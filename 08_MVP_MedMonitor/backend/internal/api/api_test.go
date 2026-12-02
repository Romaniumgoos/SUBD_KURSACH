// Интеграционные тесты REST API на реальной СУБД PostgreSQL.
//
// Тесты создают отдельную базу данных clinic_test, применяют миграции с
// демонстрационными данными семьи и проверяют сценарии всех ролей.
// Запуск: TEST_DATABASE_URL=postgres://clinic:clinic@127.0.0.1:5432/postgres go test ./...
package api

import (
	"bufio"
	"bytes"
	"context"
	"database/sql"
	"encoding/json"
	"fmt"
	"io"
	"mime/multipart"
	"net/http"
	"net/http/cookiejar"
	"net/http/httptest"
	"net/url"
	"os"
	"regexp"
	"strconv"
	"strings"
	"testing"
	"time"

	_ "github.com/jackc/pgx/v5/stdlib"

	"medmon/internal/migrate"
)

var (
	testServer *Server
	ts         *httptest.Server
	testDB     *sql.DB
	dsn        string
)

func TestMain(m *testing.M) {
	admin := os.Getenv("TEST_DATABASE_URL")
	if admin == "" {
		fmt.Println("TEST_DATABASE_URL не задан – интеграционные тесты пропущены")
		os.Exit(0)
	}
	adb, err := sql.Open("pgx", admin)
	must(err)
	adb.Exec(`DROP DATABASE IF EXISTS clinic_test WITH (FORCE)`)
	_, err = adb.Exec(`CREATE DATABASE clinic_test`)
	must(err)
	adb.Close()
	u, _ := url.Parse(admin)
	u.Path = "/clinic_test"
	dsn = ClinicDSN(u.String())
	testDB, err = sql.Open("pgx", dsn)
	must(err)
	_, err = migrate.Run(context.Background(), testDB, "../../../db", true)
	must(err)

	srv := &Server{DB: testDB, Secret: []byte("test-secret-test-secret-test-secret!"),
		PublicURL: "http://medmon.test", Hub: NewHub(),
		AuthLimit: NewLimiter(100000, 100000), DeviceLimit: NewLimiter(100000, 100000), APILimit: NewLimiter(100000, 100000)}
	testServer = srv
	ctx, cancel := context.WithCancel(context.Background())
	go srv.Hub.Listen(ctx, dsn)
	mux := http.NewServeMux()
	srv.Routes(mux)
	ts = httptest.NewServer(Logging(mux))
	time.Sleep(300 * time.Millisecond) // соединение LISTEN
	code := m.Run()
	cancel()
	ts.Close()
	os.Exit(code)
}

func must(err error) {
	if err != nil {
		panic(err)
	}
}

// client — сеанс пользователя с хранилищем cookie (refresh-токен).
type client struct {
	t     *testing.T
	token string
	http  *http.Client
}

func newClient(t *testing.T) *client {
	jar, _ := cookiejar.New(nil)
	return &client{t: t, http: &http.Client{Jar: jar}}
}

func (c *client) do(method, path string, body any) (int, []byte) {
	c.t.Helper()
	var rd io.Reader
	if body != nil {
		b, _ := json.Marshal(body)
		rd = bytes.NewReader(b)
	}
	req, _ := http.NewRequest(method, ts.URL+path, rd)
	if body != nil {
		req.Header.Set("Content-Type", "application/json")
	}
	if c.token != "" {
		req.Header.Set("Authorization", "Bearer "+c.token)
	}
	res, err := c.http.Do(req)
	if err != nil {
		c.t.Fatal(err)
	}
	defer res.Body.Close()
	data, _ := io.ReadAll(res.Body)
	return res.StatusCode, data
}

// expect выполняет запрос и проверяет код ответа; результат разбирается в out.
func (c *client) expect(want int, method, path string, body any, out any) []byte {
	c.t.Helper()
	code, data := c.do(method, path, body)
	if code != want {
		c.t.Fatalf("%s %s: ожидался код %d, получен %d: %s", method, path, want, code, data)
	}
	if out != nil {
		if err := json.Unmarshal(data, out); err != nil {
			c.t.Fatalf("%s %s: разбор ответа: %v", method, path, err)
		}
	}
	return data
}

type loginResp struct {
	Token string
	User  struct {
		Sub  int
		Role string
		Pid  int
	}
}

func login(t *testing.T, user, pass string) (*client, loginResp) {
	c := newClient(t)
	var r loginResp
	c.expect(200, "POST", "/api/auth/login", map[string]string{"username": user, "password": pass}, &r)
	c.token = r.Token
	return c, r
}

const demoPass = "Passw0rd!"

// newMember — глава семьи добавляет члена семьи для отдельного теста
// (тесты меняют пароли и блокируют учетные записи, поэтому у каждого — своя).
func newMember(t *testing.T, login string) int {
	adm, _ := login2(t, "alexey")
	var out struct{ ID int }
	adm.expect(201, "POST", "/api/members", map[string]string{"username": login, "password": demoPass,
		"email": login + "@test.by", "lastName": "Тестов", "firstName": "Тест", "relation": "брат",
		"birthDate": "1990-01-01", "gender": "M"}, &out)
	return out.ID
}

func login2(t *testing.T, user string) (*client, loginResp) { return login(t, user, demoPass) }

// ---------------------------------------------------------------- аутентификация и члены семьи

func TestMembersAndPasswordPolicy(t *testing.T) {
	adm, _ := login2(t, "alexey")
	body := map[string]string{"username": "new.member", "password": "short", "email": "nm@mail.by",
		"firstName": "Нина", "lastName": "Новик", "relation": "сестра", "birthDate": "1990-05-01", "gender": "F"}
	adm.expect(400, "POST", "/api/members", body, nil) // слабый пароль
	body["password"] = "onlyletters"
	adm.expect(400, "POST", "/api/members", body, nil)
	body["password"] = "Secret123"
	var out struct{ ID int }
	adm.expect(201, "POST", "/api/members", body, &out)
	adm.expect(409, "POST", "/api/members", body, nil) // повтор логина
	_, r := login(t, "new.member", "Secret123")
	if r.User.Role != "PATIENT" || r.User.Pid != out.ID {
		t.Fatalf("создан не член семьи: %+v", r.User)
	}
	// по умолчанию доступ врачам к новому члену семьи не открыт без явного согласия
	var n int
	testDB.QueryRow(`SELECT count(*) FROM patient_doctor WHERE patient_id = $1`, out.ID).Scan(&n)
	if n != 0 {
		t.Fatal("врач не должен получать автоматический доступ к новому члену семьи")
	}
	// член семьи не может добавлять родственников; диагноз ставит только врач
	mem, _ := login(t, "new.member", "Secret123")
	mem.expect(403, "POST", "/api/members", body, nil)
	adm.expect(403, "POST", fmt.Sprintf("/api/members/%d/conditions", out.ID), map[string]string{"code": "I10"}, nil)
	var docID int
	testDB.QueryRow(`SELECT id FROM doctors WHERE user_id = (SELECT id FROM users WHERE username = 'ivanova.doc')`).Scan(&docID)
	adm.expect(200, "POST", fmt.Sprintf("/api/members/%d/doctor", out.ID), map[string]any{"doctorId": docID, "access": true}, nil)
	doc, _ := login2(t, "ivanova.doc")
	doc.expect(400, "POST", fmt.Sprintf("/api/members/%d/conditions", out.ID), map[string]string{"code": "Q99.9"}, nil)
	doc.expect(201, "POST", fmt.Sprintf("/api/members/%d/conditions", out.ID), map[string]string{"code": "I10"}, nil)
}

