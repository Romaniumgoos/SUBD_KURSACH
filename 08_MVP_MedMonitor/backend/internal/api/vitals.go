package api

import (
	"database/sql"
	"net/http"
	"strings"
	"time"
)

// Расширенная телеметрия: справочник показателей (vital_types, коды LOINC)
// и единый журнал vital_signs. Значения приходят из трех источников:
// смарт-часы (WATCH), медицинские приборы через Health Connect на телефоне
// пациента (DEVICE) и дневник пациента (MANUAL). Проверку диапазона, нормы
// и формирование оповещений выполняют триггеры СУБД.

// dailyVital — суточные накопительные показатели часов: за день хранится одно
// (максимальное) значение, повторные пакеты его только обновляют.
var dailyVital = map[string]bool{"CALORIES": true, "DISTANCE": true, "FLOORS": true}

type vitalType struct {
	Code, Loinc, Name, Unit, Category string
	ValidMin, ValidMax                float64
	Decimals                          int
	NormMin, NormMax                  *float64
}

// VitalTypes — справочник показателей с действующей нормой: общей
// или, при указании patientId, индивидуальной нормой пациента.
func (s *Server) VitalTypes(w http.ResponseWriter, r *http.Request) {
	pid := queryInt(r, "patientId", 0)
	if pid != 0 && !s.canAccessPatient(r, pid) {
		writeError(w, http.StatusForbidden, "доступ запрещен")
		return
	}
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT t.code, t.loinc_code, t.name, t.unit, t.category::text, t.valid_min, t.valid_max, t.decimals, th.min_value, th.max_value
		  FROM vital_types t
		  LEFT JOIN LATERAL get_threshold(NULLIF($1, 0), t.code, LOCALTIMESTAMP) th ON true
		 ORDER BY t.sort_order`, pid)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	list := []vitalType{}
	for rows.Next() {
		var v vitalType
		rows.Scan(&v.Code, &v.Loinc, &v.Name, &v.Unit, &v.Category, &v.ValidMin, &v.ValidMax, &v.Decimals, &v.NormMin, &v.NormMax)
		list = append(list, v)
	}
	writeJSON(w, http.StatusOK, list)
}

// LatestVitals — последнее значение каждого показателя пациента с нормой
// и признаком выхода за нее (функция latest_vitals).
func (s *Server) LatestVitals(w http.ResponseWriter, r *http.Request) {
	id := pathID(r, "id")
	if !s.canAccessPatient(r, id) {
		writeError(w, http.StatusForbidden, "доступ запрещен")
		return
	}
	rows, err := s.DB.QueryContext(r.Context(), `SELECT * FROM latest_vitals($1)`, id)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	type item struct {
		Code, Name, Unit, Category string
		Decimals                   int
		Value                      float64
		At                         time.Time
		Source                     string
		NormMin, NormMax           *float64
		InNorm                     *bool
	}
	list := []item{}
	for rows.Next() {
		var v item
		rows.Scan(&v.Code, &v.Name, &v.Unit, &v.Decimals, &v.Category, &v.Value, &v.At, &v.Source, &v.NormMin, &v.NormMax, &v.InNorm)
		list = append(list, v)
	}
	writeJSON(w, http.StatusOK, list)
}

// VitalSeries — временной ряд одного показателя за период; поток часов
// (пульс, SpO2) при периоде больше двух суток усредняется по часам.
func (s *Server) VitalSeries(w http.ResponseWriter, r *http.Request) {
	id := pathID(r, "id")
	if !s.canAccessPatient(r, id) {
		writeError(w, http.StatusForbidden, "доступ запрещен")
		return
	}
	code := r.URL.Query().Get("type")
	days := queryInt(r, "days", 14)
	if days > 365 {
		days = 365
	}
	bucket := "second"
	if (code == "PULSE" || code == "SPO2") && days > 2 {
		bucket = "hour"
	}
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT date_trunc($3, recorded_at) AS t, avg(value), min(value), max(value), min(source::text)
		  FROM v_vital_signs
		 WHERE patient_id = $1 AND type_code = $2 AND recorded_at >= LOCALTIMESTAMP - make_interval(days => $4)
		 GROUP BY 1 ORDER BY 1`, id, code, bucket, days)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	type point struct {
		T           time.Time `json:"t"`
		V, Min, Max float64
		Source      string
	}
	list := []point{}
	for rows.Next() {
		var p point
		rows.Scan(&p.T, &p.V, &p.Min, &p.Max, &p.Source)
		list = append(list, p)
	}
	writeJSON(w, http.StatusOK, list)
}

