package api

import (
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"errors"
	"fmt"
	"net/http"
	"strings"
	"time"
	"unicode"

	"medmon/internal/auth"
)

const (
	accessTTL     = 15 * time.Minute    // короткоживущий токен доступа (JWT)
	refreshTTL    = 30 * 24 * time.Hour // сессия (refresh-токен в cookie HttpOnly)
	resetTTL      = 30 * time.Minute    // срок действия ссылки восстановления пароля
	refreshCookie = "medmon_rt"
)

// newToken — криптографически стойкий случайный токен и его SHA-256 для хранения в БД.
func newToken() (plain, hash string) {
	b := make([]byte, 32)
	rand.Read(b)
	plain = base64.RawURLEncoding.EncodeToString(b)
	return plain, hashToken(plain)
}

func hashToken(t string) string {
	h := sha256.Sum256([]byte(t))
	return hex.EncodeToString(h[:])
}

// passwordPolicy — не короче 8 символов, буквы и цифры.
func passwordPolicy(p string) error {
	var letter, digit bool
	for _, r := range p {
		letter = letter || unicode.IsLetter(r)
		digit = digit || unicode.IsDigit(r)
	}
	if len([]rune(p)) < 8 || !letter || !digit {
		return errors.New("пароль должен быть не короче 8 символов и содержать буквы и цифры")
	}
	return nil
}

// claimsFor загружает данные пользователя для выпуска токена доступа.
func (s *Server) claimsFor(r *http.Request, userID int) (auth.Claims, error) {
	var c auth.Claims
	err := s.DB.QueryRowContext(r.Context(), `
		SELECT u.id, u.username, u.role::text, COALESCE(p.id, d.id, 0), COALESCE(u.family_id, 0)
		  FROM users u
		  LEFT JOIN patients p ON p.user_id = u.id
		  LEFT JOIN doctors d  ON d.user_id = u.id
		 WHERE u.id = $1 AND u.is_active`, userID).Scan(&c.UserID, &c.Username, &c.Role, &c.ProfileID, &c.FamilyID)
	return c, err
}

// startSession создает запись сессии, устанавливает cookie и возвращает токен доступа.
func (s *Server) startSession(w http.ResponseWriter, r *http.Request, c auth.Claims) (string, error) {
	plain, hash := newToken()
	_, err := s.DB.ExecContext(r.Context(), `
		INSERT INTO auth_sessions(user_id, token_hash, user_agent, ip_address, expires_at)
		VALUES ($1, $2, left($3, 255), $4, now() + make_interval(secs => $5))`,
		c.UserID, hash, r.UserAgent(), clientIP(r), int(refreshTTL.Seconds()))
	if err != nil {
		return "", err
	}
	s.setRefreshCookie(w, plain, refreshTTL)
	return auth.Sign(c, s.Secret, accessTTL)
}

func (s *Server) setRefreshCookie(w http.ResponseWriter, value string, ttl time.Duration) {
	http.SetCookie(w, &http.Cookie{
		Name: refreshCookie, Value: value, Path: "/api/auth",
		MaxAge: int(ttl.Seconds()), HttpOnly: true, Secure: s.SecureCookies,
		SameSite: http.SameSiteStrictMode,
	})
}

