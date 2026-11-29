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
		 ORDER BY d.registered_at DESC`)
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

// DevicePing — проверка подключения часов: возвращает имя пациента,
// за которым закреплено устройство.
func (s *Server) DevicePing(w http.ResponseWriter, r *http.Request) {
	var name string
	err := s.DB.QueryRowContext(r.Context(), `
		SELECT p.first_name || ' ' || p.last_name
		  FROM wearable_devices d JOIN patients p ON p.id = d.patient_id
		 WHERE d.device_uid = $1 AND d.is_active AND d.api_key_hash = crypt($2, d.api_key_hash)`,
		r.Header.Get("X-Device-Id"), normalizeKey(r.Header.Get("X-Device-Key"))).Scan(&name)
	if err != nil {
		writeError(w, http.StatusUnauthorized, "устройство не зарегистрировано")
		return
	}
	writeJSON(w, http.StatusOK, map[string]string{"patient": name})
}

// normalizeKey — ключ устройства без дефисов и пробелов, в нижнем регистре
// (на экране часов ключ показывается группами по четыре символа).
func normalizeKey(k string) string {
	return strings.ReplaceAll(strings.ToLower(strings.TrimSpace(k)), "-", "")
}
