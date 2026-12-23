#!/usr/bin/env bash
# Khôi phục TicketDesk từ bản backup (tuần 11). GHI ĐÈ toàn bộ dữ liệu hiện tại.
#
#   deploy/scripts/restore.sh /srv/backup/ticketdesk/db_2026-12-28_020000.dump \
#                             [/srv/backup/ticketdesk/media_2026-12-28_020000.tar.gz] [--yes]
#
# Các bước: dừng web/worker/beat (không ai ghi vào DB lúc khôi phục) → pg_restore → giải nén media
# → chạy lại, đợi healthy. In ra thời gian chạy: đó là con số "mất bao lâu để khôi phục" ghi vào runbook.
set -euo pipefail

DEPLOY_DIR="$(cd "$(dirname "$0")/.." && pwd)"
COMPOSE=(docker compose -f docker-compose.prod.yml)   # tương đối: dùng sau khi đã cd vào thư mục deploy
MEDIA_VOLUME="${COMPOSE_PROJECT_NAME:-ticketdesk}_media"

# Đường dẫn tuyệt đối để mount vào container. Git Bash trên Windows (diễn tập ở máy local) cần dạng C:/...
abs_path() {
  if command -v cygpath >/dev/null; then cygpath -m "$(realpath "$1")"; else realpath "$1"; fi
}

DB_FILE=""; MEDIA_FILE=""; YES=0
for arg in "$@"; do
  case "$arg" in
    --yes) YES=1 ;;
    *.dump) DB_FILE="$(abs_path "$arg")" ;;
    *.tar.gz) MEDIA_FILE="$(abs_path "$arg")" ;;
    *) echo "Không hiểu tham số: $arg"; exit 2 ;;
  esac
done
[ -n "$DB_FILE" ] && [ -f "$DB_FILE" ] || { echo "Cần file db_*.dump"; exit 2; }
[ -z "$MEDIA_FILE" ] || [ -f "$MEDIA_FILE" ] || { echo "Không thấy $MEDIA_FILE"; exit 2; }

cd "$DEPLOY_DIR"
log() { echo "[restore $(date '+%F %T')] $*"; }
# Chạy lại đúng bản đang deploy, không phải "latest" trong .env.
CURRENT_TAG="$(cat "$DEPLOY_DIR/.deploy-state/current_tag" 2>/dev/null || true)"
[ -n "$CURRENT_TAG" ] && export IMAGE_TAG="$CURRENT_TAG"

if [ "$YES" != "1" ]; then
  echo "Sẽ GHI ĐÈ database${MEDIA_FILE:+ và file media} bằng:"
  echo "  $DB_FILE"; [ -n "$MEDIA_FILE" ] && echo "  $MEDIA_FILE"
  read -r -p "Gõ 'khoi phuc' để tiếp tục: " answer
  [ "$answer" = "khoi phuc" ] || { echo "Đã huỷ."; exit 1; }
fi

START=$(date +%s)
# Lỗi ở bất kỳ bước nào cũng phải chạy lại ứng dụng, không để site tắt. pg_restore chạy trong một
# transaction: lỗi thì database giữ nguyên dữ liệu cũ.
trap 'log "LỖI giữa chừng — chạy lại ứng dụng, kiểm tra dữ liệu"; "${COMPOSE[@]}" up -d' ERR
log "Dừng web, worker, beat"
"${COMPOSE[@]}" stop web worker beat

log "pg_restore $DB_FILE"
# --clean --if-exists: xoá bảng cũ rồi tạo lại; --single-transaction: lỗi giữa chừng thì không đổi gì.
"${COMPOSE[@]}" exec -T db sh -c \
  'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --single-transaction' \
  < "$DB_FILE"

if [ -n "$MEDIA_FILE" ]; then
  log "Khôi phục media $MEDIA_FILE"
  docker run --rm -v "$MEDIA_VOLUME":/media -v "$(dirname "$MEDIA_FILE"):/backup:ro" alpine:3 \
    sh -c "find /media -mindepth 1 -delete && tar xzf '/backup/$(basename "$MEDIA_FILE")' -C /media \
           && chown -R 1000:1000 /media"
fi

log "Chạy lại ứng dụng"
trap - ERR
"${COMPOSE[@]}" up -d --wait --wait-timeout 180
log "Xong sau $(( $(date +%s) - START )) giây"
