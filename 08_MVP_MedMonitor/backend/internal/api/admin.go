package api

import (
	"net/http"
	"strings"
	"time"
)

type User struct {
	ID            int       `json:"id"`
	Username      string    `json:"username"`
	FullName      string    `json:"fullName"`
	Email         string    `json:"email"`
	Phone         string    `json:"phone"`
	Role          string    `json:"role"`
	FamilyName    string    `json:"familyName"`
	IsActive      bool      `json:"isActive"`
	IsApproved    bool      `json:"isApproved"`
	InvitePending bool      `json:"invitePending"`
	CreatedAt     time.Time `json:"createdAt"`
}

var userSort = map[string]string{"username": "u.username", "role": "u.role", "created": "u.created_at", "name": "full_name"}

// ListUsers — учетные записи с поиском, фильтром по роли, статусом ожидания и сортировкой.
func (s *Server) ListUsers(w http.ResponseWriter, r *http.Request) {
	q, c := r.URL.Query(), claimsOf(r)
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT u.id, u.username, COALESCE(p.last_name || ' ' || p.first_name || ' (' || p.relation || ')',
		       d.last_name || ' ' || d.first_name || ' (семейный врач)',
		       CASE WHEN u.role = 'SUPERADMIN' THEN 'Системный администратор' ELSE 'Глава семьи' END) AS full_name,
		       u.email, COALESCE(u.phone, ''), u.role::text, COALESCE(f.name, 'Система'),
		       u.is_active, u.is_approved, u.invite_pending, u.created_at
		  FROM users u
		  LEFT JOIN patients p ON p.user_id = u.id
		  LEFT JOIN doctors d ON d.user_id = u.id
		  LEFT JOIN families f ON f.id = u.family_id
		 WHERE ($5 = 'SUPERADMIN' OR u.family_id = $4)
		   AND ($1 = '' OR u.role::text = $1)
		   AND ($3 <> 'pending' OR NOT u.is_approved)
		   AND (u.username ILIKE '%' || $2 || '%' OR u.email ILIKE '%' || $2 || '%')
		 ORDER BY u.is_approved ASC, `+orderBy(r, userSort, "created"), q.Get("role"), q.Get("q"), q.Get("status"), c.FamilyID, c.Role)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	list := []User{}
	for rows.Next() {
		var u User
		rows.Scan(&u.ID, &u.Username, &u.FullName, &u.Email, &u.Phone, &u.Role, &u.FamilyName, &u.IsActive, &u.IsApproved, &u.InvitePending, &u.CreatedAt)
		list = append(list, u)
	}
	writeJSON(w, http.StatusOK, list)
}

// CreateDoctor — глава семьи приглашает семейного врача.
// Доступ к отдельным членам семьи открывается точечно (или флагом grantAll).
func (s *Server) CreateDoctor(w http.ResponseWriter, r *http.Request) {
	var q struct {
		Username, Password, Email, Phone    string
		FirstName, LastName, Specialization string
		Workplace, License                  string
		GrantAll                            bool
	}
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	if strings.TrimSpace(q.LastName) == "" || strings.TrimSpace(q.FirstName) == "" || strings.TrimSpace(q.Specialization) == "" || strings.TrimSpace(q.License) == "" {
		writeError(w, http.StatusBadRequest, "укажите ФИО, специализацию и номер лицензии врача")
		return
	}
	if len([]rune(strings.TrimSpace(q.Username))) < 3 || !strings.Contains(q.Email, "@") {
		writeError(w, http.StatusBadRequest, "укажите корректный логин (от 3 символов) и e-mail врача")
		return
	}
	// без пароля — приглашение на e-mail: врач сам задаст пароль по ссылке
	invite := q.Password == ""
	if invite {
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
	c := claimsOf(r)
	var id, doctor int
	err = tx.QueryRow(`INSERT INTO users(username, password_hash, email, phone, role, invite_pending, family_id)
		VALUES ($1, crypt($2, gen_salt('bf', 10)), $3, NULLIF($4, ''), 'DOCTOR', $5, $6) RETURNING id`,
		q.Username, q.Password, q.Email, q.Phone, invite, c.FamilyID).Scan(&id)
	if err == nil {
		err = tx.QueryRow(`INSERT INTO doctors(user_id, first_name, last_name, specialization, workplace, license_number)
			VALUES ($1, btrim($2), btrim($3), btrim($4), btrim($5), btrim($6)) RETURNING id`,
			id, q.FirstName, q.LastName, q.Specialization, q.Workplace, q.License).Scan(&doctor)
	}
	if err == nil && q.GrantAll {
		_, err = tx.Exec(`INSERT INTO patient_doctor(patient_id, doctor_id) SELECT id, $1 FROM patients WHERE family_id = $2`, doctor, c.FamilyID)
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
	id, c := pathID(r, "id"), claimsOf(r)
	if id == c.UserID {
		writeError(w, http.StatusBadRequest, "нельзя заблокировать собственную учетную запись")
		return
	}
	// разблокировка также снимает временную блокировку после подбора пароля
	if _, err := s.DB.ExecContext(r.Context(), `UPDATE users SET is_active = $2,
		       failed_logins = 0, locked_until = NULL WHERE id = $1 AND role <> 'SUPERADMIN' AND ($4 = 'SUPERADMIN' OR family_id = $3)`, id, q.Active, c.FamilyID, c.Role); err != nil {
		dbError(w, err)
		return
	}
	if !q.Active {
		s.revokeAll(r, id) // заблокированный пользователь теряет все сессии
	}
	s.auditBy(r, map[bool]string{true: "UNBLOCK", false: "BLOCK"}[q.Active], "users", id, "")
	writeJSON(w, http.StatusOK, map[string]bool{"active": q.Active})
}

// ApproveUser — подтверждение заявки самостоятельно зарегистрированного члена семьи.
func (s *Server) ApproveUser(w http.ResponseWriter, r *http.Request) {
	id, c := pathID(r, "id"), claimsOf(r)
	var email, username string
	err := s.DB.QueryRowContext(r.Context(), `
		UPDATE users SET is_approved = TRUE, is_active = TRUE
		 WHERE id = $1 AND ($3 = 'SUPERADMIN' OR family_id = $2) AND NOT is_approved
		 RETURNING email, username`, id, c.FamilyID, c.Role).Scan(&email, &username)
	if err != nil {
		writeError(w, http.StatusNotFound, "заявка не найдена или уже подтверждена")
		return
	}
	s.enqueueMail(r, email, "MedMonitor: регистрация подтверждена",
		"Здравствуйте!\n\nГлава семьи подтвердил вашу учетную запись ("+username+").\nТеперь вы можете войти в MedMonitor Home под своим логином или e-mail.")
	s.auditBy(r, "APPROVE_USER", "users", id, email)
	writeJSON(w, http.StatusOK, map[string]bool{"approved": true})
}

// SetUserRole — изменение роли члена семьи между ADMIN (глава семьи) и PATIENT.
func (s *Server) SetUserRole(w http.ResponseWriter, r *http.Request) {
	var q struct{ Role string }
	if err := decode(r, &q); err != nil || (q.Role != "ADMIN" && q.Role != "PATIENT") {
		writeError(w, http.StatusBadRequest, "допустимы роли ADMIN или PATIENT")
		return
	}
	id, c := pathID(r, "id"), claimsOf(r)
	if id == c.UserID {
		writeError(w, http.StatusBadRequest, "нельзя изменить собственную роль")
		return
	}
	var curRole string
	if err := s.DB.QueryRowContext(r.Context(), `SELECT role::text FROM users WHERE id = $1 AND ($3 = 'SUPERADMIN' OR family_id = $2)`, id, c.FamilyID, c.Role).Scan(&curRole); err != nil {
		writeError(w, http.StatusNotFound, "пользователь не найден")
		return
	}
	if curRole == "DOCTOR" || curRole == "SUPERADMIN" {
		writeError(w, http.StatusBadRequest, "нельзя изменить роль врача или системного администратора")
		return
	}
	if _, err := s.DB.ExecContext(r.Context(), `UPDATE users SET role = $2::user_role WHERE id = $1`, id, q.Role); err != nil {
		dbError(w, err)
		return
	}
	s.revokeAll(r, id)
	s.auditBy(r, "SET_ROLE", "users", id, q.Role)
	writeJSON(w, http.StatusOK, map[string]string{"role": q.Role})
}

// ListAudit — журнал аудита действий пользователей.
func (s *Server) ListAudit(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT a.id, a.created_at, COALESCE(u.username, '—'), a.action, a.entity,
		       COALESCE(a.entity_id, 0), COALESCE(a.details, ''), COALESCE(a.ip_address, '')
		  FROM audit_log a LEFT JOIN users u ON u.id = a.user_id
		 WHERE ($3 = 'SUPERADMIN' OR u.family_id = $2) AND ($1 = '' OR a.action = $1)
		 ORDER BY a.created_at DESC LIMIT 200`, r.URL.Query().Get("action"), c.FamilyID, c.Role)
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

