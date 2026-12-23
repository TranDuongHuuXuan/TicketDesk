# Tuần 11 — Deploy và vận hành

Mục tiêu theo giáo trình: đưa TicketDesk lên server thật, có bảo mật, có giám sát, và khôi phục được khi có sự cố.

Tài liệu này mô tả phần đã làm trong repo. Những việc phải làm trên VPS (thuê máy, tên miền, chạy script) nằm ở
[04_HUONG_DAN_TREN_VPS.md](04_HUONG_DAN_TREN_VPS.md). Cách vận hành hằng ngày nằm ở [05_RUNBOOK.md](05_RUNBOOK.md).

## 1. Kiến trúc production

```
Internet ──443/80──► Nginx (trên VPS, Certbot cấp HTTPS)
                       │  chặn file ẩn, giới hạn upload 10 MB, giới hạn tần suất URL đăng nhập
                       ▼ http://127.0.0.1:8000   (Host, X-Forwarded-For, X-Forwarded-Proto)
                     web: Gunicorn + Django + WhiteNoise (static)      ┐
                     worker: Celery   ─ gửi email SMTP thật, xuất Excel  │ cùng image ghcr.io/…/ticketdesk:sha-xxxxxxx
                     beat: Celery Beat ─ nhắc ticket quá hạn 8:00        ┘
                     db: PostgreSQL 16 (volume ticketdesk_postgres_data) ─ không mở cổng
                     redis: Redis 7 (broker + cache)                     ─ không mở cổng
                                   │
Sentry ◄── lỗi 500, task lỗi       │ 2:00 sáng: backup.sh → /srv/backup/ticketdesk (+ rclone ra ngoài VPS)
UptimeRobot ──► https://…/healthz/ mỗi 5 phút
GitHub Actions ──SSH──► deploy/scripts/deploy.sh (merge vào main là tự deploy)
```

## 2. Những gì đã thêm

| Phần | File | Ghi chú |
|---|---|---|
| Settings production | `source/backend/config/settings/prod.py` | HSTS mặc định 1 giờ, `includeSubDomains`, `Referrer-Policy`, đọc số proxy tin cậy, Sentry |
| Kiểm tra trước deploy | `source/backend/config/checks.py` | `check --deploy` báo **lỗi** nếu secret là giá trị mẫu trong repo, cảnh báo nếu `SEED_DEMO=1` |
| Giới hạn đăng nhập sai | `source/backend/apps/accounts/login_limit.py` | Dùng chung cho trang web và API JWT; việc còn để ngỏ từ tuần 6 |
| Sentry | `prod.py`, `config/management/commands/sentry_check.py` | Chỉ bật khi có `SENTRY_DSN`; lệnh gửi lỗi thử |
| Healthcheck production | `source/backend/healthcheck.py` | Không import Django; gửi Host thật và `X-Forwarded-Proto` |
| Compose production | `deploy/docker-compose.prod.yml` | Kéo image từ GHCR, chỉ publish `127.0.0.1:8000`, giới hạn log |
| Biến môi trường | `deploy/production.env.example` | Mẫu `.env` cho VPS |
| Nginx | `deploy/nginx/ticketdesk.conf`, `ticketdesk-proxy.conf` | Reverse proxy, chỗ để Certbot thêm HTTPS |
| Chuẩn bị VPS | `deploy/scripts/setup-vps.sh` | User deploy, SSH key, tắt root, ufw, Docker, Nginx, Certbot, fail2ban |
| Deploy, rollback | `deploy/scripts/deploy.sh` | Backup → migrate → thay container → kiểm tra → tự rollback |
| Backup, khôi phục | `deploy/scripts/backup.sh`, `restore.sh` | pg_dump + media; giữ 14 ngày; có thể chép ra ngoài bằng rclone |
| Deploy tự động | `.github/workflows/ci.yml` (job `deploy`) | Chạy sau `publish`; tắt cho tới khi đặt `DEPLOY_ENABLED=true` |
| Image ghi phiên bản | `Dockerfile` (`ARG APP_VERSION`), job `publish` | Sentry ghi lỗi theo commit |
| Test | `apps/tickets/tests/test_week11.py` | 56 test |

## 3. Các quyết định và lý do

