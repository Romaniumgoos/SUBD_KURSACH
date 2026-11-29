package api

import (
	"fmt"
	"net/http"
	"strings"
	"time"
)

// Приглашения по электронной почте и первичная настройка системы.
//
// Члена семьи или семейного врача глава семьи может добавить без пароля:
// учетная запись создается с недоступным случайным паролем, а на указанный
// e-mail уходит письмо с одноразовой ссылкой (действует 72 часа), по которой
// приглашенный сам задает пароль. Ссылка использует ту же таблицу
// password_resets и тот же обработчик /api/auth/reset, что и восстановление пароля.

const inviteTTL = 72 * time.Hour

// sendInvite создает одноразовую ссылку и ставит письмо-приглашение в очередь email_outbox.
func (s *Server) sendInvite(r *http.Request, userID int, email, username, who string) error {
	plain, hash := newToken()
	_, err := s.DB.ExecContext(r.Context(), `
		WITH old AS (UPDATE password_resets SET used_at = now() WHERE user_id = $1 AND used_at IS NULL)
		INSERT INTO password_resets(user_id, token_hash, expires_at)
		VALUES ($1, $2, now() + make_interval(hours => $3))`, userID, hash, int(inviteTTL.Hours()))
	if err != nil {
		return err
	}
	link := s.PublicURL + "/#/reset?invite=1&token=" + plain
	s.enqueueMail(r, email, "Приглашение в MedMonitor Home", fmt.Sprintf(
		"Здравствуйте!\n\nВас пригласили в семейную систему мониторинга здоровья MedMonitor Home (%s).\n"+
			"Ваш логин: %s\n\nЧтобы завершить регистрацию, задайте пароль по ссылке (действует 72 часа):\n%s\n\n"+
			"После этого войдите в систему со своим логином и паролем.\n"+
			"Если вы не ожидали это письмо, просто проигнорируйте его.", who, username, link))
	return nil
}

// randomPassword — пароль, который никто не знает: до перехода по ссылке войти нельзя.
func randomPassword() string {
	p, _ := newToken()
	return p + "a1"
}

// InviteUser — повторная отправка приглашения (например, если ссылка устарела).
func (s *Server) InviteUser(w http.ResponseWriter, r *http.Request) {
	id := pathID(r, "id")
	var email, username string
	var role string
	err := s.DB.QueryRowContext(r.Context(), `SELECT email, username, role::text FROM users WHERE id = $1 AND is_active`, id).
		Scan(&email, &username, &role)
	if err != nil {
		writeError(w, http.StatusNotFound, "активный пользователь не найден")
		return
	}
	who := map[string]string{"DOCTOR": "семейный врач", "PATIENT": "член семьи", "ADMIN": "глава семьи"}[role]
	if err := s.sendInvite(r, id, email, username, who); err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "INVITE", "users", id, email)
	writeJSON(w, http.StatusOK, map[string]string{"message": "Приглашение отправлено на " + email})
}

// SetupStatus — нужна ли первичная настройка (в системе еще нет главы семьи).
func (s *Server) SetupStatus(w http.ResponseWriter, r *http.Request) {
	var exists bool
	if err := s.DB.QueryRowContext(r.Context(), `SELECT EXISTS (SELECT 1 FROM users WHERE role = 'ADMIN')`).Scan(&exists); err != nil {
		dbError(w, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]bool{"needed": !exists})
}

