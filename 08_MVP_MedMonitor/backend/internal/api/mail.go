package api

import (
	"context"
	"crypto/tls"
	"encoding/base64"
	"fmt"
	"log"
	"mime"
	"net/http"
	"net/mail"
	"net/smtp"
	"strings"
	"time"
)

// SMTPConfig — параметры почтового сервера (переменные окружения SMTP_*).
// Если Host пуст, письма остаются в очереди email_outbox и доступны
// администратору в разделе «Почта» (режим разработки и демонстрации).
type SMTPConfig struct {
	Host, Port, User, Password, From string
}

func (s *Server) mailCh() chan struct{} {
	s.mailOnce.Do(func() { s.mailNotify = make(chan struct{}, 1) })
	return s.mailNotify
}

func (s *Server) wakeMail() {
	select {
	case s.mailCh() <- struct{}{}:
	default:
	}
}

func (s *Server) enqueueMail(r *http.Request, to, subject, body string) {
	if _, err := s.DB.ExecContext(r.Context(),
		`INSERT INTO email_outbox(to_address, subject, body) VALUES ($1, $2, $3)`, to, subject, body); err != nil {
		log.Println("email_outbox:", err)
		return
	}
	s.wakeMail()
}

// MailWorker отправляет письма из очереди; до пяти попыток на письмо.
func (s *Server) MailWorker(ctx context.Context) {
	t := time.NewTicker(15 * time.Second)
	defer t.Stop()
	notify := s.mailCh()
	for {
		select {
		case <-ctx.Done():
			return
		case <-t.C:
		case <-notify:
		}
		if s.SMTP.Host == "" {
			continue
		}
		rows, err := s.DB.QueryContext(ctx, `SELECT id, to_address, subject, body FROM email_outbox
			 WHERE sent_at IS NULL AND attempts < 5 ORDER BY id LIMIT 20`)
		if err != nil {
			continue
		}
		type mail struct {
			id                int
			to, subject, body string
		}
		var batch []mail
		for rows.Next() {
			var m mail
			rows.Scan(&m.id, &m.to, &m.subject, &m.body)
			batch = append(batch, m)
		}
		rows.Close()
		for _, m := range batch {
			err := s.sendMail(m.to, m.subject, m.body)
			if err != nil {
				s.DB.ExecContext(ctx, `UPDATE email_outbox SET attempts = attempts + 1, last_error = $2 WHERE id = $1`, m.id, err.Error())
				continue
			}
			s.DB.ExecContext(ctx, `UPDATE email_outbox SET attempts = attempts + 1, sent_at = now(), last_error = NULL WHERE id = $1`, m.id)
		}
	}
}

func (s *Server) sendMail(to, subject, body string) error {
	c := s.SMTP
	port := c.Port
	if port == "" {
		port = "587"
	}
	envelopeFrom := c.From
	if parsed, err := mail.ParseAddress(c.From); err == nil && parsed.Address != "" {
		envelopeFrom = parsed.Address
	}
	b64 := base64.StdEncoding.EncodeToString([]byte(body))
	var wrapped strings.Builder
	for i := 0; i < len(b64); i += 76 {
		end := i + 76
		if end > len(b64) {
			end = len(b64)
		}
		wrapped.WriteString(b64[i:end])
		wrapped.WriteString("\r\n")
	}
	msg := strings.Join([]string{
		"From: " + c.From,
		"To: " + to,
		"Subject: " + mime.BEncoding.Encode("UTF-8", subject),
		"MIME-Version: 1.0",
		"Content-Type: text/plain; charset=UTF-8",
		"Content-Transfer-Encoding: base64",
		"Date: " + time.Now().Format(time.RFC1123Z),
		"", wrapped.String(),
	}, "\r\n")
	var a smtp.Auth
	if c.User != "" {
		a = smtp.PlainAuth("", c.User, c.Password, c.Host)
	}
	addr := fmt.Sprintf("%s:%s", c.Host, port)
	if port == "465" {
		conn, err := tls.Dial("tcp", addr, &tls.Config{ServerName: c.Host, MinVersion: tls.VersionTLS12})
		if err != nil {
			return err
		}
		defer conn.Close()
		cl, err := smtp.NewClient(conn, c.Host)
		if err != nil {
			return err
		}
		defer cl.Quit()
		if a != nil {
			if err := cl.Auth(a); err != nil {
				return err
			}
		}
		if err := cl.Mail(envelopeFrom); err != nil {
			return err
		}
		if err := cl.Rcpt(to); err != nil {
			return err
		}
		w, err := cl.Data()
		if err != nil {
			return err
		}
		if _, err := w.Write([]byte(msg)); err != nil {
			return err
		}
		return w.Close()
	}
	// smtp.SendMail использует STARTTLS, если сервер его поддерживает (порты 587 / 25)
	return smtp.SendMail(addr, a, envelopeFrom, []string{to}, []byte(msg))
}

