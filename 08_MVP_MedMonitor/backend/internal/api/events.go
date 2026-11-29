package api

import (
	"context"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"sync"
	"time"

	"medmon/internal/auth"

	"github.com/jackc/pgx/v5"
)

// Event — событие, которое СУБД публикует в канал medmon_events
// (триггер alerts_notify) и сервер передает браузерам.
type Event struct {
	Type       string          `json:"type"`
	ID         int             `json:"id"`
	PatientID  int             `json:"patientId"`
	Level      string          `json:"level"`
	Message    string          `json:"message"`
	Metric     string          `json:"metric"`
	Escalation int             `json:"escalation"` // 0 – члену семьи, 1 – и главе семьи, 2 – и врачу
	Doctors    []int           `json:"doctors"`
	CreatedAt  json.RawMessage `json:"createdAt"`
}

// Hub — рассылка событий подписчикам Server-Sent Events.
type Hub struct {
	mu   sync.Mutex
	subs map[chan Event]*auth.Claims
}

func NewHub() *Hub { return &Hub{subs: map[chan Event]*auth.Claims{}} }

// visible — кому адресовано событие (эскалация оповещений): член семьи
// получает свои события сразу, глава семьи — эскалированные (уровень ≥ 1)
// и выводы помощника, семейный врач — только эскалированные до него (уровень 2).
func visible(c *auth.Claims, e Event) bool {
	switch c.Role {
	case "ADMIN":
		return e.Escalation >= 1 || c.ProfileID == e.PatientID
	case "PATIENT":
		return c.ProfileID == e.PatientID
	case "DOCTOR":
		if e.Escalation < 2 {
			return false
		}
		for _, d := range e.Doctors {
			if d == c.ProfileID {
				return true
			}
		}
	}
	return false
}

func (h *Hub) publish(e Event) {
	h.mu.Lock()
	defer h.mu.Unlock()
	for ch, c := range h.subs {
		if visible(c, e) {
			select {
			case ch <- e:
			default: // медленный клиент не блокирует рассылку
			}
		}
	}
}

// Listen — постоянное соединение с PostgreSQL, ожидающее уведомлений
// LISTEN medmon_events; при обрыве соединение восстанавливается.
func (h *Hub) Listen(ctx context.Context, dsn string) {
	for ctx.Err() == nil {
		if err := h.listenOnce(ctx, dsn); err != nil && ctx.Err() == nil {
			log.Println("LISTEN medmon_events:", err, "– повтор через 5 с")
			select {
			case <-ctx.Done():
			case <-time.After(5 * time.Second):
			}
		}
	}
}

func (h *Hub) listenOnce(ctx context.Context, dsn string) error {
	conn, err := pgx.Connect(ctx, dsn)
	if err != nil {
		return err
	}
	defer conn.Close(context.Background())
	if _, err := conn.Exec(ctx, "LISTEN medmon_events"); err != nil {
		return err
	}
	for {
		n, err := conn.WaitForNotification(ctx)
		if err != nil {
			return err
		}
		var e Event
		if json.Unmarshal([]byte(n.Payload), &e) == nil {
			h.publish(e)
		}
	}
}

// Events — поток Server-Sent Events для текущего пользователя.
// EventSource не передает заголовки, поэтому токен доступа допускается
// в параметре access_token (только для этого маршрута).
func (s *Server) Events(w http.ResponseWriter, r *http.Request) {
	c, err := auth.Parse(r.URL.Query().Get("access_token"), s.Secret)
	if err != nil {
		writeError(w, http.StatusUnauthorized, "требуется авторизация")
		return
	}
	fl, ok := w.(http.Flusher)
	if !ok || s.Hub == nil {
		writeError(w, http.StatusNotImplemented, "поток событий недоступен")
		return
	}
	h := w.Header()
	h.Set("Content-Type", "text/event-stream")
	h.Set("Cache-Control", "no-cache")
	h.Set("X-Accel-Buffering", "no") // отключение буферизации в обратном прокси
	ch := make(chan Event, 16)
	s.Hub.mu.Lock()
	s.Hub.subs[ch] = c
	s.Hub.mu.Unlock()
	defer func() {
		s.Hub.mu.Lock()
		delete(s.Hub.subs, ch)
		s.Hub.mu.Unlock()
	}()
	fmt.Fprint(w, "retry: 5000\n: connected\n\n")
	fl.Flush()
	ping := time.NewTicker(25 * time.Second)
	defer ping.Stop()
	// токен доступа короткоживущий: по его истечении поток закрывается,
	// клиент переподключается с обновленным токеном
	expire := time.NewTimer(time.Until(time.Unix(c.ExpiresAt, 0)))
	defer expire.Stop()
	for {
		select {
		case <-r.Context().Done():
			return
		case <-expire.C:
			fmt.Fprint(w, "event: expired\ndata: {}\n\n")
			fl.Flush()
			return
		case <-ping.C:
			fmt.Fprint(w, ": ping\n\n")
			fl.Flush()
		case e := <-ch:
			b, _ := json.Marshal(e)
			fmt.Fprintf(w, "event: %s\ndata: %s\n\n", e.Type, b)
			fl.Flush()
		}
	}
}
