package api

import (
	"net/http"
	"strings"
)

type loginRequest struct {
	Username string `json:"username"`
	Password string `json:"password"`
}

// Me возвращает профиль текущего пользователя: имя, роль в семье,
// идентификатор профиля здоровья и личные контакты.
func (s *Server) Me(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	var name, relation, phone, address, notes string
	var memberID int
	s.DB.QueryRowContext(r.Context(), `
		SELECT COALESCE((SELECT last_name || ' ' || first_name FROM patients WHERE user_id = $1),
		                (SELECT last_name || ' ' || first_name FROM doctors WHERE user_id = $1), 'Глава семьи'),
		       COALESCE((SELECT relation FROM patients WHERE user_id = $1),
		                CASE WHEN $2 = 'DOCTOR' THEN 'семейный врач' ELSE '' END),
		       COALESCE((SELECT id FROM patients WHERE user_id = $1), 0),
		       COALESCE((SELECT phone FROM users WHERE id = $1), ''),
		       COALESCE((SELECT address FROM patients WHERE user_id = $1), ''),
		       COALESCE((SELECT notes FROM patients WHERE user_id = $1), '')`, c.UserID, c.Role).
		Scan(&name, &relation, &memberID, &phone, &address, &notes)
	writeJSON(w, http.StatusOK, map[string]any{
		"user": c, "fullName": name, "relation": relation, "memberId": memberID,
		"phone": phone, "address": address, "notes": notes,
	})
}

// UpdateMyProfile — редактирование собственных контактов, адреса и примечаний (аллергии/уход).
func (s *Server) UpdateMyProfile(w http.ResponseWriter, r *http.Request) {
	var q struct{ Phone, Address, Notes string }
	if err := decode(r, &q); err != nil {
		writeError(w, http.StatusBadRequest, "некорректный запрос")
		return
	}
	c := claimsOf(r)
	tx, err := s.DB.BeginTx(r.Context(), nil)
	if err != nil {
		dbError(w, err)
		return
	}
	defer tx.Rollback()
	if _, err = tx.Exec(`UPDATE users SET phone = NULLIF(btrim($2), '') WHERE id = $1`, c.UserID, q.Phone); err != nil {
		dbError(w, err)
		return
	}
	if _, err = tx.Exec(`UPDATE patients SET address = NULLIF(btrim($2), ''), notes = left(btrim($3), 500) WHERE user_id = $1`,
		c.UserID, q.Address, q.Notes); err != nil {
		dbError(w, err)
		return
	}
	if err = tx.Commit(); err != nil {
		dbError(w, err)
		return
	}
	s.auditBy(r, "UPDATE_PROFILE", "users", c.UserID, strings.TrimSpace(q.Phone))
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}
