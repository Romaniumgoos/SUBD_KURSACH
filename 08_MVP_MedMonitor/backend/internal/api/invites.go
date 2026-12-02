package api

import (
	"crypto/rand"
	"fmt"
	"net/http"
	"strings"
	"time"
)

func newFamilyCode() string {
	const alpha = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
	buf := make([]byte, 6)
	_, _ = rand.Read(buf)
	out := make([]byte, 6)
	for i, b := range buf {
		out[i] = alpha[int(b)%len(alpha)]
	}
	return "FAM-" + string(out)
}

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
	id, c := pathID(r, "id"), claimsOf(r)
	var email, username string
	var role string
	err := s.DB.QueryRowContext(r.Context(), `SELECT email, username, role::text FROM users WHERE id = $1 AND is_active AND ($3 = 'SUPERADMIN' OR family_id = $2)`, id, c.FamilyID, c.Role).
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
	var userID, famID, id int
	famCode := newFamilyCode()
	famName := "Семья " + strings.TrimSpace(q.LastName)
	err = tx.QueryRow(`INSERT INTO families(name, invite_code) VALUES ($1, $2) RETURNING id`, famName, famCode).Scan(&famID)
	if err == nil {
		err = tx.QueryRow(`INSERT INTO users(username, password_hash, email, phone, role, family_id)
			VALUES (btrim($1), crypt($2, gen_salt('bf', 10)), btrim($3), NULLIF(btrim($4), ''), 'ADMIN', $5) RETURNING id`,
			q.Username, q.Password, q.Email, q.Phone, famID).Scan(&userID)
	}
	if err == nil {
		err = tx.QueryRow(`INSERT INTO patients(user_id, family_id, last_name, first_name, middle_name, relation, birth_date, gender)
			VALUES ($1, $2, btrim($3), btrim($4), NULLIF(btrim($5), ''), 'глава семьи', $6::date, $7) RETURNING id`,
			userID, famID, q.LastName, q.FirstName, q.MiddleName, q.BirthDate, q.Gender).Scan(&id)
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

type registerRequest struct {
	memberRequest
	Role           string `json:"role"`
	FamilyCode     string `json:"familyCode"`
	FamilyName     string `json:"familyName"`
	Specialization string `json:"specialization"`
	Workplace      string `json:"workplace"`
	License        string `json:"license"`
}

// Register — самостоятельная регистрация с выбором роли:
//   - ADMIN: создание новой семьи (выдается уникальный код семьи, вход открыт сразу);
//   - PATIENT: заявка на присоединение к семье по коду семьи (ожидает одобрения главы семьи);
//   - DOCTOR: заявка врача на подключение по коду семьи (ожидает одобрения главы семьи).
func (s *Server) Register(w http.ResponseWriter, r *http.Request) {
	var q registerRequest
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	role := strings.ToUpper(strings.TrimSpace(q.Role))
	if role == "" {
		role = "PATIENT"
	}
	if role != "PATIENT" && role != "DOCTOR" && role != "ADMIN" {
		writeError(w, http.StatusBadRequest, "укажите роль: PATIENT, DOCTOR или ADMIN")
		return
	}
	if len([]rune(strings.TrimSpace(q.Username))) < 3 || !strings.Contains(q.Email, "@") ||
		strings.TrimSpace(q.LastName) == "" || strings.TrimSpace(q.FirstName) == "" {
		writeError(w, http.StatusBadRequest, "логин (от 3 символов), e-mail, фамилия и имя обязательны")
		return
	}
	if err := passwordPolicy(q.Password); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	if role == "DOCTOR" {
		if strings.TrimSpace(q.Specialization) == "" || strings.TrimSpace(q.License) == "" {
			writeError(w, http.StatusBadRequest, "для врача укажите специализацию и номер лицензии")
			return
		}
	} else {
		if err := validateMemberFields(q.memberRequest); err != nil {
			writeError(w, http.StatusBadRequest, err.Error())
			return
		}
	}

	tx, err := s.DB.BeginTx(r.Context(), nil)
	if err != nil {
		dbError(w, err)
		return
	}
	defer tx.Rollback()

	if role == "ADMIN" {
		famName := strings.TrimSpace(q.FamilyName)
		if famName == "" {
			famName = "Семья " + strings.TrimSpace(q.LastName)
		}
		famCode := newFamilyCode()
		var famID, userID, pid int
		err = tx.QueryRow(`INSERT INTO families(name, invite_code) VALUES ($1, $2) RETURNING id`, famName, famCode).Scan(&famID)
		if err == nil {
			err = tx.QueryRow(`INSERT INTO users(username, password_hash, email, phone, role, is_active, is_approved, family_id)
				VALUES (btrim($1), crypt($2, gen_salt('bf', 10)), btrim($3), NULLIF(btrim($4), ''), 'ADMIN', TRUE, TRUE, $5) RETURNING id`,
				q.Username, q.Password, q.Email, q.Phone, famID).Scan(&userID)
		}
		if err == nil {
			err = tx.QueryRow(`INSERT INTO patients(user_id, family_id, last_name, first_name, middle_name, relation, birth_date, gender, address, notes)
				VALUES ($1, $2, btrim($3), btrim($4), NULLIF(btrim($5), ''), 'глава семьи', $6::date, $7, NULLIF(btrim($8), ''), btrim($9)) RETURNING id`,
				userID, famID, q.LastName, q.FirstName, q.MiddleName, q.BirthDate, q.Gender, q.Address, q.Notes).Scan(&pid)
		}
		if err == nil {
			err = tx.Commit()
		}
		if err != nil {
			dbError(w, err)
			return
		}
		s.audit(r, &userID, "REGISTER_FAMILY", "families", famID, famName+" ("+famCode+")")
		writeJSON(w, http.StatusCreated, map[string]any{
			"ok":         true,
			"pending":    false,
			"familyCode": famCode,
			"familyName": famName,
			"message":    fmt.Sprintf("Семья «%s» создана! Код для приглашения родных и врача: %s. Теперь можно войти.", famName, famCode),
		})
		return
	}

	code := strings.TrimSpace(q.FamilyCode)
	if code == "" {
		writeError(w, http.StatusBadRequest, "укажите код семьи, к которой вы присоединяетесь")
		return
	}
	var famID int
	var famName string
	if err := tx.QueryRow(`SELECT id, name FROM families WHERE upper(invite_code) = upper(btrim($1))`, code).Scan(&famID, &famName); err != nil {
		writeError(w, http.StatusNotFound, "семья с таким кодом не найдена")
		return
	}

	var userID, profileID int
	err = tx.QueryRow(`INSERT INTO users(username, password_hash, email, phone, role, is_active, is_approved, family_id)
		VALUES (btrim($1), crypt($2, gen_salt('bf', 10)), btrim($3), NULLIF(btrim($4), ''), $5::user_role, FALSE, FALSE, $6) RETURNING id`,
		q.Username, q.Password, q.Email, q.Phone, role, famID).Scan(&userID)
	if err == nil {
		if role == "DOCTOR" {
			err = tx.QueryRow(`INSERT INTO doctors(user_id, last_name, first_name, specialization, workplace, license_number)
				VALUES ($1, btrim($2), btrim($3), btrim($4), COALESCE(NULLIF(btrim($5), ''), ''), btrim($6)) RETURNING id`,
				userID, q.LastName, q.FirstName, q.Specialization, q.Workplace, q.License).Scan(&profileID)
		} else {
			err = tx.QueryRow(`INSERT INTO patients(user_id, family_id, last_name, first_name, middle_name, relation, birth_date, gender, address, notes)
				VALUES ($1, $2, btrim($3), btrim($4), NULLIF(btrim($5), ''), COALESCE(NULLIF(btrim($6), ''), 'член семьи'),
				        $7::date, $8, NULLIF(btrim($9), ''), btrim($10)) RETURNING id`,
				userID, famID, q.LastName, q.FirstName, q.MiddleName, q.Relation, q.BirthDate, q.Gender, q.Address, q.Notes).Scan(&profileID)
		}
	}
	if err == nil {
		err = tx.Commit()
	}
	if err != nil {
		dbError(w, err)
		return
	}

	var adminEmail string
	s.DB.QueryRowContext(r.Context(), `SELECT email FROM users WHERE role = 'ADMIN' AND is_active AND family_id = $1 ORDER BY id LIMIT 1`, famID).Scan(&adminEmail)
	roleLabel := "пациента"
	if role == "DOCTOR" {
		roleLabel = "врача"
	}
	if adminEmail != "" {
		s.enqueueMail(r, adminEmail, "MedMonitor: новая заявка на регистрацию", fmt.Sprintf(
			"Пользователь %s %s (%s, %s) подал заявку в семью «%s» в роли %s.\nПодтвердите или отклоните заявку в разделе «Пользователи».",
			strings.TrimSpace(q.LastName), strings.TrimSpace(q.FirstName), strings.TrimSpace(q.Username), strings.TrimSpace(q.Email), famName, roleLabel))
	}
	s.audit(r, &userID, "REGISTER_REQUEST", "users", userID, fmt.Sprintf("%s (%s -> %s)", strings.TrimSpace(q.Email), role, famName))
	writeJSON(w, http.StatusCreated, map[string]any{
		"ok":      true,
		"pending": true,
		"message": fmt.Sprintf("Заявка на присоединение к семье «%s» отправлена главе семьи. Вы сможете войти после подтверждения.", famName),
	})
}