// Login проверяет пароль средствами pgcrypto, учитывает блокировку после
// пяти неудачных попыток и открывает сессию.
func (s *Server) Login(w http.ResponseWriter, r *http.Request) {
	var req loginRequest
	if err := decode(r, &req); err != nil || strings.TrimSpace(req.Username) == "" {
		writeError(w, http.StatusBadRequest, "укажите логин или e-mail и пароль")
		return
	}
	login := strings.TrimSpace(req.Username)
	var userID int
	err := s.DB.QueryRowContext(r.Context(), `SELECT id FROM check_password($1, $2)`,
		login, req.Password).Scan(&userID)
	if err != nil {
		var emailVerified, isApproved bool
		if e2 := s.DB.QueryRowContext(r.Context(), `SELECT email_verified, is_approved FROM users
			WHERE username = btrim($1) OR lower(email) = lower(btrim($1))`, login).Scan(&emailVerified, &isApproved); e2 == nil {
			if !emailVerified {
				writeError(w, http.StatusForbidden, "подтвердите e-mail: введите код из письма")
				return
			}
			if !isApproved {
				writeError(w, http.StatusForbidden, "заявка на регистрацию ожидает подтверждения главы семьи")
				return
			}
		}
		s.DB.ExecContext(r.Context(), `SELECT register_failed_login($1)`, login)
		s.audit(r, nil, "LOGIN_FAILED", "users", 0, "login="+login)
		var locked bool
		s.DB.QueryRowContext(r.Context(), `SELECT COALESCE(locked_until > now(), false)
			  FROM users WHERE username = btrim($1) OR lower(email) = lower(btrim($1))`, login).Scan(&locked)
		if locked {
			writeError(w, http.StatusTooManyRequests,
				"учетная запись временно заблокирована после 5 неудачных попыток входа, повторите через 15 минут")
			return
		}
		writeError(w, http.StatusUnauthorized, "неверный логин или пароль")
		return
	}
	var emailVerified bool
	if s.DB.QueryRowContext(r.Context(), `SELECT email_verified FROM users WHERE id = $1`, userID).Scan(&emailVerified) == nil && !emailVerified {
		writeError(w, http.StatusForbidden, "подтвердите e-mail: введите код из письма")
		return
	}
	s.DB.ExecContext(r.Context(), `UPDATE users SET failed_logins = 0, locked_until = NULL WHERE id = $1`, userID)
	c, err := s.claimsFor(r, userID)
	if err != nil {
		dbError(w, err)
		return
	}
	token, err := s.startSession(w, r, c)
	if err != nil {
		dbError(w, err)
		return
	}
	s.audit(r, &c.UserID, "LOGIN", "users", c.UserID, "Успешный вход")
	writeJSON(w, http.StatusOK, map[string]any{"token": token, "user": c})
}

// Refresh — выдача нового токена доступа по cookie сессии с ротацией
// refresh-токена. Повторное предъявление уже отозванного токена считается
// признаком его кражи: все сессии пользователя отзываются.
func (s *Server) Refresh(w http.ResponseWriter, r *http.Request) {
	ck, err := r.Cookie(refreshCookie)
	if err != nil || ck.Value == "" {
		writeError(w, http.StatusUnauthorized, "сессия не найдена")
		return
	}
	var (
		id, userID                       int
		revoked, rotated, fresh, expired bool
		left                             float64
	)
	// сравнение времени выполняется в СУБД (единый часовой пояс)
	err = s.DB.QueryRowContext(r.Context(), `SELECT id, user_id, revoked_at IS NOT NULL, rotated,
		       COALESCE(now() - revoked_at < interval '10 seconds', false),
		       expires_at <= now(), extract(epoch FROM expires_at - now())
		  FROM auth_sessions WHERE token_hash = $1`, hashToken(ck.Value)).
		Scan(&id, &userID, &revoked, &rotated, &fresh, &expired, &left)
	if err != nil || expired {
		s.setRefreshCookie(w, "", -1)
		writeError(w, http.StatusUnauthorized, "сессия истекла, войдите снова")
		return
	}
	// параллельное обновление из двух вкладок браузера: токен только что
	// ротирован другим запросом – это не признак кражи
	if revoked && rotated && fresh {
		writeError(w, http.StatusConflict, "сессия обновляется, повторите запрос")
		return
	}
	if revoked && !rotated { // сессия завершена (выход, смена пароля)
		s.setRefreshCookie(w, "", -1)
		writeError(w, http.StatusUnauthorized, "сессия завершена, войдите снова")
		return
	}
	if revoked {
		s.DB.ExecContext(r.Context(), `UPDATE auth_sessions SET revoked_at = now()
			 WHERE user_id = $1 AND revoked_at IS NULL`, userID)
		s.audit(r, &userID, "SESSION_REUSE", "auth_sessions", id, "повторное использование refresh-токена")
		s.setRefreshCookie(w, "", -1)
		writeError(w, http.StatusUnauthorized, "сессия отозвана, войдите снова")
		return
	}
	c, err := s.claimsFor(r, userID)
	if err != nil {
		s.setRefreshCookie(w, "", -1)
		writeError(w, http.StatusUnauthorized, "учетная запись заблокирована")
		return
	}
	plain, hash := newToken()
	tx, err := s.DB.BeginTx(r.Context(), nil)
	if err != nil {
		dbError(w, err)
		return
	}
	defer tx.Rollback()
	// ротация: старая запись отзывается, создается новая с тем же сроком
	if _, err = tx.Exec(`UPDATE auth_sessions SET revoked_at = now(), rotated = true WHERE id = $1`, id); err == nil {
		_, err = tx.Exec(`INSERT INTO auth_sessions(user_id, token_hash, user_agent, ip_address, created_at, expires_at)
			SELECT user_id, $2, left($3, 255), $4, created_at, expires_at FROM auth_sessions WHERE id = $1`,
			id, hash, r.UserAgent(), clientIP(r))
	}
	if err != nil || tx.Commit() != nil {
		dbError(w, fmt.Errorf("ротация сессии: %v", err))
		return
	}
	s.setRefreshCookie(w, plain, time.Duration(left)*time.Second)
	token, _ := auth.Sign(c, s.Secret, accessTTL)
	writeJSON(w, http.StatusOK, map[string]any{"token": token, "user": c})
}

