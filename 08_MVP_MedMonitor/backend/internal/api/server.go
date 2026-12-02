// Package api содержит HTTP-обработчики REST API MedMonitor Home.
package api

import (
	"context"
	"database/sql"
	"encoding/json"
	"errors"
	"log"
	"net/http"
	"strconv"
	"strings"
	"time"

	"medmon/internal/auth"

	"github.com/jackc/pgx/v5/pgconn"
)

type ctxKey int

const claimsKey ctxKey = 1

// Server объединяет зависимости обработчиков.
type Server struct {
	DB            *sql.DB
	Secret        []byte
	SecureCookies bool   // cookie сессии только по HTTPS (промышленный режим)
	PublicURL     string // внешний адрес системы для ссылок в письмах
	SMTP          SMTPConfig
	Hub           *Hub
	AuthLimit     *Limiter // вход, регистрация, восстановление пароля
	DeviceLimit   *Limiter // прием телеметрии от часов
	APILimit      *Limiter // прочие запросы API
}

// Routes регистрирует маршруты REST API (шаблоны маршрутизации Go 1.22+).
// Роли: SUPERADMIN – администратор системы, ADMIN – глава семьи, DOCTOR – семейный врач, PATIENT – член семьи.
func (s *Server) Routes(mux *http.ServeMux) {
	any := []string{"SUPERADMIN", "ADMIN", "DOCTOR", "PATIENT"}
	care := []string{"ADMIN", "DOCTOR"}
	admins := []string{"SUPERADMIN", "ADMIN"}
	if s.AuthLimit == nil {
		s.AuthLimit, s.DeviceLimit, s.APILimit = NewLimiter(20, 10), NewLimiter(120, 30), NewLimiter(1200, 200)
	}
	h := func(pattern string, fn http.HandlerFunc, roles ...string) {
		var hd http.Handler = fn
		if len(roles) > 0 {
			hd = s.RequireRole(fn, roles...)
		}
		mux.Handle(pattern, s.APILimit.Middleware(hd, nil))
	}
	public := func(pattern string, fn http.HandlerFunc) { // анонимные маршруты аутентификации
		mux.Handle(pattern, s.AuthLimit.Middleware(fn, nil))
	}
	// служебные проверки для оркестратора контейнеров
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) { w.Write([]byte("ok")) })
	mux.HandleFunc("GET /readyz", s.Ready)
	// аутентификация и сессии
	public("POST /api/auth/login", s.Login)
	public("POST /api/auth/refresh", s.Refresh)
	public("POST /api/auth/logout", s.Logout)
	public("POST /api/auth/forgot", s.ForgotPassword)
	public("POST /api/auth/reset", s.ResetPassword)
	public("POST /api/auth/register", s.Register)
	public("GET /api/setup", s.SetupStatus)
	public("POST /api/setup", s.Setup)
	h("GET /api/auth/me", s.Me, any...)
	h("PUT /api/me/profile", s.UpdateMyProfile, "ADMIN", "PATIENT")
	h("POST /api/auth/password", s.ChangePassword, any...)
	h("GET /api/auth/sessions", s.ListSessions, any...)
	h("DELETE /api/auth/sessions/{id}", s.RevokeSession, any...)
	mux.HandleFunc("GET /api/events", s.Events) // токен в параметре access_token
	// семья: панель, члены семьи, заболевания, семейный врач
	h("GET /api/family", s.Family, care...)
	h("GET /api/members", s.ListMembers, care...)
	h("POST /api/members", s.CreateMember, "ADMIN")
	h("GET /api/members/{id}", s.GetMember, any...)
	h("PUT /api/members/{id}", s.UpdateMember, "ADMIN")
	h("GET /api/members/{id}/conditions", s.ListConditions, any...)
	h("POST /api/members/{id}/conditions", s.AddCondition, "DOCTOR")
	h("DELETE /api/members/{id}/conditions/{cid}", s.DeleteCondition, "DOCTOR")
	h("POST /api/members/{id}/doctor", s.SetMemberDoctor, "ADMIN")
	h("GET /api/icd10", s.SearchICD10, any...)
	h("GET /api/doctors", s.ListDoctors, any...)
	h("POST /api/doctors", s.CreateDoctor, "ADMIN")
	h("GET /api/me/today", s.Today, any...)
	h("POST /api/sos", s.SOS, "PATIENT", "ADMIN")
	// устройства и телеметрия: часы и телефоны-мосты аутентифицируются ключом устройства
	byDevice := func(r *http.Request) string { return "dev:" + r.Header.Get("X-Device-Id") }
	mux.Handle("POST /api/telemetry", s.DeviceLimit.Middleware(http.HandlerFunc(s.IngestTelemetry), byDevice))
	mux.Handle("GET /api/telemetry/ping", s.AuthLimit.Middleware(http.HandlerFunc(s.DevicePing), nil))
	mux.Handle("GET /api/telemetry/companion", s.DeviceLimit.Middleware(http.HandlerFunc(s.DeviceCompanion), byDevice))
	mux.Handle("POST /api/telemetry/intakes/{id}", s.DeviceLimit.Middleware(http.HandlerFunc(s.DeviceMarkIntake), byDevice))
	mux.Handle("POST /api/telemetry/alerts/{id}/confirm", s.DeviceLimit.Middleware(http.HandlerFunc(s.DeviceConfirmAlert), byDevice))
	h("GET /api/devices", s.ListDevices, "ADMIN")
	h("POST /api/devices", s.RegisterDevice, "ADMIN")
	h("PATCH /api/devices/{id}/active", s.SetDeviceActive, "ADMIN")
	h("GET /api/patients/{id}/telemetry", s.GetTelemetry, any...)
	// показатели: справочник, последние значения, ряды, дневник и анализы
	h("GET /api/vital-types", s.VitalTypes, any...)
	h("GET /api/patients/{id}/vitals/latest", s.LatestVitals, any...)
	h("GET /api/patients/{id}/vitals/series", s.VitalSeries, any...)
	h("GET /api/patients/{id}/vitals", s.VitalEntries, any...)
	h("POST /api/patients/{id}/vitals", s.AddVitals, any...)
	h("DELETE /api/vitals/{id}", s.DeleteVital, any...)
	h("GET /api/thresholds", s.ListThresholds, any...)
	h("POST /api/thresholds", s.SetThreshold, care...)
	h("DELETE /api/thresholds", s.ResetThreshold, "DOCTOR")
	// оповещения и эскалация
	h("GET /api/alerts", s.ListAlerts, any...)
	h("POST /api/alerts/{id}/ack", s.AckAlert, care...)
	h("POST /api/alerts/{id}/confirm", s.ConfirmAlert, "PATIENT", "ADMIN")
	// лечение
	h("GET /api/patients/{id}/prescriptions", s.ListPrescriptions, any...)
	h("POST /api/prescriptions", s.CreatePrescription, "DOCTOR")
	h("POST /api/prescriptions/{id}/cancel", s.CancelPrescription, "DOCTOR")
	h("GET /api/intakes", s.ListIntakes, any...)
	h("POST /api/intakes/{id}", s.MarkIntake, "PATIENT", "ADMIN")
	// интеллектуальный помощник
	h("GET /api/insights", s.ListInsights, any...)
	h("PATCH /api/insights/{id}", s.SetInsightStatus, any...)
	h("POST /api/insights/{id}/cart", s.InsightToCart, "ADMIN", "PATIENT")
	h("POST /api/recommendations", s.AddRecommendation, "DOCTOR")
	h("POST /api/assistant/run", s.RunAssistant, care...)
	h("GET /api/assistant/rules", s.ListRules, "SUPERADMIN", "ADMIN", "DOCTOR")
	h("PUT /api/assistant/rules/{code}", s.UpdateRule, admins...)
	// аптечка: справочник, остатки, корзина, заказы
	h("GET /api/products", s.ListProducts, any...)
	h("POST /api/products", s.CreateProduct, admins...)
	h("PUT /api/products/{id}", s.UpdateProduct, admins...)
	h("DELETE /api/products/{id}", s.DeleteProduct, admins...)
	h("GET /api/products/export", s.ExportProducts, admins...)
	h("POST /api/products/import", s.ImportProducts, admins...)
	h("GET /api/stock", s.ListStock, any...)
	h("PUT /api/stock", s.SetStock, "ADMIN")
	h("GET /api/cart", s.GetCart, "ADMIN", "PATIENT")
	h("POST /api/cart/items", s.AddCartItem, "ADMIN", "PATIENT")
	h("PATCH /api/cart/items/{productId}", s.UpdateCartItem, "ADMIN", "PATIENT")
	h("DELETE /api/cart/items/{productId}", s.RemoveCartItem, "ADMIN", "PATIENT")
	h("POST /api/cart/submit", s.SubmitCart, "PATIENT")
	h("POST /api/cart/checkout", s.Checkout, "ADMIN")
	h("GET /api/orders", s.ListOrders, "ADMIN", "PATIENT")
	h("GET /api/currencies", s.ListCurrencies, any...)
	h("PUT /api/currencies/{code}", s.SetCurrencyRate, admins...)
	h("POST /api/currencies/refresh", s.RefreshRates, admins...)
	h("PATCH /api/orders/{id}/status", s.SetOrderStatus, "ADMIN")
	// аналитика и отчеты
	h("GET /api/analytics", s.Analytics, care...)
	h("GET /api/reports/member/{id}", s.MemberReport, any...)
	h("GET /api/reports/pharmacy", s.PharmacyReport, "ADMIN")
	// администрирование
	h("GET /api/families", s.ListFamilies, "SUPERADMIN")
	h("DELETE /api/families/{id}", s.DeleteFamily, "SUPERADMIN")
	h("GET /api/users", s.ListUsers, admins...)
	h("PATCH /api/users/{id}/active", s.SetUserActive, admins...)
	h("PATCH /api/users/{id}/role", s.SetUserRole, admins...)
	h("POST /api/users/{id}/approve", s.ApproveUser, admins...)
	h("DELETE /api/users/{id}", s.DeleteUser, admins...)
	h("POST /api/users/{id}/invite", s.InviteUser, admins...)
	h("GET /api/audit", s.ListAudit, admins...)
	h("GET /api/admin/outbox", s.ListOutbox, admins...)
}

