// Package auth реализует выпуск и проверку токенов JWT (HS256)
// средствами стандартной библиотеки Go.
package auth

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"strings"
	"time"
)

// Claims — полезная нагрузка токена доступа.
type Claims struct {
	UserID    int    `json:"sub"`
	Username  string `json:"name"`
	Role      string `json:"role"`
	ProfileID int    `json:"pid,omitempty"` // id в таблице patients/doctors/lab_technicians
	FamilyID  int    `json:"fid,omitempty"` // id семьи в таблице families
	ExpiresAt int64  `json:"exp"`
}

var (
	ErrInvalidToken = errors.New("invalid token")
	ErrExpiredToken = errors.New("token expired")
	b64             = base64.RawURLEncoding
	header          = b64.EncodeToString([]byte(`{"alg":"HS256","typ":"JWT"}`))
)

// Sign формирует подписанный токен со сроком действия ttl.
func Sign(c Claims, secret []byte, ttl time.Duration) (string, error) {
	c.ExpiresAt = time.Now().Add(ttl).Unix()
	payload, err := json.Marshal(c)
	if err != nil {
		return "", err
	}
	unsigned := header + "." + b64.EncodeToString(payload)
	return unsigned + "." + sign(unsigned, secret), nil
}

// Parse проверяет подпись и срок действия токена.
func Parse(token string, secret []byte) (*Claims, error) {
	parts := strings.Split(token, ".")
	if len(parts) != 3 || parts[0] != header {
		return nil, ErrInvalidToken
	}
	expected := sign(parts[0]+"."+parts[1], secret)
	if !hmac.Equal([]byte(expected), []byte(parts[2])) {
		return nil, ErrInvalidToken
	}
	raw, err := b64.DecodeString(parts[1])
	if err != nil {
		return nil, ErrInvalidToken
	}
	var c Claims
	if err := json.Unmarshal(raw, &c); err != nil {
		return nil, ErrInvalidToken
	}
	if time.Now().Unix() > c.ExpiresAt {
		return nil, ErrExpiredToken
	}
	return &c, nil
}

func sign(data string, secret []byte) string {
	m := hmac.New(sha256.New, secret)
	m.Write([]byte(data))
	return b64.EncodeToString(m.Sum(nil))
}
