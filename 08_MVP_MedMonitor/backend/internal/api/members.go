package api

import (
	"errors"
	"net/http"
	"regexp"
	"strings"
	"time"
)

// ---------------------------------------------------------------------------
// Члены семьи: учетные записи и профили здоровья, хронические заболевания
// (МКБ-10), семейный врач. Управляет составом семьи глава семьи (ADMIN).
// ---------------------------------------------------------------------------

type Member struct {
	ID         int       `json:"id"`
	UserID     int       `json:"userId"`
	Username   string    `json:"username"`
	Email      string    `json:"email"`
	Phone      string    `json:"phone"`
	Role       string    `json:"role"`
	IsActive   bool      `json:"isActive"`
	LastName   string    `json:"lastName"`
	FirstName  string    `json:"firstName"`
	MiddleName string    `json:"middleName"`
	FullName   string    `json:"fullName"`
	Relation   string    `json:"relation"`
	BirthDate  time.Time `json:"birthDate"`
	Age        int       `json:"age"`
	Gender     string    `json:"gender"`
	Address    string    `json:"address"`
	Notes      string    `json:"notes"`
	Conditions string    `json:"conditions"` // хронические заболевания: «I10 Гипертензия; …»
	Doctors    string    `json:"doctors"`
	Devices    int       `json:"devices"`
}

var memberSort = map[string]string{"name": "p.last_name, p.first_name", "age": "p.birth_date", "relation": "p.relation"}

const memberSelect = `
	SELECT p.id, u.id, u.username, u.email, COALESCE(u.phone, ''), u.role::text, u.is_active,
	       p.last_name, p.first_name, COALESCE(p.middle_name, ''),
	       p.last_name || ' ' || p.first_name || COALESCE(' ' || p.middle_name, ''), p.relation,
	       p.birth_date, date_part('year', age(p.birth_date))::int, p.gender, COALESCE(p.address, ''), p.notes,
	       COALESCE((SELECT string_agg(c.icd10_code || ' ' || i.title, '; ' ORDER BY c.icd10_code)
	                   FROM patient_conditions c JOIN icd10 i ON i.code = c.icd10_code WHERE c.patient_id = p.id), ''),
	       COALESCE((SELECT string_agg(d.last_name || ' ' || d.first_name, ', ') FROM patient_doctor pd
	                   JOIN doctors d ON d.id = pd.doctor_id WHERE pd.patient_id = p.id), ''),
	       (SELECT count(*) FROM wearable_devices wd WHERE wd.patient_id = p.id AND wd.is_active)
	  FROM patients p JOIN users u ON u.id = p.user_id`

func scanMember(sc interface{ Scan(...any) error }, m *Member) error {
	return sc.Scan(&m.ID, &m.UserID, &m.Username, &m.Email, &m.Phone, &m.Role, &m.IsActive, &m.LastName, &m.FirstName,
		&m.MiddleName, &m.FullName, &m.Relation, &m.BirthDate, &m.Age, &m.Gender, &m.Address, &m.Notes,
		&m.Conditions, &m.Doctors, &m.Devices)
}

// ListMembers — члены семьи с поиском и сортировкой; врач видит тех, кто у него наблюдается.
func (s *Server) ListMembers(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	doctor := 0
	if c.Role == "DOCTOR" {
		doctor = c.ProfileID
	}
	rows, err := s.DB.QueryContext(r.Context(), memberSelect+`
		 WHERE (p.last_name || ' ' || p.first_name || ' ' || p.relation) ILIKE '%' || $1 || '%'
		   AND (($2 = 0 AND p.family_id = $3) OR ($2 <> 0 AND EXISTS (SELECT 1 FROM patient_doctor pd WHERE pd.patient_id = p.id AND pd.doctor_id = $2)))
		 ORDER BY `+orderBy(r, memberSort, "age"), r.URL.Query().Get("q"), doctor, c.FamilyID)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	list := []Member{}
	for rows.Next() {
		var m Member
		if err := scanMember(rows, &m); err != nil {
			dbError(w, err)
			return
		}
		list = append(list, m)
	}
	writeJSON(w, http.StatusOK, list)
}

