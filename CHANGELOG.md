# Changelog

Ghi lại thay đổi đáng chú ý của TicketDesk. Định dạng theo [Keep a Changelog](https://keepachangelog.com/vi/1.1.0/),
đánh số phiên bản theo [Semantic Versioning](https://semver.org/lang/vi/). Mỗi tuần thực tập là một phiên bản
`0.<tuần>.0`; bản `1.0.0` dành cho buổi bảo vệ (tuần 12).

## [Chưa phát hành]

## [0.11.0] — tuần 11: Deploy và vận hành

### Thêm
- Giới hạn đăng nhập sai cho trang web và API JWT: 5 lần mỗi cặp (IP, tên đăng nhập), 20 lần mỗi IP, trong 15 phút;
  trả 429 kèm `Retry-After`; Redis chết thì cho qua.
- `deploy/docker-compose.prod.yml`: chạy image từ GHCR, chỉ mở `127.0.0.1:8000`, db/redis không mở cổng, giới hạn log.
- `deploy/nginx/`: reverse proxy, giới hạn upload 10 MB, giới hạn tần suất URL đăng nhập, sẵn cho Certbot.
- `deploy/scripts/`: `setup-vps.sh` (SSH key, tắt root, ufw, Docker), `deploy.sh` (backup → migrate → thay container
  → kiểm tra → tự rollback, `--rollback`), `backup.sh` (pg_dump + media, giữ 14 ngày, rclone), `restore.sh`.
- Sentry (bật khi có `SENTRY_DSN`, không gửi dữ liệu cá nhân), lệnh `manage.py sentry_check`.
- `healthcheck.py` cho production; system check `ticketdesk.E001` (secret mẫu), `ticketdesk.W001` (`SEED_DEMO=1`).
- GitHub Actions: job `deploy` qua SSH khi merge vào `main` (bật bằng biến `DEPLOY_ENABLED`); image ghi
  `APP_VERSION` theo commit.
- Runbook vận hành và hướng dẫn deploy trên VPS (`docs/week-11/`).

### Thay đổi
- Production: HSTS mặc định 1 giờ kèm `includeSubDomains`, `Referrer-Policy: same-origin`, đọc IP thật sau proxy
  (`TRUSTED_PROXY_COUNT`).
- CI không huỷ lần chạy đang dở trên `main` (tránh huỷ giữa lúc deploy).
- Giao diện đổi sang bảng màu indigo: header đậm, nút có hover/focus, badge trạng thái và export, chấm màu ưu tiên,
  thẻ số liệu; bỏ style màu viết thẳng trong template; favicon và email đồng bộ màu (`docs/week-11/06_BANG_MAU.md`).

## [0.10.0] — tuần 10: Docker và CI/CD

### Thêm
- `Dockerfile` nhiều stage (builder / runtime), chạy bằng user thường, Gunicorn 3 worker.
- `docker-compose.yml` chạy toàn hệ thống bằng một lệnh: web, worker, beat, db, redis, mailpit; healthcheck,
  volume `postgres_data` và `media`; chạy được không cần file `.env`.
- Endpoint `/healthz/` cho Docker healthcheck (kiểm tra kết nối database).
- WhiteNoise phục vụ file static ở production (nén gzip, tên file có mã băm).
- GitHub Actions: lint (ruff, mypy), test với PostgreSQL, chạy thử `docker compose`, đẩy image lên GHCR khi
  vào `main` hoặc gắn tag `v*`.
- `.dockerignore`, `.gitattributes` (file `.sh` luôn xuống dòng LF), `CHANGELOG.md`.

### Thay đổi
- `.env.example` đầy đủ biến bắt buộc; MinIO thành tuỳ chọn (`USE_S3=False` mặc định).
- Production: cookie bảo mật và chuyển hướng HTTPS cấu hình được bằng biến môi trường (mặc định vẫn bật).

## [0.9.0] — tuần 9: Frontend căn bản — 2026-12-05
### Thêm
- Wireframe 5 màn hình; CSS responsive (Flexbox, Grid, `@media`); menu thu gọn, bảng thành thẻ trên điện thoại.
- Template tag `status_badge`, `is_overdue`, `time_ago`, `nav_current`; thống kê cập nhật bằng `fetch`.

## [0.8.0] — tuần 8: Tác vụ nền và tích hợp — 2026-12-04
### Thêm
- Celery + Redis: email khi đổi trạng thái / được gán, xuất Excel chạy nền, Celery Beat nhắc ticket quá hạn.
- Cache trang thống kê, log JSON có cấu trúc.

## [0.7.0] — tuần 7: Testing và chất lượng code — 2026-12-04
### Thêm
- pytest, factory_boy, test từ tiêu chí nghiệm thu; ruff, mypy, pre-commit; coverage 94%.

## [0.6.0] — tuần 6: REST API — 2026-12-04
### Thêm
- API Category, Comment; django-filter; action `close`; Swagger sạch cảnh báo; bộ request Bruno.

## [0.5.0] — tuần 4–5: Django core, ORM nâng cao — 2026-12-04
### Thêm
- Model ticket, giao diện Django + HTMX, JWT, phân quyền; index, constraint, tối ưu truy vấn PostgreSQL.

[Chưa phát hành]: https://github.com/TranDuongHuuXuan/TicketDesk/compare/v0.10.0...HEAD
[0.10.0]: https://github.com/TranDuongHuuXuan/TicketDesk/releases/tag/v0.10.0
