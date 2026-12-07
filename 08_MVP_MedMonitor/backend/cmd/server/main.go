// Точка входа серверного приложения MedMonitor Home.
//
// Конфигурация задается переменными окружения:
//
//	DATABASE_URL    строка подключения к PostgreSQL
//	ADDR            адрес HTTP-сервера (по умолчанию :8080)
//	APP_ENV         production – промышленный режим (обязателен JWT_SECRET ≥ 32 символов,
//	                cookie сессии только по HTTPS, заголовок HSTS)
//	JWT_SECRET      ключ подписи токенов доступа
//	PUBLIC_URL      внешний адрес системы (ссылки в письмах)
//	STATIC_DIR      каталог собранного клиентского приложения
//	MIGRATIONS_DIR  каталог SQL-миграций (по умолчанию ../db)
//	DEMO_DATA       true – загрузить демонстрационные данные при первом запуске
//	TRUST_PROXY     true – сервер работает за обратным прокси (X-Forwarded-For)
//	COOKIE_SECURE   cookie сессии только по HTTPS (по умолчанию – в режиме production)
//	SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM – почтовый сервер
//	CLINIC_TZ       часовой пояс семьи (по умолчанию Europe/Minsk)
//
// Запуск с аргументом migrate применяет миграции и завершает работу.
package main

import (
	"context"
	"database/sql"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"strings"
	"syscall"
	"time"

	_ "github.com/jackc/pgx/v5/stdlib" // драйвер PostgreSQL для database/sql
	_ "time/tzdata"                    // база часовых поясов внутри программы (образ alpine без tzdata)

	"medmon/internal/api"
	"medmon/internal/migrate"
)

func env(key, def string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return def
}

func main() {
	prod := env("APP_ENV", "development") == "production"
	secret := env("JWT_SECRET", "")
	if secret == "" {
		if prod {
			log.Fatal("APP_ENV=production: задайте JWT_SECRET (не короче 32 символов)")
		}
		secret = "dev-secret-change-me-dev-secret-change-me"
		log.Println("ВНИМАНИЕ: используется ключ JWT для разработки")
	}
	if prod && len(secret) < 32 {
		log.Fatal("JWT_SECRET должен быть не короче 32 символов")
	}
	// сеанс СУБД работает в местном времени семьи (CLINIC_TZ, по умолчанию Europe/Minsk)
	dsn := api.ClinicDSN(env("DATABASE_URL", "postgres://clinic:clinic@127.0.0.1:5432/clinic"))

	db, err := sql.Open("pgx", dsn)
	if err != nil {
		log.Fatal(err)
	}
	db.SetMaxOpenConns(20)
	db.SetMaxIdleConns(5)
	db.SetConnMaxLifetime(30 * time.Minute)
	// ожидание готовности СУБД (контейнер PostgreSQL может стартовать позже)
	for i := 0; ; i++ {
		ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
		err = db.PingContext(ctx)
		cancel()
		if err == nil {
			break
		}
		if i == 20 {
			log.Fatal("нет соединения с PostgreSQL: ", err)
		}
		time.Sleep(2 * time.Second)
	}

	applied, err := migrate.Run(context.Background(), db, env("MIGRATIONS_DIR", "../db"), env("DEMO_DATA", "true") == "true")
	if err != nil {
		log.Fatal(err)
	}
	if len(applied) > 0 {
		log.Printf("применено миграций: %d", len(applied))
	}
	if len(os.Args) > 1 && os.Args[1] == "migrate" {
		return
	}

	api.TrustProxy = env("TRUST_PROXY", "false") == "true"
	smtpUser := env("SMTP_USER", "")
	smtpFrom := os.Getenv("SMTP_FROM")
	if smtpFrom == "" {
		if smtpUser != "" {
			smtpFrom = fmt.Sprintf("MedMonitor Home <%s>", smtpUser)
		} else {
			smtpFrom = "MedMonitor <no-reply@medmon.by>"
		}
	}
	srv := &api.Server{
		DB:            db,
		Secret:        []byte(secret),
		SecureCookies: env("COOKIE_SECURE", fmt.Sprint(prod)) == "true",
		PublicURL:     strings.TrimRight(env("PUBLIC_URL", "http://localhost:8080"), "/"),
		SMTP: api.SMTPConfig{
			Host: env("SMTP_HOST", ""), Port: env("SMTP_PORT", "587"),
			User: smtpUser, Password: env("SMTP_PASSWORD", ""),
			From: smtpFrom,
		},
		Hub: api.NewHub(),
	}
	ctx, stopBg := context.WithCancel(context.Background())
	go srv.Hub.Listen(ctx, dsn) // LISTEN medmon_events → Server-Sent Events
	go srv.MailWorker(ctx)      // отправка писем из очереди email_outbox
	go srv.CareWorker(ctx)      // план приема, пропуски, напоминания, эскалация оповещений
	go func() {                 // ежечасная очистка устаревших сессий
		for {
			db.ExecContext(ctx, `SELECT purge_expired_tokens()`)
			select {
			case <-ctx.Done():
				return
			case <-time.After(time.Hour):
			}
		}
	}()

	mux := http.NewServeMux()
	srv.Routes(mux)
	mux.Handle("/", spa(env("STATIC_DIR", "../frontend/dist")))

	httpSrv := &http.Server{
		Addr:              env("ADDR", ":8080"),
		Handler:           api.Logging(securityHeaders(mux, prod)),
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       30 * time.Second,
		IdleTimeout:       120 * time.Second,
	}
	go func() {
		log.Printf("MedMonitor API: http://localhost%s (режим %s)", httpSrv.Addr, env("APP_ENV", "development"))
		if err := httpSrv.ListenAndServe(); err != http.ErrServerClosed {
			log.Fatal(err)
		}
	}()
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, os.Interrupt, syscall.SIGTERM)
	<-stop
	log.Println("остановка сервера…")
	stopBg()
	shutdown, cancel2 := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel2()
	httpSrv.Shutdown(shutdown)
	db.Close()
}

// spa отдает статические файлы клиентского приложения React;
// неизвестные пути обслуживаются index.html (маршрутизация на клиенте).
func spa(dir string) http.Handler {
	fs := http.FileServer(http.Dir(dir))
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		p := filepath.Join(dir, filepath.Clean("/"+r.URL.Path))
		if st, err := os.Stat(p); err != nil || st.IsDir() {
			w.Header().Set("Cache-Control", "no-cache")
			http.ServeFile(w, r, filepath.Join(dir, "index.html"))
			return
		}
		fs.ServeHTTP(w, r)
	})
}

// securityHeaders добавляет заголовки защиты от XSS, clickjacking и
// (в промышленном режиме) принудительного HTTPS.
func securityHeaders(next http.Handler, prod bool) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		h := w.Header()
		h.Set("X-Content-Type-Options", "nosniff")
		h.Set("X-Frame-Options", "DENY")
		h.Set("Referrer-Policy", "no-referrer")
		h.Set("Permissions-Policy", "geolocation=(), microphone=(), camera=(self)")
		h.Set("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; frame-src 'self' blob:; connect-src 'self'; object-src 'none'; base-uri 'self'")
		if prod {
			h.Set("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
		}
		if strings.HasPrefix(r.URL.Path, "/api/") {
			h.Set("Cache-Control", "no-store")
		}
		next.ServeHTTP(w, r)
	})
}