func TestLoginLockoutAndUnblock(t *testing.T) {
	newMember(t, "lock.test")
	c := newClient(t)
	for i := 0; i < 4; i++ {
		c.expect(401, "POST", "/api/auth/login", map[string]string{"username": "lock.test", "password": "wrong"}, nil)
	}
	c.expect(429, "POST", "/api/auth/login", map[string]string{"username": "lock.test", "password": "wrong"}, nil)
	c.expect(429, "POST", "/api/auth/login", map[string]string{"username": "lock.test", "password": demoPass}, nil)
	adm, _ := login2(t, "alexey")
	var id int
	testDB.QueryRow(`SELECT id FROM users WHERE username = 'lock.test'`).Scan(&id)
	adm.expect(200, "PATCH", fmt.Sprintf("/api/users/%d/active", id), map[string]bool{"active": true}, nil)
	login2(t, "lock.test")
}

func TestRefreshRotationAndReuse(t *testing.T) {
	newMember(t, "refresh.test")
	c, _ := login2(t, "refresh.test")
	u, _ := url.Parse(ts.URL + "/api/auth")
	first := c.http.Jar.Cookies(u)[0].Value
	var r loginResp
	c.expect(200, "POST", "/api/auth/refresh", nil, &r)
	if r.Token == "" || c.http.Jar.Cookies(u)[0].Value == first {
		t.Fatal("refresh-токен не ротирован")
	}
	thief := newClient(t)
	thief.http.Jar.SetCookies(u, []*http.Cookie{{Name: refreshCookie, Value: first, Path: "/api/auth"}})
	thief.expect(409, "POST", "/api/auth/refresh", nil, nil)
	testDB.Exec(`UPDATE auth_sessions SET revoked_at = revoked_at - interval '1 minute' WHERE token_hash = $1`, hashToken(first))
	thief = newClient(t)
	thief.http.Jar.SetCookies(u, []*http.Cookie{{Name: refreshCookie, Value: first, Path: "/api/auth"}})
	thief.expect(401, "POST", "/api/auth/refresh", nil, nil)
	c.expect(401, "POST", "/api/auth/refresh", nil, nil)
}

func TestLogoutAndSessions(t *testing.T) {
	newMember(t, "session.test")
	a, _ := login2(t, "session.test")
	b, _ := login2(t, "session.test")
	var list []struct {
		ID      int
		Current bool
	}
	a.expect(200, "GET", "/api/auth/sessions", nil, &list)
	for _, s := range list {
		if !s.Current {
			a.expect(204, "DELETE", fmt.Sprintf("/api/auth/sessions/%d", s.ID), nil, nil)
		}
	}
	b.expect(401, "POST", "/api/auth/refresh", nil, nil)
	a.expect(204, "POST", "/api/auth/logout", nil, nil)
	a.expect(401, "POST", "/api/auth/refresh", nil, nil)
}

func TestForgotAndResetPassword(t *testing.T) {
	newMember(t, "forgot.test")
	c := newClient(t)
	c.expect(200, "POST", "/api/auth/forgot", map[string]string{"email": "nobody@nowhere.by"}, nil)
	c.expect(200, "POST", "/api/auth/forgot", map[string]string{"email": "FORGOT.TEST@TEST.BY"}, nil)
	var body string
	testDB.QueryRow(`SELECT body FROM email_outbox WHERE to_address ILIKE 'forgot.test@test.by' ORDER BY id DESC LIMIT 1`).Scan(&body)
	m := regexp.MustCompile(`token=([A-Za-z0-9_-]+)`).FindStringSubmatch(body)
	if m == nil {
		t.Fatalf("письмо не содержит ссылку: %q", body)
	}
	c.expect(400, "POST", "/api/auth/reset", map[string]string{"token": m[1], "password": "weak"}, nil)
	c.expect(200, "POST", "/api/auth/reset", map[string]string{"token": m[1], "password": "NewPass2026"}, nil)
	c.expect(400, "POST", "/api/auth/reset", map[string]string{"token": m[1], "password": "NewPass2027"}, nil)
	login(t, "forgot.test", "NewPass2026")
}

func TestChangePassword(t *testing.T) {
	newMember(t, "change.test")
	a, _ := login2(t, "change.test")
	b, _ := login2(t, "change.test")
	a.expect(400, "POST", "/api/auth/password", map[string]string{"oldPassword": "bad", "newPassword": "Changed2026"}, nil)
	a.expect(200, "POST", "/api/auth/password", map[string]string{"oldPassword": demoPass, "newPassword": "Changed2026"}, nil)
	b.expect(401, "POST", "/api/auth/refresh", nil, nil)
	a.expect(200, "POST", "/api/auth/refresh", nil, nil)
	login(t, "change.test", "Changed2026")
}

// ---------------------------------------------------------------- разграничение доступа

func TestAccessControl(t *testing.T) {
	mem, mr := login2(t, "galina") // мама
	doc, _ := login2(t, "ivanova.doc")
	other := 2 // отец
	anon := newClient(t)
	anon.expect(401, "GET", "/api/family", nil, nil)
	anon.expect(401, "GET", "/api/auth/me", nil, nil)
	mem.expect(403, "GET", "/api/family", nil, nil)
	mem.expect(403, "GET", fmt.Sprintf("/api/members/%d", other), nil, nil)
	mem.expect(403, "GET", fmt.Sprintf("/api/patients/%d/telemetry", other), nil, nil)
	mem.expect(403, "GET", fmt.Sprintf("/api/reports/member/%d?format=pdf", other), nil, nil)
	mem.expect(403, "GET", "/api/users", nil, nil)
	mem.expect(403, "GET", "/api/audit", nil, nil)
	mem.expect(403, "POST", "/api/prescriptions", map[string]any{"patientId": mr.User.Pid}, nil)
	doc.expect(403, "POST", "/api/members", map[string]string{"username": "x"}, nil)
	doc.expect(403, "GET", "/api/audit", nil, nil)
	// подмена параметра не открывает чужие выводы помощника
	var list []struct{ PatientID *int }
	mem.expect(200, "GET", fmt.Sprintf("/api/insights?patientId=%d&status=all", other), nil, &list)
	for _, x := range list {
		if x.PatientID == nil || *x.PatientID != mr.User.Pid {
			t.Fatal("члену семьи выдан чужой вывод помощника")
		}
	}
	forged := newClient(t)
	forged.token = mem.token[:len(mem.token)-4] + "AAAA"
	forged.expect(401, "GET", "/api/auth/me", nil, nil)
	// закрытие доступа врача к отдельному члену семьи действует на все маршруты
	adm, _ := login2(t, "alexey")
	privID := newMember(t, "private.member")
	var docID int
	testDB.QueryRow(`SELECT id FROM doctors WHERE user_id = (SELECT id FROM users WHERE username = 'ivanova.doc')`).Scan(&docID)
	// без разрешения доступ врачу закрыт изначально, при открытии — работает, при отзыве — закрывается
	doc.expect(403, "GET", fmt.Sprintf("/api/members/%d", privID), nil, nil)
	adm.expect(200, "POST", fmt.Sprintf("/api/members/%d/doctor", privID), map[string]any{"doctorId": docID, "access": true}, nil)
	doc.expect(200, "GET", fmt.Sprintf("/api/members/%d", privID), nil, nil)
	adm.expect(200, "POST", fmt.Sprintf("/api/members/%d/doctor", privID), map[string]any{"doctorId": docID, "access": false}, nil)
	doc.expect(403, "GET", fmt.Sprintf("/api/members/%d", privID), nil, nil)
	doc.expect(403, "GET", fmt.Sprintf("/api/patients/%d/vitals/latest", privID), nil, nil)
	doc.expect(403, "GET", fmt.Sprintf("/api/patients/%d/telemetry", privID), nil, nil)
	doc.expect(403, "GET", fmt.Sprintf("/api/reports/member/%d?format=pdf", privID), nil, nil)
	doc.expect(403, "GET", fmt.Sprintf("/api/alerts?patientId=%d", privID), nil, nil)
	doc.expect(403, "POST", "/api/thresholds", map[string]any{"patientId": privID, "metric": "PULSE", "min": 55, "max": 95}, nil)
	// чужой вывод помощника нельзя положить в корзину от имени другого члена семьи
	var otherIns int
	testDB.QueryRow(`SELECT id FROM assistant_insights WHERE patient_id = $1 AND product_id IS NOT NULL LIMIT 1`, other).Scan(&otherIns)
	if otherIns > 0 {
		mem.expect(403, "POST", fmt.Sprintf("/api/insights/%d/cart", otherIns), nil, nil)
	}
}

