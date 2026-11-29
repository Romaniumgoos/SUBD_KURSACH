package api

import (
	"context"
	"log"
	"net/http"
	"time"
)

// ---------------------------------------------------------------------------
// Интеллектуальный помощник. Правила и тренды вычисляет функция СУБД
// assistant_tick(); сервер вызывает ее раз в 10 минут, а результаты —
// выводы с советами — показывает главе семьи, членам семьи и врачу.
// ---------------------------------------------------------------------------

// AssistantWorker — фоновый запуск анализа данных семьи.
func (s *Server) AssistantWorker(ctx context.Context) {
	for {
		var n int
		if err := s.DB.QueryRowContext(ctx, `SELECT assistant_tick()`).Scan(&n); err != nil {
			if ctx.Err() == nil {
				log.Println("assistant_tick:", err)
			}
		} else if n > 0 {
			log.Printf("помощник: новых выводов %d", n)
		}
		select {
		case <-ctx.Done():
			return
		case <-time.After(10 * time.Minute):
		}
	}
}

type Insight struct {
	ID          int        `json:"id"`
	PatientID   *int       `json:"patientId"`
	PatientName string     `json:"patientName"`
	RuleCode    string     `json:"ruleCode"`
	RuleTitle   string     `json:"ruleTitle"`
	Author      string     `json:"author"` // врач для рекомендаций
	Level       string     `json:"level"`
	Title       string     `json:"title"`
	Message     string     `json:"message"`
	Advice      string     `json:"advice"`
	MetricCode  string     `json:"metricCode"`
	Forecast    *float64   `json:"forecast"`
	ProductID   *int       `json:"productId"`
	CreatedAt   time.Time  `json:"createdAt"`
	Status      string     `json:"status"`
	StatusAt    *time.Time `json:"statusAt"`
	StatusBy    string     `json:"statusBy"`
}

