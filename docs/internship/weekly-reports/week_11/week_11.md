# Báo cáo tuần 11 — Deploy và vận hành

Thực tập sinh: Trần Dương Hữu Xuân · Dự án: TicketDesk · Rainscales

## Tuần này em làm gì

- **Settings production**: thêm HSTS, `Referrer-Policy`, số proxy tin cậy và Sentry. Thêm một system check riêng
  để `check --deploy` báo lỗi nếu secret trên server vẫn là giá trị mẫu trong repo.
- **Giới hạn đăng nhập sai**, việc còn để ngỏ từ tuần 6, dùng chung cho trang web và API JWT. Đếm lần sai theo cặp
  (IP, tên đăng nhập) và theo IP. Khi bị chặn, ứng dụng không kiểm tra mật khẩu nữa. Redis chết thì cho qua.
- **Compose production** (`deploy/docker-compose.prod.yml`): kéo image từ GHCR, chỉ mở `127.0.0.1:8000`, db và
  redis không mở cổng, giới hạn kích thước log.
- **Nginx**: reverse proxy, giới hạn upload, giới hạn tần suất URL đăng nhập, chỗ để Certbot cấp HTTPS.
- **Script vận hành**:
  - `setup-vps.sh`: bảo mật VPS;
  - `deploy.sh`: backup → migrate → thay container → kiểm tra → tự rollback;
  - `backup.sh`, `restore.sh`.
- **Deploy tự động**: thêm job `deploy` vào GitHub Actions, chạy khi merge vào `main` (tắt cho tới khi có VPS).
- **Tài liệu**: runbook, hướng dẫn từng bước trên VPS, trả lời 6 câu hỏi kiểm tra.

## Kết quả và minh chứng

| Yêu cầu tuần 11 | Kết quả | Minh chứng |
|---|---|---|
| Settings production, `check --deploy` sạch | `no issues (1 silenced)`, lý do tắt W021 có ghi lại; secret mẫu bị báo lỗi | [log mục 8](../../../week-11/minh-chung/01-dien-tap-tren-may-local.txt) |
| Script deploy, migration an toàn | Deploy 18 giây; deploy bản lỗi thì tự quay lại bản trước; tự backup trước khi migrate | [log mục 1, 5, 6](../../../week-11/minh-chung/01-dien-tap-tren-may-local.txt) |
| Diễn tập backup → xoá → khôi phục | 500 ticket bị xoá, khôi phục đủ cả file đính kèm trong 13 giây | [log mục 4](../../../week-11/minh-chung/01-dien-tap-tren-may-local.txt) |
| Sentry, health check | Sentry bật đúng khi có DSN; healthcheck chạy được sau chuyển hướng HTTPS | [log mục 1, 7](../../../week-11/minh-chung/01-dien-tap-tren-may-local.txt) |
| Nginx | `nginx -t` đạt | [log mục 7](../../../week-11/minh-chung/01-dien-tap-tren-may-local.txt) |
| Runbook | Có; còn điền IP, tên miền khi có VPS | `docs/week-11/05_RUNBOOK.md` |
| Kiểm thử | 311 test đạt (+56), coverage 95%, ruff và mypy sạch | [log mục 9](../../../week-11/minh-chung/01-dien-tap-tren-may-local.txt) |
| VPS, tên miền, HTTPS, Sentry thật, uptime | **Chưa làm**: chờ thuê VPS | `docs/week-11/04_HUONG_DAN_TREN_VPS.md` |

Bảng đối chiếu đầy đủ: `docs/week-11/02_MINH_CHUNG.md`.

## Điều em học được

**Healthcheck đúng ở local có thể hỏng trên production.** Healthcheck tuần 10 gọi thẳng `127.0.0.1:8000`. Khi bật
chuyển hướng HTTPS và đặt `ALLOWED_HOSTS` thật, request đó nhận 301 hoặc 400, nên web sẽ không bao giờ healthy và
`deploy.sh` sẽ rollback mãi. Em viết `healthcheck.py` gửi request giống Nginx gửi, rồi chạy thử compose production
trên máy để chắc chắn.

**Đọc kỹ thư viện ném lỗi hay trả lỗi.** Code đếm lần đăng nhập sai của API ban đầu kiểm tra
`response.status_code == 401`. Nhưng simplejwt ném exception, DRF mới đổi exception đó thành 401, nên code đếm không
bao giờ chạy. Test bắt được lỗi này; nếu không có test, em sẽ tưởng đã chặn được dò mật khẩu.

**IP thật sau proxy.** Sau Nginx, `REMOTE_ADDR` là IP của Docker. Dùng nó thì mọi người chung một bộ đếm, chỉ một
người gõ sai là khoá cả hệ thống. Ngược lại, tin `X-Forwarded-For` khi không có proxy thì ai cũng giả được IP. Cách
đúng là Nginx ghi đè header, còn Django tin đúng một proxy.

**Diễn tập mới thấy lỗi.** Lần đầu chạy `restore.sh` lỗi giữa chừng, và web, worker, beat bị dừng luôn. Nếu đó là sự
cố thật thì site đã tắt. Em thêm `trap` để lỗi ở bước nào cũng chạy lại ứng dụng.

**Docker bỏ qua ufw.** Cổng publish ra `0.0.0.0` vẫn mở ra Internet dù ufw chặn. Vì vậy compose production chỉ mở
`127.0.0.1:8000`, và có test giữ quy tắc này.

**Không làm theo code mẫu một cách máy móc.** Giáo trình cho Nginx phục vụ `/media/`. Nhưng file đính kèm của
TicketDesk là dữ liệu riêng của từng người, phải đi qua view kiểm tra quyền. Nếu để Nginx phục vụ thì sẽ mở lại lỗi
IDOR đã chặn ở tuần 6.

## GitGuardian

PR #11 bị GitGuardian báo 7 secret. Em đã kiểm tra từng chỗ: đều là giá trị giả (mật khẩu `postgres` của DB tạm trong
CI, placeholder trong `.env.example`, giá trị mặc định cho máy local). Em sẽ đánh dấu *False positive* trên dashboard.

## Việc còn lại (cần VPS)

1. Thuê VPS (2 GB RAM, Ubuntu 24.04) và tên miền, trỏ DNS.
2. Chạy `setup-vps.sh`, clone repo, tạo `.env`, deploy lần đầu.
3. Cài Nginx và Certbot (HTTPS).
4. Thêm secret cho GitHub Actions và bật `DEPLOY_ENABLED`.
5. Kết nối Sentry và UptimeRobot, cài cron backup, diễn tập lại trên VPS.
6. Chụp 13 ảnh minh chứng, điền runbook, gắn tag `v0.11.0`.

Hướng dẫn từng bước: `docs/week-11/04_HUONG_DAN_TREN_VPS.md`.

## Tài liệu

- `docs/week-11/01_DEPLOY_VA_VAN_HANH.md`: cách làm, các quyết định, lỗi gặp và cách sửa
- `docs/week-11/02_MINH_CHUNG.md`: đối chiếu yêu cầu với kết quả
- `docs/week-11/03_CAU_HOI_KIEM_TRA.md`: trả lời 6 câu hỏi cuối tuần
- `docs/week-11/04_HUONG_DAN_TREN_VPS.md`: việc làm trên VPS
- `docs/week-11/05_RUNBOOK.md`: runbook vận hành
- `CHANGELOG.md`: lịch sử phiên bản