func TestSQLInjectionIsHarmless(t *testing.T) {
	adm, _ := login2(t, "alexey")
	adm.expect(200, "GET", "/api/members?q="+url.QueryEscape("'; DROP TABLE users; --"), nil, nil)
	adm.expect(200, "GET", "/api/products?sort="+url.QueryEscape("id; DROP TABLE users")+"&dir=desc", nil, nil)
	var n int
	testDB.QueryRow(`SELECT count(*) FROM users`).Scan(&n)
	if n == 0 {
		t.Fatal("таблица users повреждена")
	}
}

// ---------------------------------------------------------------- аптечка: корзина, заказ, получение

func TestPharmacyCartOrderAndStock(t *testing.T) {
	adm, _ := login2(t, "alexey")
	var prods []struct {
		ID       int
		Code     string
		Price    float64
		PackSize int
	}
	adm.expect(200, "GET", "/api/products?q=Бисопролол", nil, &prods)
	if len(prods) != 1 {
		t.Fatalf("поиск по справочнику: %+v", prods)
	}
	bis := prods[0]
	// отцу (id 2) Бисопролола хватит меньше чем на 5 дней – помощник предлагает купить
	var ins []struct {
		ID        int
		RuleCode  string
		ProductID *int
	}
	adm.expect(200, "GET", "/api/insights?patientId=2", nil, &ins)
	low := 0
	for _, x := range ins {
		if x.RuleCode == "STOCK_LOW" && x.ProductID != nil && *x.ProductID == bis.ID {
			low = x.ID
		}
	}
	if low == 0 {
		t.Fatal("помощник не предупредил о заканчивающемся Бисопрололе")
	}
	var cart struct {
		Total float64
		Items []struct {
			ProductID int
			Quantity  int
		}
	}
	adm.expect(200, "POST", fmt.Sprintf("/api/insights/%d/cart", low), nil, &cart)
	adm.expect(200, "POST", "/api/cart/items", map[string]any{"productId": bis.ID, "patientId": 2, "quantity": 1}, &cart)
	found := false
	for _, it := range cart.Items {
		if it.ProductID == bis.ID && it.Quantity == 2 {
			found = true
		}
	}
	if !found {
		t.Fatalf("корзина: %+v", cart)
	}
	var placed struct{ OrderID int }
	adm.expect(200, "POST", "/api/cart/checkout", map[string]string{"pharmacy": "Аптека №1"}, &placed)
	adm.expect(400, "POST", "/api/cart/checkout", nil, nil) // корзина пуста
	var before, after float64
	testDB.QueryRow(`SELECT quantity FROM medicine_stock WHERE patient_id = 2 AND product_id = $1`, bis.ID).Scan(&before)
	adm.expect(200, "PATCH", fmt.Sprintf("/api/orders/%d/status", placed.OrderID), map[string]string{"status": "RECEIVED"}, nil)
	adm.expect(409, "PATCH", fmt.Sprintf("/api/orders/%d/status", placed.OrderID), map[string]string{"status": "CANCELLED"}, nil)
	testDB.QueryRow(`SELECT quantity FROM medicine_stock WHERE patient_id = 2 AND product_id = $1`, bis.ID).Scan(&after)
	if after-before != float64(2*bis.PackSize) {
		t.Fatalf("получение заказа не пополнило аптечку: было %v, стало %v", before, after)
	}
	var status string
	testDB.QueryRow(`SELECT status FROM assistant_insights WHERE id = $1`, low).Scan(&status)
	if status != "DONE" {
		t.Fatalf("вывод «заканчивается» не закрыт после получения: %s", status)
	}
	var orders []struct {
		ID     int
		Status string
	}
	adm.expect(200, "GET", "/api/orders", nil, &orders)
	if len(orders) == 0 || orders[0].Status == "" {
		t.Fatal("история заказов пуста")
	}
}

// ---------------------------------------------------------------- лечение и списание из аптечки

func TestPrescriptionIntakeStock(t *testing.T) {
	doc, _ := login2(t, "ivanova.doc")
	mem, mr := login2(t, "galina")
	adm, _ := login2(t, "alexey")
	var prods []struct{ ID int }
	adm.expect(200, "GET", "/api/products?q=OME-20", nil, &prods)
	adm.expect(200, "PUT", "/api/stock", map[string]any{"patientId": mr.User.Pid, "productId": prods[0].ID, "quantity": 10}, nil)
	soon := wallNow().Add(30 * time.Minute).Format("15:04")
	body := map[string]any{"patientId": mr.User.Pid, "productId": prods[0].ID, "drugName": "Омепразол", "dosage": "20 мг",
		"times": []string{soon}}
	mem.expect(403, "POST", "/api/prescriptions", body, nil)
	doc.expect(400, "POST", "/api/prescriptions", map[string]any{"patientId": mr.User.Pid, "drugName": "Икс", "dosage": "1", "times": []string{"25:00"}}, nil)
	var created struct{ ID int }
	doc.expect(201, "POST", "/api/prescriptions", body, &created)
	var due int64
	must(testDB.QueryRow(`INSERT INTO medication_intakes(prescription_id, scheduled_at) VALUES ($1, LOCALTIMESTAMP(0) - interval '10 minutes') RETURNING id`, created.ID).Scan(&due))
	stranger, _ := login2(t, "anna")
	stranger.expect(409, "POST", fmt.Sprintf("/api/intakes/%d", due), map[string]string{"status": "TAKEN"}, nil)
	mem.expect(200, "POST", fmt.Sprintf("/api/intakes/%d", due), map[string]string{"status": "TAKEN"}, nil)
	var q float64
	testDB.QueryRow(`SELECT quantity FROM medicine_stock WHERE patient_id = $1 AND product_id = $2`, mr.User.Pid, prods[0].ID).Scan(&q)
	if q != 9 {
		t.Fatalf("принятая доза не списана из аптечки: %v", q)
	}
	var list []struct {
		ID        int
		DaysLeft  *int
		StockLeft *float64
	}
	mem.expect(200, "GET", fmt.Sprintf("/api/patients/%d/prescriptions", mr.User.Pid), nil, &list)
	for _, p := range list {
		if p.ID == created.ID && (p.DaysLeft == nil || *p.DaysLeft != 9) {
			t.Fatalf("остаток в днях рассчитан неверно: %+v", p)
		}
	}
	doc.expect(200, "POST", fmt.Sprintf("/api/prescriptions/%d/cancel", created.ID), nil, nil)
	doc.expect(409, "POST", fmt.Sprintf("/api/prescriptions/%d/cancel", created.ID), nil, nil)
}