// GetMember — профиль члена семьи (член семьи — только свой).
func (s *Server) GetMember(w http.ResponseWriter, r *http.Request) {
	id := pathID(r, "id")
	if !s.canAccessPatient(r, id) {
		writeError(w, http.StatusForbidden, "доступ только к собственным данным")
		return
	}
	var m Member
	if err := scanMember(s.DB.QueryRowContext(r.Context(), memberSelect+` WHERE p.id = $1`, id), &m); err != nil {
		dbError(w, err)
		return
	}
	writeJSON(w, http.StatusOK, m)
}

type memberRequest struct {
	Username, Password, Email, Phone string
	LastName, FirstName, MiddleName  string
	Relation, BirthDate, Gender      string
	Address, Notes                   string
	GrantDoctors                     bool
}

var dateRe = regexp.MustCompile(`^\d{4}-\d{2}-\d{2}$`)

func validateMemberFields(q memberRequest) error {
	if strings.TrimSpace(q.LastName) == "" || strings.TrimSpace(q.FirstName) == "" {
		return errors.New("фамилия и имя обязательны")
	}
	if len([]rune(strings.TrimSpace(q.Username))) < 3 {
		return errors.New("логин должен содержать не менее 3 символов")
	}
	if !strings.Contains(q.Email, "@") {
		return errors.New("укажите корректный адрес e-mail")
	}
	if !dateRe.MatchString(strings.TrimSpace(q.BirthDate)) {
		return errors.New("укажите дату рождения")
	}
	if q.Gender != "M" && q.Gender != "F" {
		return errors.New("укажите пол (M или F)")
	}
	return nil
}

// CreateMember — глава семьи добавляет родственника: учетная запись и профиль
// здоровья создаются в одной транзакции. Доступ врачу открывается отдельно (или по флагу grantDoctors).
func (s *Server) CreateMember(w http.ResponseWriter, r *http.Request) {
	var q memberRequest
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	if err := validateMemberFields(q); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	// без пароля — приглашение на e-mail: член семьи сам задаст пароль по ссылке
	invite := q.Password == ""
	if invite {
		q.Password = randomPassword()
	} else if err := passwordPolicy(q.Password); err != nil {
		writeError(w, http.StatusBadRequest, err.Error())
		return
	}
	tx, err := s.DB.BeginTx(r.Context(), nil)
	if err != nil {
		dbError(w, err)
		return
	}
	defer tx.Rollback()
	c := claimsOf(r)
	var userID, id int
	err = tx.QueryRow(`INSERT INTO users(username, password_hash, email, phone, role, invite_pending, family_id)
		VALUES (btrim($1), crypt($2, gen_salt('bf', 10)), btrim($3), NULLIF(btrim($4), ''), 'PATIENT', $5, $6) RETURNING id`,
		q.Username, q.Password, q.Email, q.Phone, invite, c.FamilyID).Scan(&userID)
	if err == nil {
		err = tx.QueryRow(`INSERT INTO patients(user_id, family_id, last_name, first_name, middle_name, relation, birth_date, gender, address, notes)
			VALUES ($1, $2, btrim($3), btrim($4), NULLIF(btrim($5), ''), COALESCE(NULLIF(btrim($6), ''), 'член семьи'),
			        $7::date, $8, NULLIF(btrim($9), ''), btrim($10)) RETURNING id`,
			userID, c.FamilyID, q.LastName, q.FirstName, q.MiddleName, q.Relation, q.BirthDate, q.Gender, q.Address, q.Notes).Scan(&id)
	}
	if err == nil && q.GrantDoctors {
		_, err = tx.Exec(`INSERT INTO patient_doctor(patient_id, doctor_id) SELECT $1, id FROM doctors`, id)
	}
	if err == nil {
		err = tx.Commit()
	}
	if err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "CREATE_MEMBER", "patients", id, q.Relation)
	if invite {
		if err := s.sendInvite(r, userID, strings.TrimSpace(q.Email), strings.TrimSpace(q.Username), "член семьи"); err != nil {
			dbError(w, err)
			return
		}
	}
	writeJSON(w, http.StatusCreated, map[string]any{"id": id, "invited": invite})
}

