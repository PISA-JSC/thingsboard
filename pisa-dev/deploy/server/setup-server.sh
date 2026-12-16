#!/usr/bin/env bash
# First-time setup of PISA IoT on this server. Safe to run again.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f .env ]; then
  cp .env.example .env
  sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(openssl rand -hex 24)|" .env
  echo "• Đã tạo .env với mật khẩu database ngẫu nhiên. Kiểm tra lại cổng và TB_IMAGE trong .env rồi chạy lại script."
  exit 0
fi
set -a; . ./.env; set +a
mkdir -p backups

# Port check (only while our containers are not running yet)
if [ -z "$(docker compose ps -q thingsboard 2>/dev/null)" ]; then
  busy=0
  for p in "${WEB_PORT:-8380}" "${MQTT_PORT:-1883}" "${EDGE_RPC_PORT:-7070}"; do
    if ss -ltnH "( sport = :$p )" | grep -q .; then echo "✗ Cổng $p đang bị dùng - đổi trong .env"; busy=1; fi
  done
  [ "$busy" = 0 ] || exit 1
  echo "• Cổng ${WEB_PORT:-8380}, ${MQTT_PORT:-1883}, ${EDGE_RPC_PORT:-7070} còn trống"
fi

echo "• Tải image..."
docker compose pull

if [ ! -f .installed ]; then
  echo "• Cài database lần đầu..."
  docker compose up -d postgres
  until docker compose exec -T postgres pg_isready -U postgres >/dev/null 2>&1; do sleep 2; done
  docker compose run --rm -e INSTALL_TB=true thingsboard
  touch .installed
fi

docker compose up -d
echo "• Đang khởi động (1-3 phút). Xem log: docker compose logs -f thingsboard"
echo "• Mở: http://$(hostname -I | awk '{print $1}'):${WEB_PORT:-8380}  (sysadmin@thingsboard.org / sysadmin - đổi ngay)"