// Setup — первичная настройка: создание семьи и учетной записи главы семьи.
// Доступна только пока в системе нет ни одного главы семьи.
func (s *Server) Setup(w http.ResponseWriter, r *http.Request) {
	var q memberRequest
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	if strings.TrimSpace(q.LastName) == "" || strings.TrimSpace(q.FirstName) == "" {
		writeError(w, http.StatusBadRequest, "фамилия и имя обязательны")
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
	// блокировка исключает одновременное создание двух глав семьи
	tx.Exec(`SELECT pg_advisory_xact_lock(4711)`)
	var exists bool
	tx.QueryRow(`SELECT EXISTS (SELECT 1 FROM users WHERE role = 'ADMIN')`).Scan(&exists)
	if exists {
		writeError(w, http.StatusConflict, "семья уже создана, войдите под учетной записью главы семьи")
		return
	}
	var userID, id int
	err = tx.QueryRow(`INSERT INTO users(username, password_hash, email, phone, role)
		VALUES (btrim($1), crypt($2, gen_salt('bf', 10)), btrim($3), NULLIF(btrim($4), ''), 'ADMIN') RETURNING id`,
		q.Username, q.Password, q.Email, q.Phone).Scan(&userID)
	if err == nil {
		err = tx.QueryRow(`INSERT INTO patients(user_id, last_name, first_name, middle_name, relation, birth_date, gender)
			VALUES ($1, btrim($2), btrim($3), NULLIF(btrim($4), ''), 'глава семьи', $5::date, $6) RETURNING id`,
			userID, q.LastName, q.FirstName, q.MiddleName, q.BirthDate, q.Gender).Scan(&id)
	}
	if err == nil {
		err = tx.Commit()
	}
	if err != nil {
		dbError(w, err)
		return
	}
	s.audit(r, &userID, "SETUP", "users", userID, "создана семья и учетная запись главы семьи")
	writeJSON(w, http.StatusCreated, map[string]int{"id": userID})
}

// Register — самостоятельная регистрация нового члена семьи: учетная запись создается
// с ролью PATIENT в статусе ожидания подтверждения главой семьи (is_approved = false).
func (s *Server) Register(w http.ResponseWriter, r *http.Request) {
	var q memberRequest
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	if err := validateMemberFields(q); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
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
	var hasAdmin bool
	tx.QueryRow(`SELECT EXISTS (SELECT 1 FROM users WHERE role = 'ADMIN' AND is_active)`).Scan(&hasAdmin)
	if !hasAdmin {
		writeError(w, http.StatusConflict, "семья еще не создана, выполните первичную настройку")
		return
	}
	var userID, id int
	err = tx.QueryRow(`INSERT INTO users(username, password_hash, email, phone, role, is_active, is_approved)
		VALUES (btrim($1), crypt($2, gen_salt('bf', 10)), btrim($3), NULLIF(btrim($4), ''), 'PATIENT', FALSE, FALSE) RETURNING id`,
		q.Username, q.Password, q.Email, q.Phone).Scan(&userID)
	if err == nil {
		err = tx.QueryRow(`INSERT INTO patients(user_id, last_name, first_name, middle_name, relation, birth_date, gender, address, notes)
			VALUES ($1, btrim($2), btrim($3), NULLIF(btrim($4), ''), COALESCE(NULLIF(btrim($5), ''), 'член семьи'),
			        $6::date, $7, NULLIF(btrim($8), ''), btrim($9)) RETURNING id`,
			userID, q.LastName, q.FirstName, q.MiddleName, q.Relation, q.BirthDate, q.Gender, q.Address, q.Notes).Scan(&id)
	}
	if err == nil {
		err = tx.Commit()
	}
	if err != nil {
		dbError(w, err)
		return
	}
	var adminEmail string
	s.DB.QueryRowContext(r.Context(), `SELECT email FROM users WHERE role = 'ADMIN' AND is_active ORDER BY id LIMIT 1`).Scan(&adminEmail)
	if adminEmail != "" {
		s.enqueueMail(r, adminEmail, "MedMonitor: новая заявка на регистрацию", fmt.Sprintf(
			"Пользователь %s %s (%s, %s) подал заявку на присоединение к семье.\nПодтвердите или отклоните заявку в разделе «Пользователи».",
			strings.TrimSpace(q.LastName), strings.TrimSpace(q.FirstName), strings.TrimSpace(q.Username), strings.TrimSpace(q.Email)))
	}
	s.audit(r, &userID, "REGISTER_REQUEST", "users", userID, strings.TrimSpace(q.Email))
	writeJSON(w, http.StatusCreated, map[string]any{
		"ok":      true,
		"pending": true,
		"message": "Заявка на регистрацию отправлена главе семьи. Вы сможете войти после подтверждения.",
	})
}