// Logout завершает текущую сессию.
func (s *Server) Logout(w http.ResponseWriter, r *http.Request) {
	if ck, err := r.Cookie(refreshCookie); err == nil {
		s.DB.ExecContext(r.Context(), `UPDATE auth_sessions SET revoked_at = now()
			 WHERE token_hash = $1 AND revoked_at IS NULL`, hashToken(ck.Value))
	}
	s.setRefreshCookie(w, "", -1)
	w.WriteHeader(http.StatusNoContent)
}

// ListSessions — активные сессии текущего пользователя (устройства входа).
func (s *Server) ListSessions(w http.ResponseWriter, r *http.Request) {
	current := ""
	if ck, err := r.Cookie(refreshCookie); err == nil {
		current = hashToken(ck.Value)
	}
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT id, COALESCE(user_agent, ''), COALESCE(ip_address, ''), created_at, last_used_at, token_hash = $2
		  FROM auth_sessions
		 WHERE user_id = $1 AND revoked_at IS NULL AND expires_at > now()
		 ORDER BY last_used_at DESC`, claimsOf(r).UserID, current)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	type sess struct {
		ID        int       `json:"id"`
		UserAgent string    `json:"userAgent"`
		IP        string    `json:"ip"`
		CreatedAt time.Time `json:"createdAt"`
		LastUsed  time.Time `json:"lastUsedAt"`
		Current   bool      `json:"current"`
	}
	list := []sess{}
	for rows.Next() {
		var x sess
		rows.Scan(&x.ID, &x.UserAgent, &x.IP, &x.CreatedAt, &x.LastUsed, &x.Current)
		list = append(list, x)
	}
	writeJSON(w, http.StatusOK, list)
}

// RevokeSession — завершение выбранной сессии (выход на другом устройстве).
func (s *Server) RevokeSession(w http.ResponseWriter, r *http.Request) {
	s.DB.ExecContext(r.Context(), `UPDATE auth_sessions SET revoked_at = now()
		 WHERE id = $1 AND user_id = $2 AND revoked_at IS NULL`, pathID(r, "id"), claimsOf(r).UserID)
	w.WriteHeader(http.StatusNoContent)
}

// revokeAll — отзыв всех сессий пользователя (смена пароля, блокировка).
func (s *Server) revokeAll(r *http.Request, userID int) {
	s.DB.ExecContext(r.Context(), `UPDATE auth_sessions SET revoked_at = now()
		 WHERE user_id = $1 AND revoked_at IS NULL`, userID)
}

// ForgotPassword — запрос ссылки для восстановления пароля на e-mail.
// Ответ одинаков независимо от наличия адреса в системе (защита от перебора).
func (s *Server) ForgotPassword(w http.ResponseWriter, r *http.Request) {
	var q struct{ Email string }
	if err := decode(r, &q); err != nil || !strings.Contains(q.Email, "@") {
		writeError(w, http.StatusBadRequest, "укажите адрес электронной почты")
		return
	}
	var userID int
	var username string
	err := s.DB.QueryRowContext(r.Context(), `SELECT id, username FROM users
		 WHERE lower(email) = lower($1) AND is_active`, strings.TrimSpace(q.Email)).Scan(&userID, &username)
	if err == nil {
		plain, hash := newToken()
		_, err = s.DB.ExecContext(r.Context(), `
			WITH old AS (UPDATE password_resets SET used_at = now() WHERE user_id = $1 AND used_at IS NULL)
			INSERT INTO password_resets(user_id, token_hash, expires_at)
			VALUES ($1, $2, now() + make_interval(mins => $3))`, userID, hash, int(resetTTL.Minutes()))
		if err == nil {
			link := s.PublicURL + "/#/reset?token=" + plain
			s.enqueueMail(r, q.Email, "MedMonitor: восстановление пароля", fmt.Sprintf(
				"Здравствуйте!\n\nДля учетной записи %s запрошено восстановление пароля.\n"+
					"Перейдите по ссылке, чтобы задать новый пароль (действует 30 минут):\n%s\n\n"+
					"Если вы не запрашивали восстановление, проигнорируйте это письмо.", username, link))
			s.audit(r, &userID, "PASSWORD_RESET_REQUEST", "users", userID, "")
		}
	}
	writeJSON(w, http.StatusOK, map[string]string{
		"message": "Если адрес зарегистрирован, на него отправлено письмо со ссылкой для восстановления пароля"})
}

// ResetPassword — установка нового пароля по одноразовому токену из письма.
func (s *Server) ResetPassword(w http.ResponseWriter, r *http.Request) {
	var q struct{ Token, Password string }
	if err := decode(r, &q); err != nil || q.Token == "" {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	if err := passwordPolicy(q.Password); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	tx, err := s.DB.BeginTx(r.Context(), nil)
	if err != nil {
		dbError(w, err)
		return
	}
	defer tx.Rollback()
	var resetID, userID int
	err = tx.QueryRow(`SELECT id, user_id FROM password_resets
		 WHERE token_hash = $1 AND used_at IS NULL AND expires_at > now() FOR UPDATE`,
		hashToken(q.Token)).Scan(&resetID, &userID)
	if err != nil {
		writeError(w, http.StatusBadRequest, "ссылка недействительна или устарела, запросите новую")
		return
	}
	tx.Exec(`UPDATE password_resets SET used_at = now() WHERE id = $1`, resetID)
	tx.Exec(`UPDATE users SET password_hash = crypt($2, gen_salt('bf', 10)), password_changed_at = now(),
	                          invite_pending = FALSE, failed_logins = 0, locked_until = NULL WHERE id = $1`, userID, q.Password)
	tx.Exec(`UPDATE auth_sessions SET revoked_at = now() WHERE user_id = $1 AND revoked_at IS NULL`, userID)
	if err = tx.Commit(); err != nil {
		dbError(w, err)
		return
	}
	s.audit(r, &userID, "PASSWORD_RESET", "users", userID, "пароль изменен по ссылке из письма")
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

// ChangePassword — смена пароля авторизованным пользователем. Остальные
// сессии пользователя завершаются, текущая продолжается.
func (s *Server) ChangePassword(w http.ResponseWriter, r *http.Request) {
	var q struct{ OldPassword, NewPassword string }
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	if err := passwordPolicy(q.NewPassword); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	c := claimsOf(r)
	res, err := s.DB.ExecContext(r.Context(), `UPDATE users
		   SET password_hash = crypt($3, gen_salt('bf', 10)), password_changed_at = now()
		 WHERE id = $1 AND password_hash = crypt($2, password_hash)`, c.UserID, q.OldPassword, q.NewPassword)
	if err != nil {
		dbError(w, err)
		return
	}
	if n, _ := res.RowsAffected(); n == 0 {
		writeError(w, http.StatusBadRequest, "текущий пароль указан неверно")
		return
	}
	current := ""
	if ck, err := r.Cookie(refreshCookie); err == nil {
		current = hashToken(ck.Value)
	}
	s.DB.ExecContext(r.Context(), `UPDATE auth_sessions SET revoked_at = now()
		 WHERE user_id = $1 AND revoked_at IS NULL AND token_hash <> $2`, c.UserID, current)
	s.auditBy(r, "PASSWORD_CHANGE", "users", c.UserID, "")
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}
