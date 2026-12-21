# Tuần 10 — Docker và CI/CD

Mục tiêu tuần: đóng gói ứng dụng để chạy giống nhau ở mọi nơi; tự động kiểm tra mọi thay đổi.

| Việc | Đầu tuần | Sau tuần 10 |
|---|---|---|
| Image ứng dụng | Không có; Django, Celery chạy trực tiếp trên Windows | `Dockerfile` nhiều stage, user thường, Gunicorn |
| Docker Compose | `db`, `redis`, `mailpit` | Thêm `web`, `worker`, `beat`; healthcheck; volume `media` dùng chung |
| Chạy trên máy khác | Cần Python, venv, `.env`, chạy 4 lệnh ở 3 terminal | **`docker compose up -d --build`**, không cần `.env` |
| Static ở production | Không phục vụ được khi `DEBUG=False` | WhiteNoise: nén gzip, tên file có mã băm |
| `.env.example` | Thiếu biến bắt buộc, mặc định `USE_S3=True` | Đủ biến, MinIO tuỳ chọn, hướng dẫn ký tự `$` |
| CI | Không có | GitHub Actions: lint → test (PostgreSQL) → chạy thử compose → đẩy image GHCR |
| Phát hành | Không có | `CHANGELOG.md`, tag image theo commit và phiên bản |
| Test | 236 đạt | 255 đạt (+19 test tuần 10), coverage 95% |

Minh chứng: [02_MINH_CHUNG.md](02_MINH_CHUNG.md) · việc cần làm trên GitHub: [04_HUONG_DAN_GITHUB.md](04_HUONG_DAN_GITHUB.md).

## 1. Dockerfile nhiều stage

[`source/backend/Dockerfile`](../../source/backend/Dockerfile):

```dockerfile
FROM python:3.11-slim AS base            # cùng Python 3.11 với máy dev
FROM base AS builder
RUN python -m venv /opt/venv
COPY requirements.txt .                  # chép trước code → đổi code không cài lại thư viện
RUN pip install -r requirements.txt
FROM base AS runtime
RUN useradd --create-home --uid 1000 app
COPY --from=builder /opt/venv /opt/venv  # chỉ lấy thư viện đã cài
COPY --chown=app:app . .
RUN … python manage.py collectstatic --noinput
USER app                                 # không chạy bằng root
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", …]
```

- Giáo trình dùng `uv` + `uv.lock`; dự án dùng `pip` + `requirements.txt` (đã ghim phiên bản) từ tuần 4, nên em
  giữ `pip` — cùng nguyên tắc: thư viện khai báo đầy đủ, cài lại được y hệt.
- Kết quả: image 520 MB, chạy bằng `uid=1000(app)`, không có `gcc`. Build lần đầu 1 phút 13 giây; đổi code rồi
  build lại 12,5 giây vì lớp `pip install` lấy từ cache.
- [`docker-entrypoint.sh`](../../source/backend/docker-entrypoint.sh): `RUN_MIGRATIONS=1` thì `migrate`,
  `SEED_DEMO=1` thì tạo tài khoản mẫu, rồi `exec` lệnh chính (Gunicorn / Celery nhận tín hiệu dừng trực tiếp).
- [`.dockerignore`](../../source/backend/.dockerignore): không đưa `venv/`, `.env`, `media/`, cache vào image.
- [`.gitattributes`](../../.gitattributes): file `.sh` luôn xuống dòng LF — clone trên Windows mà bị đổi thành CRLF
  thì container Linux báo "not found" khi chạy script.

## 2. Docker Compose: toàn hệ thống

[`docker-compose.yml`](../../docker-compose.yml) — một image, ba vai trò:

| Service | Lệnh | Đợi | Ghi chú |
|---|---|---|---|
| `web` | Gunicorn :8000 | `db`, `redis` **healthy** | Build image; `RUN_MIGRATIONS=1`; healthcheck gọi `/healthz/` |
| `worker` | `celery worker --concurrency 2` | `web` **healthy** | Đợi web migrate xong mới nhận task |
| `beat` | `celery beat` | `web` **healthy** | Nhắc ticket quá hạn 8:00 |
| `db` | PostgreSQL 16 | — | Volume `postgres_data`; healthcheck `pg_isready` |
| `redis` | Redis 7 | — | Broker (db 0) + cache (db 1) |
| `mailpit` | SMTP giả :1025, web :8025 | — | Xem email ứng dụng gửi |

- Container gọi nhau bằng **tên service** (`POSTGRES_HOST=db`, `REDIS_URL=redis://redis:6379`), không phải
  `localhost`.
- Volume `media` gắn vào cả `web` và `worker`: worker ghi file Excel, web đọc file đó để cho người dùng tải.
- Mọi biến có giá trị mặc định (`${POSTGRES_PASSWORD:-ticketdesk}`) nên **không cần `.env`**; có `.env` thì dùng.
- `/healthz/` ([`config/health.py`](../../source/backend/config/health.py)): `SELECT 1` vào database; trả 503 khi
  database không kết nối được.
