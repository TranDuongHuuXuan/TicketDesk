# TicketDesk

[![CI](https://github.com/TranDuongHuuXuan/TicketDesk/actions/workflows/ci.yml/badge.svg)](https://github.com/TranDuongHuuXuan/TicketDesk/actions/workflows/ci.yml)

Helpdesk nội bộ: nhân viên các phòng ban gửi yêu cầu hỗ trợ, nhân viên IT xử lý, quản lý theo dõi.
Dự án capstone thực tập Python/Django tại Rainscales.

- Django 5.2, PostgreSQL 16 (chạy bằng Docker)
- Giao diện: Django template + HTMX, đăng nhập bằng session (xem `docs/adr/003-giao-dien-django-htmx.md`)
- REST API (DRF + JWT) ở `/api/`, Swagger ở `/api/docs/`, dùng để tích hợp và kiểm thử
- Không có đăng ký công khai: admin cấp tài khoản ở `/accounts/users/`

## Chạy nhanh bằng Docker (một lệnh)

Cần Docker Desktop (hoặc Docker Engine + Compose v2). Không cần cài Python, không cần file `.env`.

```bash
git clone https://github.com/TranDuongHuuXuan/TicketDesk.git
cd TicketDesk
docker compose up -d --build
```

| Địa chỉ | Nội dung |
|---|---|
| http://localhost:8000 | Ứng dụng (tài khoản mẫu `manager` / `Demo@12345`, xem thêm ở trang đăng nhập) |
| http://localhost:8000/api/docs/ | Swagger |
| http://localhost:8025 | Mailpit — email ứng dụng gửi ra |
| http://localhost:8000/healthz/ | Kiểm tra sức khoẻ (Docker healthcheck) |

Hệ thống gồm `web` (Gunicorn), `worker` + `beat` (Celery), `db` (PostgreSQL 16), `redis`, `mailpit`.
Web tự chạy `migrate` và tạo tài khoản mẫu khi khởi động (`SEED_DEMO=1`, chỉ dành cho máy local / demo).
Dừng: `docker compose down` (giữ dữ liệu) · xoá cả dữ liệu: `docker compose down -v`.

Image cũng có trên GitHub Container Registry sau khi CI chạy trên `main`:
`docker pull ghcr.io/tranduonghuuxuan/ticketdesk:latest`.

## Chạy backend (Windows / PowerShell)

```powershell
# 1. PostgreSQL bằng Docker (từ thư mục gốc dự án, cần file .env)
docker compose up -d db

# 2. Môi trường Python
cd source/backend
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# 3. Database + dữ liệu mẫu
python manage.py migrate
python manage.py seed_demo                    # admin / manager / agent1 / customer1 ... mật khẩu Demo@12345
python manage.py seed_tickets --count 10000   # (tuỳ chọn) dữ liệu lớn để đo hiệu năng

# 4. Chạy server
python manage.py runserver
```

Mở http://127.0.0.1:8000/ và đăng nhập bằng một tài khoản mẫu. Thanh django-debug-toolbar hiện ở bên phải
(chỉ trong môi trường dev) để xem số query SQL của từng trang.

## Tác vụ nền (tuần 8)

Cần Redis (broker + cache) và Mailpit (SMTP giả để xem email):

```powershell
docker compose up -d redis mailpit          # Mailpit: http://localhost:8025
cd source/backend
venv\Scripts\celery -A config worker -l info --pool=solo   # terminal 1 (Windows: --pool=solo)
venv\Scripts\celery -A config beat -l info                 # terminal 2: nhắc ticket quá hạn 8:00 mỗi ngày
```

Đổi trạng thái / gán ticket → email gửi nền; danh sách ticket có nút **Xuất Excel** (trang `/tickets/exports/`,
API `/api/exports/`); trang thống kê được cache trong Redis.

## Settings

| Module | Dùng khi |
|---|---|
| `config.settings.dev` | Mặc định của `manage.py`: DEBUG, debug-toolbar |
| `config.settings.prod` | Mặc định của `wsgi.py`/`asgi.py`: DEBUG=False, bắt buộc `DJANGO_ALLOWED_HOSTS` |

Biến môi trường đọc từ `source/backend/.env` (hoặc `.env` ở thư mục gốc): `DJANGO_SECRET_KEY`,
`DJANGO_DEBUG`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`.

## Lệnh quản trị

| Lệnh | Mục đích |
|---|---|
| `python manage.py seed_demo` | Tài khoản demo theo vai trò + vài ticket (chạy lại không trùng) |
| `python manage.py seed_tickets --count 10000 [--clear]` | Nạp nhiều ticket/bình luận bằng `bulk_create` |
| `python manage.py measure_queries [--explain]` | Đo số query/thời gian trước–sau tối ưu, EXPLAIN ANALYZE |
| `python manage.py measure_stats_cache [--runs 20]` | Đo thời gian trang thống kê khi không có / có cache |
| `python -m pytest` | Chạy toàn bộ test (cần PostgreSQL đang chạy; cài trước `pip install -r requirements-dev.txt`) |
| `python -m pytest --cov --cov-report=term-missing` | Chạy test kèm đo coverage |
| `ruff check . && ruff format --check . && mypy .` | Kiểm tra lint, format, kiểu |
| `scripts/ci-local.sh` (chạy trong Docker, xem đầu file) | Chạy các bước CI (lint + test) trên Linux trước khi push |

## Tài liệu

- Tuần 02–03: `docs/` (yêu cầu, user story, thiết kế database, đặc tả API)
- Tuần 04: `docs/week-04/` (custom user + JWT, ticket REST API, giao diện Django + HTMX)
- Tuần 05: `docs/week-05/` (ORM nâng cao + PostgreSQL, báo cáo tối ưu truy vấn)
- Tuần 06: `docs/week-06/` (REST API với DRF + django-filter, kiểm tra bảo mật, đối chiếu đặc tả, câu hỏi kiểm tra);
  bộ request Bruno ở `docs/week-06/Minh chứng/` (mở bằng Bruno, chọn môi trường `local`)
- Tuần 07: `docs/week-07/` (pytest + factory_boy, test từ tiêu chí nghiệm thu, coverage, ruff, mypy,
  pre-commit, code review, câu hỏi kiểm tra)
- Tuần 08: `docs/week-08/` (Celery + Redis, email thông báo, xuất Excel chạy nền, Celery Beat, cache, logging;
  minh chứng ảnh chụp ở `docs/week-08/minh-chung/`)
- Tuần 09: `docs/week-09/` (wireframe, CSS responsive, HTMX, template tag, fetch; minh chứng trước / sau trên
  điện thoại ở `docs/week-09/minh-chung/`)
- Tuần 10: `docs/week-10/` (Dockerfile, docker compose toàn hệ thống, GitHub Actions CI, GHCR; minh chứng ở
  `docs/week-10/minh-chung/`) · lịch sử phiên bản: `CHANGELOG.md`
- Tuần 11: `docs/week-11/` (deploy lên VPS: Nginx, HTTPS, deploy tự động, Sentry, backup / khôi phục, giới hạn
  đăng nhập sai; runbook ở `docs/week-11/05_RUNBOOK.md`) · file chạy trên server: `deploy/`
- Báo cáo tuần: `docs/internship/weekly-reports/`

## File storage (local or MinIO)

Attachments are stored locally by default (`USE_S3=False`, under `source/backend/media/`). Set `USE_S3=True` and the `AWS_*` variables from `.env.example` to use the existing Kidspeak MinIO service. TicketDesk uses its own private `ticketdesk-media` bucket and dedicated `ticketdesk-app` credential; it does not access `kidspeak-media`.

Install backend dependencies from `source/backend`:

```powershell
python -m pip install -r requirements.txt
```

Create the external Docker network only if it does not already exist. Put the existing MinIO root credentials and a newly generated, distinct `TICKETDESK_MINIO_SECRET` in the ignored project-root `.env.docker` file. Run the one-shot bucket initializer from the project root:

```powershell
docker network create kidspeak-net
docker compose --env-file .env.docker --profile storage-init run --rm media-init-ticketdesk
```

If Docker reports that the network already exists, continue with the second command. The initializer is separate from default Compose services and creates only the TicketDesk bucket, user, and scoped policy. The app credential can operate only on `ticketdesk-media`.

This repository currently runs Django on Windows and Compose contains PostgreSQL, not Django web/worker containers. For host-run Django, set both `AWS_S3_ENDPOINT_URL=http://localhost:9000` and `AWS_S3_PUBLIC_ENDPOINT_URL=http://localhost:9000` in the ignored environment file loaded by Django (`.env` or `source/backend/.env`). If Django later runs in a container on `kidspeak-net`, set the private endpoint to `http://media:9000`; keep the public endpoint reachable by the browser. Private bucket links are presigned and expire after `AWS_QUERYSTRING_EXPIRE` seconds (default 3600).

When `USE_S3=True`, Django does not serve local `/media/` files and does not need a `media_data` volume. When `USE_S3=False`, local uploads are under `source/backend/media/`. Back up the bucket with MinIO Client after configuring an alias, for example:

```powershell
mc mirror myminio/ticketdesk-media D:/backup/ticketdesk-media
```

Attachments are limited to 5 MB. Allowed formats are PNG/JPG/JPEG/WebP, MP3/WAV/OGG, PDF, and DOCX. The API is `POST`/`GET /api/tickets/{ticket_id}/attachments/`; the ticket creator, its assigned support agent, and managers can both upload and list. Pillow verifies image uploads. The `Attachment` table is created by migration `tickets.0002_attachment`.