// ---------------------------------------------------------------- помощник: правила на демо-данных

func TestAssistantRulesOnDemoFamily(t *testing.T) {
	adm, _ := login2(t, "alexey")
	adm.expect(200, "POST", "/api/assistant/run", nil, nil)
	var ins []struct {
		PatientID *int
		RuleCode  string
		Level     string
		Forecast  *float64
	}
	adm.expect(200, "GET", "/api/insights", nil, &ins)
	got := map[string]int{}
	for _, x := range ins {
		if x.PatientID != nil {
			got[x.RuleCode] = *x.PatientID
		}
		if x.RuleCode == "BP_TREND" && (x.Forecast == nil || *x.Forecast < 140) {
			t.Fatalf("тренд давления без прогноза: %+v", x)
		}
	}
	want := map[string]int{"BP_TREND": 2, "WEIGHT_GAIN": 2, "GLUCOSE_MEAL": 3, "LOW_ACTIVITY": 4, "MISSED_TIME": 4}
	for rule, pid := range want {
		if got[rule] != pid {
			t.Fatalf("правило %s: ожидался вывод по члену семьи %d, выводы: %v", rule, pid, got)
		}
	}
	// повторный запуск не дублирует открытые выводы
	var before, after int
	testDB.QueryRow(`SELECT count(*) FROM assistant_insights`).Scan(&before)
	adm.expect(200, "POST", "/api/assistant/run", nil, nil)
	testDB.QueryRow(`SELECT count(*) FROM assistant_insights`).Scan(&after)
	if before != after {
		t.Fatalf("повторный анализ создал дубликаты: %d → %d", before, after)
	}
	// порог правила меняется данными: отключенное правило не срабатывает
	adm.expect(200, "PUT", "/api/assistant/rules/FEVER", map[string]any{"threshold": 37.5, "windowDays": 2, "level": "HIGH", "isEnabled": false}, nil)
	var rules []struct {
		Code      string
		IsEnabled bool
	}
	adm.expect(200, "GET", "/api/assistant/rules", nil, &rules)
	for _, r := range rules {
		if r.Code == "FEVER" && r.IsEnabled {
			t.Fatal("правило не отключено")
		}
	}
	// рекомендация врача появляется в ленте члена семьи
	doc, _ := login2(t, "ivanova.doc")
	doc.expect(201, "POST", "/api/recommendations", map[string]any{"patientId": 3, "message": "Ужин не позднее 19:30"}, nil)
	mem, _ := login2(t, "galina")
	var mine []struct {
		ID     int
		Author string
	}
	mem.expect(200, "GET", "/api/insights", nil, &mine)
	ok := false
	for _, x := range mine {
		if x.Author != "" {
			ok = true
			mem.expect(200, "PATCH", "/api/insights/"+strconv.Itoa(x.ID), map[string]string{"status": "SEEN"}, nil)
		}
	}
	if !ok {
		t.Fatal("рекомендация врача не видна члену семьи")
	}
}

// ---------------------------------------------------------------- оповещения, эскалация, «Мне плохо»

func TestTelemetryAlertsEscalationAndSOS(t *testing.T) {
	adm, _ := login2(t, "alexey")
	mem, mr := login2(t, "anna")
	adm.expect(201, "POST", "/api/devices", map[string]any{"patientId": mr.User.Pid, "deviceUid": "WEAR-TEST01",
		"deviceKey": "abcd-efgh-jkmn", "model": "Test Watch"}, nil)
	// глава семьи подписан на события
	req, _ := http.NewRequest("GET", ts.URL+"/api/events?access_token="+adm.token, nil)
	res, err := http.DefaultClient.Do(req)
	must(err)
	defer res.Body.Close()
	events := make(chan string, 8)
	go func() {
		sc := bufio.NewScanner(res.Body)
		for sc.Scan() {
			if strings.HasPrefix(sc.Text(), "data: ") {
				events <- sc.Text()
			}
		}
	}()
	time.Sleep(150 * time.Millisecond)
	send := func(key string, body any) (int, map[string]int) {
		b, _ := json.Marshal(body)
		r, _ := http.NewRequest("POST", ts.URL+"/api/telemetry", bytes.NewReader(b))
		r.Header.Set("X-Device-Id", "WEAR-TEST01")
		r.Header.Set("X-Device-Key", key)
		res, err := http.DefaultClient.Do(r)
		must(err)
		defer res.Body.Close()
		var out map[string]int
		json.NewDecoder(res.Body).Decode(&out)
		return res.StatusCode, out
	}
	at := time.Now().UTC().Add(-time.Minute).Truncate(time.Second)
	batch := map[string]any{"measurements": []map[string]any{
		{"pulse": 72, "steps": 1500, "recordedAt": at.Add(-time.Minute)},
		{"pulse": 112, "recordedAt": at}}}
	if code, _ := send("wrong-key-000", batch); code != 401 {
		t.Fatalf("неверный ключ устройства принят: %d", code)
	}
	code, out := send("abcdefghjkmn", batch)
	if code != 202 || out["accepted"] != 2 || out["alerts"] != 1 {
		t.Fatalf("пакет обработан неверно: %d %v", code, out)
	}
	if _, out = send("abcd-efgh-jkmn", batch); out["accepted"] != 0 || out["duplicates"] != 2 {
		t.Fatalf("повторная отправка создала дубликаты: %v", out)
	}
	// пульс 112 (норма 50–100, +12 %) – высокий уровень: сначала только самой бабушке
	var alertID, esc int
	testDB.QueryRow(`SELECT id, escalation_level FROM alerts WHERE patient_id = $1 AND metric_value = 112 ORDER BY id DESC LIMIT 1`,
		mr.User.Pid).Scan(&alertID, &esc)
	if esc != 0 {
		t.Fatalf("оповещение сразу эскалировано: %d", esc)
	}
	// 15 минут без подтверждения – эскалация главе семьи; еще час – врачу
	testDB.Exec(`UPDATE alerts SET created_at = created_at - interval '20 minutes' WHERE id = $1`, alertID)
	var n int
	testDB.QueryRow(`SELECT escalate_alerts()`).Scan(&n)
	testDB.QueryRow(`SELECT escalation_level FROM alerts WHERE id = $1`, alertID).Scan(&esc)
	if esc != 1 {
		t.Fatalf("нет эскалации главе семьи: %d", esc)
	}
	testDB.Exec(`UPDATE alerts SET escalated_at = escalated_at - interval '70 minutes' WHERE id = $1`, alertID)
	testDB.QueryRow(`SELECT escalate_alerts()`).Scan(&n)
	testDB.QueryRow(`SELECT escalation_level FROM alerts WHERE id = $1`, alertID).Scan(&esc)
	if esc != 2 {
		t.Fatalf("нет эскалации врачу: %d", esc)
	}
	doc, _ := login2(t, "ivanova.doc")
	var docAlerts []struct{ ID int }
	doc.expect(200, "GET", "/api/alerts?open=1", nil, &docAlerts)
	seen := false
	for _, a := range docAlerts {
		seen = seen || a.ID == alertID
	}
	if !seen {
		t.Fatal("эскалированное оповещение не видно врачу")
	}
	doc.expect(200, "POST", fmt.Sprintf("/api/alerts/%d/ack", alertID), nil, nil)
	doc.expect(409, "POST", fmt.Sprintf("/api/alerts/%d/ack", alertID), nil, nil)
	// «Мне плохо» – критическое оповещение сразу главе семьи и врачу
	mem.expect(201, "POST", "/api/sos", map[string]string{"comment": "кружится голова"}, nil)
	testDB.QueryRow(`SELECT escalation_level FROM alerts WHERE patient_id = $1 AND metric_code = 'SOS' ORDER BY id DESC LIMIT 1`,
		mr.User.Pid).Scan(&esc)
	if esc != 2 {
		t.Fatalf("кнопка «Мне плохо» не дошла до врача: %d", esc)
	}
	if code, out = send("abcdefghjkmn", map[string]any{"measurements": []map[string]any{{"sos": true, "recordedAt": time.Now().UTC()}}}); code != 202 || out["alerts"] != 1 {
		t.Fatalf("SOS с часов: %d %v", code, out)
	}
	deadline := time.After(3 * time.Second)
	for {
		select {
		case e := <-events:
			if strings.Contains(e, `"metric":"SOS"`) {
				return
			}
		case <-deadline:
			t.Fatal("событие «Мне плохо» не доставлено главе семьи по SSE")
		}
	}
}