// RequireRole проверяет JWT и допускает только перечисленные роли.
func (s *Server) RequireRole(next http.Handler, roles ...string) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		token := strings.TrimPrefix(r.Header.Get("Authorization"), "Bearer ")
		claims, err := auth.Parse(token, s.Secret)
		if err != nil {
			writeError(w, http.StatusUnauthorized, "требуется авторизация")
			return
		}
		for _, role := range roles {
			if claims.Role == role {
				next.ServeHTTP(w, r.WithContext(context.WithValue(r.Context(), claimsKey, claims)))
				return
			}
		}
		writeError(w, http.StatusForbidden, "недостаточно прав")
	})
}

// Ready — готовность к обслуживанию: доступность СУБД.
func (s *Server) Ready(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), 2*time.Second)
	defer cancel()
	if err := s.DB.PingContext(ctx); err != nil {
		writeError(w, http.StatusServiceUnavailable, "СУБД недоступна")
		return
	}
	w.Write([]byte("ready"))
}

func claimsOf(r *http.Request) *auth.Claims {
	c, _ := r.Context().Value(claimsKey).(*auth.Claims)
	return c
}

// Logging — журналирование запросов с временем обработки.
func Logging(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		next.ServeHTTP(w, r)
		if strings.HasPrefix(r.URL.Path, "/api/") {
			log.Printf("%s %s %v", r.Method, r.URL.Path, time.Since(start).Round(time.Microsecond))
		}
	})
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	json.NewEncoder(w).Encode(v)
}

