package api

import (
	"context"
	"database/sql"
	"encoding/json"
	"log"
	"net/http"
	"regexp"
	"strconv"
	"strings"
	"time"
)

// ---------------------------------------------------------------------------
// Лечение: лекарственные назначения, план приема, напоминания, панель
// «Семья» для главы семьи и врача и сводка «Сегодня» для члена семьи.
// ---------------------------------------------------------------------------

// CareWorker — фоновая служба: раз в минуту вызывает функцию СУБД care_tick()
// (план приема на 2 суток, фиксация пропусков, напоминания о приеме,
// эскалация неподтвержденных оповещений главе семьи и врачу).
func (s *Server) CareWorker(ctx context.Context) {
	for {
		var out string
		if err := s.DB.QueryRowContext(ctx, `SELECT care_tick()::text`).Scan(&out); err != nil {
			if ctx.Err() == nil {
				log.Println("care_tick:", err)
			}
		} else {
			var n map[string]int
			if json.Unmarshal([]byte(out), &n) == nil && n["missed"]+n["alerts"]+n["reminders"]+n["completed"]+n["escalated"] > 0 {
				log.Printf("сопровождение лечения: пропусков %d, оповещений %d, напоминаний %d, эскалаций %d, завершено назначений %d",
					n["missed"], n["alerts"], n["reminders"], n["escalated"], n["completed"])
			}
		}
		select {
		case <-ctx.Done():
			return
		case <-time.After(time.Minute):
		}
	}
}

type Prescription struct {
	ID           int        `json:"id"`
	PatientID    int        `json:"patientId"`
	PrescribedBy string     `json:"prescribedBy"`
	ProductID    *int       `json:"productId"`
	DrugName     string     `json:"drugName"`
	Dosage       string     `json:"dosage"`
	UnitsPerDose float64    `json:"unitsPerDose"`
	Instructions string     `json:"instructions"`
	Times        []string   `json:"times"`
	StartDate    time.Time  `json:"startDate"`
	EndDate      *time.Time `json:"endDate"`
	Status       string     `json:"status"`
	CreatedAt    time.Time  `json:"createdAt"`
	Taken        int        `json:"taken"`     // за 30 суток
	Missed       int        `json:"missed"`    // пропущено и отказано за 30 суток
	Adherence    *int       `json:"adherence"` // % приверженности за 30 суток
	AtcCode      string     `json:"atcCode"`
	StockLeft    *float64   `json:"stockLeft"` // остаток в аптечке, ед.
	DaysLeft     *int       `json:"daysLeft"`  // на сколько дней хватит
}

