package api

import (
	"context"
	"net/http"
)

type kv struct {
	Label string  `json:"label"`
	Value float64 `json:"value"`
	Extra float64 `json:"extra"`
}

// series выполняет агрегирующий запрос, возвращающий пары «метка — значение».
func (s *Server) series(ctx context.Context, query string, args ...any) ([]kv, error) {
	rows, err := s.DB.QueryContext(ctx, query, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	list := []kv{}
	for rows.Next() {
		var x kv
		if err := rows.Scan(&x.Label, &x.Value, &x.Extra); err != nil {
			return nil, err
		}
		list = append(list, x)
	}
	return list, rows.Err()
}

// Analytics — аналитика здоровья семьи: реакция на оповещения, приверженность
// лечению по членам семьи, тренды давления и сахара, работа помощника,
// расходы на лекарства. Для врача учитываются только наблюдаемые члены семьи.
func (s *Server) Analytics(w http.ResponseWriter, r *http.Request) {
	ctx := r.Context()
	c := claimsOf(r)
	doctor := 0
	if c.Role == "DOCTOR" {
		doctor = c.ProfileID
	}
	out := map[string]any{}
	vis := func(col string) string {
		return "(($1 = 0 AND EXISTS (SELECT 1 FROM patients px WHERE px.id = " + col + " AND px.family_id = $2)) OR ($1 <> 0 AND EXISTS (SELECT 1 FROM patient_doctor pd WHERE pd.patient_id = " + col + " AND pd.doctor_id = $1)))"
	}
	var k struct {
		Members, WithDevice, OpenAlerts, Escalated int
		ReactionMinutes, SeenMinutes               *float64
		Adherence                                  *float64
		ActivePrescriptions, InsightsNew           int
		InsightsDone, InsightsTotal                int
		Spent30                                    float64
		LowStock                                   int
	}
	err := s.DB.QueryRowContext(ctx, `
		SELECT (SELECT count(*) FROM patients p WHERE ($1 = 0 AND p.family_id = $2) OR ($1 <> 0 AND EXISTS (SELECT 1 FROM patient_doctor pd WHERE pd.patient_id = p.id AND pd.doctor_id = $1))),
		       (SELECT count(DISTINCT wd.patient_id) FROM wearable_devices wd WHERE wd.is_active AND `+vis("wd.patient_id")+`),
		       (SELECT count(*) FROM alerts a WHERE a.acknowledged_at IS NULL AND a.created_at > LOCALTIMESTAMP - interval '7 days' AND `+vis("a.patient_id")+`),
		       (SELECT count(*) FROM alerts a WHERE a.escalation_level > 0 AND a.created_at > LOCALTIMESTAMP - interval '30 days' AND `+vis("a.patient_id")+`),
		       (SELECT round(percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM a.acknowledged_at - a.created_at) / 60)::numeric, 1)
		          FROM alerts a WHERE a.level >= 'MEDIUM' AND a.acknowledged_at IS NOT NULL AND a.created_at > LOCALTIMESTAMP - interval '30 days' AND `+vis("a.patient_id")+`),
		       (SELECT round(percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM a.patient_seen_at - a.created_at) / 60)::numeric, 1)
		          FROM alerts a WHERE a.patient_seen_at IS NOT NULL AND a.created_at > LOCALTIMESTAMP - interval '30 days' AND `+vis("a.patient_id")+`),
		       (SELECT round(100.0 * count(*) FILTER (WHERE i.status = 'TAKEN') / NULLIF(count(*), 0), 1)
		          FROM medication_intakes i JOIN prescriptions pr ON pr.id = i.prescription_id
		         WHERE i.status <> 'PLANNED' AND i.scheduled_at > LOCALTIMESTAMP - interval '7 days' AND `+vis("pr.patient_id")+`),
		       (SELECT count(*) FROM prescriptions pr WHERE pr.status = 'ACTIVE' AND `+vis("pr.patient_id")+`),
		       (SELECT count(*) FROM assistant_insights ai WHERE ai.status IN ('NEW', 'SEEN') AND `+vis("ai.patient_id")+`),
		       (SELECT count(*) FROM assistant_insights ai WHERE ai.status = 'DONE' AND ai.rule_code IS NOT NULL AND `+vis("ai.patient_id")+`),
		       (SELECT count(*) FROM assistant_insights ai WHERE ai.rule_code IS NOT NULL AND `+vis("ai.patient_id")+`),
		       (SELECT COALESCE(sum(o.to_pay), 0) FROM pharmacy_orders o JOIN users u ON u.id = o.created_by WHERE o.status = 'RECEIVED' AND $1 = 0 AND u.family_id = $2
		           AND o.received_at > LOCALTIMESTAMP - interval '30 days'),
		       (SELECT count(*) FROM v_medicine_stock v WHERE v.days_left IS NOT NULL AND v.days_left <= v.min_days AND `+vis("v.patient_id")+`)`, doctor, c.FamilyID).
		Scan(&k.Members, &k.WithDevice, &k.OpenAlerts, &k.Escalated, &k.ReactionMinutes, &k.SeenMinutes, &k.Adherence,
			&k.ActivePrescriptions, &k.InsightsNew, &k.InsightsDone, &k.InsightsTotal, &k.Spent30, &k.LowStock)
	if err != nil {
		dbError(w, err)
		return
	}
	out["kpi"] = k
	queries := map[string]string{
		// оповещения по суткам за 14 дней: всего и высокого/критического уровня
		"alertsByDay": `SELECT to_char(d, 'DD.MM'), count(a.id), count(a.id) FILTER (WHERE a.level IN ('HIGH', 'CRITICAL'))
		   FROM generate_series(CURRENT_DATE - 13, CURRENT_DATE, interval '1 day') d
		   LEFT JOIN alerts a ON a.created_at >= d AND a.created_at < d + interval '1 day'
		        AND ` + vis("a.patient_id") + `
		  GROUP BY d ORDER BY d`,
		// оповещения по членам семьи за 30 суток (всего / высокого уровня)
		"alertsByMember": `SELECT p.first_name || ' (' || p.relation || ')', count(a.id), count(a.id) FILTER (WHERE a.level >= 'HIGH')
		   FROM patients p LEFT JOIN alerts a ON a.patient_id = p.id AND a.created_at > LOCALTIMESTAMP - interval '30 days'
		  WHERE ($1 = 0 AND p.family_id = $2) OR ($1 <> 0 AND EXISTS (SELECT 1 FROM patient_doctor pd WHERE pd.patient_id = p.id AND pd.doctor_id = $1))
		  GROUP BY p.id ORDER BY 2 DESC`,
		// приверженность лечению по членам семьи за 14 суток, %
		"adherenceByMember": `SELECT p.first_name || ' (' || p.relation || ')',
		        round(100.0 * count(*) FILTER (WHERE i.status = 'TAKEN') / count(*), 1), count(*)
		   FROM medication_intakes i JOIN prescriptions pr ON pr.id = i.prescription_id JOIN patients p ON p.id = pr.patient_id
		  WHERE i.status <> 'PLANNED' AND i.scheduled_at > LOCALTIMESTAMP - interval '14 days'
		    AND ` + vis("p.id") + `
		  GROUP BY p.id ORDER BY 2`,
		// среднее систолическое давление по суткам (у кого есть измерения) — первый член семьи с данными
		"bpByDay": `SELECT to_char(d, 'DD.MM'),
		        COALESCE(round(avg(v.value) FILTER (WHERE v.type_code = 'BP_SYS')::numeric, 1), 0),
		        COALESCE(round(avg(v.value) FILTER (WHERE v.type_code = 'BP_DIA')::numeric, 1), 0)
		   FROM generate_series(CURRENT_DATE - 13, CURRENT_DATE, interval '1 day') d
		   LEFT JOIN vital_signs v ON v.recorded_at >= d AND v.recorded_at < d + interval '1 day'
		        AND v.type_code IN ('BP_SYS', 'BP_DIA')
		        AND v.patient_id = (SELECT vs.patient_id FROM vital_signs vs WHERE vs.type_code = 'BP_SYS'
		                             AND ` + vis("vs.patient_id") + `
		                             GROUP BY vs.patient_id ORDER BY count(*) DESC LIMIT 1)
		  GROUP BY d ORDER BY d`,
		// выводы помощника по правилам за 30 суток (всего / выполнено)
		"insightsByRule": `SELECT r.title, count(i.id), count(i.id) FILTER (WHERE i.status = 'DONE')
		   FROM assistant_rules r LEFT JOIN assistant_insights i ON i.rule_code = r.code
		        AND i.created_at > LOCALTIMESTAMP - interval '30 days'
		        AND ` + vis("i.patient_id") + `
		  GROUP BY r.code, r.title HAVING count(i.id) > 0 ORDER BY 2 DESC`,
		// шаги по суткам у членов семьи с часами (среднее по семье)
		"stepsByDay": `SELECT to_char(day, 'DD.MM'), round(avg(steps)), count(*)
		   FROM (SELECT patient_id, recorded_at::date AS day, max(steps) AS steps FROM iot_logs
		          WHERE steps IS NOT NULL AND recorded_at > CURRENT_DATE - 13
		            AND ` + vis("iot_logs.patient_id") + `
		          GROUP BY 1, 2) t
		  GROUP BY day ORDER BY day`,
		// расходы на лекарства по месяцам с учетом скидки, BYN
		"spendByMonth": `SELECT to_char(date_trunc('month', o.placed_at), 'MM.YYYY'), sum(o.to_pay), count(*)
		   FROM pharmacy_orders o JOIN users u ON u.id = o.created_by
		  WHERE o.status = 'RECEIVED' AND $1 = 0 AND u.family_id = $2 AND o.placed_at > LOCALTIMESTAMP - interval '6 months'
		  GROUP BY date_trunc('month', o.placed_at) ORDER BY date_trunc('month', o.placed_at)`,
	}
	for name, q := range queries {
		data, err := s.series(ctx, q, doctor, c.FamilyID)
		if err != nil {
			dbError(w, err)
			return
		}
		out[name] = data
	}
	writeJSON(w, http.StatusOK, out)
}
