# TicketDesk — Runbook vận hành

Tài liệu cho người trực hệ thống: gặp chuyện gì thì làm gì. Mọi lệnh chạy trên VPS bằng user `deploy`, trong thư
mục `/srv/ticketdesk/deploy`. Đặt alias cho ngắn:

```bash
cd /srv/ticketdesk/deploy
alias dc='docker compose -f docker-compose.prod.yml'
```

## 1. Thông tin hệ thống

| | |
|---|---|
| Địa chỉ | `https://<domain>` *(điền khi có VPS)* |
| Máy chủ | `<nhà cung cấp>`, Ubuntu 24.04, `<ip>`, `<RAM/CPU>` |
| Đăng nhập | `ssh deploy@<ip>` (chỉ SSH key; root và mật khẩu đã tắt) |
| Code | `/srv/ticketdesk` (git clone, nhánh `main`) |
| Secret | `/srv/ticketdesk/deploy/.env` (quyền 600, không có trong git). Bản sao: `<nơi lưu, ví dụ trình quản lý mật khẩu>` |
| Image | `ghcr.io/tranduonghuuxuan/ticketdesk:sha-<commit>` |
| Bản đang chạy | `cat .deploy-state/current_tag` · lịch sử: `.deploy-state/history.log` |
| Backup | `/srv/backup/ticketdesk` (02:00 mỗi ngày, giữ 14 ngày) `<+ rclone remote nếu có>` |
| Giám sát | Sentry `<link project>` · UptimeRobot `<link>` · cảnh báo gửi về `<email>` |
| Người phụ trách | Trần Dương Hữu Xuân · mentor: `<tên>` |

Các thành phần: Nginx (trên host, HTTPS bằng Certbot) → `web` (Gunicorn, `127.0.0.1:8000`) · `worker`, `beat`
(Celery) · `db` (PostgreSQL 16) · `redis`. Chi tiết: [01_DEPLOY_VA_VAN_HANH.md](01_DEPLOY_VA_VAN_HANH.md).

## 2. Deploy và rollback

| Việc | Lệnh |
|---|---|
| Deploy (bình thường là tự động khi merge vào `main`) | `scripts/deploy.sh sha-<commit>` |
| Quay lại bản trước | `scripts/deploy.sh --rollback` |
| Quay lại một bản cụ thể | `scripts/deploy.sh sha-<commit cũ>` (xem tag trong `.deploy-state/history.log`) |
| Đổi biến trong `.env` | sửa `.env`, rồi `scripts/deploy.sh $(cat .deploy-state/current_tag)` |

`deploy.sh` tự backup trước khi migrate, và tự rollback nếu web không healthy hoặc `/healthz/` lỗi. Rollback **không
đảo ngược migration**. Nếu migration làm hỏng dữ liệu thì khôi phục bản backup ngay trước lần deploy đó (mục 5).

## 3. Xem log và trạng thái

```bash
dc ps                                   # trạng thái + healthy
dc logs -f --tail=100 web worker        # log ứng dụng (JSON)
dc logs --since=1h web | grep '"level": "ERROR"'
dc logs web | grep login_blocked        # IP bị chặn vì đăng nhập sai
sudo tail -f /var/log/nginx/access.log /var/log/nginx/error.log
df -h / && docker system df             # ổ đĩa
free -h                                 # RAM
curl -s https://<domain>/healthz/
```

## 4. Sự cố thường gặp

### Site trả 502 Bad Gateway
Nginx không gọi được Gunicorn.
1. Chạy `dc ps`. Nếu web đang `restarting` hoặc `unhealthy`, xem `dc logs --tail=100 web`.
2. Nếu lỗi do bản vừa deploy thì chạy `scripts/deploy.sh --rollback`.
3. Nếu web chết vì hết RAM (dmesg có `Out of memory`), giảm `--workers` trong compose, hoặc nâng VPS.

### Site trả 500 (có Sentry báo)
1. Mở Sentry để xem stack trace. `release` cho biết lỗi bắt đầu từ commit nào.
2. Nếu không sửa nhanh được thì rollback, rồi sửa sau qua PR.

### Hết ổ đĩa
1. Kiểm tra bằng `df -h /`, `docker system df`, `du -sh /srv/backup/ticketdesk`.
2. Dọn image cũ: `docker image prune -a --filter "until=168h"`. `deploy.sh` cũng tự dọn image cũ hơn 7 ngày.
3. Log container đã giới hạn 5 × 10 MB mỗi service. Log Nginx do logrotate xoay vòng.
4. Giảm `BACKUP_KEEP_DAYS` nếu backup chiếm nhiều chỗ.
5. PostgreSQL hết chỗ sẽ ngừng ghi. Sau khi giải phóng ổ đĩa: `dc restart db web worker beat`.

