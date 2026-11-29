package api

import (
	"net/http"
	"strings"
	"time"
)

type User struct {
	ID        int       `json:"id"`
	Username  string    `json:"username"`
	FullName  string    `json:"fullName"`
	Email     string    `json:"email"`
	Phone     string    `json:"phone"`
	Role      string    `json:"role"`
	IsActive  bool      `json:"isActive"`
	CreatedAt time.Time `json:"createdAt"`
}

var userSort = map[string]string{"username": "u.username", "role": "u.role", "created": "u.created_at", "name": "full_name"}

// ListUsers — учетные записи с поиском, фильтром по роли и сортировкой.
func (s *Server) ListUsers(w http.ResponseWriter, r *http.Request) {
	q := r.URL.Query()
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT u.id, u.username, COALESCE(p.last_name || ' ' || p.first_name || ' (' || p.relation || ')',
		       d.last_name || ' ' || d.first_name || ' (семейный врач)', 'Глава семьи') AS full_name,
		       u.email, COALESCE(u.phone, ''), u.role::text, u.is_active, u.created_at
		  FROM users u
		  LEFT JOIN patients p ON p.user_id = u.id LEFT JOIN doctors d ON d.user_id = u.id
		 WHERE ($1 = '' OR u.role::text = $1)
		   AND (u.username ILIKE '%' || $2 || '%' OR u.email ILIKE '%' || $2 || '%')
		 ORDER BY `+orderBy(r, userSort, "created"), q.Get("role"), q.Get("q"))
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	list := []User{}
	for rows.Next() {
		var u User
		rows.Scan(&u.ID, &u.Username, &u.FullName, &u.Email, &u.Phone, &u.Role, &u.IsActive, &u.CreatedAt)
		list = append(list, u)
	}
	writeJSON(w, http.StatusOK, list)
}

// CreateDoctor — глава семьи приглашает семейного врача: учетная запись врача
// получает доступ к данным всех членов семьи (доступ можно ограничить).
func (s *Server) CreateDoctor(w http.ResponseWriter, r *http.Request) {
	var q struct {
		Username, Password, Email, Phone    string
		FirstName, LastName, Specialization string
		Workplace, License                  string
	}
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	// без пароля — приглашение на e-mail: врач сам задаст пароль по ссылке
	invite := q.Password == ""
	if invite {
		if !strings.Contains(q.Email, "@") {
			writeError(w, http.StatusBadRequest, "для приглашения укажите e-mail врача или задайте пароль")
			return
		}
		q.Password = randomPassword()
	} else if err := passwordPolicy(q.Password); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	q.Username, q.Email = strings.TrimSpace(q.Username), strings.TrimSpace(q.Email)
	tx, err := s.DB.BeginTx(r.Context(), nil)
	if err != nil {
		dbError(w, err)
		return
	}
	defer tx.Rollback()
	var id, doctor int
	err = tx.QueryRow(`INSERT INTO users(username, password_hash, email, phone, role)
		VALUES ($1, crypt($2, gen_salt('bf', 10)), $3, NULLIF($4, ''), 'DOCTOR') RETURNING id`,
		q.Username, q.Password, q.Email, q.Phone).Scan(&id)
	if err == nil {
		err = tx.QueryRow(`INSERT INTO doctors(user_id, first_name, last_name, specialization, workplace, license_number)
			VALUES ($1, $2, $3, $4, $5, $6) RETURNING id`,
			id, q.FirstName, q.LastName, q.Specialization, q.Workplace, q.License).Scan(&doctor)
	}
	if err == nil {
		_, err = tx.Exec(`INSERT INTO patient_doctor(patient_id, doctor_id) SELECT id, $1 FROM patients`, doctor)
	}
	if err == nil {
		err = tx.Commit()
	}
	if err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "CREATE_DOCTOR", "users", id, q.LastName)
	if invite {
		if err := s.sendInvite(r, id, q.Email, q.Username, "семейный врач"); err != nil {
			dbError(w, err)
			return
		}
	}
	writeJSON(w, http.StatusCreated, map[string]any{"id": id, "invited": invite})
}

// SetUserActive — блокировка/разблокировка учетной записи.
func (s *Server) SetUserActive(w http.ResponseWriter, r *http.Request) {
	var q struct{ Active bool }
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	id := pathID(r, "id")
	if id == claimsOf(r).UserID {
		writeError(w, http.StatusBadRequest, "нельзя заблокировать собственную учетную запись")
		return
	}
	// разблокировка также снимает временную блокировку после подбора пароля
	if _, err := s.DB.ExecContext(r.Context(), `UPDATE users SET is_active = $2,
		       failed_logins = 0, locked_until = NULL WHERE id = $1`, id, q.Active); err != nil {
		dbError(w, err)
		return
	}
	if !q.Active {
		s.revokeAll(r, id) // заблокированный пользователь теряет все сессии
	}
	s.auditBy(r, map[bool]string{true: "UNBLOCK", false: "BLOCK"}[q.Active], "users", id, "")
	writeJSON(w, http.StatusOK, map[string]bool{"active": q.Active})
}

// ListAudit — журнал аудита действий пользователей.
func (s *Server) ListAudit(w http.ResponseWriter, r *http.Request) {
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT a.id, a.created_at, COALESCE(u.username, '—'), a.action, a.entity,
		       COALESCE(a.entity_id, 0), COALESCE(a.details, ''), COALESCE(a.ip_address, '')
		  FROM audit_log a LEFT JOIN users u ON u.id = a.user_id
		 WHERE ($1 = '' OR a.action = $1)
		 ORDER BY a.created_at DESC LIMIT 200`, r.URL.Query().Get("action"))
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	type entry struct {
		ID                   int
		At                   time.Time
		User, Action, Entity string
		EntityID             int
		Details, IP          string
	}
	list := []entry{}
	for rows.Next() {
		var e entry
		rows.Scan(&e.ID, &e.At, &e.User, &e.Action, &e.Entity, &e.EntityID, &e.Details, &e.IP)
		list = append(list, e)
	}
	writeJSON(w, http.StatusOK, list)
}
