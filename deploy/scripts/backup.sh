#!/usr/bin/env bash
# Backup TicketDesk: database (pg_dump) + file đính kèm / file Excel (volume media). Tuần 11.
#
#   deploy/scripts/backup.sh
#
# Chạy tự động lúc 2 giờ sáng (crontab -e của user deploy):
#   0 2 * * * /srv/ticketdesk/deploy/scripts/backup.sh >> /srv/backup/ticketdesk/backup.log 2>&1
#
# Kết quả trong $BACKUP_DIR (mặc định /srv/backup/ticketdesk):
#   db_YYYY-MM-DD_HHMMSS.dump        định dạng custom của pg_dump (-Fc), khôi phục bằng pg_restore
#   media_YYYY-MM-DD_HHMMSS.tar.gz
# Giữ $BACKUP_KEEP_DAYS ngày (mặc định 14). Có RCLONE_REMOTE thì chép thêm ra ngoài VPS —
# VPS hỏng hẳn thì backup nằm trên chính VPS đó cũng mất theo.
set -euo pipefail
umask 077                                   # file backup chứa toàn bộ dữ liệu: chỉ chủ sở hữu đọc được

DEPLOY_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$DEPLOY_DIR"
COMPOSE=(docker compose -f docker-compose.prod.yml)
# Volume media do Compose đặt tên theo project ("name: ticketdesk" → ticketdesk_media).
MEDIA_VOLUME="${COMPOSE_PROJECT_NAME:-ticketdesk}_media"

env_value() { grep -E "^$1=" .env 2>/dev/null | tail -n1 | cut -d= -f2- || true; }
BACKUP_DIR="${BACKUP_DIR:-$(env_value BACKUP_DIR)}"; BACKUP_DIR="${BACKUP_DIR:-/srv/backup/ticketdesk}"
KEEP_DAYS="${BACKUP_KEEP_DAYS:-$(env_value BACKUP_KEEP_DAYS)}"; KEEP_DAYS="${KEEP_DAYS:-14}"
RCLONE_REMOTE="${RCLONE_REMOTE:-$(env_value RCLONE_REMOTE)}"

log() { echo "[backup $(date '+%F %T')] $*"; }
mkdir -p "$BACKUP_DIR"
TS="$(date +%F_%H%M%S)"
DB_FILE="$BACKUP_DIR/db_$TS.dump"
MEDIA_FILE="$BACKUP_DIR/media_$TS.tar.gz"

log "pg_dump → $DB_FILE"
# Ghi ra file .part rồi mới đổi tên: backup dở dang (hết ổ đĩa, bị ngắt) không bị tính là backup tốt.
"${COMPOSE[@]}" exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$DB_FILE.part"
# Kiểm tra file đọc được: pg_restore --list đọc mục lục của bản dump.
"${COMPOSE[@]}" exec -T db pg_restore --list < "$DB_FILE.part" > /dev/null
mv "$DB_FILE.part" "$DB_FILE"

log "media → $MEDIA_FILE"
docker run --rm -v "$MEDIA_VOLUME":/media:ro -v "$BACKUP_DIR:/backup" alpine:3 \
  tar czf "/backup/media_$TS.tar.gz.part" -C /media .
mv "$MEDIA_FILE.part" "$MEDIA_FILE"

log "Dung lượng: db $(du -h "$DB_FILE" | cut -f1), media $(du -h "$MEDIA_FILE" | cut -f1)"

find "$BACKUP_DIR" -maxdepth 1 \( -name 'db_*.dump' -o -name 'media_*.tar.gz' \) -mtime +"$KEEP_DAYS" -delete
find "$BACKUP_DIR" -maxdepth 1 -name '*.part' -mmin +60 -delete

if [ -n "$RCLONE_REMOTE" ]; then
  if command -v rclone >/dev/null; then
    log "Chép ra ngoài VPS: $RCLONE_REMOTE"
    rclone copy "$BACKUP_DIR" "$RCLONE_REMOTE" --include "db_$TS.dump" --include "media_$TS.tar.gz"
  else
    log "CẢNH BÁO: có RCLONE_REMOTE nhưng chưa cài rclone — backup chỉ nằm trên VPS."
  fi
fi
log "Xong"