// UpdateMember — изменение профиля и контактов члена семьи.
func (s *Server) UpdateMember(w http.ResponseWriter, r *http.Request) {
	var q memberRequest
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	id := pathID(r, "id")
	tx, err := s.DB.BeginTx(r.Context(), nil)
	if err != nil {
		dbError(w, err)
		return
	}
	defer tx.Rollback()
	_, err = tx.Exec(`UPDATE patients SET last_name = btrim($2), first_name = btrim($3), middle_name = NULLIF(btrim($4), ''),
		relation = COALESCE(NULLIF(btrim($5), ''), relation), birth_date = $6::date, gender = $7,
		address = NULLIF(btrim($8), ''), notes = btrim($9) WHERE id = $1`,
		id, q.LastName, q.FirstName, q.MiddleName, q.Relation, q.BirthDate, q.Gender, q.Address, q.Notes)
	if err == nil {
		_, err = tx.Exec(`UPDATE users u SET email = btrim($2), phone = NULLIF(btrim($3), '')
			FROM patients p WHERE p.id = $1 AND u.id = p.user_id`, id, q.Email, q.Phone)
	}
	if err == nil {
		err = tx.Commit()
	}
	if err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "UPDATE_MEMBER", "patients", id, "")
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

// DeleteUser — удаление учетной записи (профиль и данные удаляются каскадно).
func (s *Server) DeleteUser(w http.ResponseWriter, r *http.Request) {
	id, c := pathID(r, "id"), claimsOf(r)
	if id == c.UserID {
		writeError(w, http.StatusBadRequest, "нельзя удалить собственную учетную запись")
		return
	}
	res, err := s.DB.ExecContext(r.Context(), `DELETE FROM users WHERE id = $1 AND role <> 'SUPERADMIN' AND ($3 = 'SUPERADMIN' OR family_id = $2)`, id, c.FamilyID, c.Role)
	if err != nil {
		dbError(w, err)
		return
	}
	if n, _ := res.RowsAffected(); n == 0 {
		writeError(w, http.StatusNotFound, "пользователь не найден")
		return
	}
	s.auditBy(r, "DELETE", "users", id, "")
	w.WriteHeader(http.StatusNoContent)
}

// ---------------------------------------------------------------- заболевания (МКБ-10)

// SearchICD10 — поиск по справочнику МКБ-10 (код или название).
func (s *Server) SearchICD10(w http.ResponseWriter, r *http.Request) {
	rows, err := s.DB.QueryContext(r.Context(), `SELECT code, title FROM icd10
		 WHERE code ILIKE $1 || '%' OR title ILIKE '%' || $1 || '%' ORDER BY code LIMIT 30`, r.URL.Query().Get("q"))
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	type row struct{ Code, Title string }
	list := []row{}
	for rows.Next() {
		var x row
		rows.Scan(&x.Code, &x.Title)
		list = append(list, x)
	}
	writeJSON(w, http.StatusOK, list)
}

type Condition struct {
	ID        int        `json:"id"`
	Code      string     `json:"code"`
	Title     string     `json:"title"`
	Note      string     `json:"note"`
	OnsetDate *time.Time `json:"onsetDate"`
}

// ListConditions — хронические заболевания члена семьи (основание наблюдения).
func (s *Server) ListConditions(w http.ResponseWriter, r *http.Request) {
	id := pathID(r, "id")
	if !s.canAccessPatient(r, id) {
		writeError(w, http.StatusForbidden, "доступ только к собственным данным")
		return
	}
	rows, err := s.DB.QueryContext(r.Context(), `SELECT c.id, c.icd10_code, i.title, c.note, c.onset_date
		  FROM patient_conditions c JOIN icd10 i ON i.code = c.icd10_code WHERE c.patient_id = $1 ORDER BY c.icd10_code`, id)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	list := []Condition{}
	for rows.Next() {
		var c Condition
		rows.Scan(&c.ID, &c.Code, &c.Title, &c.Note, &c.OnsetDate)
		list = append(list, c)
	}
	writeJSON(w, http.StatusOK, list)
}

