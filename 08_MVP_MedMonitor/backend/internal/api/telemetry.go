package api

import (
	"fmt"
	"net/http"
	"strings"
	"time"
)

type measurement struct {
	Pulse      *int      `json:"pulse"`
	SpO2       *int      `json:"spo2"`
	Steps      *int      `json:"steps"`
	RecordedAt time.Time `json:"recordedAt"`
	// дополнительные показатели по кодам справочника vital_types:
	// {"HRV": 41, "SKIN_TEMP": 33.2, "CALORIES": 1850}
	Vitals map[string]float64 `json:"vitals"`
	// WATCH – датчики часов (по умолчанию); DEVICE – медицинский прибор,
	// данные которого переданы из Health Connect телефона пациента
	Source string `json:"source"`
	// кнопка «Мне плохо» на часах
	SOS bool `json:"sos"`
}

// IngestTelemetry — прием пакета измерений от часов Wear OS.
// Устройство аутентифицируется по UID и секретному ключу (хэш BCrypt в БД),
// оповещения формирует триггер iot_logs_check_vitals. Повторно отправленные
// измерения (тот же момент времени) пропускаются – часы могут безопасно
// повторять отправку после обрыва связи.
func (s *Server) IngestTelemetry(w http.ResponseWriter, r *http.Request) {
	var req struct{ Measurements []measurement }
	if err := decode(r, &req); err != nil || len(req.Measurements) == 0 || len(req.Measurements) > 500 {
		writeError(w, http.StatusBadRequest, "ожидается от 1 до 500 измерений")
		return
	}
	now := time.Now().UTC()
	for _, m := range req.Measurements {
		if m.RecordedAt.IsZero() || m.RecordedAt.After(now.Add(5*time.Minute)) || m.RecordedAt.Before(now.AddDate(0, 0, -30)) {
			writeError(w, http.StatusBadRequest, "время измерения вне допустимого диапазона (не старше 30 суток и не в будущем)")
			return
		}
		if m.Pulse == nil && m.SpO2 == nil && m.Steps == nil && len(m.Vitals) == 0 && !m.SOS {
			writeError(w, http.StatusBadRequest, "измерение не содержит показателей")
			return
		}
	}
	known, err := s.vitalCodes(r)
	if err != nil {
		dbError(w, err)
		return
	}
	for _, m := range req.Measurements {
		if m.Source != "" && m.Source != "WATCH" && m.Source != "DEVICE" {
			writeError(w, http.StatusBadRequest, "источник измерения: WATCH или DEVICE")
			return
		}
		for code := range m.Vitals {
			if !known[code] || (m.Source != "DEVICE" && (code == "PULSE" || code == "SPO2")) {
				writeError(w, http.StatusBadRequest, "неизвестный показатель "+code)
				return
			}
		}
	}
	device := r.Header.Get("X-Device-Id")
	var patientID int
	err = s.DB.QueryRowContext(r.Context(), `SELECT patient_id FROM wearable_devices
		 WHERE device_uid = $1 AND is_active AND api_key_hash = crypt($2, api_key_hash)`,
		device, normalizeKey(r.Header.Get("X-Device-Key"))).Scan(&patientID)
	if err != nil {
		writeError(w, http.StatusUnauthorized, "устройство не зарегистрировано")
		return
	}
	tx, err := s.DB.BeginTx(r.Context(), nil)
	if err != nil {
		dbError(w, err)
		return
	}
	defer tx.Rollback()
	var alertsBefore, alertsAfter int
	tx.QueryRow(`SELECT count(*) FROM alerts WHERE patient_id = $1`, patientID).Scan(&alertsBefore)
	accepted := 0
	vitals := 0
	for _, m := range req.Measurements {
		if m.SOS && m.RecordedAt.After(now.Add(-10*time.Minute)) {
			if _, err := tx.Exec(`INSERT INTO alerts(patient_id, level, message, metric_code, created_at)
				VALUES ($1, 'CRITICAL', 'Нажата кнопка «Мне плохо» (смарт-часы)', 'SOS', $2)`, patientID, toClinic(m.RecordedAt)); err != nil {
				dbError(w, err)
				return
			}
		}
		src := m.Source
		if src == "" {
			src = "WATCH"
		}
		for code, v := range m.Vitals {
			ok, err := insertDeviceVital(tx, patientID, device, src, code, v, toClinic(m.RecordedAt))
			if err != nil {
				dbError(w, err)
				return
			}
			if ok {
				vitals++
			}
		}
		if m.Pulse == nil && m.SpO2 == nil && m.Steps == nil {
			continue
		}
		res, err := tx.Exec(`INSERT INTO iot_logs(patient_id, device_id, pulse_bpm, spo2_percent, steps, recorded_at)
			VALUES ($1, $2, $3, $4, $5, $6) ON CONFLICT (device_id, recorded_at) DO NOTHING`,
			patientID, device, m.Pulse, m.SpO2, m.Steps, toClinic(m.RecordedAt))
		if err != nil {
			dbError(w, err)
			return
		}
		n, _ := res.RowsAffected()
		accepted += int(n)
	}
	tx.Exec(`UPDATE wearable_devices SET last_seen_at = now() WHERE device_uid = $1`, device)
	tx.QueryRow(`SELECT count(*) FROM alerts WHERE patient_id = $1`, patientID).Scan(&alertsAfter)
	if err = tx.Commit(); err != nil {
		dbError(w, err)
		return
	}
	withStream := 0
	for _, m := range req.Measurements {
		if m.Pulse != nil || m.SpO2 != nil || m.Steps != nil {
			withStream++
		}
	}
	writeJSON(w, http.StatusAccepted, map[string]int{
		"accepted": accepted, "duplicates": withStream - accepted, "vitals": vitals, "alerts": alertsAfter - alertsBefore})
}