// ListPrescriptions — назначения члена семьи с приверженностью и остатком в аптечке.
func (s *Server) ListPrescriptions(w http.ResponseWriter, r *http.Request) {
	id := pathID(r, "id")
	if !s.canAccessPatient(r, id) {
		writeError(w, http.StatusForbidden, "доступ только к собственным данным")
		return
	}
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT p.id, p.patient_id, COALESCE(d.last_name || ' ' || d.first_name, pt.first_name, u.username, '—'), p.product_id,
		       p.drug_name, p.dosage, p.units_per_dose, p.instructions,
		       array_to_string(ARRAY(SELECT to_char(t, 'HH24:MI') FROM unnest(p.intake_times) t ORDER BY t), ','),
		       p.start_date, p.end_date, p.status::text, p.created_at,
		       (SELECT count(*) FROM medication_intakes i WHERE i.prescription_id = p.id AND i.status = 'TAKEN'
		           AND i.scheduled_at > LOCALTIMESTAMP - interval '30 days'),
		       (SELECT count(*) FROM medication_intakes i WHERE i.prescription_id = p.id AND i.status IN ('MISSED', 'SKIPPED')
		           AND i.scheduled_at > LOCALTIMESTAMP - interval '30 days'),
		       COALESCE(p.atc_code, ''), st.quantity, st.days_left
		  FROM prescriptions p
		  LEFT JOIN users u ON u.id = p.prescribed_by
		  LEFT JOIN doctors d ON d.user_id = p.prescribed_by
		  LEFT JOIN patients pt ON pt.user_id = p.prescribed_by
		  LEFT JOIN v_medicine_stock st ON st.patient_id = p.patient_id AND st.product_id = p.product_id
		 WHERE p.patient_id = $1
		 ORDER BY p.status = 'ACTIVE' DESC, p.start_date DESC`, id)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	list := []Prescription{}
	for rows.Next() {
		var p Prescription
		var times string
		if err := rows.Scan(&p.ID, &p.PatientID, &p.PrescribedBy, &p.ProductID, &p.DrugName, &p.Dosage, &p.UnitsPerDose,
			&p.Instructions, &times, &p.StartDate, &p.EndDate, &p.Status, &p.CreatedAt, &p.Taken, &p.Missed,
			&p.AtcCode, &p.StockLeft, &p.DaysLeft); err != nil {
			dbError(w, err)
			return
		}
		p.Times = strings.Split(times, ",")
		if p.Taken+p.Missed > 0 {
			a := (100*p.Taken + (p.Taken+p.Missed)/2) / (p.Taken + p.Missed)
			p.Adherence = &a
		}
		list = append(list, p)
	}
	writeJSON(w, http.StatusOK, list)
}

var timeRe = regexp.MustCompile(`^([01]\d|2[0-3]):[0-5]\d$`)

// CreatePrescription — назначение препарата семейным врачом или главой семьи
// (по рецепту врача); триггер СУБД сразу формирует план приема.
func (s *Server) CreatePrescription(w http.ResponseWriter, r *http.Request) {
	var q struct {
		PatientID                      int
		ProductID                      *int
		DrugName, Dosage, Instructions string
		AtcCode                        string
		UnitsPerDose                   float64
		Times                          []string
		StartDate, EndDate             string
	}
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	c := claimsOf(r)
	if c.Role == "DOCTOR" && !s.isTreatingDoctor(r, q.PatientID, c.ProfileID) {
		writeError(w, http.StatusForbidden, "назначать препараты может только врач, у которого наблюдается член семьи")
		return
	}
	if len(q.Times) == 0 || len(q.Times) > 6 {
		writeError(w, http.StatusBadRequest, "укажите от 1 до 6 времен приема")
		return
	}
	for _, t := range q.Times {
		if !timeRe.MatchString(t) {
			writeError(w, http.StatusBadRequest, "время приема задается в формате ЧЧ:ММ")
			return
		}
	}
	if q.StartDate == "" {
		q.StartDate = wallNow().Format("2006-01-02")
	}
	if q.UnitsPerDose <= 0 {
		q.UnitsPerDose = 1
	}
	var id int
	err := s.DB.QueryRowContext(r.Context(), `
		INSERT INTO prescriptions(patient_id, prescribed_by, product_id, drug_name, dosage, units_per_dose, instructions,
		                          intake_times, start_date, end_date, atc_code)
		VALUES ($1, $2, $3, btrim($4), btrim($5), $6, btrim($7), string_to_array($8, ',')::time[], $9::date,
		        NULLIF($10, '')::date, COALESCE(NULLIF(upper(btrim($11)), ''), (SELECT atc_code FROM products WHERE id = $3)))
		RETURNING id`,
		q.PatientID, c.UserID, q.ProductID, q.DrugName, q.Dosage, q.UnitsPerDose, q.Instructions,
		strings.Join(q.Times, ","), q.StartDate, q.EndDate, q.AtcCode).Scan(&id)
	if err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "CREATE_PRESCRIPTION", "prescriptions", id, q.DrugName)
	writeJSON(w, http.StatusCreated, map[string]int{"id": id})
}

// CancelPrescription — отмена активного назначения (будущие дозы удаляет триггер).
func (s *Server) CancelPrescription(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	res, err := s.DB.ExecContext(r.Context(), `
		UPDATE prescriptions p SET status = 'CANCELLED', closed_at = LOCALTIMESTAMP(0)
		 WHERE p.id = $1 AND p.status = 'ACTIVE'
		   AND ($3 = 'ADMIN' OR EXISTS (SELECT 1 FROM patient_doctor pd WHERE pd.patient_id = p.patient_id AND pd.doctor_id = $2))`,
		pathID(r, "id"), c.ProfileID, c.Role)
	if err != nil {
		dbError(w, err)
		return
	}
	if n, _ := res.RowsAffected(); n == 0 {
		writeError(w, http.StatusConflict, "назначение уже завершено или недоступно")
		return
	}
	s.auditBy(r, "CANCEL_PRESCRIPTION", "prescriptions", pathID(r, "id"), "")
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

func (s *Server) isTreatingDoctor(r *http.Request, patient, doctor int) bool {
	var ok bool
	s.DB.QueryRowContext(r.Context(), `SELECT EXISTS (SELECT 1 FROM patient_doctor WHERE patient_id = $1 AND doctor_id = $2)`,
		patient, doctor).Scan(&ok)
	return ok
}

type Intake struct {
	ID           int64      `json:"id"`
	Prescription int        `json:"prescriptionId"`
	DrugName     string     `json:"drugName"`
	Dosage       string     `json:"dosage"`
	Instructions string     `json:"instructions"`
	ScheduledAt  time.Time  `json:"scheduledAt"`
	Status       string     `json:"status"`
	MarkedAt     *time.Time `json:"markedAt"`
}

func (s *Server) intakes(ctx context.Context, patient int, from, to string) ([]Intake, error) {
	rows, err := s.DB.QueryContext(ctx, `
		SELECT i.id, p.id, p.drug_name, p.dosage, p.instructions, i.scheduled_at, i.status::text, i.marked_at
		  FROM medication_intakes i JOIN prescriptions p ON p.id = i.prescription_id
		 WHERE p.patient_id = $1 AND i.scheduled_at >= `+from+` AND i.scheduled_at < `+to+`
		 ORDER BY i.scheduled_at, p.drug_name`, patient)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	list := []Intake{}
	for rows.Next() {
		var x Intake
		if err := rows.Scan(&x.ID, &x.Prescription, &x.DrugName, &x.Dosage, &x.Instructions, &x.ScheduledAt, &x.Status, &x.MarkedAt); err != nil {
			return nil, err
		}
		list = append(list, x)
	}
	return list, rows.Err()
}

// ListIntakes — план приема: days=1 — сегодня, иначе последние N суток.
func (s *Server) ListIntakes(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	patient := queryInt(r, "patientId", 0)
	if c.Role == "PATIENT" || patient == 0 {
		patient = c.ProfileID
	}
	if !s.canAccessPatient(r, patient) {
		writeError(w, http.StatusForbidden, "доступ только к собственным данным")
		return
	}
	days := queryInt(r, "days", 1)
	if days > 60 {
		days = 60
	}
	from := "CURRENT_DATE - " + strconv.Itoa(days-1)
	list, err := s.intakes(r.Context(), patient, from, "CURRENT_DATE + 1")
	if err != nil {
		dbError(w, err)
		return
	}
	writeJSON(w, http.StatusOK, list)
}

// MarkIntake — отметка о приеме (TAKEN) или отказе (SKIPPED). Член семьи
// отмечает свои дозы; глава семьи может отметить дозу за родственника
// (например, когда сам дал бабушке таблетку). Принятая доза списывается
// из аптечки триггером medication_intakes_stock.
func (s *Server) MarkIntake(w http.ResponseWriter, r *http.Request) {
	var q struct{ Status string }
	if err := decode(r, &q); err != nil || (q.Status != "TAKEN" && q.Status != "SKIPPED") {
		writeError(w, http.StatusBadRequest, "статус приема: TAKEN или SKIPPED")
		return
	}
	id, _ := strconv.ParseInt(r.PathValue("id"), 10, 64)
	c := claimsOf(r)
	patient := c.ProfileID
	if c.Role == "ADMIN" {
		s.DB.QueryRowContext(r.Context(), `SELECT p.patient_id FROM medication_intakes i
			JOIN prescriptions p ON p.id = i.prescription_id WHERE i.id = $1`, id).Scan(&patient)
	}
	var ok sql.NullBool // NULL – прием не найден или вне допустимого окна
	err := s.DB.QueryRowContext(r.Context(), `SELECT mark_intake($1, $2, $3::intake_status)`,
		id, patient, q.Status).Scan(&ok)
	if err != nil {
		dbError(w, err)
		return
	}
	if !ok.Valid || !ok.Bool {
		writeError(w, http.StatusConflict, "отметить можно только свой прием в пределах суток")
		return
	}
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

func plural(n int, one, few, many string) string {
	n10, n100 := n%10, n%100
	switch {
	case n10 == 1 && n100 != 11:
		return one
	case n10 >= 2 && n10 <= 4 && (n100 < 10 || n100 >= 20):
		return few
	}
	return many
}

// ---------------------------------------------------------------- «Сегодня» члена семьи

// Today — главная страница члена семьи: самочувствие по данным часов, план
// приема на сегодня, неподтвержденные уведомления, советы помощника и врача.
func (s *Server) Today(w http.ResponseWriter, r *http.Request) {
	ctx, pid := r.Context(), claimsOf(r).ProfileID
	if p := queryInt(r, "patientId", 0); p != 0 && claimsOf(r).Role != "PATIENT" {
		pid = p
	}
	if !s.canAccessPatient(r, pid) {
		writeError(w, http.StatusForbidden, "доступ запрещен")
		return
	}
	out := map[string]any{}
	var v struct {
		Pulse, SpO2, Steps          *int
		LastSeen                    *time.Time
		HasDevice                   bool
		PulseMin, PulseMax, SpO2Min float64
	}
	err := s.DB.QueryRowContext(ctx, `
		SELECT (SELECT pulse_bpm FROM iot_logs WHERE patient_id = $1 AND pulse_bpm IS NOT NULL ORDER BY recorded_at DESC LIMIT 1),
		       (SELECT spo2_percent FROM iot_logs WHERE patient_id = $1 AND spo2_percent IS NOT NULL ORDER BY recorded_at DESC LIMIT 1),
		       (SELECT max(steps) FROM iot_logs WHERE patient_id = $1 AND recorded_at >= CURRENT_DATE),
		       (SELECT max(last_seen_at) FROM wearable_devices WHERE patient_id = $1 AND is_active AND COALESCE(model, '') NOT ILIKE 'Телефон%'),
		       EXISTS (SELECT 1 FROM wearable_devices WHERE patient_id = $1 AND is_active AND COALESCE(model, '') NOT ILIKE 'Телефон%'),
		       COALESCE((SELECT min_value FROM get_threshold($1, 'PULSE', LOCALTIMESTAMP)), 50),
		       COALESCE((SELECT max_value FROM get_threshold($1, 'PULSE', LOCALTIMESTAMP)), 100),
		       COALESCE((SELECT min_value FROM get_threshold($1, 'SPO2', LOCALTIMESTAMP)), 94)`, pid).
		Scan(&v.Pulse, &v.SpO2, &v.Steps, &v.LastSeen, &v.HasDevice, &v.PulseMin, &v.PulseMax, &v.SpO2Min)
	if err != nil {
		dbError(w, err)
		return
	}
	out["vitals"] = v
	intakes, err := s.intakes(ctx, pid, "CURRENT_DATE", "CURRENT_DATE + 1")
	if err != nil {
		dbError(w, err)
		return
	}
	out["intakes"] = intakes

	type item struct {
		ID     int        `json:"id"`
		Title  string     `json:"title"`
		Detail string     `json:"detail"`
		Level  string     `json:"level"`
		At     *time.Time `json:"at"`
	}
	list := func(query string) []item {
		res := []item{}
		rows, err := s.DB.QueryContext(ctx, query, pid)
		if err != nil {
			log.Println("today:", err)
			return res
		}
		defer rows.Close()
		for rows.Next() {
			var x item
			rows.Scan(&x.ID, &x.Title, &x.Detail, &x.Level, &x.At)
			res = append(res, x)
		}
		return res
	}
	// уведомления, с которыми член семьи еще не ознакомился
	out["alerts"] = list(`SELECT a.id, a.message, a.metric_code, a.level::text, a.created_at FROM alerts a
		 WHERE a.patient_id = $1 AND a.patient_seen_at IS NULL AND a.acknowledged_at IS NULL
		   AND a.created_at > LOCALTIMESTAMP - interval '7 days'
		 ORDER BY a.level DESC, a.created_at DESC LIMIT 5`)
	// советы помощника и рекомендации врача, адресованные этому члену семьи
	out["insights"] = list(`SELECT i.id, i.title, i.message || CASE WHEN i.advice <> '' THEN ' ' || i.advice ELSE '' END,
		       i.level::text, i.created_at
		  FROM assistant_insights i
		 WHERE i.patient_id = $1 AND i.status IN ('NEW', 'SEEN') AND (i.rule_code IS NULL OR i.rule_code <> 'STOCK_LOW')
		 ORDER BY i.created_at DESC LIMIT 4`)
	// лекарства, которые скоро закончатся
	out["stock"] = list(`SELECT v.product_id, v.product_name || COALESCE(' ' || NULLIF(v.strength, ''), ''),
		       'осталось ' || trim_scale(v.quantity) || ' ' || v.unit, 'LOW', v.updated_at
		  FROM v_medicine_stock v WHERE v.patient_id = $1 AND v.days_left IS NOT NULL AND v.days_left <= v.min_days`)
	// семейный врач
	out["doctors"] = list(`SELECT d.id, d.last_name || ' ' || d.first_name, d.specialization, d.workplace, NULL::timestamp
		  FROM patient_doctor pd JOIN doctors d ON d.id = pd.doctor_id WHERE pd.patient_id = $1 ORDER BY d.last_name`)
	writeJSON(w, http.StatusOK, out)
}
