package api

import (
	"bytes"
	"fmt"
	"net/http"
	"time"

	"medmon/internal/report"
)

// sendReport сериализует отчет в запрошенный формат (pdf, docx, xlsx).
func sendReport(w http.ResponseWriter, r *http.Request, d *report.Document, name string) {
	format := r.URL.Query().Get("format")
	f, ok := report.Formats[format]
	if !ok {
		writeError(w, http.StatusBadRequest, "формат: pdf, docx или xlsx")
		return
	}
	var buf bytes.Buffer
	if err := f.Write(&buf, d); err != nil {
		writeError(w, http.StatusInternalServerError, "ошибка формирования отчета")
		return
	}
	w.Header().Set("Content-Type", f.MIME)
	w.Header().Set("Content-Disposition", fmt.Sprintf("attachment; filename=%s.%s", name, format))
	w.Write(buf.Bytes())
}

func footer(r *http.Request) string {
	return fmt.Sprintf("Сформировано: %s, пользователь: %s. MedMonitor Home",
		wallNow().Format("02.01.2006 15:04"), claimsOf(r).Username)
}

// MemberReport — выписка для семейного врача: показатели за 30 суток,
// назначения с приверженностью, заболевания, выводы помощника, оповещения.
func (s *Server) MemberReport(w http.ResponseWriter, r *http.Request) {
	id := pathID(r, "id")
	if !s.canAccessPatient(r, id) {
		writeError(w, http.StatusForbidden, "доступ запрещен")
		return
	}
	ctx := r.Context()
	var name, relation, gender, notes string
	var birth time.Time
	var age int
	var avgP, maxP, avgS, minS *float64
	err := s.DB.QueryRowContext(ctx, `
		SELECT p.last_name || ' ' || p.first_name || COALESCE(' ' || p.middle_name, ''), p.relation, p.birth_date,
		       date_part('year', age(p.birth_date))::int, p.gender, p.notes,
		       round(avg(l.pulse_bpm), 1)::float8, max(l.pulse_bpm)::float8,
		       round(avg(l.spo2_percent), 1)::float8, min(l.spo2_percent)::float8
		  FROM patients p
		  LEFT JOIN iot_logs l ON l.patient_id = p.id AND l.recorded_at > LOCALTIMESTAMP - interval '7 days'
		 WHERE p.id = $1 GROUP BY p.id`, id).
		Scan(&name, &relation, &birth, &age, &gender, &notes, &avgP, &maxP, &avgS, &minS)
	if err != nil {
		dbError(w, err)
		return
	}
	d := &report.Document{
		Title:    "Сводка о состоянии здоровья для семейного врача",
		Subtitle: name + " (" + relation + ")",
		Fields: [][2]string{
			{"Дата рождения", fmt.Sprintf("%s (%d лет)", birth.Format("02.01.2006"), age)},
			{"Пол", map[string]string{"M": "мужской", "F": "женский"}[gender]},
			{"Особенности", map[bool]string{true: "—", false: notes}[notes == ""]},
			{"Пульс по часам за 7 суток (средний / максимальный), уд/мин", fmtPair(avgP, maxP)},
			{"SpO2 по часам за 7 суток (средняя / минимальная), %", fmtPair(avgS, minS)},
		},
		Footer: footer(r),
	}
	conds, err := s.table(r, "Хронические заболевания (МКБ-10)", []string{"Код", "Заболевание", "Примечание"},
		[]float64{0.8, 3.6, 2.6}, `
		SELECT c.icd10_code, i.title, c.note FROM patient_conditions c JOIN icd10 i ON i.code = c.icd10_code
		 WHERE c.patient_id = $1 ORDER BY c.icd10_code`, id)
	if err != nil {
		dbError(w, err)
		return
	}
	vit, err := s.table(r, "Показатели за 30 суток", []string{"Показатель", "Измерений", "Среднее", "Мин.", "Макс.", "Последнее", "Норма"},
		[]float64{2.4, 0.9, 0.9, 0.8, 0.8, 1.4, 1.2}, `
		SELECT t.name || ', ' || t.unit, count(*)::text, round(avg(v.value)::numeric, t.decimals)::text,
		       round(min(v.value)::numeric, t.decimals)::text, round(max(v.value)::numeric, t.decimals)::text,
		       to_char(max(v.recorded_at), 'DD.MM HH24:MI'),
		       COALESCE((SELECT th.min_value || '–' || th.max_value FROM get_threshold($1, t.code, LOCALTIMESTAMP) th), '—')
		  FROM v_vital_signs v JOIN vital_types t ON t.code = v.type_code
		 WHERE v.patient_id = $1 AND v.recorded_at > LOCALTIMESTAMP - interval '30 days'
		 GROUP BY t.code, t.name, t.unit, t.decimals, t.sort_order ORDER BY t.sort_order`, id)
	if err != nil {
		dbError(w, err)
		return
	}
	rx, err := s.table(r, "Лекарственные назначения и приверженность лечению (30 суток)",
		[]string{"Препарат", "Дозировка", "Время приема", "Статус", "Принято доз", "В аптечке"},
		[]float64{2, 1.1, 1.2, 1.1, 1.1, 1.2}, `
		SELECT p.drug_name, p.dosage,
		       array_to_string(ARRAY(SELECT to_char(t, 'HH24:MI') FROM unnest(p.intake_times) t ORDER BY t), ', '),
		       CASE p.status WHEN 'ACTIVE' THEN 'действует' WHEN 'COMPLETED' THEN 'завершено' ELSE 'отменено' END,
		       (SELECT count(*) FILTER (WHERE i.status = 'TAKEN') || ' из ' || count(*)
		          FROM medication_intakes i WHERE i.prescription_id = p.id AND i.status <> 'PLANNED'
		           AND i.scheduled_at > LOCALTIMESTAMP - interval '30 days'),
		       COALESCE((SELECT trim_scale(v.quantity) || ' ' || v.unit || COALESCE(' (' || v.days_left || ' дн.)', '')
		                   FROM v_medicine_stock v WHERE v.patient_id = p.patient_id AND v.product_id = p.product_id), '—')
		  FROM prescriptions p WHERE p.patient_id = $1
		 ORDER BY p.status = 'ACTIVE' DESC, p.start_date DESC`, id)
	if err != nil {
		dbError(w, err)
		return
	}
	ins, err := s.table(r, "Выводы помощника и рекомендации (30 суток)", []string{"Дата", "Источник", "Вывод", "Статус"},
		[]float64{1, 1.4, 4, 1}, `
		SELECT to_char(i.created_at, 'DD.MM.YYYY'), COALESCE(r.title, 'Рекомендация врача'), i.title || '. ' || i.message,
		       CASE i.status WHEN 'NEW' THEN 'новый' WHEN 'SEEN' THEN 'прочитан' WHEN 'DONE' THEN 'выполнен' ELSE 'отклонен' END
		  FROM assistant_insights i LEFT JOIN assistant_rules r ON r.code = i.rule_code
		 WHERE i.patient_id = $1 AND i.created_at > LOCALTIMESTAMP - interval '30 days' ORDER BY i.created_at DESC`, id)
	if err != nil {
		dbError(w, err)
		return
	}
	alerts, err := s.table(r, "Оповещения о выходе показателей за норму (30 суток)",
		[]string{"Дата и время", "Уровень", "Описание", "Реакция"},
		[]float64{1.4, 1, 3.2, 1.6}, `
		SELECT to_char(a.created_at, 'DD.MM.YYYY HH24:MI'), a.level::text, a.message,
		       COALESCE('принято ' || to_char(a.acknowledged_at, 'DD.MM HH24:MI'), 'не обработано')
		  FROM alerts a WHERE a.patient_id = $1 AND a.created_at > LOCALTIMESTAMP - interval '30 days'
		 ORDER BY a.created_at DESC LIMIT 30`, id)
	if err != nil {
		dbError(w, err)
		return
	}
	d.Tables = append(d.Tables, conds, vit, rx, ins, alerts)
	s.auditBy(r, "REPORT", "patients", id, r.URL.Query().Get("format"))
	sendReport(w, r, d, fmt.Sprintf("member_%d_report", id))
}

