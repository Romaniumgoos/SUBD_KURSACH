#!/bin/sh
# Восстановление БД из резервной копии: ./scripts/restore.sh backups/clinic_YYYYMMDD_HHMMSS.dump
# Сервер приложения на время восстановления останавливается.
set -eu
cd "$(dirname "$0")/.."
[ -f "${1:-}" ] || { echo "укажите файл резервной копии"; exit 1; }
docker compose stop app
docker compose exec -T db psql -U clinic -d postgres -c "DROP DATABASE IF EXISTS clinic WITH (FORCE)" -c "CREATE DATABASE clinic"
docker compose exec -T db pg_restore -U clinic -d clinic --no-owner < "$1"
docker compose start app
echo "база данных восстановлена из $1"
