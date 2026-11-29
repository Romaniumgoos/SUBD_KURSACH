package api

import "net/http"

type loginRequest struct {
	Username string `json:"username"`
	Password string `json:"password"`
}

// Me возвращает профиль текущего пользователя: имя, роль в семье и
// идентификатор профиля здоровья (у главы семьи он тоже может быть).
func (s *Server) Me(w http.ResponseWriter, r *http.Request) {
	c := claimsOf(r)
	var name, relation string
	var memberID int
	s.DB.QueryRowContext(r.Context(), `
		SELECT COALESCE((SELECT last_name || ' ' || first_name FROM patients WHERE user_id = $1),
		                (SELECT last_name || ' ' || first_name FROM doctors WHERE user_id = $1), 'Глава семьи'),
		       COALESCE((SELECT relation FROM patients WHERE user_id = $1),
		                CASE WHEN $2 = 'DOCTOR' THEN 'семейный врач' ELSE '' END),
		       COALESCE((SELECT id FROM patients WHERE user_id = $1), 0)`, c.UserID, c.Role).Scan(&name, &relation, &memberID)
	writeJSON(w, http.StatusOK, map[string]any{"user": c, "fullName": name, "relation": relation, "memberId": memberID})
}
