# syntax=docker/dockerfile:1
# Многоэтапная сборка MedMonitor Home: клиент React → сервер Go → минимальный образ

FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM golang:1.24-alpine AS api
WORKDIR /src
COPY backend/go.mod backend/go.sum ./
RUN go mod download
COPY backend/ ./
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/medmon ./cmd/server

FROM alpine:3.20
# в alpine уже есть корневые сертификаты и busybox wget (проверка готовности)
RUN adduser -D -H -u 10001 medmon
WORKDIR /app
COPY --from=api /out/medmon /app/
COPY --from=web /web/dist /app/web
COPY db/*.sql /app/db/
ENV ADDR=:8080 STATIC_DIR=/app/web MIGRATIONS_DIR=/app/db TZ=UTC
USER medmon
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s --retries=3 CMD wget -qO- http://127.0.0.1:8080/readyz || exit 1
ENTRYPOINT ["/app/medmon"]