### 3.1 Giới hạn đăng nhập sai: đếm lần sai, không đếm mọi request

- Hai bộ đếm trong một cửa sổ 15 phút:
  - Cặp (IP, tên đăng nhập): sai 5 lần thì bị khoá. Cặp này chặn việc dò mật khẩu cho một tài khoản.
  - IP: sai 20 lần thì bị khoá. Bộ đếm này chặn kiểu thử một mật khẩu cho rất nhiều tài khoản (password spraying).
- **Không khoá theo tên đăng nhập một mình.** Nếu làm vậy, người ngoài chỉ cần gõ sai 5 lần là khoá được tài
  khoản của người khác. Test `test_other_ip_is_not_blocked` giữ quy tắc này.
- Khi đang bị chặn, ứng dụng trả 429 và không kiểm tra mật khẩu, **kể cả khi mật khẩu đúng**. Nếu không, kẻ dò vẫn
  biết được lúc nào mình đoán trúng.
- Đăng nhập đúng thì xoá bộ đếm của cặp đó. Bộ đếm theo IP giữ nguyên.
- Tên đăng nhập được đổi sang chữ thường rồi băm trước khi làm khoá cache. Vì vậy `AGENT11` và `agent11` dùng chung
  bộ đếm, và log không chứa tên đăng nhập thô.
- Khi Redis chết, ứng dụng **cho qua** và ghi log, không trả 500 ở trang đăng nhập. Đây là cùng cách xử lý với cache
  thống kê ở tuần 8.
- Nginx có thêm một lớp thứ hai: mỗi IP được tối đa 10 request/phút vào URL đăng nhập.

### 3.2 IP thật khi chạy sau Nginx

Khi chạy sau Nginx, `REMOTE_ADDR` là IP của Docker gateway. Nếu dùng nó, mọi người dùng sẽ chung một bộ đếm, và chỉ
một người gõ sai là khoá cả hệ thống. Cách xử lý:

- Nginx **ghi đè** `X-Forwarded-For` bằng `$remote_addr`, không nối thêm.
- Django tin đúng `TRUSTED_PROXY_COUNT=1` proxy và đọc phần tử cuối của header.
- Ở máy local không có proxy thì giá trị này là 0, và header bị bỏ qua. Lý do: khi không có proxy, header do client
  tự gửi, và tin vào là bị giả IP.
- DRF dùng chung giá trị này qua `NUM_PROXIES`.

### 3.3 Nginx không phục vụ `/media/` và `/static/`

Code mẫu trong giáo trình có `location /media/` và `location /static/`. TicketDesk cố ý bỏ cả hai:

- **`/media/`:** đây là file đính kèm và file Excel của từng người. Django trả file qua view có kiểm tra quyền
  (tuần 6). Nếu cho Nginx phục vụ thì ai biết đường dẫn cũng tải được, tức là quay lại lỗi IDOR đã chặn.
- **`/static/`:** file static nằm trong image và đã có WhiteNoise phục vụ, với file nén sẵn và header cache dài hạn
  (tuần 10). Nếu để Nginx phục vụ thì mỗi lần deploy phải chép static ra máy chủ.

### 3.4 Healthcheck production

Healthcheck kiểu tuần 10 gọi thẳng `http://127.0.0.1:8000/healthz/`. Trên production cách này hỏng vì hai lý do:

- `SECURE_SSL_REDIRECT=True` làm Django trả 301 sang `https://127.0.0.1`, mà trong container không có HTTPS.
- Host `127.0.0.1` không có trong `ALLOWED_HOSTS`, nên bị trả 400.

`healthcheck.py` gửi request giống hệt Nginx gửi: Host là tên miền đầu tiên trong `DJANGO_ALLOWED_HOSTS`, kèm
`X-Forwarded-Proto: https`. File này không import Django, vì nó chạy mỗi 15 giây.

### 3.5 Deploy: migrate trước, rồi mới thay container

Thứ tự trong `deploy.sh`:

1. Pull image mới. Bản cũ vẫn đang phục vụ người dùng.
2. **Backup.**
3. `migrate` bằng image mới, trong một container tạm.
4. Thay container và đợi healthcheck báo healthy.
5. Gọi `https://<tên-miền>/healthz/` từ ngoài vào.

