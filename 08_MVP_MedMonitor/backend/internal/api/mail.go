package api

import (
	"context"
	"encoding/base64"
	"fmt"
	"log"
	"mime"
	"net/http"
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

func (s *Server) enqueueMail(r *http.Request, to, subject, body string) {
	if _, err := s.DB.ExecContext(r.Context(),
		`INSERT INTO email_outbox(to_address, subject, body) VALUES ($1, $2, $3)`, to, subject, body); err != nil {
		log.Println("email_outbox:", err)
	}
}

// MailWorker отправляет письма из очереди; до пяти попыток на письмо.
func (s *Server) MailWorker(ctx context.Context) {
	t := time.NewTicker(15 * time.Second)
	defer t.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-t.C:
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
	msg := strings.Join([]string{
		"From: " + c.From,
		"To: " + to,
		"Subject: " + mime.BEncoding.Encode("UTF-8", subject),
		"MIME-Version: 1.0",
		"Content-Type: text/plain; charset=UTF-8",
		"Content-Transfer-Encoding: base64",
		"Date: " + time.Now().Format(time.RFC1123Z),
		"", base64.StdEncoding.EncodeToString([]byte(body)),
	}, "\r\n")
	var a smtp.Auth
	if c.User != "" {
		a = smtp.PlainAuth("", c.User, c.Password, c.Host)
	}
	// smtp.SendMail использует STARTTLS, если сервер его поддерживает
	return smtp.SendMail(fmt.Sprintf("%s:%s", c.Host, c.Port), a, c.From, []string{to}, []byte(msg))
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
	writeJSON(w, http.StatusOK, map[string]any{"smtpConfigured": s.SMTP.Host != "", "items": list})
}
