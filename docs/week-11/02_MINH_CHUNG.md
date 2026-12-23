# Tuần 11 — Minh chứng

Phần trong repo đã chạy thật ngày 22/12/2026 trên máy local (Windows 11, Docker Desktop). Compose production chạy
với tên project riêng, nên không đụng vào DB dev. Log đầy đủ:
[minh-chung/01-dien-tap-tren-may-local.txt](minh-chung/01-dien-tap-tren-may-local.txt).

Phần trên VPS **chưa làm** (chờ thuê VPS và tên miền). Cột "Minh chứng" ghi rõ ảnh cần chụp ở bước nào của
[04_HUONG_DAN_TREN_VPS.md](04_HUONG_DAN_TREN_VPS.md).

## 1. Đối chiếu yêu cầu tuần 11

| Yêu cầu (theo giáo trình) | Trong repo | Đã kiểm tra trên máy local | Trên VPS |
|---|---|---|---|
| **Thứ 2** — user deploy, SSH key, tắt root, firewall, cài Docker | [setup-vps.sh](../../deploy/scripts/setup-vps.sh) | `bash -n`; test giữ các dòng cấu hình quan trọng | Ảnh 02 (bước 2) |
| **Thứ 3** — Nginx reverse proxy, static/media | [ticketdesk.conf](../../deploy/nginx/ticketdesk.conf), [ticketdesk-proxy.conf](../../deploy/nginx/ticketdesk-proxy.conf) | `nginx -t` đạt (log mục 7); static do WhiteNoise trả 200 (mục 2) | Ảnh 04, 06 (bước 5) |
| **Thứ 3** — HTTPS với Certbot | Cấu hình có chỗ cho Certbot; `/.well-known/` không bị chặn | — (cần tên miền thật) | Ảnh 04, 05 (bước 5) |
| **Thứ 3** — settings production | [prod.py](../../source/backend/config/settings/prod.py), [checks.py](../../source/backend/config/checks.py) | `check --deploy`: `no issues (1 silenced)`; secret mẫu bị báo lỗi `ticketdesk.E001` (mục 8). HTTP → 301 HTTPS, Host lạ → 400, HSTS, cookie `Secure` (mục 2) | Ảnh 03 (bước 4) |
| **Thứ 4** — script deploy, migration an toàn | [deploy.sh](../../deploy/scripts/deploy.sh) | Deploy lần đầu 18 giây (mục 1); deploy bản lỗi → **tự rollback** (mục 5); `--rollback` bằng tay (mục 6); backup trước mỗi lần migrate | Ảnh 08 (bước 6) |
| **Thứ 4** — merge `main` là tự deploy | [ci.yml — job deploy](../../.github/workflows/ci.yml) | YAML hợp lệ, test kiểm tra điều kiện chạy, `known_hosts`, `concurrency` | Ảnh 07 (bước 6) |
| **Thứ 5** — Sentry, cảnh báo lỗi | `prod.py`, [sentry_check](../../source/backend/config/management/commands/sentry_check.py) | Image khởi động với `SENTRY_DSN`: `sentry active: True release: local-week11` (mục 7) | Ảnh 09, 10 (bước 7) |
| **Thứ 5** — health check, uptime monitor | [healthcheck.py](../../source/backend/healthcheck.py), `/healthz/` | Web `healthy` dù bật chuyển hướng HTTPS và `ALLOWED_HOSTS` thật (mục 1) | Ảnh 11 (bước 7) |
| **Thứ 5** — đọc log bằng `docker compose logs` | Log JSON (tuần 8), giới hạn kích thước log | Dòng `login_blocked` trong log web (mục 3) | Ảnh 12 (bước 7) |
| **Thứ 6** — diễn tập backup → xoá → khôi phục | [backup.sh](../../deploy/scripts/backup.sh), [restore.sh](../../deploy/scripts/restore.sh) | 500 ticket → xoá còn 0 → khôi phục đủ 500 ticket, 518 bình luận, file đính kèm; **13 giây** (mục 4) | Ảnh 13, 14 (bước 8) |
| **Thứ 6** — runbook | [05_RUNBOOK.md](05_RUNBOOK.md) | — | Điền IP, tên miền (bước 9) |
| **Thứ 6** — câu hỏi kiểm tra | [03_CAU_HOI_KIEM_TRA.md](03_CAU_HOI_KIEM_TRA.md) | 6/6 câu | — |
| Việc tồn từ tuần 6 — giới hạn đăng nhập sai | [login_limit.py](../../source/backend/apps/accounts/login_limit.py) | Sai 5 lần → 429 dù mật khẩu đúng; IP khác vẫn đăng nhập được; giả IP ở đầu X-Forwarded-For không né được (mục 3) | — |
| Checklist mentor: `DEBUG=False`, `ALLOWED_HOSTS`, `SECRET_KEY` từ env, `check --deploy` sạch, chỉ mở 22/80/443 | `prod.py` gán cứng `DEBUG=False`; secret và hosts từ `.env`; ufw trong `setup-vps.sh`; compose chỉ publish `127.0.0.1:8000` | Có (mục 2, 8) | Ảnh 02, 03 |
| Chất lượng | 56 test mới | 311 test đạt, coverage 95%, ruff / mypy sạch (mục 9) | — |

## 2. Ảnh cần chụp trên VPS

| Ảnh | Nội dung | Bước |
|---|---|---|
| 02 | `ssh deploy@` vào được, `ssh root@` bị từ chối, `ufw status` | 2 |
| 03 | `check --deploy` trên VPS | 4 |
| 04 | Trình duyệt mở `https://<domain>`, có ổ khoá | 5 |
| 05 | SSL Labs | 5 |
| 06 | `curl` http → 301, `/healthz/`, header HSTS | 5 |
| 07 | GitHub Actions 5 job xanh | 6 |
| 08 | `history.log` có tag trùng commit vừa merge | 6 |
| 09, 10 | Lỗi thử trên Sentry, email cảnh báo | 7 |
| 11 | UptimeRobot: Up, email Down/Up | 7 |
| 12 | `docker compose logs` web, worker | 7 |
| 13 | Diễn tập backup → xoá → khôi phục trên VPS | 8 |
| 14 | `crontab -l`, các file backup lúc 02:00 | 8 |
