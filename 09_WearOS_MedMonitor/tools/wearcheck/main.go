// wearcheck — тестовый приемник телеметрии для проверки приложения часов
// на эмуляторе Wear OS без развертывания СУБД. Реализует тот же протокол,
// что и сервер АИС (GET /api/telemetry/ping, POST /api/telemetry), проверяет
// заголовки устройства и формат пакета и записывает принятое в журнал.
//
//	wearcheck.exe -addr :8099 -out wearcheck.jsonl
package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"net/http"
	"os"
	"sync"
	"time"
)

type measurement struct {
	Pulse      *int      `json:"pulse"`
	SpO2       *int      `json:"spo2"`
	Steps      *int      `json:"steps"`
	RecordedAt time.Time `json:"recordedAt"`
}

func main() {
	addr := flag.String("addr", ":8099", "адрес HTTP")
	out := flag.String("out", "wearcheck.jsonl", "журнал принятых пакетов")
	flag.Parse()
	f, err := os.OpenFile(*out, os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0o644)
	if err != nil {
		log.Fatal(err)
	}
	var mu sync.Mutex
	record := func(v map[string]any) {
		v["at"] = time.Now().UTC().Format(time.RFC3339)
		b, _ := json.Marshal(v)
		mu.Lock()
		f.Write(append(b, '\n'))
		mu.Unlock()
		log.Println(string(b))
	}
	reply := func(w http.ResponseWriter, code int, v any) {
		w.Header().Set("Content-Type", "application/json; charset=utf-8")
		w.WriteHeader(code)
		json.NewEncoder(w).Encode(v)
	}
	device := func(r *http.Request) (string, bool) {
		id, key := r.Header.Get("X-Device-Id"), r.Header.Get("X-Device-Key")
		return id, len(id) > 5 && len(key) >= 12
	}
	http.HandleFunc("GET /api/telemetry/ping", func(w http.ResponseWriter, r *http.Request) {
		id, ok := device(r)
		record(map[string]any{"type": "ping", "device": id, "ok": ok})
		if !ok {
			reply(w, 401, map[string]string{"error": "устройство не зарегистрировано"})
			return
		}
		reply(w, 200, map[string]string{"patient": "Тестовый пациент"})
	})
	seen := map[string]bool{}
	http.HandleFunc("POST /api/telemetry", func(w http.ResponseWriter, r *http.Request) {
		id, ok := device(r)
		if !ok {
			record(map[string]any{"type": "telemetry", "device": id, "error": "нет заголовков устройства"})
			reply(w, 401, map[string]string{"error": "устройство не зарегистрировано"})
			return
		}
		var req struct{ Measurements []measurement }
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil || len(req.Measurements) == 0 || len(req.Measurements) > 500 {
			record(map[string]any{"type": "telemetry", "device": id, "error": fmt.Sprint("формат пакета: ", err)})
			reply(w, 400, map[string]string{"error": "ожидается от 1 до 500 измерений"})
			return
		}
		now := time.Now().UTC()
		accepted, dup, maxPulse, minPulse, steps := 0, 0, 0, 999, -1
		for _, m := range req.Measurements {
			if m.RecordedAt.IsZero() || m.RecordedAt.After(now.Add(5*time.Minute)) || m.RecordedAt.Before(now.AddDate(0, 0, -30)) {
				record(map[string]any{"type": "telemetry", "device": id, "error": "время измерения вне диапазона: " + m.RecordedAt.String()})
				reply(w, 400, map[string]string{"error": "время измерения вне допустимого диапазона"})
				return
			}
			if m.Pulse != nil && (*m.Pulse < 20 || *m.Pulse > 300) {
				reply(w, 400, map[string]string{"error": "пульс вне домена"})
				return
			}
			k := id + m.RecordedAt.String()
			mu.Lock()
			if seen[k] {
				dup++
			} else {
				seen[k] = true
				accepted++
			}
			mu.Unlock()
			if m.Pulse != nil {
				maxPulse, minPulse = max(maxPulse, *m.Pulse), min(minPulse, *m.Pulse)
			}
			if m.Steps != nil {
				steps = *m.Steps
			}
		}
		alerts := 0
		if maxPulse > 120 {
			alerts = 1
		}
		record(map[string]any{"type": "telemetry", "device": id, "count": len(req.Measurements), "accepted": accepted,
			"duplicates": dup, "pulseMin": minPulse, "pulseMax": maxPulse, "steps": steps})
		reply(w, 202, map[string]int{"accepted": accepted, "duplicates": dup, "alerts": alerts})
	})
	log.Printf("wearcheck: прием телеметрии на %s, журнал %s", *addr, *out)
	log.Fatal(http.ListenAndServe(*addr, nil))
}
