# Changelog

Ghi lại thay đổi đáng chú ý của TicketDesk. Định dạng theo [Keep a Changelog](https://keepachangelog.com/vi/1.1.0/),
đánh số phiên bản theo [Semantic Versioning](https://semver.org/lang/vi/). Mỗi tuần thực tập là một phiên bản
`0.<tuần>.0`; bản `1.0.0` dành cho buổi bảo vệ (tuần 12).

## [Chưa phát hành]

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