// ---------------------------------------------------------------- показатели: дневник, приборы, нормы

func TestVitalsDiaryDevicesAndNorms(t *testing.T) {
	adm, _ := login2(t, "alexey")
	doc, _ := login2(t, "ivanova.doc")
	mem, mr := login2(t, "sergey")
	stranger, _ := login2(t, "galina")
	pid := mr.User.Pid
	u := fmt.Sprintf("/api/patients/%d/vitals", pid)
	var types []vitalType
	mem.expect(200, "GET", "/api/vital-types", nil, &types)
	byCode := map[string]vitalType{}
	for _, v := range types {
		byCode[v.Code] = v
	}
	if byCode["BP_SYS"].Loinc != "8480-6" || byCode["HBA1C"].Category != "LAB" {
		t.Fatalf("справочник показателей неполон: %+v", byCode["HBA1C"])
	}
	at := wallNow().Add(-3 * time.Minute).Format("2006-01-02T15:04")
	var res struct {
		Saved  int
		Alerts []string
	}
	mem.expect(201, "POST", u, map[string]any{"recordedAt": at, "values": map[string]float64{"BP_SYS": 124, "BP_DIA": 79, "PULSE": 70}}, &res)
	if res.Saved != 3 || len(res.Alerts) != 0 {
		t.Fatalf("нормальное давление: %+v", res)
	}
	at2 := wallNow().Add(-2 * time.Minute).Format("2006-01-02T15:04")
	mem.expect(201, "POST", u, map[string]any{"recordedAt": at2, "values": map[string]float64{"BP_SYS": 172, "BP_DIA": 104}}, &res)
	if len(res.Alerts) != 2 || !strings.Contains(res.Alerts[0], "дневник") {
		t.Fatalf("высокое давление не дало оповещений: %+v", res)
	}
	mem.expect(409, "POST", u, map[string]any{"recordedAt": at2, "values": map[string]float64{"BP_SYS": 172}}, nil)
	body := mem.expect(400, "POST", u, map[string]any{"values": map[string]float64{"TEMP": 51}}, nil)
	if !strings.Contains(string(body), "вне допустимого диапазона") {
		t.Fatalf("сообщение о диапазоне: %s", body)
	}
	mem.expect(400, "POST", u, map[string]any{"values": map[string]float64{"BP_SYS": 80, "BP_DIA": 95}}, nil)
	mem.expect(400, "POST", u, map[string]any{"values": map[string]float64{"CALORIES": 2000}}, nil)
	stranger.expect(403, "POST", u, map[string]any{"values": map[string]float64{"WEIGHT": 80}}, nil)
	// анализ из лаборатории вносится тем же способом и проверяется по норме
	mem.expect(201, "POST", u, map[string]any{"values": map[string]float64{"CHOL": 6.4}, "note": "бланк"}, &res)
	if len(res.Alerts) != 1 {
		t.Fatalf("холестерин выше нормы без оповещения: %+v", res)
	}
	// индивидуальная норма
	doc.expect(201, "POST", "/api/thresholds", map[string]any{"patientId": pid, "metric": "GLUCOSE", "min": 4, "max": 10}, nil)
	mem.expect(201, "POST", u, map[string]any{"values": map[string]float64{"GLUCOSE": 9.04}}, &res)
	if len(res.Alerts) != 0 {
		t.Fatalf("индивидуальная норма не учтена: %+v", res)
	}
	doc.expect(400, "POST", "/api/thresholds", map[string]any{"patientId": pid, "metric": "NOPE", "min": 1, "max": 2}, nil)
	// прибор через Health Connect и суточная активность часов
	adm.expect(201, "POST", "/api/devices", map[string]any{"patientId": pid, "deviceUid": "HC-TEST01",
		"deviceKey": "hcte-st01-key0", "model": "Телефон: Health Connect"}, nil)
	send := func(body any) (int, map[string]int) {
		b, _ := json.Marshal(body)
		r, _ := http.NewRequest("POST", ts.URL+"/api/telemetry", bytes.NewReader(b))
		r.Header.Set("X-Device-Id", "HC-TEST01")
		r.Header.Set("X-Device-Key", "hcte-st01-key0")
		resp, err := http.DefaultClient.Do(r)
		must(err)
		defer resp.Body.Close()
		var out map[string]int
		json.NewDecoder(resp.Body).Decode(&out)
		return resp.StatusCode, out
	}
	now := time.Now().UTC().Truncate(time.Second)
	batch := map[string]any{"measurements": []map[string]any{
		{"source": "DEVICE", "recordedAt": now.Add(-90 * time.Second), "vitals": map[string]float64{"GLUCOSE": 13.2}},
		{"recordedAt": now.Add(-80 * time.Second), "vitals": map[string]float64{"HRV": 38, "CALORIES": 900}},
		{"recordedAt": now.Add(-70 * time.Second), "vitals": map[string]float64{"CALORIES": 950}},
	}}
	code, out := send(batch)
	if code != 202 || out["vitals"] != 4 || out["alerts"] != 1 {
		t.Fatalf("пакет прибора и часов: %d %v", code, out)
	}
	var calories int
	testDB.QueryRow(`SELECT count(*) FROM vital_signs WHERE patient_id = $1 AND type_code = 'CALORIES'
		AND recorded_at::date = LOCALTIMESTAMP::date AND device_id = 'HC-TEST01'`, pid).Scan(&calories)
	if calories != 1 {
		t.Fatalf("суточный показатель должен храниться одной записью, найдено %d", calories)
	}
	var latest []struct {
		Code   string
		InNorm *bool
	}
	doc.expect(200, "GET", u+"/latest", nil, &latest)
	for _, l := range latest {
		if l.Code == "BP_SYS" && (l.InNorm == nil || *l.InNorm) {
			t.Fatal("высокое давление не отмечено как выход за норму")
		}
	}
	var entries []struct {
		ID     int64
		Source string
		Mine   bool
	}
	mem.expect(200, "GET", u, nil, &entries)
	var mine int64
	for _, e := range entries {
		if e.Mine && e.Source == "MANUAL" {
			mine = e.ID
			break
		}
	}
	doc.expect(404, "DELETE", fmt.Sprintf("/api/vitals/%d", mine), nil, nil)
	mem.expect(200, "DELETE", fmt.Sprintf("/api/vitals/%d", mine), nil, nil)
}