- Service MinIO cũ đặt trong profile `storage-init`: em làm thí nghiệm xác nhận Compose **không** đòi mạng ngoài
  `kidspeak-net` khi profile đó không bật, nên máy khác chạy được.

### Lỗi gặp khi làm

| Lỗi | Nguyên nhân | Cách sửa |
|---|---|---|
| `additional privileges requested: --allow=fs.read=…Dockerfile` | 3 service cùng `build`, Compose (bake) xin thêm quyền | Chỉ `web` build; `worker`, `beat` dùng `image: ticketdesk:local` + `pull_policy: never` |
| `"x2p" variable is not set` | `DJANGO_SECRET_KEY` trong `.env` có ký tự `$`, Compose hiểu `$x2p` là biến → container nhận secret khác | Ghi chú trong `.env.example`: viết `$$` hoặc đặt trong nháy đơn |
| Không đăng nhập được qua `http://localhost` | `prod.py` bắt buộc cookie HTTPS | `DJANGO_SECURE_COOKIES`, `DJANGO_SECURE_SSL_REDIRECT` đọc từ biến môi trường, mặc định vẫn bật; compose local tắt |
| CSS không hiện khi `DEBUG=False` | Django không phục vụ static ở production | WhiteNoise (chỉ bật trong `prod.py`) |
| 144 cảnh báo "No directory at staticfiles" khi chạy test | WhiteNoise bật ở mọi môi trường, dev/test chưa `collectstatic` | Chuyển middleware sang `prod.py` |
| Cảnh báo `InsecureKeyLengthWarning` khi chạy thử CI trên Linux | Secret mẫu ngắn hơn 32 byte (JWT HS256) | Đổi secret mẫu của CI và compose ≥ 32 ký tự |

## 3. Biến môi trường, secret, 12-factor

| Nguyên tắc 12-factor | TicketDesk |
|---|---|
| Cấu hình từ biến môi trường | `django-environ`; secret, DB, Redis, email đều đọc từ env; `.env` không commit |
| Khai báo đủ thư viện | `requirements.txt` ghim phiên bản; image cài đúng file đó |
| Không giữ trạng thái trong tiến trình | File upload / Excel ở volume `media` (hoặc S3); session trong DB; cache trong Redis |
| Log ra stdout | Gunicorn `--access-logfile -`, log JSON của ứng dụng, Celery đều ra stdout → `docker compose logs` |
| Dev ≈ production | Cùng image cho web / worker / beat; compose chạy `config.settings.prod` |

## 4. GitHub Actions

[`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) chạy cho **mọi pull request** và mỗi lần push:

```
lint ─┐
      ├─► compose ─► publish (chỉ main / tag v*)
test ─┘
```

| Job | Làm gì |
|---|---|
| `lint` | `ruff check`, `ruff format --check`, `mypy` |
| `test` | PostgreSQL 16 làm service container; `makemigrations --check`; `pytest --cov`; lưu `coverage.xml` |
| `compose` | `docker compose up -d --build --wait` **không có `.env`** (giống máy sạch), gọi `/healthz/`, trang đăng nhập, schema API |
| `publish` | Đăng nhập GHCR bằng `GITHUB_TOKEN`, build và đẩy `ghcr.io/<owner>/ticketdesk` |

Tag image: `sha-<commit>` (luôn có, rollback chính xác), `0.10.0` và `0.10` khi gắn tag `v0.10.0`, `latest` khi vào
`main`. Không bao giờ chỉ có `latest`.

Trước khi push, em **chạy thử các bước CI trên Linux** ngay trên máy bằng
[`scripts/ci-local.sh`](../../scripts/ci-local.sh) (container `python:3.11` cài thư viện từ đầu + container
`postgres:16`; lệnh chạy ghi ở đầu file). Lần đầu bắt được 1 lỗi ruff (dòng chú thích dài) và 9 cảnh báo JWT chỉ xuất hiện trên
Linux; sửa xong thì cả 5 bước xanh, 0 cảnh báo.

## 5. Phát hành

- [`CHANGELOG.md`](../../CHANGELOG.md) theo Keep a Changelog, mỗi tuần một phiên bản `0.<tuần>.0`.
- Sau khi merge: gắn tag `v0.10.0` → CI đẩy image `ghcr.io/…/ticketdesk:0.10.0` (hướng dẫn ở
  [04_HUONG_DAN_GITHUB.md](04_HUONG_DAN_GITHUB.md)).

## 6. Kiểm thử

19 test mới trong `apps/tickets/tests/test_week10.py`: `/healthz/` (200 và 503), settings production (mặc định
bảo mật, tắt HTTPS được bằng biến môi trường, WhiteNoise đứng ngay sau SecurityMiddleware), Dockerfile (nhiều stage,
không root, chép requirements trước code), `.dockerignore`, entrypoint xuống dòng LF, compose (đủ 6 service, thứ tự
khởi động, volume, tên service), workflow CI (chạy cho PR, thứ tự job, Postgres thật, không chỉ tag `latest`).

```
python -m pytest
255 passed, 4 xfailed
```
