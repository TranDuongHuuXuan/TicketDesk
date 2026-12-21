# Tuần 10 — Câu hỏi kiểm tra cuối tuần

Thực tập sinh: Trần Dương Hữu Xuân · Chủ đề: Docker và CI/CD

Câu trả lời có ví dụ lấy từ TicketDesk.

---

## Câu 1. Image và container khác nhau thế nào?

- **Image**: khuôn **chỉ đọc** gồm hệ điều hành tối thiểu, Python, thư viện và code. Build một lần, dùng nhiều lần.
- **Container**: một **tiến trình đang chạy** tạo từ image, có lớp ghi riêng, mạng riêng.

TicketDesk build **một** image `ticketdesk:local` rồi chạy **ba** container từ nó, chỉ khác lệnh: `web` (Gunicorn),
`worker` (`celery worker`), `beat` (`celery beat`). Sửa code thì build lại image; tạo lại container không làm thay
đổi image.

## Câu 2. Vì sao dùng Dockerfile nhiều stage?

Tách bước **build** khỏi bước **chạy**:

- stage `builder` tạo virtualenv và chạy `pip install` (file tạm, cache, công cụ build ở lại đây);
- stage `runtime` chỉ `COPY --from=builder /opt/venv` và code.

Image cuối nhỏ hơn, không có công cụ build (kiểm tra: `which gcc` → "không có gcc"), ít bề mặt tấn công. Kết hợp
chép `requirements.txt` trước code: đổi code rồi build lại chỉ mất 12,5 giây thay vì 1 phút 13 giây, vì lớp
`pip install` được lấy từ cache.

## Câu 3. `depends_on` có đảm bảo PostgreSQL đã sẵn sàng nhận kết nối không?

**Không.** Mặc định `depends_on` chỉ đợi container **khởi động**, mà PostgreSQL cần vài giây sau đó mới nhận kết
nối. Phải kết hợp healthcheck:

```yaml
db:
  healthcheck: { test: ["CMD-SHELL", "pg_isready …"] }
web:
  depends_on:
    db: { condition: service_healthy }
worker:
  depends_on:
    web: { condition: service_healthy }   # web có healthcheck gọi /healthz/
```

TicketDesk đi thêm một bước: worker và beat đợi **web healthy** — tức là web đã chạy `migrate` xong và trả lời
`/healthz/` — nên worker không bao giờ nhận task trên database chưa có bảng.

## Câu 4. Volume `pgdata` để làm gì? Nếu không có thì sao?

Volume lưu dữ liệu **bên ngoài** vòng đời container. Không có volume thì dữ liệu nằm trong lớp ghi của container:
`docker compose down` hay tạo lại container (ví dụ khi đổi phiên bản image) là **mất hết** dữ liệu.

TicketDesk có hai volume:

- `postgres_data`: database (10.006 ticket vẫn còn sau nhiều lần `down` / `up` trong tuần);
- `media`: file đính kèm và file Excel — gắn vào cả `web` lẫn `worker` để worker ghi, web đọc.

`docker compose down` giữ volume; `docker compose down -v` mới xoá — lúc thử "máy sạch" em chỉ xoá volume của
project thử `ticketdesk-clean`.

## Câu 5. Vì sao không commit file `.env`?

`.env` chứa **secret**: `DJANGO_SECRET_KEY`, mật khẩu database, khoá MinIO. Lên GitHub một lần là coi như lộ, kể cả
khi xoá commit sau đó (lịch sử, bản fork, bản cache) — phải đổi toàn bộ secret.

TicketDesk: `.env` nằm trong `.gitignore` và `.dockerignore` (không vào cả image); chỉ commit `.env.example` với giá
trị giả. CI dùng secret giả `ci-only-not-a-real-secret-key-…`; đẩy image dùng `GITHUB_TOKEN` do GitHub cấp cho mỗi
lần chạy, không lưu ở đâu cả.

## Câu 6. Chỉ dùng tag `latest` cho image có vấn đề gì?

`latest` là **nhãn di động**: hôm nay trỏ bản này, mai trỏ bản khác. Không biết server đang chạy code nào, hai máy
`docker pull latest` ở hai thời điểm có thể khác nhau, và **không rollback chính xác** được.

CI của TicketDesk luôn gắn thêm tag cố định: `sha-<commit>` cho mọi lần đẩy, `0.10.0` / `0.10` khi gắn tag phiên
bản. Triển khai thì dùng tag cố định; `latest` chỉ để tiện thử nhanh. Có test kiểm tra workflow luôn có
`type=sha` và `type=semver`.
