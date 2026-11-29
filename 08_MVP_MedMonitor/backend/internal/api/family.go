package api

import (
	"net/http"
	"strconv"
	"strings"
	"time"
)

// ---------------------------------------------------------------------------
// Панель «Семья»: состояние каждого члена семьи (светофор по баллам внимания
// из представления v_member_status), причины, последние показатели, лекарства
// на сегодня и пульс за сутки. Доступна главе семьи и семейному врачу.
// ---------------------------------------------------------------------------

type FamilyCard struct {
	PatientID    int        `json:"patientId"`
	FullName     string     `json:"fullName"`
	Relation     string     `json:"relation"`
	Age          int        `json:"age"`
	Gender       string     `json:"gender"`
	Status       string     `json:"status"` // RED, YELLOW, GREEN
	RiskScore    int        `json:"riskScore"`
	Reasons      []string   `json:"reasons"`
	Pulse        *int       `json:"pulse"`
	SpO2         *int       `json:"spo2"`
	Steps        *int       `json:"steps"`
	BP           string     `json:"bp"`
	BPAt         *time.Time `json:"bpAt"`
	Glucose      *float64   `json:"glucose"`
	HasDevice    bool       `json:"hasDevice"`
	DeviceSilent bool       `json:"deviceSilent"`
	LastSeen     *time.Time `json:"lastSeen"`
	Adherence    *int       `json:"adherence"`
	DosesToday   string     `json:"dosesToday"`
	OpenAlerts   int        `json:"openAlerts"`
	OpenInsights int        `json:"openInsights"`
	LowStock     int        `json:"lowStock"`
	Conditions   string     `json:"conditions"`
	Pulse24h     []*float64 `json:"pulse24h"`
}

func familyStatus(score int) string {
	switch {
	case score >= 40:
		return "RED"
	case score >= 15:
		return "YELLOW"
	}
	return "GREEN"
}

// Family — карточки членов семьи, упорядоченные по баллам внимания.
func (s *Server) Family(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	doctor := 0
	if c.Role == "DOCTOR" {
		doctor = c.ProfileID
	}
	rows, err := s.DB.QueryContext(r.Context(), `
		SELECT f.patient_id, p.last_name || ' ' || p.first_name || COALESCE(' ' || p.middle_name, ''), f.relation,
		       date_part('year', age(p.birth_date))::int, p.gender, f.risk_score,
		       m.crit_alerts, m.high_alerts, m.other_alerts, m.intakes_missed, m.device_silent, m.has_device, m.last_seen,
		       m.adherence, m.high_insights, m.open_insights, m.low_stock,
		       f.pulse::int, (SELECT spo2_percent FROM iot_logs l WHERE l.patient_id = f.patient_id AND spo2_percent IS NOT NULL
		                       ORDER BY recorded_at DESC LIMIT 1), f.steps::int, COALESCE(f.bp, ''),
		       (SELECT max(recorded_at) FROM vital_signs v WHERE v.patient_id = f.patient_id AND v.type_code = 'BP_SYS'),
		       f.glucose, f.doses_today,
		       COALESCE((SELECT string_agg(c.icd10_code, ', ' ORDER BY c.icd10_code) FROM patient_conditions c
		                  WHERE c.patient_id = f.patient_id), '')
		  FROM family_summary() f JOIN patients p ON p.id = f.patient_id JOIN v_member_status m ON m.patient_id = f.patient_id
		 WHERE ($1 = 0 AND p.family_id = $2)
		    OR ($1 <> 0 AND EXISTS (SELECT 1 FROM patient_doctor pd WHERE pd.patient_id = f.patient_id AND pd.doctor_id = $1))
		 ORDER BY f.risk_score DESC, p.birth_date`, doctor, c.FamilyID)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	list := []*FamilyCard{}
	index := map[int]*FamilyCard{}
	ids := []string{}
	for rows.Next() {
		f := &FamilyCard{Reasons: []string{}}
		var crit, high, other, missed, highIns int
		if err := rows.Scan(&f.PatientID, &f.FullName, &f.Relation, &f.Age, &f.Gender, &f.RiskScore,
			&crit, &high, &other, &missed, &f.DeviceSilent, &f.HasDevice, &f.LastSeen,
			&f.Adherence, &highIns, &f.OpenInsights, &f.LowStock,
			&f.Pulse, &f.SpO2, &f.Steps, &f.BP, &f.BPAt, &f.Glucose, &f.DosesToday, &f.Conditions); err != nil {
			dbError(w, err)
			return
		}
		f.Status = familyStatus(f.RiskScore)
		f.OpenAlerts = crit + high + other
		if crit > 0 {
			f.Reasons = append(f.Reasons, strconv.Itoa(crit)+" "+plural(crit, "критическое оповещение", "критических оповещения", "критических оповещений"))
		}
		if high > 0 {
			f.Reasons = append(f.Reasons, strconv.Itoa(high)+" "+plural(high, "оповещение высокого уровня", "оповещения высокого уровня", "оповещений высокого уровня"))
		}
		if other > 0 {
			f.Reasons = append(f.Reasons, strconv.Itoa(other)+" "+plural(other, "непринятое оповещение", "непринятых оповещения", "непринятых оповещений"))
		}
		if highIns > 0 {
			f.Reasons = append(f.Reasons, strconv.Itoa(highIns)+" "+plural(highIns, "важный вывод помощника", "важных вывода помощника", "важных выводов помощника"))
		}
		if missed > 0 {
			f.Reasons = append(f.Reasons, "пропущено доз за неделю: "+strconv.Itoa(missed))
		}
		if f.DeviceSilent {
			f.Reasons = append(f.Reasons, "часы не передают данные")
		}
		if f.LowStock > 0 {
			f.Reasons = append(f.Reasons, "заканчиваются лекарства: "+strconv.Itoa(f.LowStock))
		}
		list = append(list, f)
		index[f.PatientID] = f
		ids = append(ids, strconv.Itoa(f.PatientID))
	}
	rows.Close()
	if len(ids) > 0 {
		pr, err := s.DB.QueryContext(r.Context(), `
			SELECT patient_id, 23 - floor(extract(epoch FROM LOCALTIMESTAMP - recorded_at) / 3600)::int, avg(pulse_bpm)
			  FROM iot_logs
			 WHERE patient_id = ANY(string_to_array($1, ',')::int[]) AND pulse_bpm IS NOT NULL
			   AND recorded_at > LOCALTIMESTAMP - interval '24 hours'
			 GROUP BY 1, 2`, strings.Join(ids, ","))
		if err != nil {
			dbError(w, err)
			return
		}
		defer pr.Close()
		for pr.Next() {
			var pid, slot int
			var v float64
			pr.Scan(&pid, &slot, &v)
			f := index[pid]
			if f == nil || slot < 0 || slot > 23 {
				continue
			}
			if f.Pulse24h == nil {
				f.Pulse24h = make([]*float64, 24)
			}
			vv := float64(int(v + 0.5))
			f.Pulse24h[slot] = &vv
		}
	}
	sum := map[string]int{"RED": 0, "YELLOW": 0, "GREEN": 0, "alerts": 0, "insights": 0, "lowStock": 0}
	for _, f := range list {
		sum[f.Status]++
		sum["alerts"] += f.OpenAlerts
		sum["insights"] += f.OpenInsights
		sum["lowStock"] += f.LowStock
	}
	writeJSON(w, http.StatusOK, map[string]any{"members": list, "summary": sum})
}