// GetTelemetry — временной ряд показателей; при периоде более суток
// значения агрегируются по часам средствами СУБД.
func (s *Server) GetTelemetry(w http.ResponseWriter, r *http.Request) {
	id := pathID(r, "id")
	if !s.canAccessPatient(r, id) {
		writeError(w, http.StatusForbidden, "доступ запрещен")
		return
	}
	hours := queryInt(r, "hours", 24)
	bucket := "minute"
	if hours > 24 {
		bucket = "hour"
	}
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT date_trunc($2, recorded_at) AS t,
		       round(avg(pulse_bpm))::int, round(avg(spo2_percent))::int,
		       max(pulse_bpm), min(spo2_percent), max(steps)
		  FROM iot_logs
		 WHERE patient_id = $1
		   AND recorded_at >= (SELECT max(recorded_at) FROM iot_logs WHERE patient_id = $1)
		                      - make_interval(hours => $3)
		 GROUP BY 1 ORDER BY 1`, id, bucket, hours)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	type point struct {
		T                 time.Time `json:"t"`
		Pulse, SpO2       *int
		MaxPulse, MinSpO2 *int
		Steps             *int
	}
	list := []point{}
	for rows.Next() {
		var p point
		rows.Scan(&p.T, &p.Pulse, &p.SpO2, &p.MaxPulse, &p.MinSpO2, &p.Steps)
		list = append(list, p)
	}
	writeJSON(w, http.StatusOK, list)
}

type Alert struct {
	ID          int        `json:"id"`
	PatientID   int        `json:"patientId"`
	PatientName string     `json:"patientName"`
	Level       string     `json:"level"`
	Message     string     `json:"message"`
	MetricCode  string     `json:"metricCode"`
	CreatedAt   time.Time  `json:"createdAt"`
	Escalation  int        `json:"escalation"` // 0 – член семьи, 1 – глава семьи, 2 – врач
	AckAt       *time.Time `json:"acknowledgedAt"`
	AckBy       string     `json:"acknowledgedBy"`
	SeenAt      *time.Time `json:"patientSeenAt"`
}

// ListAlerts — журнал оповещений. Член семьи видит свои; врач — оповещения,
// эскалированные до него (уровень 2), если не запрошен конкретный член семьи.
func (s *Server) ListAlerts(w http.ResponseWriter, r *http.Request) {
	c, q := claimsOf(r), r.URL.Query()
	patient, minEsc := queryInt(r, "patientId", 0), 0
	if c.Role == "PATIENT" {
		patient = c.ProfileID
	} else if c.Role == "DOCTOR" {
		if patient != 0 && !s.isTreatingDoctor(r, patient, c.ProfileID) {
			writeError(w, http.StatusForbidden, "доступ запрещен")
			return
		}
		if patient == 0 && q.Get("all") != "1" {
			minEsc = 2
		}
	}
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT a.id, a.patient_id, p.first_name || ' (' || p.relation || ')', a.level::text, a.message,
		       a.metric_code, a.created_at, a.escalation_level, a.acknowledged_at,
		       COALESCE(d.last_name || ' ' || d.first_name, pa.first_name, u.username, ''), a.patient_seen_at
		  FROM alerts a JOIN patients p ON p.id = a.patient_id
		  LEFT JOIN users u ON u.id = a.acknowledged_by
		  LEFT JOIN doctors d ON d.user_id = a.acknowledged_by
		  LEFT JOIN patients pa ON pa.user_id = a.acknowledged_by
		 WHERE ($1 = 0 OR a.patient_id = $1) AND a.escalation_level >= $2
		   AND ($3 = FALSE OR a.acknowledged_at IS NULL)
		   AND (($4 <> 'ADMIN' OR p.family_id = $6)
		        AND ($4 <> 'DOCTOR' OR EXISTS (SELECT 1 FROM patient_doctor pd WHERE pd.patient_id = a.patient_id AND pd.doctor_id = $5)))
		 ORDER BY a.acknowledged_at IS NULL DESC, a.level DESC, a.created_at DESC
		 LIMIT 200`, patient, minEsc, q.Get("open") == "1", c.Role, c.ProfileID, c.FamilyID)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	list := []Alert{}
	for rows.Next() {
		var a Alert
		rows.Scan(&a.ID, &a.PatientID, &a.PatientName, &a.Level, &a.Message, &a.MetricCode,
			&a.CreatedAt, &a.Escalation, &a.AckAt, &a.AckBy, &a.SeenAt)
		list = append(list, a)
	}
	writeJSON(w, http.StatusOK, list)
}