// AddCondition — добавление заболевания (код МКБ-10 проверяется внешним ключом).
func (s *Server) AddCondition(w http.ResponseWriter, r *http.Request) {
	var q struct{ Code, Note, OnsetDate string }
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	id := pathID(r, "id")
	if !s.canAccessPatient(r, id) {
		writeError(w, http.StatusForbidden, "член семьи не наблюдается у вас")
		return
	}
	_, err := s.DB.ExecContext(r.Context(), `INSERT INTO patient_conditions(patient_id, icd10_code, note, onset_date)
		VALUES ($1, upper(btrim($2)), btrim($3), NULLIF($4, '')::date)`, id, q.Code, q.Note, q.OnsetDate)
	if err != nil {
		if strings.Contains(err.Error(), "23503") {
			writeError(w, http.StatusBadRequest, "код отсутствует в справочнике МКБ-10")
			return
		}
		dbError(w, err)
		return
	}
	s.auditBy(r, "ADD_CONDITION", "patient_conditions", id, q.Code)
	writeJSON(w, http.StatusCreated, map[string]bool{"ok": true})
}

// DeleteCondition — удаление ошибочно внесенного заболевания.
func (s *Server) DeleteCondition(w http.ResponseWriter, r *http.Request) {
	id := pathID(r, "id")
	if !s.canAccessPatient(r, id) {
		writeError(w, http.StatusForbidden, "член семьи не наблюдается у вас")
		return
	}
	_, err := s.DB.ExecContext(r.Context(), `DELETE FROM patient_conditions WHERE id = $1 AND patient_id = $2`,
		pathID(r, "cid"), id)
	if err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "DELETE_CONDITION", "patient_conditions", pathID(r, "id"), "")
	w.WriteHeader(http.StatusNoContent)
}

// ---------------------------------------------------------------- семейный врач

// ListDoctors — врачи, приглашенные семьей; член семьи видит только своих лечащих врачей без служебных контактов.
func (s *Server) ListDoctors(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	rows, err := s.DB.QueryContext(r.Context(), `SELECT d.id, d.user_id, d.last_name || ' ' || d.first_name,
		       d.specialization, d.workplace,
		       CASE WHEN $1 = 'PATIENT' THEN '' ELSE COALESCE(u.phone, '') END,
		       CASE WHEN $1 = 'PATIENT' THEN '' ELSE u.email END,
		       CASE WHEN $1 = 'PATIENT' THEN 0 ELSE (SELECT count(*) FROM patient_doctor pd WHERE pd.doctor_id = d.id) END
		  FROM doctors d JOIN users u ON u.id = d.user_id
		 WHERE u.is_approved
		   AND (($1 = 'PATIENT' AND EXISTS (SELECT 1 FROM patient_doctor pd WHERE pd.patient_id = $2 AND pd.doctor_id = d.id))
		        OR ($1 <> 'PATIENT' AND (u.family_id = $3 OR EXISTS (SELECT 1 FROM patient_doctor pd JOIN patients p ON p.id = pd.patient_id WHERE pd.doctor_id = d.id AND p.family_id = $3))))
		 ORDER BY d.last_name`, c.Role, c.ProfileID, c.FamilyID)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	type row struct {
		ID, UserID                                    int
		Name, Specialization, Workplace, Phone, Email string
		Members                                       int
	}
	list := []row{}
	for rows.Next() {
		var x row
		rows.Scan(&x.ID, &x.UserID, &x.Name, &x.Specialization, &x.Workplace, &x.Phone, &x.Email, &x.Members)
		list = append(list, x)
	}
	writeJSON(w, http.StatusOK, list)
}

// SetMemberDoctor — открыть или закрыть врачу доступ к данным члена семьи.
func (s *Server) SetMemberDoctor(w http.ResponseWriter, r *http.Request) {
	var q struct {
		DoctorID int
		Access   bool
	}
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	id := pathID(r, "id")
	if !s.canAccessPatient(r, id) {
		writeError(w, http.StatusForbidden, "доступ запрещен")
		return
	}
	var err error
	if q.Access {
		_, err = s.DB.ExecContext(r.Context(), `INSERT INTO patient_doctor(patient_id, doctor_id) VALUES ($1, $2)
			ON CONFLICT DO NOTHING`, id, q.DoctorID)
	} else {
		_, err = s.DB.ExecContext(r.Context(), `DELETE FROM patient_doctor WHERE patient_id = $1 AND doctor_id = $2`, id, q.DoctorID)
	}
	if err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, map[bool]string{true: "DOCTOR_ACCESS", false: "DOCTOR_REVOKE"}[q.Access], "patient_doctor", id, "")
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}
