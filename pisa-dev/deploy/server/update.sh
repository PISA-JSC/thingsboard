#!/usr/bin/env bash
# Pull the newest image and restart. Run by the GitHub Actions deploy job (self-hosted runner) or by hand.
# First run on a new server falls through to setup-server.sh (creates .env, installs the database).
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -f .installed ]; then
  exec ./setup-server.sh
fi
docker compose pull
docker compose up -d
docker image prune -f >/dev/null
echo "$(date '+%F %T') updated: $(docker compose images thingsboard --format '{{.Repository}}:{{.Tag}}' 2>/dev/null | tail -1)"