// ---------------------------------------------------------------- панель семьи, импорт/экспорт, отчеты

func TestFamilyBoardImportExportAndReports(t *testing.T) {
	adm, _ := login2(t, "alexey")
	var fam struct {
		Members []struct {
			PatientID int
			Status    string
			Reasons   []string
		}
		Summary map[string]int
	}
	adm.expect(200, "GET", "/api/family", nil, &fam)
	if len(fam.Members) < 4 || fam.Members[0].PatientID != 2 || fam.Members[0].Status == "GREEN" {
		t.Fatalf("панель семьи: первым должен быть отец с ненулевыми баллами внимания: %+v", fam.Members)
	}
	var an map[string]any
	adm.expect(200, "GET", "/api/analytics", nil, &an)
	if an["kpi"] == nil || an["adherenceByMember"] == nil {
		t.Fatal("аналитика неполна")
	}
	for _, f := range []string{"json", "xml", "csv"} {
		data := adm.expect(200, "GET", "/api/products/export?format="+f, nil, nil)
		var buf bytes.Buffer
		mw := multipart.NewWriter(&buf)
		fw, _ := mw.CreateFormFile("file", "medicines."+f)
		fw.Write(data)
		mw.Close()
		req, _ := http.NewRequest("POST", ts.URL+"/api/products/import", &buf)
		req.Header.Set("Content-Type", mw.FormDataContentType())
		req.Header.Set("Authorization", "Bearer "+adm.token)
		res, err := http.DefaultClient.Do(req)
		must(err)
		var out struct{ Imported int }
		json.NewDecoder(res.Body).Decode(&out)
		res.Body.Close()
		if res.StatusCode != 200 || out.Imported < 20 {
			t.Fatalf("импорт %s: код %d, записей %d", f, res.StatusCode, out.Imported)
		}
	}
	magic := map[string]string{"pdf": "%PDF", "docx": "PK", "xlsx": "PK"}
	for f, m := range magic {
		for _, p := range []string{"/api/reports/pharmacy?format=" + f, "/api/reports/member/2?format=" + f} {
			data := adm.expect(200, "GET", p, nil, nil)
			if !bytes.HasPrefix(data, []byte(m)) {
				t.Fatalf("%s: неверная сигнатура файла", p)
			}
		}
	}
}

func TestRateLimiter(t *testing.T) {
	l := NewLimiter(60, 3)
	for i := 0; i < 3; i++ {
		if ok, _ := l.Allow("ip"); !ok {
			t.Fatal("запрос в пределах лимита отклонен")
		}
	}
	if ok, wait := l.Allow("ip"); ok || wait <= 0 {
		t.Fatal("лимит не сработал")
	}
	if ok, _ := l.Allow("other"); !ok {
		t.Fatal("лимит одного клиента повлиял на другого")
	}
}

func TestHealth(t *testing.T) {
	c := newClient(t)
	c.expect(200, "GET", "/readyz", nil, nil)
}

// ---------------------------------------------------------------- приглашения и первичная настройка

// inviteToken — токен из последнего письма-приглашения на адрес.
func inviteToken(t *testing.T, email string) string {
	t.Helper()
	var body, subject string
	testDB.QueryRow(`SELECT subject, body FROM email_outbox WHERE to_address ILIKE $1 ORDER BY id DESC LIMIT 1`, email).Scan(&subject, &body)
	m := regexp.MustCompile(`invite=1&token=([A-Za-z0-9_-]+)`).FindStringSubmatch(body)
	if m == nil || subject != "Приглашение в MedMonitor Home" {
		t.Fatalf("нет письма-приглашения для %s: %q", email, body)
	}
	return m[1]
}

func TestInviteMemberAndDoctorByEmail(t *testing.T) {
	adm, _ := login2(t, "alexey")
	// без пароля и без e-mail — нельзя
	adm.expect(400, "POST", "/api/members", map[string]string{"username": "inv.nomail", "lastName": "Без", "firstName": "Почты",
		"birthDate": "1990-01-01", "gender": "F"}, nil)
	// член семьи по приглашению: до установки пароля войти нельзя
	var out struct {
		ID      int
		Invited bool
	}
	adm.expect(201, "POST", "/api/members", map[string]string{"username": "inv.member", "email": "inv.member@test.by",
		"lastName": "Приглашенная", "firstName": "Ольга", "relation": "сестра", "birthDate": "1995-02-03", "gender": "F"}, &out)
	if !out.Invited {
		t.Fatal("ожидалось приглашение")
	}
	tok := inviteToken(t, "inv.member@test.by")
	c := newClient(t)
	c.expect(401, "POST", "/api/auth/login", map[string]string{"username": "inv.member", "password": demoPass}, nil)
	c.expect(200, "POST", "/api/auth/reset", map[string]string{"token": tok, "password": "Invited2026"}, nil)
	_, r := login(t, "inv.member", "Invited2026")
	if r.User.Role != "PATIENT" || r.User.Pid != out.ID {
		t.Fatalf("приглашенный вошел не как член семьи: %+v", r.User)
	}
	// семейный врач по приглашению (например, преподаватель со своей почтой)
	var doc struct{ ID int }
	adm.expect(201, "POST", "/api/doctors", map[string]string{"username": "teacher.doc", "email": "teacher@bsuir.test",
		"firstName": "Андрей", "lastName": "Проверяющий", "specialization": "Терапевт", "license": "LIC-TEACH-1"}, &doc)
	first := inviteToken(t, "teacher@bsuir.test")
	// повторное приглашение аннулирует прежнюю ссылку
	adm.expect(200, "POST", fmt.Sprintf("/api/users/%d/invite", doc.ID), map[string]string{}, nil)
	second := inviteToken(t, "teacher@bsuir.test")
	c.expect(400, "POST", "/api/auth/reset", map[string]string{"token": first, "password": "Teacher2026"}, nil)
	c.expect(200, "POST", "/api/auth/reset", map[string]string{"token": second, "password": "Teacher2026"}, nil)
	d, dr := login(t, "teacher.doc", "Teacher2026")
	if dr.User.Role != "DOCTOR" {
		t.Fatalf("ожидалась роль врача: %+v", dr.User)
	}
	d.expect(200, "GET", "/api/family", nil, nil) // врач видит семью
	d.expect(403, "GET", "/api/users", nil, nil)  // но не администрирование
	// член семьи не может рассылать приглашения
	mem, _ := login(t, "inv.member", "Invited2026")
	mem.expect(403, "POST", fmt.Sprintf("/api/users/%d/invite", doc.ID), map[string]string{}, nil)
}