Nếu bước 4 hoặc 5 lỗi, script tự chạy lại bản trước. Rollback **chỉ đổi code, không đảo ngược migration**. Vì vậy
migration phải tương thích ngược: muốn xoá một cột thì phải deploy 2 lần (câu 3 trong
[03_CAU_HOI_KIEM_TRA.md](03_CAU_HOI_KIEM_TRA.md)). Bản sao lưu ở bước 2 là đường lui khi migration làm hỏng dữ liệu.

Deploy theo tag commit (`sha-abc1234`), không theo `latest`. Như vậy luôn biết đang chạy bản nào, và rollback về
đúng bản trước đó.

### 3.6 Backup

- **Database:** dùng `pg_dump -Fc`. Script ghi ra file `.part`, kiểm tra bằng `pg_restore --list` rồi mới đổi tên.
  Nhờ vậy backup dở dang (hết ổ đĩa, bị ngắt giữa chừng) không bị tính là backup tốt.
- **File đính kèm và Excel:** nén volume `media`. Chỉ backup database là chưa đủ, vì file đính kèm sẽ mất.
- `umask 077`: chỉ chủ sở hữu đọc được file. Giữ 14 ngày.
- Nếu khai báo `RCLONE_REMOTE`, script chép thêm backup ra ngoài VPS. VPS hỏng hẳn thì bản backup nằm trên chính VPS
  đó cũng mất theo.
- `restore.sh` dừng web, worker và beat trước khi khôi phục, chạy `pg_restore --single-transaction` (lỗi giữa chừng
  thì dữ liệu cũ còn nguyên), và lỗi ở bất kỳ bước nào cũng chạy lại ứng dụng.

### 3.7 Bảo mật VPS

- `setup-vps.sh` đặt cấu hình SSH vào `/etc/ssh/sshd_config.d/00-ticketdesk-hardening.conf`. Tên bắt đầu bằng `00-`
  là có lý do: sshd lấy giá trị **gặp đầu tiên**, mà trên nhiều VPS, file `50-cloud-init.conf` đặt
  `PasswordAuthentication yes`. Nếu đặt tên `99-…` thì cấu hình tắt mật khẩu không có tác dụng.
- Script chạy `sshd -t` trước khi restart, để file cấu hình sai không làm mất SSH.
- **Docker bỏ qua ufw:** cổng publish ra `0.0.0.0` vẫn mở ra Internet dù ufw chặn. Vì vậy compose production chỉ
  publish `127.0.0.1:8000`, còn db và redis không publish gì. Test `test_only_web_publishes_and_only_on_localhost`
  giữ quy tắc này.

### 3.8 HSTS và check `security.W021`

`SECURE_HSTS_SECONDS` để mặc định 3600 (1 giờ) như giáo trình. Khi site chạy ổn 1–2 tuần thì tăng lên 1 năm. Lý do
tăng dần: HSTS đã gửi thì không rút lại được.

`check --deploy` còn một cảnh báo là `security.W021` (HSTS preload), và tôi tắt nó trong `SILENCED_SYSTEM_CHECKS`.
Preload đưa tên miền vào danh sách cứng trong trình duyệt. Nó cần `max-age` ít nhất 1 năm, phải đăng ký với
hstspreload.org, và gần như không gỡ ra được. Như vậy không hợp với tên miền thực tập hay portfolio.

### 3.9 Sentry

- Chỉ bật khi có `SENTRY_DSN`. Máy local và CI không gửi gì.
- Không gửi thông tin người dùng (id, email, IP) và nội dung form/JSON. Lúc đăng nhập, nội dung form có mật khẩu.
  Bản `sentry-sdk` 3.x đã đổi `send_default_pii` thành `data_collection`, nên dùng
  `data_collection={"user_info": False, "http_bodies": []}`.
- `release` là commit của image, do CI truyền vào lúc build. Nhờ vậy nhìn trên Sentry biết lỗi bắt đầu từ bản nào.
- Kiểm tra bằng lệnh `manage.py sentry_check`, không làm một URL cố ý gây lỗi. URL đó ai cũng gọi được, sẽ làm đầy
  Sentry.

### 3.10 Deploy tự động trong CI

