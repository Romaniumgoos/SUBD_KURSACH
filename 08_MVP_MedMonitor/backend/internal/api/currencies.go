package api

import (
	"encoding/json"
	"fmt"
	"net/http"
	"strings"
	"time"
)

// Currency — валюта оплаты и ее курс к белорусскому рублю.
type Currency struct {
	Code      string    `json:"code"`
	Name      string    `json:"name"`
	NameEn    string    `json:"nameEn"`
	Symbol    string    `json:"symbol"`
	Scale     int       `json:"scale"`
	Rate      float64   `json:"rate"`
	UpdatedAt time.Time `json:"updatedAt"`
	Source    string    `json:"source"`
}

// ListCurrencies — справочник валют с курсами (для пересчета суммы заказа).
func (s *Server) ListCurrencies(w http.ResponseWriter, r *http.Request) {
	rows, err := s.DB.QueryContext(r.Context(), `SELECT code, name, name_en, symbol, scale, rate, updated_at, source
		FROM currencies ORDER BY code <> 'BYN', code`)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	list := []Currency{}
	for rows.Next() {
		var c Currency
		rows.Scan(&c.Code, &c.Name, &c.NameEn, &c.Symbol, &c.Scale, &c.Rate, &c.UpdatedAt, &c.Source)
		list = append(list, c)
	}
	writeJSON(w, http.StatusOK, list)
}

// SetCurrencyRate — ручная установка курса системным администратором.
func (s *Server) SetCurrencyRate(w http.ResponseWriter, r *http.Request) {
	var q struct {
		Rate  float64
		Scale int
	}
	code := strings.ToUpper(r.PathValue("code"))
	if err := decode(r, &q); err != nil || q.Rate <= 0 || code == "BYN" {
		writeError(w, http.StatusBadRequest, "укажите положительный курс (BYN за единицу валюты)")
		return
	}
	if q.Scale == 0 {
		q.Scale = 1
	}
	res, err := s.DB.ExecContext(r.Context(), `UPDATE currencies SET rate = $2, scale = $3,
		updated_at = LOCALTIMESTAMP(0), source = 'manual' WHERE code = $1`, code, q.Rate, q.Scale)
	if err != nil {
		dbError(w, err)
		return
	}
	if n, _ := res.RowsAffected(); n == 0 {
		writeError(w, http.StatusNotFound, "валюта не найдена")
		return
	}
	s.auditBy(r, "SET_RATE", "currencies", 0, fmt.Sprintf("%s: %d = %.4f BYN", code, q.Scale, q.Rate))
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}

// NBRBURL — адрес API официальных курсов Национального банка Республики Беларусь.
var NBRBURL = "https://api.nbrb.by/exrates/rates/%s?parammode=2"

// RefreshRates — загрузка официальных курсов с сайта НБРБ.
// Если сайт недоступен (нет интернета), остаются прежние курсы.
func (s *Server) RefreshRates(w http.ResponseWriter, r *http.Request) {
	rows, err := s.DB.QueryContext(r.Context(), `SELECT code FROM currencies WHERE code <> 'BYN'`)
	if err != nil {
		dbError(w, err)
		return
	}
	var codes []string
	for rows.Next() {
		var c string
		rows.Scan(&c)
		codes = append(codes, c)
	}
	rows.Close()
	client := &http.Client{Timeout: 5 * time.Second}
	updated, failed := []string{}, []string{}
	for _, code := range codes {
		var rate struct {
			Cur_Scale        int
			Cur_OfficialRate float64
		}
		res, err := client.Get(fmt.Sprintf(NBRBURL, code))
		if err == nil {
			err = json.NewDecoder(res.Body).Decode(&rate)
			res.Body.Close()
		}
		if err != nil || rate.Cur_OfficialRate <= 0 || rate.Cur_Scale <= 0 {
			failed = append(failed, code)
			continue
		}
		if _, err := s.DB.ExecContext(r.Context(), `UPDATE currencies SET rate = $2, scale = $3,
			updated_at = LOCALTIMESTAMP(0), source = 'nbrb' WHERE code = $1`, code, rate.Cur_OfficialRate, rate.Cur_Scale); err != nil {
			failed = append(failed, code)
			continue
		}
		updated = append(updated, code)
	}
	if len(updated) > 0 {
		s.auditBy(r, "SET_RATE", "currencies", 0, "курсы НБРБ: "+strings.Join(updated, ", "))
	}
	writeJSON(w, http.StatusOK, map[string]any{"updated": updated, "failed": failed})
}
