#!/usr/bin/env bash
# Daily PostgreSQL backup, keeps the last 14 days. Cron (as root):
#   15 2 * * * /opt/pisa-iot/backup.sh >> /var/log/pisa-backup.log 2>&1
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p backups
f="thingsboard-$(date +%Y%m%d-%H%M).dump"
docker compose exec -T postgres pg_dump -U postgres -d thingsboard -Fc -f "/backups/$f"
find backups -name 'thingsboard-*.dump' -mtime +14 -delete
echo "$(date '+%F %T') backup ok: backups/$f"
