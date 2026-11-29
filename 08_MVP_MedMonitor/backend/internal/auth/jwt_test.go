package auth

import (
	"strings"
	"testing"
	"time"
)

var secret = []byte("unit-test-secret-unit-test-secret")

func TestSignParse(t *testing.T) {
	tok, err := Sign(Claims{UserID: 7, Username: "rogal", Role: "PATIENT", ProfileID: 1}, secret, time.Minute)
	if err != nil {
		t.Fatal(err)
	}
	c, err := Parse(tok, secret)
	if err != nil || c.UserID != 7 || c.Role != "PATIENT" || c.ProfileID != 1 {
		t.Fatalf("разбор токена: %+v, %v", c, err)
	}
}

func TestTamperedAndExpired(t *testing.T) {
	tok, _ := Sign(Claims{UserID: 7, Role: "PATIENT"}, secret, time.Minute)
	parts := strings.Split(tok, ".")
	// подмена роли в полезной нагрузке без знания ключа
	forged, _ := Sign(Claims{UserID: 7, Role: "ADMIN"}, []byte("other-key"), time.Minute)
	if _, err := Parse(parts[0]+"."+strings.Split(forged, ".")[1]+"."+parts[2], secret); err != ErrInvalidToken {
		t.Fatal("токен с подмененной ролью принят")
	}
	if _, err := Parse(tok, []byte("wrong-secret")); err != ErrInvalidToken {
		t.Fatal("токен с чужой подписью принят")
	}
	old, _ := Sign(Claims{UserID: 7}, secret, -time.Second)
	if _, err := Parse(old, secret); err != ErrExpiredToken {
		t.Fatal("просроченный токен принят")
	}
	// алгоритм none не поддерживается
	if _, err := Parse("eyJhbGciOiJub25lIn0."+parts[1]+".", secret); err == nil {
		t.Fatal("принят токен без подписи")
	}
}
