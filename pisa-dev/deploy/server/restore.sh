#!/usr/bin/env bash
# Restore a pg_dump (-Fc) into the server database, e.g. the dump taken from the dev Mac.
#   ./restore.sh backups/thingsboard-local.dump
set -euo pipefail
cd "$(dirname "$0")"
dump="${1:?usage: ./restore.sh backups/<file>.dump}"
read -r -p "This REPLACES all data in the server database. Type YES to continue: " ok
[ "$ok" = "YES" ] || { echo "cancelled"; exit 1; }
docker compose stop thingsboard
docker compose exec -T postgres psql -U postgres -c "DROP DATABASE IF EXISTS thingsboard WITH (FORCE);" -c "CREATE DATABASE thingsboard;"
docker compose exec -T postgres pg_restore -U postgres -d thingsboard --no-owner "/backups/$(basename "$dump")"
docker compose up -d thingsboard
echo "restored $dump"