// ListFamilies — список всех семей системы для глобального администратора (SUPERADMIN).
func (s *Server) ListFamilies(w http.ResponseWriter, r *http.Request) {
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT f.id, f.name, f.invite_code, f.created_at,
		       COALESCE((SELECT p.last_name || ' ' || p.first_name FROM users u LEFT JOIN patients p ON p.user_id = u.id
		                  WHERE u.family_id = f.id AND u.role = 'ADMIN' ORDER BY u.id LIMIT 1), '—'),
		       COALESCE((SELECT u.email FROM users u WHERE u.family_id = f.id AND u.role = 'ADMIN' ORDER BY u.id LIMIT 1), '—'),
		       (SELECT count(*) FROM patients p WHERE p.family_id = f.id),
		       (SELECT count(*) FROM users u WHERE u.family_id = f.id),
		       (SELECT count(*) FROM users u WHERE u.family_id = f.id AND NOT u.is_approved),
		       (SELECT count(*) FROM wearable_devices d JOIN patients p ON p.id = d.patient_id WHERE p.family_id = f.id AND d.is_active),
		       (SELECT count(*) FROM alerts a JOIN patients p ON p.id = a.patient_id WHERE p.family_id = f.id AND a.acknowledged_at IS NULL)
		  FROM families f
		 ORDER BY f.id`)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	type fam struct {
		ID         int       `json:"id"`
		Name       string    `json:"name"`
		InviteCode string    `json:"inviteCode"`
		CreatedAt  time.Time `json:"createdAt"`
		HeadName   string    `json:"headName"`
		HeadEmail  string    `json:"headEmail"`
		Members    int       `json:"members"`
		Users      int       `json:"users"`
		Pending    int       `json:"pending"`
		Devices    int       `json:"devices"`
		OpenAlerts int       `json:"openAlerts"`
	}
	list := []fam{}
	for rows.Next() {
		var x fam
		rows.Scan(&x.ID, &x.Name, &x.InviteCode, &x.CreatedAt, &x.HeadName, &x.HeadEmail, &x.Members, &x.Users, &x.Pending, &x.Devices, &x.OpenAlerts)
		list = append(list, x)
	}
	writeJSON(w, http.StatusOK, list)
}

// DeleteFamily — удаление семьи (каскадно удаляет пользователей, профили и данные этой семьи).
func (s *Server) DeleteFamily(w http.ResponseWriter, r *http.Request) {
	id := pathID(r, "id")
	var name string
	if err := s.DB.QueryRowContext(r.Context(), `DELETE FROM families WHERE id = $1 RETURNING name`, id).Scan(&name); err != nil {
		writeError(w, http.StatusNotFound, "семья не найдена")
		return
	}
	s.auditBy(r, "DELETE_FAMILY", "families", id, name)
	w.WriteHeader(http.StatusNoContent)
}
