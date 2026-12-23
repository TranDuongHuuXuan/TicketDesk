#!/usr/bin/env bash
# Deploy TicketDesk trên VPS (tuần 11). Chạy bằng user deploy, trong repo đã clone ở /srv/ticketdesk.
#
#   deploy/scripts/deploy.sh                 # bản mới nhất (tag latest)
#   deploy/scripts/deploy.sh sha-abc1234     # đúng một commit (CI gọi kiểu này)
#   deploy/scripts/deploy.sh --rollback      # quay lại bản chạy trước đó
#
# Các bước:
#   1. kéo image về (chưa đụng tới bản đang chạy)
#   2. backup database (để còn đường lui nếu migration làm hỏng dữ liệu)
#   3. migrate bằng image MỚI, trong container tạm — bản cũ vẫn phục vụ người dùng
#   4. thay container, đợi healthcheck của web báo healthy
#   5. gọi /healthz/ qua HTTPS từ ngoài vào (đi qua Nginx)
# Bước 4 hoặc 5 lỗi → tự chạy lại bản trước đó và thoát mã 1.
#
# Lưu ý: rollback chỉ đổi code, KHÔNG đảo ngược migration. Vì vậy migration phải tương thích
# ngược (xoá cột = 2 lần deploy, xem docs/week-11/03_CAU_HOI_KIEM_TRA.md câu 3).
set -euo pipefail

DEPLOY_DIR="$(cd "$(dirname "$0")/.." && pwd)"          # .../deploy
cd "$DEPLOY_DIR"
COMPOSE=(docker compose -f docker-compose.prod.yml)
STATE_DIR="$DEPLOY_DIR/.deploy-state"
mkdir -p "$STATE_DIR"

log() { echo "[deploy $(date '+%F %T')] $*"; }

[ -f .env ] || { echo "Thiếu deploy/.env (cp production.env.example .env)"; exit 1; }
SITE_URL="$(grep -E '^SITE_URL=' .env | tail -n1 | cut -d= -f2- || true)"

CURRENT_TAG="$(cat "$STATE_DIR/current_tag" 2>/dev/null || true)"
PREVIOUS_TAG="$(cat "$STATE_DIR/previous_tag" 2>/dev/null || true)"

if [ "${1:-}" = "--rollback" ]; then
  [ -n "$PREVIOUS_TAG" ] || { echo "Chưa có bản trước đó để quay lại."; exit 1; }
  TAG="$PREVIOUS_TAG"
  SKIP_MIGRATE=1
  log "ROLLBACK: $CURRENT_TAG → $TAG"
else
  TAG="${1:-latest}"
  SKIP_MIGRATE=0
fi
export IMAGE_TAG="$TAG"

check_public() {
  [ -n "$SITE_URL" ] || return 0
  curl --fail --silent --show-error --max-time 10 \
       --retry 5 --retry-delay 3 --retry-all-errors "$SITE_URL/healthz/" >/dev/null
}

start_version() {
  IMAGE_TAG="$1" "${COMPOSE[@]}" up -d --remove-orphans --wait --wait-timeout "${WAIT_TIMEOUT:-180}"
}

if [ "${SKIP_PULL:-0}" = "1" ]; then           # chỉ dùng khi diễn tập trên máy local với image tự build
  log "1/5 Bỏ qua pull (SKIP_PULL=1), dùng image $TAG có sẵn"
else
  log "1/5 Kéo image $TAG"
  "${COMPOSE[@]}" pull web worker beat
fi

if [ "$SKIP_MIGRATE" = "0" ]; then
  if [ "${SKIP_BACKUP:-0}" != "1" ] && [ -n "$("${COMPOSE[@]}" ps -q db 2>/dev/null)" ]; then
    log "2/5 Backup trước khi migrate"
    "$DEPLOY_DIR/scripts/backup.sh"
  else
    log "2/5 Bỏ qua backup (lần deploy đầu hoặc SKIP_BACKUP=1)"
  fi
  log "3/5 Migrate bằng image mới"
  "${COMPOSE[@]}" up -d --wait db redis
  "${COMPOSE[@]}" run --rm --no-deps web python manage.py migrate --noinput
else
  log "2-3/5 Rollback: không backup, không migrate"
fi

log "4/5 Thay container, đợi web healthy"
if start_version "$TAG" && { log "5/5 Kiểm tra $SITE_URL/healthz/"; check_public; }; then
  if [ "$TAG" != "$CURRENT_TAG" ]; then
    [ -n "$CURRENT_TAG" ] && echo "$CURRENT_TAG" > "$STATE_DIR/previous_tag"
    echo "$TAG" > "$STATE_DIR/current_tag"
  fi
  echo "$(date '+%F %T') OK $TAG" >> "$STATE_DIR/history.log"
  docker image prune -f --filter "until=168h" >/dev/null || true   # dọn image cũ hơn 7 ngày
  log "Xong: đang chạy $TAG"
  exit 0
fi

echo "$(date '+%F %T') FAIL $TAG" >> "$STATE_DIR/history.log"
log "Deploy $TAG LỖI. Log web gần nhất:"
"${COMPOSE[@]}" logs --tail=50 web || true
if [ -n "$CURRENT_TAG" ] && [ "$CURRENT_TAG" != "$TAG" ]; then
  log "Quay lại bản đang chạy trước đó: $CURRENT_TAG"
  start_version "$CURRENT_TAG" || log "Rollback cũng lỗi — xem runbook, mục Sự cố."
fi
exit 1
