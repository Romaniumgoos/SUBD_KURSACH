package api

import (
	"crypto/rand"
	"encoding/hex"
	"net/http"
	"strings"
	"time"
)

type Device struct {
	ID           int        `json:"id"`
	PatientID    int        `json:"patientId"`
	PatientName  string     `json:"patientName"`
	DeviceUID    string     `json:"deviceUid"`
	Model        string     `json:"model"`
	RegisteredAt time.Time  `json:"registeredAt"`
	IsActive     bool       `json:"isActive"`
	LastSeen     *time.Time `json:"lastSeen"`
	Measurements int        `json:"measurements"`
}

// ListDevices — зарегистрированные смарт-часы с датой последней передачи данных.
func (s *Server) ListDevices(w http.ResponseWriter, r *http.Request) {
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT d.id, d.patient_id, p.first_name || ' (' || p.relation || ')', d.device_uid,
		       COALESCE(d.model, ''), d.registered_at, d.is_active, d.last_seen_at,
		       (SELECT count(*) FROM iot_logs l WHERE l.device_id = d.device_uid)
		     + (SELECT count(*) FROM vital_signs v WHERE v.device_id = d.device_uid)
		  FROM wearable_devices d JOIN patients p ON p.id = d.patient_id
		 WHERE p.family_id = $1
		 ORDER BY d.registered_at DESC`, claimsOf(r).FamilyID)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	list := []Device{}
	for rows.Next() {
		var d Device
		rows.Scan(&d.ID, &d.PatientID, &d.PatientName, &d.DeviceUID, &d.Model,
			&d.RegisteredAt, &d.IsActive, &d.LastSeen, &d.Measurements)
		list = append(list, d)
	}
	writeJSON(w, http.StatusOK, list)
}

// RegisterDevice — регистрация часов пациента. Секретный ключ генерируется
// криптографически стойким генератором, возвращается один раз и хранится
// в базе данных только в виде хэша BCrypt.
func (s *Server) RegisterDevice(w http.ResponseWriter, r *http.Request) {
	var q struct {
		PatientID int
		DeviceUID string
		DeviceKey string // ключ с экрана часов; если пуст – генерируется сервером
		Model     string
	}
	if err := decode(r, &q); err != nil || q.DeviceUID == "" || q.PatientID == 0 {
		writeError(w, http.StatusBadRequest, "укажите члена семьи и идентификатор устройства")
		return
	}
	key := normalizeKey(q.DeviceKey)
	if key == "" {
		raw := make([]byte, 16)
		rand.Read(raw)
		key = hex.EncodeToString(raw)
	} else if len(key) < 12 {
		writeError(w, http.StatusBadRequest, "ключ устройства не короче 12 символов")
		return
	}
	var id int
	err := s.DB.QueryRowContext(r.Context(), `
		INSERT INTO wearable_devices(patient_id, device_uid, api_key_hash, model)
		VALUES ($1, $2, crypt($3, gen_salt('bf', 8)), NULLIF($4, '')) RETURNING id`,
		q.PatientID, q.DeviceUID, key, q.Model).Scan(&id)
	if err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "CREATE", "wearable_devices", id, q.DeviceUID)
	writeJSON(w, http.StatusCreated, map[string]any{"id": id, "deviceUid": q.DeviceUID, "deviceKey": key})
}

// SetDeviceActive — отключение утерянных или замененных часов.
func (s *Server) SetDeviceActive(w http.ResponseWriter, r *http.Request) {
	var q struct{ Active bool }
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	if _, err := s.DB.ExecContext(r.Context(),
		`UPDATE wearable_devices SET is_active = $2 WHERE id = $1`, pathID(r, "id"), q.Active); err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, map[bool]string{true: "UNBLOCK", false: "BLOCK"}[q.Active], "wearable_devices", pathID(r, "id"), "")
	writeJSON(w, http.StatusOK, map[string]bool{"active": q.Active})
}

// deviceAuth — аутентификация носимого устройства по заголовкам X-Device-Id / X-Device-Key.
func (s *Server) deviceAuth(r *http.Request) (patientID int, patientName string, ok bool) {
	err := s.DB.QueryRowContext(r.Context(), `
		SELECT d.patient_id, p.first_name || ' ' || p.last_name
		  FROM wearable_devices d JOIN patients p ON p.id = d.patient_id
		 WHERE d.device_uid = $1 AND d.is_active AND d.api_key_hash = crypt($2, d.api_key_hash)`,
		r.Header.Get("X-Device-Id"), normalizeKey(r.Header.Get("X-Device-Key"))).Scan(&patientID, &patientName)
	return patientID, patientName, err == nil
}

// DevicePing — проверка подключения часов: возвращает имя пациента,
// за которым закреплено устройство.
func (s *Server) DevicePing(w http.ResponseWriter, r *http.Request) {
	_, name, ok := s.deviceAuth(r)
	if !ok {
		writeError(w, http.StatusUnauthorized, "устройство не зарегистрировано")
		return
	}
	writeJSON(w, http.StatusOK, map[string]string{"patient": name})
}

// DeviceCompanion — сводка для экрана смарт-часов: владелец, приемы лекарств на сегодня и открытые оповещения.
func (s *Server) DeviceCompanion(w http.ResponseWriter, r *http.Request) {
	pid, name, ok := s.deviceAuth(r)
	if !ok {
		writeError(w, http.StatusUnauthorized, "устройство не зарегистрировано")
		return
	}
	intakes, err := s.intakes(r.Context(), pid, "CURRENT_DATE", "CURRENT_DATE + 1")
	if err != nil {
		dbError(w, err)
		return
	}
	type watchAlert struct {
		ID        int64     `json:"id"`
		Level     string    `json:"level"`
		Message   string    `json:"message"`
		CreatedAt time.Time `json:"createdAt"`
	}
	alerts := []watchAlert{}
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT id, level::text, message, created_at
		  FROM alerts
		 WHERE patient_id = $1 AND patient_seen_at IS NULL AND acknowledged_at IS NULL
		   AND created_at > LOCALTIMESTAMP - interval '7 days'
		 ORDER BY level DESC, created_at DESC LIMIT 5`, pid)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	for rows.Next() {
		var a watchAlert
		if rows.Scan(&a.ID, &a.Level, &a.Message, &a.CreatedAt) == nil {
			alerts = append(alerts, a)
		}
	}
	writeJSON(w, http.StatusOK, map[string]any{
		"patient": name,
		"intakes": intakes,
		"alerts":  alerts,
	})
}