// ListInsights — лента выводов помощника и рекомендаций врача.
// Параметры: patientId, status=open (новые и прочитанные) или all.
func (s *Server) ListInsights(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	patient := queryInt(r, "patientId", 0)
	if c.Role == "PATIENT" {
		patient = c.ProfileID
	}
	open := r.URL.Query().Get("status") != "all"
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT i.id, i.patient_id, COALESCE(p.first_name || ' (' || p.relation || ')', 'Вся семья'),
		       COALESCE(i.rule_code, ''), COALESCE(ru.title, 'Рекомендация врача'),
		       COALESCE(d.last_name || ' ' || d.first_name, ''), i.level::text, i.title, i.message, i.advice,
		       COALESCE(i.metric_code, ''), i.forecast, i.product_id, i.created_at, i.status::text, i.status_at,
		       COALESCE(sb.username, '')
		  FROM assistant_insights i
		  LEFT JOIN patients p ON p.id = i.patient_id
		  LEFT JOIN assistant_rules ru ON ru.code = i.rule_code
		  LEFT JOIN doctors d ON d.user_id = i.author_id
		  LEFT JOIN users sb ON sb.id = i.status_by
		 WHERE ($1 = 0 OR i.patient_id = $1) AND ($2 = FALSE OR i.status IN ('NEW', 'SEEN'))
		   AND ($3 <> 'ADMIN' OR p.family_id = $5)
		   AND ($3 <> 'DOCTOR' OR i.patient_id IN (SELECT patient_id FROM patient_doctor WHERE doctor_id = $4))
		 ORDER BY i.status IN ('NEW', 'SEEN') DESC, i.level DESC, i.created_at DESC
		 LIMIT 200`, patient, open, c.Role, c.ProfileID, c.FamilyID)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	list := []Insight{}
	for rows.Next() {
		var x Insight
		if err := rows.Scan(&x.ID, &x.PatientID, &x.PatientName, &x.RuleCode, &x.RuleTitle, &x.Author, &x.Level,
			&x.Title, &x.Message, &x.Advice, &x.MetricCode, &x.Forecast, &x.ProductID, &x.CreatedAt, &x.Status,
			&x.StatusAt, &x.StatusBy); err != nil {
			dbError(w, err)
			return
		}
		list = append(list, x)
	}
	writeJSON(w, http.StatusOK, list)
}

// SetInsightStatus — «Понятно» (SEEN), «Сделано» (DONE), «Не актуально» (DISMISSED).
func (s *Server) SetInsightStatus(w http.ResponseWriter, r *http.Request) {
	var q struct{ Status string }
	if err := decode(r, &q); err != nil || (q.Status != "SEEN" && q.Status != "DONE" && q.Status != "DISMISSED") {
		writeError(w, http.StatusBadRequest, "статус: SEEN, DONE или DISMISSED")
		return
	}
	c := claimsOf(r)
	res, err := s.DB.ExecContext(r.Context(), `
		UPDATE assistant_insights SET status = $2::insight_status, status_at = LOCALTIMESTAMP(0), status_by = $3
		 WHERE id = $1 AND status IN ('NEW', 'SEEN')
		   AND ($4 <> 'PATIENT' OR patient_id = $5)
		   AND ($4 <> 'DOCTOR' OR patient_id IN (SELECT patient_id FROM patient_doctor WHERE doctor_id = $6))`,
		pathID(r, "id"), q.Status, c.UserID, c.Role, c.ProfileID, c.ProfileID)
	if err != nil {
		dbError(w, err)
		return
	}
	if n, _ := res.RowsAffected(); n == 0 {
		writeError(w, http.StatusConflict, "вывод уже закрыт или недоступен")
		return
	}
	s.auditBy(r, "INSIGHT_"+q.Status, "assistant_insights", pathID(r, "id"), "")
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

// InsightToCart — по выводу «лекарство заканчивается» положить упаковку в корзину.
func (s *Server) InsightToCart(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	var product, patient *int
	err := s.DB.QueryRowContext(r.Context(), `SELECT product_id, patient_id FROM assistant_insights WHERE id = $1`,
		pathID(r, "id")).Scan(&product, &patient)
	if err != nil || product == nil {
		writeError(w, http.StatusBadRequest, "у вывода нет связанного лекарства")
		return
	}
	if c.Role == "PATIENT" && (patient == nil || *patient != c.ProfileID) {
		writeError(w, http.StatusForbidden, "доступ только к собственным данным")
		return
	}
	id, err := cartID(r.Context(), s.DB, c.UserID)
	if err == nil {
		_, err = s.DB.ExecContext(r.Context(), `
			INSERT INTO pharmacy_order_items(order_id, product_id, patient_id, quantity, unit_price)
			SELECT $1, p.id, $3, 1, p.price FROM products p WHERE p.id = $2
			ON CONFLICT (order_id, product_id) DO NOTHING`, id, *product, patient)
	}
	if err == nil {
		_, err = s.DB.ExecContext(r.Context(), `UPDATE assistant_insights SET status = 'SEEN', status_at = LOCALTIMESTAMP(0),
			status_by = $2 WHERE id = $1 AND status = 'NEW'`, pathID(r, "id"), c.UserID)
	}
	if err != nil {
		dbError(w, err)
		return
	}
	s.GetCart(w, r)
}

// AddRecommendation — рекомендация семейного врача члену семьи (в ленте советов).
func (s *Server) AddRecommendation(w http.ResponseWriter, r *http.Request) {
	var q struct {
		PatientID              int
		Title, Message, Advice string
	}
	if err := decode(r, &q); err != nil || len([]rune(q.Message)) < 3 {
		writeError(w, http.StatusBadRequest, "введите текст рекомендации")
		return
	}
	c := claimsOf(r)
	if !s.isTreatingDoctor(r, q.PatientID, c.ProfileID) {
		writeError(w, http.StatusForbidden, "член семьи не наблюдается у вас")
		return
	}
	if q.Title == "" {
		q.Title = "Рекомендация врача"
	}
	var id int
	err := s.DB.QueryRowContext(r.Context(), `INSERT INTO assistant_insights(patient_id, author_id, level, title, message, advice)
		VALUES ($1, $2, 'LOW', btrim($3), btrim($4), btrim($5)) RETURNING id`,
		q.PatientID, c.UserID, q.Title, q.Message, q.Advice).Scan(&id)
	if err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "ADD_RECOMMENDATION", "assistant_insights", id, "")
	writeJSON(w, http.StatusCreated, map[string]int{"id": id})
}

// RunAssistant — запустить анализ немедленно (кнопка «Проверить сейчас»).
func (s *Server) RunAssistant(w http.ResponseWriter, r *http.Request) {
	var n int
	if err := s.DB.QueryRowContext(r.Context(), `SELECT assistant_tick()`).Scan(&n); err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "ASSISTANT_RUN", "assistant_insights", 0, "")
	writeJSON(w, http.StatusOK, map[string]int{"created": n})
}

type Rule struct {
	Code        string  `json:"code"`
	Title       string  `json:"title"`
	Description string  `json:"description"`
	Threshold   float64 `json:"threshold"`
	WindowDays  int     `json:"windowDays"`
	Level       string  `json:"level"`
	IsEnabled   bool    `json:"isEnabled"`
	Fired30     int     `json:"fired30"`
}

// ListRules — правила помощника с числом срабатываний за 30 суток.
func (s *Server) ListRules(w http.ResponseWriter, r *http.Request) {
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT r.code, r.title, r.description, r.threshold, r.window_days, r.level::text, r.is_enabled,
		       (SELECT count(*) FROM assistant_insights i WHERE i.rule_code = r.code
		          AND i.created_at > LOCALTIMESTAMP - interval '30 days')
		  FROM assistant_rules r ORDER BY r.title`)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	list := []Rule{}
	for rows.Next() {
		var x Rule
		rows.Scan(&x.Code, &x.Title, &x.Description, &x.Threshold, &x.WindowDays, &x.Level, &x.IsEnabled, &x.Fired30)
		list = append(list, x)
	}
	writeJSON(w, http.StatusOK, list)
}

// UpdateRule — изменение порога, окна анализа и включение правила.
func (s *Server) UpdateRule(w http.ResponseWriter, r *http.Request) {
	var q Rule
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	res, err := s.DB.ExecContext(r.Context(), `UPDATE assistant_rules SET threshold = $2, window_days = $3,
		level = $4::alert_level, is_enabled = $5 WHERE code = $1`,
		r.PathValue("code"), q.Threshold, q.WindowDays, q.Level, q.IsEnabled)
	if err != nil {
		dbError(w, err)
		return
	}
	if n, _ := res.RowsAffected(); n == 0 {
		writeError(w, http.StatusNotFound, "правило не найдено")
		return
	}
	s.auditBy(r, "UPDATE_RULE", "assistant_rules", 0, r.PathValue("code"))
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}