func TestSetupOnlyWithoutFamilyHead(t *testing.T) {
	c := newClient(t)
	var st struct{ Needed bool }
	c.expect(200, "GET", "/api/setup", nil, &st)
	if st.Needed {
		t.Fatal("в демо-базе глава семьи уже есть — настройка не нужна")
	}
	c.expect(409, "POST", "/api/setup", map[string]string{"username": "intruder", "password": "Intruder2026",
		"email": "x@test.by", "lastName": "Взлом", "firstName": "Иван", "birthDate": "1990-01-01", "gender": "M"}, nil)
}

// ---------------------------------------------------------------- скидки и конвертация валюты

func TestDiscountAndCurrencyConversion(t *testing.T) {
	adm, _ := login2(t, "alexey")
	var cur []struct {
		Code  string
		Scale int
		Rate  float64
	}
	adm.expect(200, "GET", "/api/currencies", nil, &cur)
	if len(cur) < 4 || cur[0].Code != "BYN" {
		t.Fatalf("справочник валют: %+v", cur)
	}
	adm.expect(200, "PUT", "/api/currencies/USD", map[string]any{"rate": 3.2, "scale": 1}, nil)
	adm.expect(400, "PUT", "/api/currencies/BYN", map[string]any{"rate": 2}, nil) // базовую валюту менять нельзя
	// собираем корзину дороже 100 BYN – скидка 5 % (или 7 % постоянному покупателю)
	var prods []struct {
		ID    int
		Price float64
	}
	adm.expect(200, "GET", "/api/products?sort=price&dir=desc", nil, &prods)
	var cart struct {
		Total, DiscountPct, ToPay float64
	}
	for _, p := range prods[:4] {
		adm.expect(200, "POST", "/api/cart/items", map[string]any{"productId": p.ID, "quantity": 5}, &cart)
	}
	adm.expect(200, "GET", "/api/cart", nil, &cart)
	if cart.Total < 100 || cart.DiscountPct < 5 {
		t.Fatalf("предварительная скидка: %+v", cart)
	}
	adm.expect(400, "POST", "/api/cart/checkout", map[string]string{"currency": "XYZ"}, nil) // неизвестная валюта
	var res struct {
		OrderID                           int
		DiscountPct, ToPay, ToPayCurrency float64
		Currency                          string
	}
	adm.expect(200, "POST", "/api/cart/checkout", map[string]string{"pharmacy": "Аптека №2", "currency": "usd", "paymentMethod": "erip"}, &res)
	wantPay := cart.Total - float64(int(cart.Total*res.DiscountPct+0.5))/100
	if res.Currency != "USD" || res.DiscountPct != cart.DiscountPct || abs(res.ToPay-wantPay) > 0.011 || abs(res.ToPayCurrency-res.ToPay/3.2) > 0.011 {
		t.Fatalf("оформление со скидкой и конвертацией: %+v, корзина %+v", res, cart)
	}
	var orders []struct {
		ID            int
		Currency      string
		Rate          float64
		PaymentMethod string
		ToPayCurrency float64
	}
	adm.expect(200, "GET", "/api/orders?sort=date&dir=desc", nil, &orders)
	if orders[0].ID != res.OrderID || orders[0].Currency != "USD" || orders[0].Rate != 3.2 || orders[0].PaymentMethod != "ERIP" {
		t.Fatalf("история заказов не хранит валюту и курс: %+v", orders[0])
	}
	// изменение курса не меняет уже оформленный заказ
	adm.expect(200, "PUT", "/api/currencies/USD", map[string]any{"rate": 4}, nil)
	adm.expect(200, "GET", "/api/orders?sort=date&dir=desc", nil, &orders)
	if orders[0].ToPayCurrency != res.ToPayCurrency {
		t.Fatal("курс в оформленном заказе изменился")
	}
	mem, _ := login2(t, "sergey")
	mem.expect(403, "PUT", "/api/currencies/USD", map[string]any{"rate": 1}, nil)
}

func TestWearCompanionEndpoints(t *testing.T) {
	adm, _ := login2(t, "alexey")
	var reg struct {
		DeviceUID, DeviceKey string
	}
	adm.expect(201, "POST", "/api/devices", map[string]any{
		"patientId": 2, "deviceUid": "WEAR-990011", "model": "Pixel Watch 2",
	}, &reg)
	h := map[string]string{"X-Device-Id": reg.DeviceUID, "X-Device-Key": reg.DeviceKey}

	var comp struct {
		Patient string `json:"patient"`
		Intakes []struct {
			ID int64 `json:"id"`
		} `json:"intakes"`
	}
	reqComp, _ := http.NewRequest("GET", ts.URL+"/api/telemetry/companion", nil)
	for k, v := range h {
		reqComp.Header.Set(k, v)
	}
	resp, err := http.DefaultClient.Do(reqComp)
	if err != nil || resp.StatusCode != 200 {
		t.Fatalf("companion status=%v err=%v", resp.StatusCode, err)
	}
	json.NewDecoder(resp.Body).Decode(&comp)
	resp.Body.Close()
	if comp.Patient == "" {
		t.Fatalf("expected patient name in companion response: %+v", comp)
	}

	reqBad, _ := http.NewRequest("GET", ts.URL+"/api/telemetry/companion", nil)
	reqBad.Header.Set("X-Device-Id", reg.DeviceUID)
	reqBad.Header.Set("X-Device-Key", "wrong-key")
	respBad, _ := http.DefaultClient.Do(reqBad)
	if respBad.StatusCode != 401 {
		t.Fatalf("expected 401 for wrong device key, got %d", respBad.StatusCode)
	}
	respBad.Body.Close()
}

