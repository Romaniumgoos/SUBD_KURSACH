package api

import (
	"bytes"
	"fmt"
	"net/http"
	"strings"
	"time"

	"medmon/internal/report"
)

func rText(lang, ru, en string) string {
	if lang == "en" {
		return en
	}
	return ru
}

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

func footer(r *http.Request, lang string) string {
	if lang == "en" {
		return fmt.Sprintf("Generated: %s, user: %s. MedMonitor Home",
			wallNow().Format("02/01/2006 15:04"), claimsOf(r).Username)
	}
	return fmt.Sprintf("Сформировано: %s, пользователь: %s. MedMonitor Home",
		wallNow().Format("02.01.2006 15:04"), claimsOf(r).Username)
}

// MemberReport — выписка для семейного врача: показатели за 30 суток,
// назначения с приверженностью, заболевания, оповещения.
func (s *Server) MemberReport(w http.ResponseWriter, r *http.Request) {
	id := pathID(r, "id")
	if !s.canAccessPatient(r, id) {
		writeError(w, http.StatusForbidden, "доступ запрещен")
		return
	}
	lang := reportLang(r)
	ctx := r.Context()
	var name, relation, gender, address, notes string
	var birth time.Time
	var age int
	var avgP, maxP, avgS, minS *float64
	err := s.DB.QueryRowContext(ctx, `
		SELECT p.last_name || ' ' || p.first_name || COALESCE(' ' || p.middle_name, ''), p.relation, p.birth_date,
		       date_part('year', age(p.birth_date))::int, p.gender, COALESCE(p.address, ''), p.notes,
		       round(avg(l.pulse_bpm), 1)::float8, max(l.pulse_bpm)::float8,
		       round(avg(l.spo2_percent), 1)::float8, min(l.spo2_percent)::float8
		  FROM patients p
		  LEFT JOIN iot_logs l ON l.patient_id = p.id AND l.recorded_at > LOCALTIMESTAMP - interval '7 days'
		 WHERE p.id = $1 GROUP BY p.id`, id).
		Scan(&name, &relation, &birth, &age, &gender, &address, &notes, &avgP, &maxP, &avgS, &minS)
	if err != nil {
		dbError(w, err)
		return
	}
	dispName := name
	dispRel := relation
	dispAddr := address
	dispNotes := notes
	if lang == "en" {
		dispName = translitRuToEn(name)
		dispRel = trRelation(relation, "en")
		dispAddr = trPharmacy(address, "en")
		dispNotes = trNote(notes, "en")
	}
	birthVal := fmt.Sprintf("%s (%d %s)", birth.Format(rText(lang, "02.01.2006", "02/01/2006")), age, rText(lang, "лет", "yrs"))
	genderMap := map[string]string{
		"M": rText(lang, "мужской", "male"),
		"F": rText(lang, "женский", "female"),
	}
	fields := [][2]string{
		{rText(lang, "Дата рождения", "Date of birth"), birthVal},
		{rText(lang, "Пол", "Gender"), genderMap[gender]},
	}
	if dispAddr != "" {
		fields = append(fields, [2]string{rText(lang, "Адрес", "Address"), dispAddr})
	}
	fields = append(fields,
		[2]string{rText(lang, "Особенности", "Notes"), map[bool]string{true: "—", false: dispNotes}[dispNotes == ""]},
		[2]string{rText(lang, "Пульс по часам за 7 суток (средний / максимальный), уд/мин", "Watch pulse over 7 days (avg / max), bpm"), fmtPair(avgP, maxP, lang)},
		[2]string{rText(lang, "SpO2 по часам за 7 суток (средняя / минимальная), %", "Watch SpO2 over 7 days (avg / min), %"), fmtPair(avgS, minS, lang)},
	)
	d := &report.Document{
		Title:     rText(lang, "Сводка о состоянии здоровья для семейного врача", "Health Summary for Family Doctor"),
		Subtitle:  dispName + " (" + dispRel + ")",
		SheetName: rText(lang, "Отчет", "Report"),
		Fields:    fields,
		Footer:    footer(r, lang),
	}
	conds, err := s.table(r, lang,
		rText(lang, "Хронические заболевания (МКБ-10)", "Chronic Conditions (ICD-10)"),
		[]string{rText(lang, "Код", "Code"), rText(lang, "Заболевание", "Condition"), rText(lang, "Примечание", "Note")},
		[]float64{0.8, 3.6, 2.6}, `
		SELECT c.icd10_code, i.title, c.note FROM patient_conditions c JOIN icd10 i ON i.code = c.icd10_code
		 WHERE c.patient_id = $1 ORDER BY c.icd10_code`, id)
	if err != nil {
		dbError(w, err)
		return
	}
	if lang == "en" {
		for _, row := range conds.Rows {
			if row[0] != "" && row[0] != "No data" {
				if t, ok := icd10EnMap[row[0]]; ok {
					row[1] = t
				} else {
					row[1] = translitRuToEn(row[1])
				}
				row[2] = trNote(row[2], "en")
			}
		}
	}

	dateFmt := rText(lang, "DD.MM HH24:MI", "DD/MM HH24:MI")
	vit, err := s.table(r, lang,
		rText(lang, "Показатели за 30 суток", "Vitals Over Last 30 Days"),
		[]string{
			rText(lang, "Показатель", "Indicator"),
			rText(lang, "Измерений", "Count"),
			rText(lang, "Среднее", "Average"),
			rText(lang, "Мин.", "Min"),
			rText(lang, "Макс.", "Max"),
			rText(lang, "Последнее", "Latest"),
			rText(lang, "Норма", "Norm"),
		},
		[]float64{2.4, 0.9, 0.9, 0.8, 0.8, 1.4, 1.2}, `
		SELECT t.name || ', ' || t.unit, count(*)::text, round(avg(v.value)::numeric, t.decimals)::text,
		       round(min(v.value)::numeric, t.decimals)::text, round(max(v.value)::numeric, t.decimals)::text,
		       to_char(max(v.recorded_at), '`+dateFmt+`'),
		       COALESCE((SELECT th.min_value || '–' || th.max_value FROM get_threshold($1, t.code, LOCALTIMESTAMP) th), '—')
		  FROM v_vital_signs v JOIN vital_types t ON t.code = v.type_code
		 WHERE v.patient_id = $1 AND v.recorded_at > LOCALTIMESTAMP - interval '30 days'
		 GROUP BY t.code, t.name, t.unit, t.decimals, t.sort_order ORDER BY t.sort_order`, id)
	if err != nil {
		dbError(w, err)
		return
	}
	if lang == "en" {
		for _, row := range vit.Rows {
			if row[0] != "No data" {
				row[0] = trVital(row[0], "en")
			}
		}
	}

	rx, err := s.table(r, lang,
		rText(lang, "Лекарственные назначения и приверженность лечению (30 суток)", "Medication Prescriptions and Adherence (30 Days)"),
		[]string{
			rText(lang, "Препарат", "Medicine"),
			rText(lang, "Дозировка", "Dosage"),
			rText(lang, "Время приема", "Intake time"),
			rText(lang, "Статус", "Status"),
			rText(lang, "Принято доз", "Doses taken"),
			rText(lang, "В аптечке", "In cabinet"),
		},
		[]float64{2, 1.1, 1.2, 1.1, 1.1, 1.2}, `
		SELECT p.drug_name, p.dosage,
		       array_to_string(ARRAY(SELECT to_char(t, 'HH24:MI') FROM unnest(p.intake_times) t ORDER BY t), ', '),
		       p.status::text,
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
	rxStatus := map[string]string{
		"ACTIVE":    rText(lang, "действует", "active"),
		"COMPLETED": rText(lang, "завершено", "completed"),
		"CANCELLED": rText(lang, "отменено", "cancelled"),
	}
	for _, row := range rx.Rows {
		if row[0] != "No data" && row[0] != "Нет данных" {
			if st, ok := rxStatus[row[3]]; ok {
				row[3] = st
			}
			if lang == "en" {
				row[0] = trDrug(row[0], "en")
				row[1] = trUnitText(row[1], "en")
				row[4] = trUnitText(row[4], "en")
				row[5] = trUnitText(row[5], "en")
			}
		}
	}

	dtFullFmt := rText(lang, "DD.MM.YYYY HH24:MI", "DD/MM/YYYY HH24:MI")
	alerts, err := s.table(r, lang,
		rText(lang, "Оповещения о выходе показателей за норму (30 суток)", "Out-of-Norm Alerts (30 Days)"),
		[]string{
			rText(lang, "Дата и время", "Date & time"),
			rText(lang, "Уровень", "Level"),
			rText(lang, "Описание", "Description"),
			rText(lang, "Реакция", "Response"),
		},
		[]float64{1.4, 1, 3.2, 1.6}, `
		SELECT to_char(a.created_at, '`+dtFullFmt+`'), a.level::text, a.message,
		       COALESCE(to_char(a.acknowledged_at, '`+dateFmt+`'), '')
		  FROM alerts a WHERE a.patient_id = $1 AND a.created_at > LOCALTIMESTAMP - interval '30 days'
		 ORDER BY a.created_at DESC LIMIT 30`, id)
	if err != nil {
		dbError(w, err)
		return
	}
	lvlMap := map[string]string{
		"LOW":      rText(lang, "Низкий", "Low"),
		"MEDIUM":   rText(lang, "Средний", "Medium"),
		"HIGH":     rText(lang, "Высокий", "High"),
		"CRITICAL": rText(lang, "Критический", "Critical"),
	}
	for _, row := range alerts.Rows {
		if row[0] != "No data" && row[0] != "Нет данных" {
			if lv, ok := lvlMap[row[1]]; ok {
				row[1] = lv
			}
			if lang == "en" {
				row[2] = trAlertMsg(row[2], "en")
			}
			if row[3] == "" {
				row[3] = rText(lang, "не обработано", "unacknowledged")
			} else {
				row[3] = rText(lang, "принято ", "acknowledged ") + row[3]
			}
		}
	}

	d.Tables = append(d.Tables, conds, vit, rx, alerts)
	s.auditBy(r, "REPORT", "patients", id, r.URL.Query().Get("format"))
	sendReport(w, r, d, fmt.Sprintf("member_%d_report", id))
}

// PharmacyReport — расходы семьи на лекарства и история заказов за период.
func (s *Server) PharmacyReport(w http.ResponseWriter, r *http.Request) {
	lang := reportLang(r)
	famID := claimsOf(r).FamilyID
	from := r.URL.Query().Get("from")
	if from == "" {
		from = wallNow().AddDate(0, -3, 0).Format("2006-01-02")
	}
	dateShort := rText(lang, "DD.MM.YYYY", "DD/MM/YYYY")
	orders, err := s.table(r, lang,
		rText(lang, "История заказов", "Order History"),
		[]string{
			"№",
			rText(lang, "Дата", "Date"),
			rText(lang, "Аптека", "Pharmacy"),
			rText(lang, "Состав заказа", "Items"),
			rText(lang, "Статус", "Status"),
			rText(lang, "Сумма, BYN", "Amount, BYN"),
			rText(lang, "Скидка", "Discount"),
			rText(lang, "К оплате", "Due"),
			rText(lang, "Оплата", "Payment"),
		},
		[]float64{0.4, 0.9, 1.4, 2.8, 0.9, 0.8, 0.6, 0.8, 1.2}, `
		SELECT o.id::text, to_char(o.placed_at, '`+dateShort+`'), o.pharmacy,
		       (SELECT string_agg(p.name || ' ×' || i.quantity, ', ' ORDER BY p.name) FROM pharmacy_order_items i
		          JOIN products p ON p.id = i.product_id WHERE i.order_id = o.id),
		       o.status::text,
		       to_char(o.total_amount, 'FM999990.00'), trim_scale(o.discount_pct) || '%',
		       to_char(o.to_pay, 'FM999990.00'),
		       to_char(o.to_pay_currency, 'FM999990.00') || ' ' || o.currency || ', ' || o.payment_method
		  FROM pharmacy_orders o JOIN users u ON u.id = o.created_by
		 WHERE o.status <> 'CART' AND o.placed_at >= $1::date AND u.family_id = $2 ORDER BY o.placed_at`, from, famID)
	if err != nil {
		dbError(w, err)
		return
	}
	ordStatus := map[string]string{
		"PLACED":    rText(lang, "оформлен", "placed"),
		"RECEIVED":  rText(lang, "получен", "received"),
		"CANCELLED": rText(lang, "отменен", "cancelled"),
	}
	for _, row := range orders.Rows {
		if row[0] != "No data" && row[0] != "Нет данных" {
			if st, ok := ordStatus[row[4]]; ok {
				row[4] = st
			}
			if idx := strings.LastIndex(row[8], ", "); idx > 0 {
				pm := row[8][idx+2:]
				pmText := map[string]string{
					"CARD": rText(lang, "карта", "card"),
					"CASH": rText(lang, "наличные", "cash"),
					"ERIP": rText(lang, "ЕРИП", "ERIP"),
				}[pm]
				if pmText != "" {
					row[8] = row[8][:idx+2] + pmText
				}
			}
			if lang == "en" {
				row[2] = trPharmacy(row[2], "en")
				row[3] = trDrug(row[3], "en")
			}
		}
	}

	byMember, err := s.table(r, lang,
		rText(lang, "Расходы по членам семьи", "Expenses by Family Member"),
		[]string{
			rText(lang, "Член семьи", "Family member"),
			rText(lang, "Позиций", "Items"),
			rText(lang, "Сумма, BYN", "Amount, BYN"),
		}, nil, `
		SELECT COALESCE(pt.first_name || ' (' || pt.relation || ')', 'для всей семьи'), count(*)::text,
		       to_char(sum(i.quantity * i.unit_price), 'FM999990.00')
		  FROM pharmacy_order_items i JOIN pharmacy_orders o ON o.id = i.order_id JOIN users u ON u.id = o.created_by
		  LEFT JOIN patients pt ON pt.id = i.patient_id
		 WHERE o.status = 'RECEIVED' AND o.placed_at >= $1::date AND u.family_id = $2
		 GROUP BY pt.id, pt.first_name, pt.relation ORDER BY sum(i.quantity * i.unit_price) DESC`, from, famID)
	if err != nil {
		dbError(w, err)
		return
	}
	if lang == "en" {
		for _, row := range byMember.Rows {
			if row[0] != "No data" {
				row[0] = trNameAndRelation(row[0], "en")
			}
		}
	}

	stock, err := s.table(r, lang,
		rText(lang, "Аптечка: что скоро закончится", "Medicine Cabinet: Running Low"),
		[]string{
			rText(lang, "Член семьи", "Family member"),
			rText(lang, "Лекарство", "Medicine"),
			rText(lang, "Остаток", "Stock"),
			rText(lang, "Хватит на, дн.", "Days left"),
		},
		[]float64{1.8, 3, 1.2, 1.2}, `
		SELECT p.first_name || ' (' || p.relation || ')', v.product_name || ' ' || v.strength,
		       trim_scale(v.quantity) || ' ' || v.unit, v.days_left::text
		  FROM v_medicine_stock v JOIN patients p ON p.id = v.patient_id
		 WHERE v.days_left IS NOT NULL AND p.family_id = $1 ORDER BY v.days_left LIMIT 15`, famID)
	if err != nil {
		dbError(w, err)
		return
	}
	if lang == "en" {
		for _, row := range stock.Rows {
			if row[0] != "No data" {
				row[0] = trNameAndRelation(row[0], "en")
				row[1] = trDrug(row[1], "en")
				row[2] = trUnitText(row[2], "en")
			}
		}
	}

	d := &report.Document{
		Title:     rText(lang, "Отчет по домашней аптечке и расходам на лекарства", "Home Medicine Cabinet and Medication Expenses Report"),
		Subtitle:  rText(lang, "Период: с ", "Period: from ") + from + rText(lang, " по ", " to ") + wallNow().Format("2006-01-02"),
		SheetName: rText(lang, "Отчет", "Report"),
		Tables:    []report.Table{byMember, orders, stock},
		Footer:    footer(r, lang),
	}
	sendReport(w, r, d, "pharmacy_report")
}

// table выполняет запрос и формирует табличный раздел отчета.
func (s *Server) table(r *http.Request, lang, heading string, cols []string, widths []float64,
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
		t.Rows[0][0] = rText(lang, "Нет данных", "No data")
	}
	return t, rows.Err()
}

func fmtPair(a, b *float64, lang string) string {
	if a == nil || b == nil {
		return rText(lang, "нет данных", "no data")
	}
	return fmt.Sprintf("%.1f / %.0f", *a, *b)
}