// AckAlert — глава семьи или врач отмечает, что меры приняты.
func (s *Server) AckAlert(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	res, err := s.DB.ExecContext(r.Context(), `
		UPDATE alerts SET acknowledged_by = $2, acknowledged_at = LOCALTIMESTAMP(0)
		 WHERE id = $1 AND acknowledged_at IS NULL
		   AND ($3 <> 'DOCTOR' OR EXISTS (SELECT 1 FROM patient_doctor pd WHERE pd.patient_id = alerts.patient_id AND pd.doctor_id = $4))`,
		pathID(r, "id"), c.UserID, c.Role, c.ProfileID)
	if err != nil {
		dbError(w, err)
		return
	}
	if n, _ := res.RowsAffected(); n == 0 {
		writeError(w, http.StatusConflict, "оповещение уже обработано")
		return
	}
	s.auditBy(r, "ACK", "alerts", pathID(r, "id"), "")
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

// ConfirmAlert — член семьи подтверждает, что ознакомился с уведомлением
// (после этого оно не эскалируется главе семьи).
func (s *Server) ConfirmAlert(w http.ResponseWriter, r *http.Request) {
	_, err := s.DB.ExecContext(r.Context(), `UPDATE alerts SET patient_seen_at = LOCALTIMESTAMP(0)
		 WHERE id = $1 AND patient_id = $2 AND patient_seen_at IS NULL`,
		pathID(r, "id"), claimsOf(r).ProfileID)
	if err != nil {
		dbError(w, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

// SOS — кнопка «Мне плохо»: критическое оповещение сразу главе семьи и врачу.
func (s *Server) SOS(w http.ResponseWriter, r *http.Request) {
	var q struct{ Comment string }
	decode(r, &q)
	pid := claimsOf(r).ProfileID
	if pid == 0 {
		writeError(w, http.StatusBadRequest, "кнопка доступна члену семьи")
		return
	}
	if err := s.raiseSOS(r, pid, q.Comment, "приложение"); err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "SOS", "alerts", pid, q.Comment)
	writeJSON(w, http.StatusCreated, map[string]bool{"ok": true})
}

func (s *Server) raiseSOS(r *http.Request, patient int, comment, via string) error {
	msg := "Нажата кнопка «Мне плохо» (" + via + ")"
	if c := strings.TrimSpace(comment); c != "" {
		if len([]rune(c)) > 200 {
			c = string([]rune(c)[:200])
		}
		msg += ": " + c
	}
	_, err := s.DB.ExecContext(r.Context(), `INSERT INTO alerts(patient_id, level, message, metric_code, created_at)
		VALUES ($1, 'CRITICAL', $2, 'SOS', LOCALTIMESTAMP(0))`, patient, msg)
	return err
}

func (s *Server) ListThresholds(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	pid := queryInt(r, "patientId", 0)
	if c.Role == "PATIENT" {
		pid = c.ProfileID
	} else if pid != 0 && !s.canAccessPatient(r, pid) {
		writeError(w, http.StatusForbidden, "доступ запрещен")
		return
	}
	hist := queryInt(r, "history", 0) == 1
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT t.id, COALESCE(t.patient_id, 0), COALESCE(p.first_name || ' (' || p.relation || ')', 'Общая норма'),
		       t.metric_code, vt.name, vt.unit, t.min_value, t.max_value, COALESCE(u.username, '—'), t.valid_from, t.valid_to
		  FROM medical_thresholds t
		  JOIN vital_types vt ON vt.code = t.metric_code
		  LEFT JOIN patients p ON p.id = t.patient_id
		  LEFT JOIN users u ON u.id = t.set_by
		 WHERE ($4 OR t.valid_to IS NULL) AND ($1 = 0 OR t.patient_id = $1 OR t.patient_id IS NULL)
		   AND ($2 <> 'DOCTOR' OR t.patient_id IS NULL OR EXISTS (SELECT 1 FROM patient_doctor pd WHERE pd.patient_id = t.patient_id AND pd.doctor_id = $3))
		 ORDER BY t.patient_id NULLS FIRST, vt.sort_order, t.valid_from DESC`, pid, c.Role, c.ProfileID, hist)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	type th struct {
		ID, PatientID           int
		Patient, Metric         string
		MetricName, Unit        string
		Min, Max                float64
		Doctor                  string
		From                    time.Time
		To                      *time.Time
	}
	list := []th{}
	for rows.Next() {
		var t th
		rows.Scan(&t.ID, &t.PatientID, &t.Patient, &t.Metric, &t.MetricName, &t.Unit, &t.Min, &t.Max, &t.Doctor, &t.From, &t.To)
		list = append(list, t)
	}
	writeJSON(w, http.StatusOK, list)
}

// SetThreshold — установка нормы с проверкой физиологического диапазона и ролей:
// семейный врач (DOCTOR) задает индивидуальные нормы своим пациентам;
// глава семьи (ADMIN) может корректировать только общие базовые нормы (patientId = 0).
func (s *Server) SetThreshold(w http.ResponseWriter, r *http.Request) {
	var q struct {
		PatientID int
		Metric    string
		Min, Max  float64
	}
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	c := claimsOf(r)
	if c.Role == "DOCTOR" {
		if q.PatientID <= 0 {
			writeError(w, http.StatusForbidden, "врач устанавливает индивидуальную норму конкретному пациенту")
			return
		}
		if !s.canAccessPatient(r, q.PatientID) {
			writeError(w, http.StatusForbidden, "член семьи не наблюдается у вас")
			return
		}
	} else if c.Role == "ADMIN" {
		if q.PatientID != 0 {
			writeError(w, http.StatusForbidden, "индивидуальную медицинскую норму устанавливает семейный врач")
			return
		}
	}
	var name string
	var vMin, vMax float64
	err := s.DB.QueryRowContext(r.Context(), `SELECT name, valid_min, valid_max FROM vital_types WHERE code = $1`, q.Metric).
		Scan(&name, &vMin, &vMax)
	if err != nil {
		writeError(w, http.StatusBadRequest, "неизвестный показатель "+q.Metric)
		return
	}
	if q.Min >= q.Max {
		writeError(w, http.StatusBadRequest, "нижняя граница нормы должна быть меньше верхней")
		return
	}
	if q.Min < vMin || q.Max > vMax {
		writeError(w, http.StatusBadRequest, fmt.Sprintf("границы для «%s» должны быть в диапазоне %g–%g", name, vMin, vMax))
		return
	}
	tx, err := s.DB.BeginTx(r.Context(), nil)
	if err != nil {
		dbError(w, err)
		return
	}
	defer tx.Rollback()
	if q.PatientID == 0 {
		_, err = tx.Exec(`UPDATE medical_thresholds SET valid_to = GREATEST(LOCALTIMESTAMP, valid_from + interval '1 second')
			 WHERE patient_id IS NULL AND metric_code = $1 AND valid_to IS NULL`, q.Metric)
	} else {
		_, err = tx.Exec(`UPDATE medical_thresholds SET valid_to = GREATEST(LOCALTIMESTAMP, valid_from + interval '1 second')
			 WHERE patient_id = $1 AND metric_code = $2 AND valid_to IS NULL`, q.PatientID, q.Metric)
	}
	if err == nil {
		_, err = tx.Exec(`INSERT INTO medical_thresholds(patient_id, metric_code, min_value, max_value, set_by, valid_from)
			VALUES (NULLIF($1, 0), $2, $3, $4, $5, date_trunc('minute', LOCALTIMESTAMP))`, q.PatientID, q.Metric, q.Min, q.Max, c.UserID)
	}
	if err == nil {
		err = tx.Commit()
	}
	if err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "SET_THRESHOLD", "medical_thresholds", q.PatientID, q.Metric)
	writeJSON(w, http.StatusCreated, map[string]bool{"ok": true})
}

// ResetThreshold — сброс индивидуальной нормы пациента обратно к общей (доступно врачу).
func (s *Server) ResetThreshold(w http.ResponseWriter, r *http.Request) {
	pid := queryInt(r, "patientId", 0)
	metric := strings.TrimSpace(r.URL.Query().Get("metric"))
	if pid <= 0 || metric == "" {
		writeError(w, http.StatusBadRequest, "укажите patientId и metric")
		return
	}
	if !s.canAccessPatient(r, pid) {
		writeError(w, http.StatusForbidden, "член семьи не наблюдается у вас")
		return
	}
	res, err := s.DB.ExecContext(r.Context(), `
		UPDATE medical_thresholds SET valid_to = GREATEST(LOCALTIMESTAMP, valid_from + interval '1 second')
		 WHERE patient_id = $1 AND metric_code = $2 AND valid_to IS NULL`, pid, metric)
	if err != nil {
		dbError(w, err)
		return
	}
	if n, _ := res.RowsAffected(); n == 0 {
		writeError(w, http.StatusNotFound, "активная индивидуальная норма не найдена")
		return
	}
	s.auditBy(r, "RESET_THRESHOLD", "medical_thresholds", pid, metric)
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}