Job `deploy` chạy sau `publish`, chỉ trên `main`, và chỉ khi biến repo `DEPLOY_ENABLED=true`. Trước khi có VPS, CI
không báo đỏ.

- Khoá của VPS được lưu sẵn trong secret `VPS_KNOWN_HOSTS` (lấy bằng `ssh-keyscan`), không dùng
  `StrictHostKeyChecking=no`, để chống giả mạo máy chủ.
- `concurrency: deploy-production` với `cancel-in-progress: false`: hai lần deploy không bao giờ chạy chồng lên nhau.
- Workflow trước đây huỷ lần chạy cũ khi có commit mới trên mọi nhánh. Giờ riêng `main` thì **không huỷ**, vì huỷ
  giữa lúc đang deploy có thể để VPS ở trạng thái dở dang.

## 4. Lỗi gặp trong tuần và cách sửa

| Lỗi | Phát hiện nhờ | Sửa |
|---|---|---|
| API đăng nhập sai 5 lần vẫn đăng nhập được | Test `test_429_after_limit` | simplejwt báo sai mật khẩu bằng **exception** (DRF đổi thành 401), không trả response 401. Code kiểm tra `response.status_code` không bao giờ chạy. Đổi sang bắt `AuthenticationFailed` |
| Trang đăng nhập bị chặn trả 500 | Test web | Khi bị chặn phải dùng form **không gắn** dữ liệu POST: gắn vào thì `form.errors` sẽ gọi `authenticate()`, tức vẫn kiểm tra mật khẩu. Form chưa gắn dữ liệu thì không gọi được `add_error`, nên thông báo được truyền qua context |
| Healthcheck tuần 10 sẽ hỏng trên production | Đọc lại cấu hình trước khi deploy | Thêm `healthcheck.py` (mục 3.4) |
| `sentry_sdk.init()` không nhận `send_default_pii` | mypy | Bản 3.x dùng `data_collection` |
| `restore.sh` lỗi giữa chừng để lại site **tắt** | Diễn tập trên máy local | Thêm `trap ... ERR` để luôn chạy lại ứng dụng. Lỗi lần đó do đường dẫn Git Bash trên Windows; trên Linux không gặp nhưng vẫn sửa cho chạy được ở cả hai |
| Deploy trên `main` có thể bị huỷ giữa chừng | Đọc lại `concurrency` của workflow | Không huỷ lần chạy trên `main` |
| Cấu hình SSH tắt mật khẩu không có tác dụng trên VPS dùng cloud-init | Đọc tài liệu sshd (giá trị đầu tiên thắng) | Đặt tên file `00-…` |

## 5. GitGuardian báo 7 "secret" trong PR #11

Đã kiểm tra từng chỗ: tất cả đều là **giá trị giả**, không có secret thật nào bị lộ.

- `.github/workflows/ci.yml`, `scripts/ci-local.sh`: mật khẩu `postgres` của database tạm trong CI, và
  `DJANGO_SECRET_KEY=ci-only-not-a-real-secret-key…`.
- `.env.example`: placeholder `thay-bang-chuoi-ngau-nhien…`, `thay-mat-khau`.
- `docker-compose.yml`: placeholder MinIO và giá trị mặc định cho máy local.

Việc cần làm: trên dashboard GitGuardian, đánh dấu 7 incident là *False positive*. Để các giá trị mẫu này không bao
giờ lên production, tuần này đã thêm check `ticketdesk.E001`: `check --deploy` báo lỗi nếu `DJANGO_SECRET_KEY` chứa
chuỗi mẫu của repo.

## 6. Kiểm thử

| | Kết quả |
|---|---|
| pytest | 311 đạt (+56 test tuần 11), 4 xfail như cũ |
| coverage | 95% |
| ruff / ruff format / mypy | sạch |
| `check --deploy` với cấu hình production | `no issues (1 silenced)` |
| Diễn tập compose production trên máy local | deploy, HTTPS redirect, header bảo mật, giới hạn đăng nhập, backup → xoá → khôi phục (13 giây), tự rollback khi deploy bản lỗi, `nginx -t` |

Log diễn tập: [minh-chung/01-dien-tap-tren-may-local.txt](minh-chung/01-dien-tap-tren-may-local.txt).