func TestRolesRegistrationNormsAndCart(t *testing.T) {
	adm, _ := login2(t, "alexey")
	doc, _ := login2(t, "ivanova.doc")
	// 1. Вход по e-mail
	var admEmail string
	must(testDB.QueryRow(`SELECT email FROM users WHERE username = 'alexey'`).Scan(&admEmail))
	_, er := login(t, strings.ToUpper(admEmail), demoPass)
	if er.User.Sub != 1 || er.User.Role != "ADMIN" {
		t.Fatalf("вход по e-mail: %+v", er.User)
	}
	// 2. Самостоятельная регистрация по коду семьи + подтверждение главой семьи
	anon := newClient(t)
	anon.expect(404, "POST", "/api/auth/register", map[string]string{
		"role": "PATIENT", "familyCode": "NO-SUCH-CODE",
		"username": "bad.fam", "password": "SelfReg123", "email": "bad@test.by",
		"lastName": "Тест", "firstName": "Иван", "birthDate": "2000-01-01", "gender": "M",
	}, nil)
	anon.expect(201, "POST", "/api/auth/register", map[string]string{
		"role": "PATIENT", "familyCode": "ROGAL-2026",
		"username": "self.reg", "password": "SelfReg123", "email": "self.reg@test.by",
		"lastName": "Смирнова", "firstName": "Елена", "birthDate": "2002-04-12", "gender": "F",
	}, nil)
	anon.expect(403, "POST", "/api/auth/login", map[string]string{"username": "self.reg", "password": "SelfReg123"}, nil)
	var users []struct {
		ID         int
		Username   string
		IsApproved bool
	}
	adm.expect(200, "GET", "/api/users?status=pending", nil, &users)
	var selfID int
	for _, u := range users {
		if u.Username == "self.reg" && !u.IsApproved {
			selfID = u.ID
		}
	}
	if selfID == 0 {
		t.Fatal("самостоятельно зарегистрированный пользователь не найден в списке ожидания")
	}
	adm.expect(200, "POST", fmt.Sprintf("/api/users/%d/approve", selfID), nil, nil)
	mem, _ := login(t, "self.reg@test.by", "SelfReg123")
	// 3. Редактирование собственного профиля и смена роли
	mem.expect(200, "PUT", "/api/me/profile", map[string]string{"phone": "+375291112233", "address": "г. Минск", "notes": "аллергия на пенициллин"}, nil)
	adm.expect(200, "PATCH", fmt.Sprintf("/api/users/%d/role", selfID), map[string]string{"role": "ADMIN"}, nil)
	_, promoted := login(t, "self.reg", "SelfReg123")
	if promoted.User.Role != "ADMIN" {
		t.Fatalf("роль не обновлена: %+v", promoted.User)
	}
	adm.expect(200, "PATCH", fmt.Sprintf("/api/users/%d/role", selfID), map[string]string{"role": "PATIENT"}, nil)
	mem, mr := login(t, "self.reg", "SelfReg123")
	// 4. Валидация норм, сброс нормы и разграничение ADMIN vs DOCTOR
	adm.expect(403, "POST", "/api/thresholds", map[string]any{"patientId": 2, "metric": "PULSE", "min": 55, "max": 95}, nil)
	doc.expect(400, "POST", "/api/thresholds", map[string]any{"patientId": 2, "metric": "PULSE", "min": 5, "max": 95}, nil)
	doc.expect(201, "POST", "/api/thresholds", map[string]any{"patientId": 2, "metric": "PULSE", "min": 55, "max": 95}, nil)
	doc.expect(200, "DELETE", "/api/thresholds?patientId=2&metric=PULSE", nil, nil)
	adm.expect(201, "POST", "/api/thresholds", map[string]any{"patientId": 0, "metric": "STEPS", "min": 4000, "max": 20000}, nil)
	adm.expect(403, "POST", "/api/prescriptions", map[string]any{"patientId": mr.User.Pid, "drugName": "Аспирин", "dosage": "75 мг", "times": []string{"09:00"}}, nil)
	// 5. Корзина пациента -> отправка главе семьи -> оформление заказа только у ADMIN
	var prods []struct{ ID int }
	mem.expect(200, "GET", "/api/products", nil, &prods)
	mem.expect(200, "POST", "/api/cart/items", map[string]any{"productId": prods[0].ID, "quantity": 1}, nil)
	mem.expect(403, "POST", "/api/cart/checkout", map[string]string{"pharmacy": "Аптека №1"}, nil)
	mem.expect(200, "POST", "/api/cart/submit", nil, nil)
	// 6. Создание новой семьи (ADMIN) и регистрация врача (DOCTOR) по коду новой семьи
	var famRes struct {
		FamilyCode string `json:"familyCode"`
	}
	anon.expect(201, "POST", "/api/auth/register", map[string]string{
		"role": "ADMIN", "familyName": "Семья Петровых",
		"username": "petrov.head", "password": "SelfReg123", "email": "petrov@test.by",
		"lastName": "Петров", "firstName": "Игорь", "birthDate": "1985-05-10", "gender": "M",
	}, &famRes)
	if famRes.FamilyCode == "" {
		t.Fatal("не выдан код новой семьи")
	}
	newAdm, _ := login(t, "petrov.head", "SelfReg123")
	var famCards struct {
		Cards []any `json:"cards"`
	}
	newAdm.expect(200, "GET", "/api/family", nil, &famCards)
	if len(famCards.Cards) != 0 {
		t.Fatalf("новая семья без добавленных родственников не должна видеть чужую семью, получено %d", len(famCards.Cards))
	}
	anon.expect(201, "POST", "/api/auth/register", map[string]string{
		"role": "DOCTOR", "familyCode": famRes.FamilyCode,
		"username": "petrov.doc", "password": "SelfReg123", "email": "petrov.doc@test.by",
		"lastName": "Соколова", "firstName": "Мария", "specialization": "Терапевт", "license": "BY-778899",
	}, nil)
	anon.expect(403, "POST", "/api/auth/login", map[string]string{"username": "petrov.doc", "password": "SelfReg123"}, nil)
	// Старый глава семьи Рогаль НЕ видит заявку врача из семьи Петровых
	adm.expect(200, "GET", "/api/users?status=pending", nil, &users)
	for _, u := range users {
		if u.Username == "petrov.doc" {
			t.Fatal("чужой глава семьи не должен видеть заявку другой семьи")
		}
	}
	newAdm.expect(200, "GET", "/api/users?status=pending", nil, &users)
	var docUID int
	for _, u := range users {
		if u.Username == "petrov.doc" {
			docUID = u.ID
		}
	}
	if docUID == 0 {
		t.Fatal("заявка врача не пришла главе новой семьи")
	}
	newAdm.expect(200, "POST", fmt.Sprintf("/api/users/%d/approve", docUID), nil, nil)
	newDoc, _ := login(t, "petrov.doc", "SelfReg123")
	newDoc.expect(200, "GET", "/api/family", nil, &famCards)

	// 7. Глобальный администратор системы (SUPERADMIN) видит все семьи и всех пользователей
	sa, sr := login2(t, "sysadmin")
	if sr.User.Role != "SUPERADMIN" {
		t.Fatalf("ожидалась роль SUPERADMIN, получено %s", sr.User.Role)
	}
	var allFams []struct {
		ID   int
		Name string
	}
	sa.expect(200, "GET", "/api/families", nil, &allFams)
	if len(allFams) < 2 {
		t.Fatalf("SUPERADMIN должен видеть все семьи (>= 2), получено %d", len(allFams))
	}
	sa.expect(200, "GET", "/api/users", nil, &users)
	// обычный ADMIN не имеет доступа к /api/families
	adm.expect(403, "GET", "/api/families", nil, nil)
}

func abs(x float64) float64 {
	if x < 0 {
		return -x
	}
	return x
}
