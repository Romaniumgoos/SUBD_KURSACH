#!/bin/sh
# Внеплановая резервная копия: ./scripts/backup-now.sh
set -eu
cd "$(dirname "$0")/.."
f="backups/clinic_$(date -u +%Y%m%d_%H%M%S)_manual.dump"
mkdir -p backups
docker compose exec -T db pg_dump -U clinic -d clinic -Fc -Z 6 > "$f"
echo "готово: $f"
