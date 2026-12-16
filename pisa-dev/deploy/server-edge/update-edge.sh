#!/usr/bin/env bash
# Start / update the Edge on this server. Safe to run any time (the deploy job runs it after the server).
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f .env ]; then
  cp .env.example .env
  sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(openssl rand -hex 24)|" .env
  chmod 600 .env
  echo "• Edge: đã tạo $(pwd)/.env"
fi
set -a; . ./.env; set +a

if [ -z "${EDGE_KEY:-}" ] || [ -z "${EDGE_SECRET:-}" ]; then
  echo "• Edge: chưa có EDGE_KEY/EDGE_SECRET trong $(pwd)/.env -> bỏ qua."
  echo "  Tạo Edge ở http://<server>:8380 (Quản lý Edge -> Danh sách Edge -> +), dán key/secret vào .env rồi chạy lại."
  exit 0
fi

if ! docker network inspect pisa-iot_default >/dev/null 2>&1; then
  echo "✗ Edge: chưa có mạng pisa-iot_default - server ThingsBoard chưa chạy"; exit 1
fi

if [ -z "$(docker compose ps -q tb-edge 2>/dev/null)" ]; then
  busy=0
  for p in "${EDGE_WEB_PORT:-8381}" "${EDGE_MQTT_PORT:-1884}"; do
    if ss -ltnH "( sport = :$p )" | grep -q .; then echo "✗ Edge: cổng $p đang bị dùng - đổi trong .env"; busy=1; fi
  done
  [ "$busy" = 0 ] || exit 1
fi

docker compose pull
docker compose up -d
echo "• Edge: đang khởi động (lần đầu 2-3 phút). Log: docker compose -f $(pwd)/docker-compose.yml logs -f tb-edge"
echo "• Edge UI: http://$(hostname -I | awk '{print $1}'):${EDGE_WEB_PORT:-8381}"
