# Báo cáo tuần 10 — Docker và CI/CD

Thực tập sinh: Trần Dương Hữu Xuân · Dự án: TicketDesk · Rainscales

## Tuần này em làm gì

- **Dockerfile nhiều stage**: stage builder cài thư viện, stage runtime chỉ chép virtualenv và code, chạy bằng user
  thường, Gunicorn 3 worker; file static gom lúc build, WhiteNoise phục vụ.
- **Docker Compose cho toàn hệ thống**: thêm `web`, `worker`, `beat` vào `db`, `redis`, `mailpit` đã có; healthcheck
  và thứ tự khởi động (worker đợi web migrate xong); volume `media` dùng chung giữa web và worker. Chạy được
  **không cần file `.env`**.
- **Biến môi trường**: viết lại `.env.example` đủ biến; cấu hình HTTPS của production đọc từ biến môi trường.
- **Thử trên máy sạch**: bản sao chỉ gồm file sẽ commit, build không cache, volume mới.
- **GitHub Actions**: lint → test với PostgreSQL → chạy thử compose → đẩy image lên GHCR. Chạy thử các bước trên
  Linux trước khi push.
- **Phát hành**: `CHANGELOG.md`, tag image theo commit và phiên bản.

## Kết quả và minh chứng

| Yêu cầu tuần 10 | Kết quả | Minh chứng |
|---|---|---|
| Image build được | 520 MB, user `app`, không có gcc; build lại 12,5 giây nhờ cache | [build](../../../week-10/minh-chung/01-docker-build-image.png) |
| `docker compose up` chạy toàn hệ thống | 6 service, lên trong 15 giây | [compose ps](../../../week-10/minh-chung/06-compose-ps-healthz.png), [ứng dụng](../../../week-10/minh-chung/02-web-trong-docker.png) |
| Worker, beat trong container | Email gửi được, xuất Excel qua volume dùng chung | [email](../../../week-10/minh-chung/04-email-tu-worker-trong-docker.png), [Excel](../../../week-10/minh-chung/05-xuat-excel-trong-docker.png) |
| Mentor clone và chạy được | Máy sạch: 37 migration, tài khoản mẫu, đăng nhập được | [máy sạch](../../../week-10/minh-chung/09-may-sach-mot-lenh.png), [danh sách](../../../week-10/minh-chung/08-may-sach-danh-sach.png) |
| CI cho mỗi PR | Workflow 4 job; các bước chạy thử trên Linux đều xanh | [chạy thử CI](../../../week-10/minh-chung/11-ci-chay-thu-tren-linux.png) |
| Image trên GHCR, bảo vệ nhánh | Đã cấu hình; làm trên GitHub sau khi push / merge | `docs/week-10/04_HUONG_DAN_GITHUB.md` |
| Kiểm thử | 255 test đạt (+19), coverage 95% | [CI Linux](../../../week-10/minh-chung/11-ci-chay-thu-tren-linux.png) |

Bảng đối chiếu đầy đủ: `docs/week-10/02_MINH_CHUNG.md`.

## Điều em học được

**Chạy thử CI trên Linux trước khi push.** Em chạy các bước của workflow trong container `python:3.11` cài thư viện
từ đầu, nối với container `postgres:16`. Lần đầu bắt được một lỗi ruff (dòng chú thích em vừa viết dài quá) và 9
cảnh báo chỉ có trên Linux: secret mẫu ngắn hơn 32 byte nên thư viện JWT cảnh báo khoá HMAC yếu. Trên máy Windows em
không thấy vì `.env` thật có secret dài.

**`depends_on` không đủ.** Phải có healthcheck và `condition: service_healthy`. Em cho worker đợi cả web healthy để
worker không nhận task trước khi `migrate` chạy xong.

**Ký tự `$` trong `.env`.** Docker Compose hiểu `$x2p` trong secret là một biến và thay bằng chuỗi rỗng, nên container
nhận secret khác với Django chạy ngoài Docker. Lỗi này không làm hỏng gì nên rất dễ bỏ qua; em ghi hướng dẫn vào
`.env.example`.

**Hàng đợi giữ task.** Khi worker vừa khởi động trong Docker, nó xử lý ngay 2 email tạo từ lúc demo tuần 9 (khi đó
chưa có worker nào chạy) — task nằm chờ trong Redis chứ không mất.

**Kiểm tra thay vì đoán.** Em không chắc máy mentor có chạy được khi thiếu mạng ngoài `kidspeak-net` (của MinIO), nên
làm một file compose nhỏ với mạng không tồn tại để xác nhận Compose bỏ qua service nằm trong profile chưa bật.

## Cần làm tiếp trên GitHub

1. Push branch, mở PR, chụp các check CI xanh.
2. Bật bảo vệ nhánh `main` (bắt buộc PR và CI xanh).
3. Merge, kiểm tra image trên GHCR, gắn tag `v0.10.0`.

Hướng dẫn từng bước: `docs/week-10/04_HUONG_DAN_GITHUB.md`.

## Tài liệu

- `docs/week-10/01_DOCKER_VA_CICD.md` — cách làm, lỗi gặp và cách sửa
- `docs/week-10/02_MINH_CHUNG.md` — đối chiếu yêu cầu với ảnh chụp
- `docs/week-10/03_CAU_HOI_KIEM_TRA.md` — trả lời 6 câu hỏi cuối tuần
- `docs/week-10/04_HUONG_DAN_GITHUB.md` — việc cần làm trên GitHub
- `CHANGELOG.md` — lịch sử phiên bản
