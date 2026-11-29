#!/bin/sh
# Периодическое резервное копирование БД (pg_dump, сжатый формат custom)
# с удалением копий старше BACKUP_KEEP_DAYS дней.
set -eu
mkdir -p /backups
sleep "${BACKUP_FIRST_DELAY:-300}"   # первая копия – после инициализации схемы
while true; do
  f="/backups/clinic_$(date -u +%Y%m%d_%H%M%S).dump"
  if pg_dump -Fc -Z 6 -f "$f.tmp"; then
    mv "$f.tmp" "$f"
    echo "$(date -u '+%F %T') резервная копия: $f ($(du -h "$f" | cut -f1))"
  else
    rm -f "$f.tmp"; echo "$(date -u '+%F %T') ОШИБКА резервного копирования" >&2
  fi
  find /backups -name 'clinic_*.dump' -mtime +"${BACKUP_KEEP_DAYS:-14}" -delete
  sleep "$(( ${BACKUP_INTERVAL_HOURS:-24} * 3600 ))"
done