// DeviceMarkIntake — отметка приема лекарства прямо со смарт-часов (вызывает mark_intake и списывает остаток).
func (s *Server) DeviceMarkIntake(w http.ResponseWriter, r *http.Request) {
	pid, _, ok := s.deviceAuth(r)
	if !ok {
		writeError(w, http.StatusUnauthorized, "устройство не зарегистрировано")
		return
	}
	var q struct{ Status string }
	if r.ContentLength > 0 {
		if err := decode(r, &q); err != nil {
			writeError(w, http.StatusBadRequest, "некорректный запрос")
			return
		}
	}
	if q.Status == "" {
		q.Status = "TAKEN"
	}
	if q.Status != "TAKEN" && q.Status != "SKIPPED" {
		writeError(w, http.StatusBadRequest, "допустимы статусы TAKEN или SKIPPED")
		return
	}
	id := pathID(r, "id")
	var done bool
	if err := s.DB.QueryRowContext(r.Context(),
		`SELECT COALESCE(mark_intake($1, $2, $3::intake_status), false)`, id, pid, q.Status).Scan(&done); err != nil {
		dbError(w, err)
		return
	}
	if !done {
		writeError(w, http.StatusConflict, "прием недоступен для отметки (вне окна или другое устройство)")
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"ok": true, "status": q.Status})
}

// DeviceConfirmAlert — подтверждение прочтения оповещения на экране смарт-часов.
func (s *Server) DeviceConfirmAlert(w http.ResponseWriter, r *http.Request) {
	pid, _, ok := s.deviceAuth(r)
	if !ok {
		writeError(w, http.StatusUnauthorized, "устройство не зарегистрировано")
		return
	}
	s.DB.ExecContext(r.Context(), `UPDATE alerts SET patient_seen_at = COALESCE(patient_seen_at, LOCALTIMESTAMP(0)) WHERE id = $1 AND patient_id = $2`,
		pathID(r, "id"), pid)
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

// normalizeKey — ключ устройства без дефисов и пробелов, в нижнем регистре
// (на экране часов ключ показывается группами по четыре символа).
func normalizeKey(k string) string {
	return strings.ReplaceAll(strings.ToLower(strings.TrimSpace(k)), "-", "")
}