func writeError(w http.ResponseWriter, status int, msg string) {
	writeJSON(w, status, map[string]string{"error": msg})
}

// dbError переводит ошибки СУБД в HTTP-ответы.
func dbError(w http.ResponseWriter, err error) {
	if errors.Is(err, sql.ErrNoRows) {
		writeError(w, http.StatusNotFound, "запись не найдена")
		return
	}
	msg := err.Error()
	switch {
	case strings.Contains(msg, "23505"):
		writeError(w, http.StatusConflict, "запись с такими данными уже существует")
	case strings.Contains(msg, "23502"):
		writeError(w, http.StatusBadRequest, "не заполнено обязательное поле")
	case strings.Contains(msg, "23503"):
		writeError(w, http.StatusConflict, "запись используется в связанных данных")
	case strings.Contains(msg, "23514"), strings.Contains(msg, "22P02"), strings.Contains(msg, "22007"):
		// клиенту сообщается только имя нарушенного ограничения, без текста SQL
		var pg *pgconn.PgError
		if errors.As(err, &pg) && pg.ConstraintName == "vital_signs_value_range" {
			writeError(w, http.StatusBadRequest, pg.Message) // «Пульс: значение … вне допустимого диапазона …»
		} else if errors.As(err, &pg) && pg.ConstraintName != "" {
			writeError(w, http.StatusBadRequest, "данные не удовлетворяют ограничению "+pg.ConstraintName)
		} else {
			writeError(w, http.StatusBadRequest, "данные имеют недопустимый формат или значение")
		}
	case strings.Contains(msg, "22023"): // RAISE в функциях СУБД: понятное сообщение для пользователя
		var pg *pgconn.PgError
		if errors.As(err, &pg) {
			writeError(w, http.StatusBadRequest, pg.Message)
		} else {
			writeError(w, http.StatusBadRequest, "недопустимое значение")
		}
	default:
		log.Println("db error:", msg)
		writeError(w, http.StatusInternalServerError, "внутренняя ошибка сервера")
	}
}