// VitalEntries — журнал измерений дневника и приборов (без потока часов).
func (s *Server) VitalEntries(w http.ResponseWriter, r *http.Request) {
	id := pathID(r, "id")
	if !s.canAccessPatient(r, id) {
		writeError(w, http.StatusForbidden, "доступ запрещен")
		return
	}
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT v.id, v.type_code, t.name, t.unit, t.decimals, v.value, v.recorded_at, v.source::text,
		       COALESCE(v.device_id, ''), COALESCE(v.note, ''), v.entered_by = $2,
		       CASE WHEN th.min_value IS NULL THEN NULL ELSE v.value BETWEEN th.min_value AND th.max_value END
		  FROM vital_signs v JOIN vital_types t ON t.code = v.type_code
		  LEFT JOIN LATERAL get_threshold(v.patient_id, v.type_code, v.recorded_at) th ON true
		 WHERE v.patient_id = $1 AND v.source <> 'WATCH' AND ($4 = '' OR t.category::text = $4)
		 ORDER BY v.recorded_at DESC, t.sort_order LIMIT $3`, id, claimsOf(r).UserID, queryInt(r, "limit", 60), r.URL.Query().Get("category"))
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	type entry struct {
		ID                   int64
		Code, Name, Unit     string
		Decimals             int
		Value                float64
		At                   time.Time
		Source, Device, Note string
		Mine                 bool
		InNorm               *bool
	}
	list := []entry{}
	for rows.Next() {
		var e entry
		rows.Scan(&e.ID, &e.Code, &e.Name, &e.Unit, &e.Decimals, &e.Value, &e.At, &e.Source, &e.Device, &e.Note, &e.Mine, &e.InNorm)
		list = append(list, e)
	}
	writeJSON(w, http.StatusOK, list)
}

// AddVitals — запись дневника: пациент (или врач на приеме) вносит одно или
// несколько значений, измеренных в один момент, например давление и пульс.
func (s *Server) AddVitals(w http.ResponseWriter, r *http.Request) {
	id := pathID(r, "id")
	c := claimsOf(r)
	if !s.canAccessPatient(r, id) {
		writeError(w, http.StatusForbidden, "доступ запрещен")
		return
	}
	var q struct {
		RecordedAt string // местное время поликлиники: 2026-11-04T08:15
		Note       string
		Values     map[string]float64
	}
	if err := decode(r, &q); err != nil || len(q.Values) == 0 || len(q.Values) > 10 {
		writeError(w, http.StatusBadRequest, "укажите от 1 до 10 показателей")
		return
	}
	at := wallNow()
	if q.RecordedAt != "" {
		t, err := time.ParseInLocation("2006-01-02T15:04", q.RecordedAt, time.UTC)
		if err != nil {
			writeError(w, http.StatusBadRequest, "время измерения задается в формате ГГГГ-ММ-ДДTЧЧ:ММ")
			return
		}
		at = t
	}
	if at.After(wallNow().Add(5*time.Minute)) || at.Before(wallNow().AddDate(0, 0, -30)) {
		writeError(w, http.StatusBadRequest, "время измерения – не в будущем и не старше 30 суток")
		return
	}
	if len([]rune(q.Note)) > 255 {
		writeError(w, http.StatusBadRequest, "комментарий не длиннее 255 символов")
		return
	}
	known, err := s.vitalCodes(r)
	if err != nil {
		dbError(w, err)
		return
	}
	for code := range q.Values {
		if !known[code] || dailyVital[code] || code == "HRV" || code == "SKIN_TEMP" || code == "STEPS" {
			writeError(w, http.StatusBadRequest, "показатель "+code+" нельзя внести вручную")
			return
		}
	}
	if q.Values["BP_SYS"] != 0 && q.Values["BP_DIA"] != 0 && q.Values["BP_SYS"] <= q.Values["BP_DIA"] {
		writeError(w, http.StatusBadRequest, "систолическое давление должно быть больше диастолического")
		return
	}
	tx, err := s.DB.BeginTx(r.Context(), nil)
	if err != nil {
		dbError(w, err)
		return
	}
	defer tx.Rollback()
	var lastAlert int
	tx.QueryRow(`SELECT COALESCE(max(id), 0) FROM alerts`).Scan(&lastAlert)
	for code, v := range q.Values {
		if _, err := tx.Exec(`INSERT INTO vital_signs(patient_id, type_code, value, recorded_at, source, entered_by, note)
			VALUES ($1, $2, $3, $4, 'MANUAL', $5, NULLIF($6, ''))`, id, code, v, at, c.UserID, strings.TrimSpace(q.Note)); err != nil {
			dbError(w, err)
			return
		}
	}
	alerts := []string{}
	rows, _ := tx.Query(`SELECT message FROM alerts WHERE patient_id = $1 AND id > $2 ORDER BY id`, id, lastAlert)
	for rows != nil && rows.Next() {
		var m string
		rows.Scan(&m)
		alerts = append(alerts, m)
	}
	if rows != nil {
		rows.Close()
	}
	if err = tx.Commit(); err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "ADD_VITALS", "vital_signs", id, strings.Join(keys(q.Values), ","))
	writeJSON(w, http.StatusCreated, map[string]any{"saved": len(q.Values), "alerts": alerts})
}

// DeleteVital — удаление ошибочной записи дневника ее автором или администратором.
func (s *Server) DeleteVital(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	res, err := s.DB.ExecContext(r.Context(), `DELETE FROM vital_signs
		 WHERE id = $1 AND source = 'MANUAL' AND (entered_by = $2 OR $3 = 'ADMIN')`, pathID(r, "id"), c.UserID, c.Role)
	if err != nil {
		dbError(w, err)
		return
	}
	if n, _ := res.RowsAffected(); n == 0 {
		writeError(w, http.StatusNotFound, "удалить можно только свою запись дневника")
		return
	}
	s.auditBy(r, "DELETE_VITAL", "vital_signs", pathID(r, "id"), "")
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

func (s *Server) vitalCodes(r *http.Request) (map[string]bool, error) {
	rows, err := s.DB.QueryContext(r.Context(), `SELECT code FROM vital_types`)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	m := map[string]bool{}
	for rows.Next() {
		var c string
		rows.Scan(&c)
		m[c] = true
	}
	return m, nil
}

// insertDeviceVital — значение от часов или прибора в составе пакета телеметрии.
// Повтор того же измерения пропускается; суточные показатели обновляются.
func insertDeviceVital(tx *sql.Tx, patientID int, device, source, code string, v float64, at time.Time) (bool, error) {
	if dailyVital[code] {
		var newer bool
		tx.QueryRow(`SELECT EXISTS (SELECT 1 FROM vital_signs WHERE patient_id = $1 AND type_code = $2
			AND source = $3 AND recorded_at::date = $4::date AND value >= $5)`, patientID, code, source, at, v).Scan(&newer)
		if newer {
			return false, nil
		}
		if _, err := tx.Exec(`DELETE FROM vital_signs WHERE patient_id = $1 AND type_code = $2
			AND source = $3 AND recorded_at::date = $4::date`, patientID, code, source, at); err != nil {
			return false, err
		}
	}
	res, err := tx.Exec(`INSERT INTO vital_signs(patient_id, type_code, value, recorded_at, source, device_id)
		VALUES ($1, $2, $3, $4, $5, $6) ON CONFLICT DO NOTHING`, patientID, code, v, at, source, device)
	if err != nil {
		return false, err
	}
	n, _ := res.RowsAffected()
	return n > 0, nil
}

func keys(m map[string]float64) []string {
	out := make([]string, 0, len(m))
	for k := range m {
		out = append(out, k)
	}
	return out
}