// PharmacyReport — расходы семьи на лекарства и история заказов за период.
func (s *Server) PharmacyReport(w http.ResponseWriter, r *http.Request) {
	from := r.URL.Query().Get("from")
	if from == "" {
		from = wallNow().AddDate(0, -3, 0).Format("2006-01-02")
	}
	orders, err := s.table(r, "История заказов", []string{"№", "Дата", "Аптека", "Состав заказа", "Статус", "Сумма, BYN", "Скидка", "К оплате", "Оплата"},
		[]float64{0.4, 0.9, 1.4, 2.8, 0.9, 0.8, 0.6, 0.8, 1.2}, `
		SELECT o.id::text, to_char(o.placed_at, 'DD.MM.YYYY'), o.pharmacy,
		       (SELECT string_agg(p.name || ' ×' || i.quantity, ', ' ORDER BY p.name) FROM pharmacy_order_items i
		          JOIN products p ON p.id = i.product_id WHERE i.order_id = o.id),
		       CASE o.status WHEN 'PLACED' THEN 'оформлен' WHEN 'RECEIVED' THEN 'получен' ELSE 'отменен' END,
		       to_char(o.total_amount, 'FM999990.00'), trim_scale(o.discount_pct) || '%',
		       to_char(o.to_pay, 'FM999990.00'),
		       to_char(o.to_pay_currency, 'FM999990.00') || ' ' || o.currency || ', ' ||
		       CASE o.payment_method WHEN 'CARD' THEN 'карта' WHEN 'CASH' THEN 'наличные' ELSE 'ЕРИП' END
		  FROM pharmacy_orders o
		 WHERE o.status <> 'CART' AND o.placed_at >= $1::date ORDER BY o.placed_at`, from)
	if err != nil {
		dbError(w, err)
		return
	}
	byMember, err := s.table(r, "Расходы по членам семьи", []string{"Член семьи", "Позиций", "Сумма, BYN"}, nil, `
		SELECT COALESCE(pt.first_name || ' (' || pt.relation || ')', 'для всей семьи'), count(*)::text,
		       to_char(sum(i.quantity * i.unit_price), 'FM999990.00')
		  FROM pharmacy_order_items i JOIN pharmacy_orders o ON o.id = i.order_id
		  LEFT JOIN patients pt ON pt.id = i.patient_id
		 WHERE o.status = 'RECEIVED' AND o.placed_at >= $1::date
		 GROUP BY pt.id, pt.first_name, pt.relation ORDER BY sum(i.quantity * i.unit_price) DESC`, from)
	if err != nil {
		dbError(w, err)
		return
	}
	stock, err := s.table(r, "Аптечка: что скоро закончится", []string{"Член семьи", "Лекарство", "Остаток", "Хватит на, дн."},
		[]float64{1.8, 3, 1.2, 1.2}, `
		SELECT p.first_name || ' (' || p.relation || ')', v.product_name || ' ' || v.strength,
		       trim_scale(v.quantity) || ' ' || v.unit, v.days_left::text
		  FROM v_medicine_stock v JOIN patients p ON p.id = v.patient_id
		 WHERE v.days_left IS NOT NULL ORDER BY v.days_left LIMIT 15`)
	if err != nil {
		dbError(w, err)
		return
	}
	d := &report.Document{
		Title:    "Отчет по домашней аптечке и расходам на лекарства",
		Subtitle: "Период: с " + from + " по " + wallNow().Format("2006-01-02"),
		Tables:   []report.Table{byMember, orders, stock},
		Footer:   footer(r),
	}
	sendReport(w, r, d, "pharmacy_report")
}

// table выполняет запрос и формирует табличный раздел отчета.
func (s *Server) table(r *http.Request, heading string, cols []string, widths []float64,
	query string, args ...any) (report.Table, error) {
	t := report.Table{Heading: heading, Columns: cols, Widths: widths}
	rows, err := s.DB.QueryContext(r.Context(), query, args...)
	if err != nil {
		return t, err
	}
	defer rows.Close()
	for rows.Next() {
		vals := make([]string, len(cols))
		ptrs := make([]any, len(cols))
		for i := range vals {
			ptrs[i] = &vals[i]
		}
		if err := rows.Scan(ptrs...); err != nil {
			return t, err
		}
		t.Rows = append(t.Rows, vals)
	}
	if len(t.Rows) == 0 {
		t.Rows = [][]string{make([]string, len(cols))}
		t.Rows[0][0] = "Нет данных"
	}
	return t, rows.Err()
}

func fmtPair(a, b *float64) string {
	if a == nil || b == nil {
		return "нет данных"
	}
	return fmt.Sprintf("%.1f / %.0f", *a, *b)
}