// ListOutbox — журнал исходящих писем (администратор).
func (s *Server) ListOutbox(w http.ResponseWriter, r *http.Request) {
	rows, err := s.DB.QueryContext(r.Context(), `SELECT id, to_address, subject, body, created_at, sent_at,
		       attempts, COALESCE(last_error, '') FROM email_outbox ORDER BY id DESC LIMIT 100`)
	if err != nil {
		dbError(w, err)
		return
	}
	defer rows.Close()
	type mail struct {
		ID        int        `json:"id"`
		To        string     `json:"to"`
		Subject   string     `json:"subject"`
		Body      string     `json:"body"`
		CreatedAt time.Time  `json:"createdAt"`
		SentAt    *time.Time `json:"sentAt"`
		Attempts  int        `json:"attempts"`
		LastError string     `json:"lastError"`
	}
	list := []mail{}
	for rows.Next() {
		var m mail
		rows.Scan(&m.ID, &m.To, &m.Subject, &m.Body, &m.CreatedAt, &m.SentAt, &m.Attempts, &m.LastError)
		list = append(list, m)
	}
	writeJSON(w, http.StatusOK, map[string]any{
		"smtpConfigured": s.SMTP.Host != "",
		"smtpHost":       s.SMTP.Host,
		"smtpPort":       s.SMTP.Port,
		"smtpFrom":       s.SMTP.From,
		"items":          list,
	})
}

// TestSMTP — отправка тестового письма для проверки настроек SMTP.
func (s *Server) TestSMTP(w http.ResponseWriter, r *http.Request) {
	if s.SMTP.Host == "" {
		writeError(w, http.StatusBadRequest, "SMTP не настроен: задайте SMTP_HOST, SMTP_USER, SMTP_PASSWORD в .env")
		return
	}
	var q struct{ To string }
	_ = decode(r, &q)
	to := strings.TrimSpace(q.To)
	if to == "" {
		s.DB.QueryRowContext(r.Context(), `SELECT email FROM users WHERE id = $1`, claimsOf(r).UserID).Scan(&to)
	}
	if !strings.Contains(to, "@") {
		writeError(w, http.StatusBadRequest, "укажите корректный адрес e-mail получателя")
		return
	}
	subj := "MedMonitor Home — проверка SMTP"
	body := fmt.Sprintf("Тестовое письмо от MedMonitor Home.\n\nСервер SMTP: %s:%s\nОтправитель: %s\nВремя: %s",
		s.SMTP.Host, s.SMTP.Port, s.SMTP.From, wallNow().Format("02.01.2006 15:04:05"))
	err := s.sendMail(to, subj, body)
	if err != nil {
		s.DB.ExecContext(r.Context(),
			`INSERT INTO email_outbox(to_address, subject, body, attempts, last_error) VALUES ($1, $2, $3, 1, $4)`,
			to, subj, body, err.Error())
		writeError(w, http.StatusBadGateway, "ошибка SMTP: "+err.Error())
		return
	}
	s.DB.ExecContext(r.Context(),
		`INSERT INTO email_outbox(to_address, subject, body, attempts, sent_at) VALUES ($1, $2, $3, 1, now())`,
		to, subj, body)
	s.auditBy(r, "SMTP_TEST", "email_outbox", 0, to)
	writeJSON(w, http.StatusOK, map[string]string{"message": "Тестовое письмо отправлено на " + to})
}

// RetryOutbox — повторная постановка письма в очередь на немедленную отправку.
func (s *Server) RetryOutbox(w http.ResponseWriter, r *http.Request) {
	id := pathID(r, "id")
	res, err := s.DB.ExecContext(r.Context(),
		`UPDATE email_outbox SET attempts = 0, last_error = NULL WHERE id = $1 AND sent_at IS NULL`, id)
	if err != nil {
		dbError(w, err)
		return
	}
	if n, _ := res.RowsAffected(); n == 0 {
		writeError(w, http.StatusNotFound, "неотправленное письмо не найдено")
		return
	}
	s.wakeMail()
	writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
}