### Redis chết
- Đăng nhập, xem và sửa ticket vẫn chạy (cache và giới hạn đăng nhập đều "cho qua"; giới hạn đăng nhập tạm không
  có tác dụng).
- Email và xuất Excel không gửi vào hàng đợi được (có log `enqueue_failed`).
- Xử lý: `dc restart redis`, rồi `dc ps` kiểm tra worker đã kết nối lại.

### Migration lỗi khi deploy
`deploy.sh` dừng ở bước 3, bản cũ **vẫn chạy**, người dùng không bị ảnh hưởng.
1. Đọc lỗi trong output của `deploy.sh`.
2. Sửa migration qua PR, merge, và để CI deploy lại.
3. Nếu migration chạy được một nửa rồi lỗi (PostgreSQL chạy mỗi migration trong transaction, nên hiếm gặp), khôi
   phục bản backup vừa tạo ở bước 2.

### Không nhận được email
1. Xem `dc logs worker | grep -i smtp`.
2. Kiểm tra `EMAIL_*` trong `.env`. Với Gmail phải dùng App password.
3. Task gửi email tự retry, nên sau khi sửa `.env` và deploy lại, email đang chờ sẽ được gửi.

### Chứng chỉ HTTPS sắp hết hạn
Certbot tự gia hạn (`systemctl list-timers | grep certbot`). Thử: `sudo certbot renew --dry-run`. Gia hạn ngay:
`sudo certbot renew && sudo systemctl reload nginx`.

### Bị dò mật khẩu
- Django tự chặn mỗi cặp (IP, tên) sau 5 lần sai, và mỗi IP sau 20 lần sai, trong 15 phút. Nginx giới hạn
  10 request/phút vào URL đăng nhập.
- Xem IP bị chặn: `dc logs web | grep login_blocked`.
- Chặn hẳn một IP: `sudo ufw insert 1 deny from <ip>`.
- Người dùng thật bị chặn nhầm: đợi 15 phút, hoặc xoá bộ đếm (cache nằm ở Redis db 1):
  `dc exec redis sh -c "redis-cli -n 1 --scan --pattern '*login-fail*' | xargs -r redis-cli -n 1 del"`.

### Lộ secret
1. Tạo `DJANGO_SECRET_KEY` mới trong `.env` (mọi người dùng sẽ bị đăng xuất, mọi JWT bị vô hiệu).
2. Đổi mật khẩu SMTP và tạo lại Sentry DSN nếu cần.
3. Deploy lại.
4. Muốn đổi mật khẩu PostgreSQL: chạy `ALTER USER` trong DB trước, rồi mới sửa `.env`.

## 5. Backup và khôi phục

```bash
scripts/backup.sh                                     # backup ngay (cron chạy 02:00 mỗi ngày)
ls -lt /srv/backup/ticketdesk | head                  # các bản backup
tail /srv/backup/ticketdesk/backup.log                # kết quả các lần chạy tự động
scripts/restore.sh /srv/backup/ticketdesk/db_<thời điểm>.dump \
                   /srv/backup/ticketdesk/media_<thời điểm>.tar.gz
```

`restore.sh` **ghi đè** toàn bộ dữ liệu: nó hỏi xác nhận, dừng web/worker/beat, khôi phục rồi chạy lại. Trước khi
khôi phục một bản cũ, nên backup trạng thái hiện tại để còn đường lui.

### Lần diễn tập gần nhất

| Ngày | Ở đâu | Dữ liệu | Kết quả | Thời gian khôi phục |
|---|---|---|---|---|
| 22/12/2026 | Máy local (compose production, project riêng) | 500 ticket, 518 bình luận, 1 file đính kèm | Đủ dữ liệu và file; web healthy | 13 giây |
| *(điền)* | VPS | | | |

Diễn tập lại mỗi tháng, và sau mỗi lần đổi cách lưu dữ liệu.

## 6. Kiểm tra định kỳ (mỗi tuần)

- [ ] `tail backup.log`: backup các đêm đều `Xong`.
- [ ] Sentry: không có issue mới chưa xử lý.
- [ ] UptimeRobot: uptime ≥ 99%.
- [ ] `df -h /` dưới 80%.
- [ ] `sudo apt list --upgradable`: bản vá bảo mật tự cài (unattended-upgrades); khởi động lại khi có
  `/var/run/reboot-required`.