func decode(r *http.Request, v any) error {
	r.Body = http.MaxBytesReader(nil, r.Body, 5<<20)
	return json.NewDecoder(r.Body).Decode(v)
}

func pathID(r *http.Request, name string) int {
	id, _ := strconv.Atoi(r.PathValue(name))
	return id
}

func queryInt(r *http.Request, name string, def int) int {
	if v, err := strconv.Atoi(r.URL.Query().Get(name)); err == nil && v > 0 {
		return v
	}
	return def
}

// audit фиксирует значимое действие пользователя в журнале.
func (s *Server) audit(r *http.Request, userID *int, action, entity string, entityID int, details string) {
	_, err := s.DB.ExecContext(r.Context(),
		`INSERT INTO audit_log(user_id, action, entity, entity_id, details, ip_address)
		 VALUES ($1, $2, $3, NULLIF($4, 0), $5, $6)`,
		userID, action, entity, entityID, details, clientIP(r))
	if err != nil {
		log.Println("audit:", err)
	}
}

func (s *Server) auditBy(r *http.Request, action, entity string, id int, details string) {
	uid := claimsOf(r).UserID
	s.audit(r, &uid, action, entity, id, details)
}

// canAccessPatient — права на просмотр и ведение медицинских данных члена семьи:
// глава семьи видит всех, член семьи — только себя, семейный врач — только
// тех членов семьи, к которым ему открыт доступ (таблица patient_doctor).
func (s *Server) canAccessPatient(r *http.Request, patientID int) bool {
	c := claimsOf(r)
	switch c.Role {
	case "ADMIN":
		var ok bool
		s.DB.QueryRowContext(r.Context(),
			`SELECT EXISTS (SELECT 1 FROM patients WHERE id = $1 AND family_id = $2)`,
			patientID, c.FamilyID).Scan(&ok)
		return ok
	case "PATIENT":
		return c.ProfileID == patientID
	case "DOCTOR":
		return s.isTreatingDoctor(r, patientID, c.ProfileID)
	}
	return false
}

// orderBy возвращает безопасное выражение сортировки из белого списка.
func orderBy(r *http.Request, allowed map[string]string, def string) string {
	col, ok := allowed[r.URL.Query().Get("sort")]
	if !ok {
		col = allowed[def]
		if def == "date" && r.URL.Query().Get("dir") == "" {
			return col + " DESC" // хронологические журналы – новые записи первыми
		}
	}
	if r.URL.Query().Get("dir") == "desc" {
		return col + " DESC"
	}
	return col + " ASC"
}
