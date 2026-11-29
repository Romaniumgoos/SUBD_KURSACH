package api

import (
	"net"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"time"
)

// Limiter — ограничитель частоты запросов по алгоритму «корзина токенов»
// (token bucket) с ключом по IP-адресу клиента или идентификатору устройства.
type Limiter struct {
	mu      sync.Mutex
	buckets map[string]*bucket
	rate    float64 // пополнение, токенов в секунду
	burst   float64 // емкость корзины
}

type bucket struct {
	tokens float64
	last   time.Time
}

// NewLimiter создает ограничитель: perMinute запросов в минуту, всплеск burst.
func NewLimiter(perMinute, burst int) *Limiter {
	l := &Limiter{buckets: map[string]*bucket{}, rate: float64(perMinute) / 60, burst: float64(burst)}
	go func() { // периодическая очистка неактивных ключей
		for range time.Tick(5 * time.Minute) {
			l.mu.Lock()
			for k, b := range l.buckets {
				if time.Since(b.last) > 10*time.Minute {
					delete(l.buckets, k)
				}
			}
			l.mu.Unlock()
		}
	}()
	return l
}

// Allow расходует один токен; при пустой корзине возвращает время ожидания.
func (l *Limiter) Allow(key string) (bool, time.Duration) {
	l.mu.Lock()
	defer l.mu.Unlock()
	now := time.Now()
	b, ok := l.buckets[key]
	if !ok {
		b = &bucket{tokens: l.burst, last: now}
		l.buckets[key] = b
	}
	b.tokens = min(l.burst, b.tokens+now.Sub(b.last).Seconds()*l.rate)
	b.last = now
	if b.tokens < 1 {
		return false, time.Duration((1 - b.tokens) / l.rate * float64(time.Second))
	}
	b.tokens--
	return true, 0
}

// Middleware ограничивает частоту запросов; keyFn задает ключ (по умолчанию IP).
func (l *Limiter) Middleware(next http.Handler, keyFn func(*http.Request) string) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		key := clientIP(r)
		if keyFn != nil {
			key = keyFn(r)
		}
		if ok, wait := l.Allow(key); !ok {
			w.Header().Set("Retry-After", strconv.Itoa(int(wait.Seconds())+1))
			writeError(w, http.StatusTooManyRequests, "слишком много запросов, повторите позже")
			return
		}
		next.ServeHTTP(w, r)
	})
}

// TrustProxy — учитывать заголовок X-Forwarded-For (сервер за обратным прокси).
var TrustProxy bool

// clientIP — адрес клиента для журнала аудита и ограничения частоты запросов.
func clientIP(r *http.Request) string {
	if TrustProxy {
		if xff := r.Header.Get("X-Forwarded-For"); xff != "" {
			return strings.TrimSpace(strings.Split(xff, ",")[0])
		}
	}
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		return r.RemoteAddr
	}
	return host
}
