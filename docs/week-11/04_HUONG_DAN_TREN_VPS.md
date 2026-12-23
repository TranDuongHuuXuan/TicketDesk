# Tuần 11 — Việc làm trên VPS (từng bước)

Phần trong repo đã xong, xem [01_DEPLOY_VA_VAN_HANH.md](01_DEPLOY_VA_VAN_HANH.md). File này liệt kê những việc
**chỉ làm được khi có VPS và tên miền**, theo đúng thứ tự. Mỗi bước có ảnh cần chụp làm minh chứng (lưu vào
`docs/week-11/minh-chung/`).

Trong hướng dẫn: `<ip>` là IP của VPS, `<domain>` là tên miền cho TicketDesk (ví dụ `ticketdesk.tenban.com`).

## 0. Việc tồn từ tuần 10 (trên GitHub)

1. Settings → Branches: bảo vệ `main`. Bật "Require a pull request" và "Require status checks" (`lint`, `test`,
   `compose`).
2. Gắn tag phiên bản: `git tag v0.10.0 b066d9b && git push origin v0.10.0`.
3. GitGuardian: đánh dấu 7 incident của PR #11 là *False positive* (lý do ở
   [01_DEPLOY_VA_VAN_HANH.md, mục 5](01_DEPLOY_VA_VAN_HANH.md#5-gitguardian-báo-7-secret-trong-pr-11)).

## 1. Thuê VPS và trỏ tên miền

1. VPS chạy **Ubuntu 24.04**, tối thiểu **2 GB RAM** (TicketDesk chạy 5 container). Khi tạo máy, chọn đăng nhập bằng
   **SSH key**: dán nội dung file `~/.ssh/id_ed25519.pub` của bạn. Chưa có key thì tạo bằng
   `ssh-keygen -t ed25519`.
2. Vào trang quản lý tên miền, tạo bản ghi DNS **A**: `<domain>` → `<ip>`. Kiểm tra bằng `nslookup <domain>`; thường
   mất vài phút đến 1 giờ.

## 2. Bảo mật VPS (Thứ 2)

```bash
# trên máy bạn, từ thư mục repo
scp deploy/scripts/setup-vps.sh root@<ip>:/root/
ssh root@<ip> 'bash /root/setup-vps.sh'
```

Script hỏi mật khẩu cho user `deploy`. Mật khẩu này chỉ dùng khi chạy `sudo`, không dùng để SSH.

**Trước khi đóng phiên root**, mở một terminal MỚI và kiểm tra:

```bash
ssh deploy@<ip>          # phải vào được
ssh root@<ip>            # phải bị từ chối: Permission denied
```

📸 **Ảnh 02**: hai lệnh trên, cùng với `sudo ufw status verbose` (chỉ mở 22, 80, 443).

## 3. Lấy code và tạo `.env` (Thứ 3)

```bash
ssh deploy@<ip>
git clone https://github.com/TranDuongHuuXuan/TicketDesk.git /srv/ticketdesk
cd /srv/ticketdesk/deploy
cp production.env.example .env && chmod 600 .env
python3 -c "import secrets; print(secrets.token_urlsafe(50))"   # → DJANGO_SECRET_KEY
python3 -c "import secrets; print(secrets.token_urlsafe(24))"   # → POSTGRES_PASSWORD
nano .env        # thay mọi <...>: tên miền, secret, mật khẩu DB, SMTP
```

**Email thật (SMTP):** nếu dùng Gmail, bật xác minh 2 bước rồi tạo *App password* và điền vào `EMAIL_HOST_PASSWORD`.
Có thể dùng Brevo hoặc Mailjet thay Gmail, cả hai đều có gói miễn phí.

**Image trên GHCR:** package mặc định là private. Chọn một trong hai cách:

- GitHub → Packages → `ticketdesk` → Package settings → *Change visibility* → Public (đơn giản nhất, vì repo đã
  public);
- hoặc đăng nhập trên VPS bằng một Personal Access Token chỉ có quyền `read:packages`:
  `echo <token> | docker login ghcr.io -u <github-user> --password-stdin`.

## 4. Deploy lần đầu

```bash
cd /srv/ticketdesk
deploy/scripts/deploy.sh latest            # hoặc sha-xxxxxxx của commit mới nhất trên main
cd deploy
docker compose -f docker-compose.prod.yml exec web python manage.py check --deploy
docker compose -f docker-compose.prod.yml exec web python manage.py createsuperuser
```

Lúc này site đang chạy ở `127.0.0.1:8000` nhưng chưa ra Internet, vì còn thiếu Nginx. Bước 5 của `deploy.sh` có thể
báo lỗi do `SITE_URL` chưa có HTTPS. Nếu vậy, tạm để trống `SITE_URL` trong `.env`, chạy lại, rồi điền lại sau bước 5.

📸 **Ảnh 03**: `check --deploy` báo `System check identified no issues (1 silenced)`.

## 5. Nginx và HTTPS

```bash
cd /srv/ticketdesk
sudo cp deploy/nginx/ticketdesk-proxy.conf /etc/nginx/snippets/ticketdesk-proxy.conf
sudo cp deploy/nginx/ticketdesk.conf /etc/nginx/sites-available/ticketdesk
sudo sed -i 's/ticketdesk.example.com/<domain>/g' /etc/nginx/sites-available/ticketdesk
sudo ln -s /etc/nginx/sites-available/ticketdesk /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d <domain>           # nhập email, đồng ý điều khoản, chọn chuyển hướng HTTP → HTTPS
sudo certbot renew --dry-run               # kiểm tra tự gia hạn
```

Sau đó điền lại `SITE_URL=https://<domain>` trong `.env` nếu đã để trống ở bước 4, rồi chạy lại
`deploy/scripts/deploy.sh latest`.

Kiểm tra:

```bash
curl -I http://<domain>/healthz/           # 301 → https://
curl -s https://<domain>/healthz/          # {"status": "ok", "database": "ok"}
curl -sI https://<domain>/accounts/login/ | grep -i strict-transport
```

📸 **Ảnh 04**: trình duyệt mở `https://<domain>` (có ổ khoá) và trang đăng nhập.
📸 **Ảnh 05**: kết quả kiểm tra tại [SSL Labs](https://www.ssllabs.com/ssltest/) (mục tiêu hạng A).
📸 **Ảnh 06**: ba lệnh `curl` ở trên.

## 6. Deploy tự động từ GitHub Actions (Thứ 4)

Trên máy bạn, tạo một SSH key **riêng** cho CI. Không dùng key cá nhân, để khi cần thì thu hồi được mà không ảnh
hưởng gì khác.

```bash
ssh-keygen -t ed25519 -f ticketdesk-ci -N "" -C "github-actions-ticketdesk"
ssh-copy-id -i ticketdesk-ci.pub deploy@<ip>
ssh-keyscan -H <ip>                         # copy toàn bộ output
```

Vào GitHub → Settings → Secrets and variables → Actions:

| Loại | Tên | Giá trị |
|---|---|---|
| Secret | `VPS_HOST` | `<ip>` |
| Secret | `VPS_USER` | `deploy` |
| Secret | `VPS_SSH_KEY` | nội dung file `ticketdesk-ci` (private key) |
| Secret | `VPS_KNOWN_HOSTS` | output của `ssh-keyscan` |
| Variable | `SITE_URL` | `https://<domain>` |
| Variable | `DEPLOY_ENABLED` | `true` |

Xoá file `ticketdesk-ci` trên máy sau khi đã dán vào GitHub.

Thử: tạo một PR nhỏ (ví dụ sửa README), merge vào `main`, rồi xem job `deploy` chạy.

📸 **Ảnh 07**: tab Actions, cả 5 job xanh (lint → test → compose → publish → deploy).
📸 **Ảnh 08**: trên VPS, `cat /srv/ticketdesk/deploy/.deploy-state/history.log` có dòng `OK sha-…` trùng commit
vừa merge.

## 7. Giám sát (Thứ 5)

**Sentry**

1. Đăng ký [sentry.io](https://sentry.io), gói Developer miễn phí. Tạo project loại **Django** và copy DSN.
2. Điền `SENTRY_DSN=` trong `.env`, rồi chạy `deploy/scripts/deploy.sh <tag đang chạy>` để container nhận biến mới.
3. Gửi lỗi thử:
   `docker compose -f docker-compose.prod.yml exec web python manage.py sentry_check`.
4. Sentry → Alerts: kiểm tra rule mặc định "gửi email khi có issue mới" đang bật.

📸 **Ảnh 09**: lỗi `SentryCheckError` trên Sentry (có `release` là mã commit, `environment` là production).
📸 **Ảnh 10**: email cảnh báo Sentry gửi về.

**Uptime monitor**

[UptimeRobot](https://uptimerobot.com) (miễn phí): tạo monitor *HTTP(s)*, URL `https://<domain>/healthz/`, chu kỳ
5 phút, cảnh báo qua email. Thử: `docker compose -f docker-compose.prod.yml stop web`, đợi email báo down, rồi
`docker compose -f docker-compose.prod.yml start web`.

📸 **Ảnh 11**: dashboard UptimeRobot (Up), cùng email báo Down rồi Up.

**Đọc log**

```bash
docker compose -f docker-compose.prod.yml logs -f --tail=50 web worker
```

📸 **Ảnh 12**: log JSON của web và worker. Có thể thử đăng nhập sai 6 lần để thấy dòng `login_blocked`.

## 8. Backup tự động và diễn tập (Thứ 6)

```bash
crontab -e
# thêm dòng:
0 2 * * * /srv/ticketdesk/deploy/scripts/backup.sh >> /srv/backup/ticketdesk/backup.log 2>&1
```

Tuỳ chọn: chép backup ra ngoài VPS (Google Drive).

```bash
sudo apt install rclone && rclone config     # tạo remote tên gdrive
# thêm vào .env: RCLONE_REMOTE=gdrive:ticketdesk-backup
```

**Diễn tập** (làm giống lần đã chạy trên máy local, xem
[minh-chung/01-dien-tap-tren-may-local.txt](minh-chung/01-dien-tap-tren-may-local.txt)):

```bash
cd /srv/ticketdesk/deploy
C="docker compose -f docker-compose.prod.yml"
$C exec web python manage.py seed_tickets --count 200 --seed 11     # dữ liệu để diễn tập
./scripts/backup.sh
$C exec web python manage.py shell -c "from apps.tickets.models import Ticket; print(Ticket.objects.count())"
$C exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "TRUNCATE tickets_ticket CASCADE;"'   # sự cố
$C exec web python manage.py shell -c "from apps.tickets.models import Ticket; print(Ticket.objects.count())"
ls -t /srv/backup/ticketdesk/
./scripts/restore.sh /srv/backup/ticketdesk/db_<...>.dump /srv/backup/ticketdesk/media_<...>.tar.gz
$C exec web python manage.py shell -c "from apps.tickets.models import Ticket; print(Ticket.objects.count())"
```

Ghi số giây mà `restore.sh` in ra vào [05_RUNBOOK.md](05_RUNBOOK.md), mục "Lần diễn tập gần nhất". Sau khi diễn tập,
xoá ticket mẫu:
`$C exec web python manage.py shell -c "from apps.tickets.models import Ticket; print(Ticket.objects.filter(title__startswith='[seed]').delete())"`.

📸 **Ảnh 13**: toàn bộ quá trình: số ticket trước, sau khi xoá, sau khi khôi phục, và thời gian khôi phục.
📸 **Ảnh 14**: `crontab -l` và `ls -l /srv/backup/ticketdesk` sau một đêm (có file backup lúc 02:00).

## 9. Hoàn tất

1. Điền thông tin thật (IP, tên miền, nhà cung cấp) vào [05_RUNBOOK.md](05_RUNBOOK.md), mục 1.
2. Thêm ảnh vào bảng của [02_MINH_CHUNG.md](02_MINH_CHUNG.md).
3. Sau 1–2 tuần chạy ổn, tăng `DJANGO_SECURE_HSTS_SECONDS=31536000`.
4. Gắn tag `v0.11.0`.
