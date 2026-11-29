package api

import (
	"net/url"
	"os"
	"strings"
	"time"
)

// Время поликлиники. Отметки времени хранятся в базе как местное время
// поликлиники (TIMESTAMP без часового пояса): сеанс СУБД работает в часовом
// поясе поликлиники (параметр timezone строки подключения), поэтому now(),
// LOCALTIMESTAMP и CURRENT_DATE дают местное время. Измерения часов приходят
// в UTC и переводятся в местное время перед записью.

// ClinicTZ — часовой пояс поликлиники (переменная CLINIC_TZ, по умолчанию Europe/Minsk).
var ClinicTZ = loadClinicTZ()

func loadClinicTZ() *time.Location {
	name := os.Getenv("CLINIC_TZ")
	if name == "" {
		name = "Europe/Minsk"
	}
	if loc, err := time.LoadLocation(name); err == nil {
		return loc
	}
	return time.FixedZone("MSK", 3*3600) // Минск: UTC+3, без перехода на летнее время
}

// ClinicDSN добавляет к строке подключения часовой пояс поликлиники.
func ClinicDSN(dsn string) string {
	if strings.Contains(strings.ToLower(dsn), "timezone=") {
		return dsn
	}
	sep := "?"
	if strings.Contains(dsn, "?") {
		sep = "&"
	}
	return dsn + sep + "timezone=" + url.QueryEscape(ClinicTZ.String())
}

// toClinic — момент времени как местное время поликлиники (для записи в TIMESTAMP).
func toClinic(t time.Time) time.Time { return t.In(ClinicTZ) }

// wallNow — текущее местное время поликлиники в том же виде, в каком драйвер
// возвращает значения TIMESTAMP (настенное время с зоной UTC).
func wallNow() time.Time {
	n := time.Now().In(ClinicTZ)
	return time.Date(n.Year(), n.Month(), n.Day(), n.Hour(), n.Minute(), n.Second(), 0, time.UTC)
}

// fhirTime — значение TIMESTAMP (местное время поликлиники) в формате FHIR
// с явным смещением, например 2026-11-04T10:20:00+03:00.
func fhirTime(t time.Time) string {
	return time.Date(t.Year(), t.Month(), t.Day(), t.Hour(), t.Minute(), t.Second(), 0, ClinicTZ).Format(time.RFC3339)
}

// parseFHIRTime — дата-время FHIR (с любым смещением) в местное время поликлиники
// в виде строки для TIMESTAMP; значение без смещения считается местным.
func parseFHIRTime(s string) string {
	if t, err := time.Parse(time.RFC3339, s); err == nil {
		return t.In(ClinicTZ).Format("2006-01-02 15:04:05")
	}
	return strings.TrimSuffix(strings.Replace(s, "T", " ", 1), "Z")
}
