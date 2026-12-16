#!/usr/bin/env bash
# Update to the newest config + image. Called by GitHub Actions (deploy job) or by hand.
set -euo pipefail
cd "$(dirname "$0")"
git -C ../../.. pull --ff-only
docker compose pull
docker compose up -d
docker image prune -f >/dev/null
echo "$(date '+%F %T') updated: $(docker compose images thingsboard --format '{{.Repository}}:{{.Tag}}' 2>/dev/null | tail -1)"
