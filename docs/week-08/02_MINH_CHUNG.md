# Tuần 08 — Minh chứng

Mọi ảnh chụp từ lần chạy thật ngày 04/12/2026 trên máy local: Django dev server, Celery worker (`--pool=solo`),
Celery Beat, Redis 7 và Mailpit chạy bằng Docker, database PostgreSQL có 10.006 ticket. Ảnh giao diện web và
Mailpit chụp bằng Playwright điều khiển Chrome; ảnh dạng terminal là log thật hiển thị lại (chỉ lược dòng trống,
banner khởi động, rút gọn traceback dài). Thư mục: [`minh-chung/`](minh-chung/).

## 1. Đối chiếu yêu cầu tuần 8 với kết quả

| Yêu cầu (theo giáo trình) | Kết quả | Minh chứng |
|---|---|---|
| **Thứ 2** — Worker nhận và chạy task | Celery 5.7 + Redis 7; worker đăng ký 4 task, nhận / chạy / báo `succeeded` | [12 Redis, Mailpit chạy bằng Docker](minh-chung/12-docker-redis-mailpit.png) · [13 log worker](minh-chung/13-celery-worker-log.png) |
| **Thứ 3** — Email hiện trong Mailpit khi đổi trạng thái | Đổi trạng thái / gán ticket → email HTML gửi nền, gọi trong `transaction.on_commit` | [01 khách tạo ticket](minh-chung/01-khach-hang-tao-ticket.png) · [02 quản lý gán](minh-chung/02-quan-ly-gan-ticket.png) · [03 nhân viên đổi trạng thái](minh-chung/03-nhan-vien-doi-trang-thai.png) · [04 hộp thư Mailpit](minh-chung/04-mailpit-hop-thu.png) · [05 email đổi trạng thái](minh-chung/05-email-doi-trang-thai.png) · [06 email được gán](minh-chung/06-email-duoc-gan.png) |
| **Thứ 4** — File Excel tải được (chạy nền) | Nút "Xuất Excel" theo bộ lọc; 966 ticket xuất trong ~0,4 giây; trang tự cập nhật bằng HTMX; API `/api/exports/` trả 202 | [07 danh sách đã lọc (966)](minh-chung/07-danh-sach-truoc-khi-xuat.png) · [08 đang xuất](minh-chung/08-xuat-excel-vua-gui-yeu-cau.png) · [09 hoàn tất](minh-chung/09-xuat-excel-hoan-tat.png) · [16 nội dung file](minh-chung/16-noi-dung-file-excel.png) · [file .xlsx thật](minh-chung/ticketdesk-tickets-5.xlsx) · [15 API](minh-chung/15-api-opt-out-va-xuat-excel.png) |
| **Thứ 4** — Celery Beat nhắc ticket quá hạn | Lịch 8:00 mỗi ngày (demo: mỗi phút); gửi 1 lần / ngày cho quản lý và admin | [11 email nhắc 2985 ticket](minh-chung/11-email-nhac-qua-han.png) · [14 log Beat](minh-chung/14-celery-beat-log.png) · [13 log worker: các lần sau `sent: 0`](minh-chung/13-celery-worker-log.png) |
| **Thứ 5** — Thời gian phản hồi trước / sau cache | Web 42,9 → 30,9 ms (1,4×); API 54,5 → 24,7 ms (2,2×); 7 → 2 query | [17 số đo](minh-chung/17-do-thoi-gian-cache.png) · [10 trang thống kê](minh-chung/10-trang-thong-ke.png) · [12 key cache trong Redis](minh-chung/12-docker-redis-mailpit.png) |
| **Thứ 5** — Upload có kiểm tra định dạng / dung lượng | Đã có từ tuần 4–5 (đuôi file, ≤ 5 MB, ảnh thật, S3/MinIO), có test | `apps/tickets/test_attachments.py`, `apps/tickets/tests/test_attachment_api.py` |
| **Thứ 6** — Logging có cấu trúc | Log nghiệp vụ dạng JSON (`event`, `ticket_id`, `task_id`, `duration_ms`…); lỗi task ghi tập trung | [13 log worker (dòng JSON màu xanh)](minh-chung/13-celery-worker-log.png) · [21 log khi Redis chết](minh-chung/21-redis-chet-request-van-chay.png) |
| **Thứ 6** — Lỗi SMTP, task chạy hai lần | Retry có giới hạn (5 lần, backoff); idempotent: chạy trùng → 1 email, Beat gọi trùng → `sent: 0` | [13 log worker](minh-chung/13-celery-worker-log.png) · [18 test tuần 8](minh-chung/18-pytest-tuan-8.png) |
| **Thứ 6** — Tính năng chạy nền ổn định | Redis chết: đổi trạng thái vẫn thành công, có log; 208 test đạt, coverage 95%, ruff / mypy sạch | [21 Redis chết](minh-chung/21-redis-chet-request-van-chay.png) · [19 pytest + coverage](minh-chung/19-pytest-toan-bo-va-coverage.png) · [20 ruff, mypy, schema](minh-chung/20-ruff-mypy-schema.png) |
| **Bài tập 1** — Email khi đổi trạng thái (Celery) | Hoàn thành, kèm tắt thông báo (US-10, AC10-2) | [05](minh-chung/05-email-doi-trang-thai.png) · [15 tắt thông báo → `opt-out`](minh-chung/15-api-opt-out-va-xuat-excel.png) |
| **Bài tập 2** — Xuất Excel chạy nền, tải về khi xong | Hoàn thành (web + API) | [09](minh-chung/09-xuat-excel-hoan-tat.png) · [ticketdesk-tickets-5.xlsx](minh-chung/ticketdesk-tickets-5.xlsx) |
| **Bài tập 3** — Cache thống kê, đo lại thời gian | Hoàn thành | [17](minh-chung/17-do-thoi-gian-cache.png) |
| **Câu hỏi kiểm tra** (6 câu) | Đã trả lời | [03_CAU_HOI_KIEM_TRA.md](03_CAU_HOI_KIEM_TRA.md) |

## 2. Luồng email thông báo

**customer1** tạo ticket #10011 → **manager** gán cho agent1 → **agent1** chuyển sang Resolved.

![Khách hàng tạo ticket](minh-chung/01-khach-hang-tao-ticket.png)
![Quản lý gán cho agent1](minh-chung/02-quan-ly-gan-ticket.png)
![Nhân viên đổi trạng thái](minh-chung/03-nhan-vien-doi-trang-thai.png)

Worker gửi 3 email (khách: New → In progress, nhân viên: được gán, khách: In progress → Resolved). Hai email "cần
xử lý gấp" phía dưới do Celery Beat gửi.

![Hộp thư Mailpit](minh-chung/04-mailpit-hop-thu.png)
![Email đổi trạng thái](minh-chung/05-email-doi-trang-thai.png)
![Email được gán](minh-chung/06-email-duoc-gan.png)

## 3. Xuất Excel chạy nền

![Danh sách lọc New + High: 966 ticket](minh-chung/07-danh-sach-truoc-khi-xuat.png)
![Vừa gửi yêu cầu: Đang xuất](minh-chung/08-xuat-excel-vua-gui-yeu-cau.png)
![Hoàn tất: 966 dòng, nút tải](minh-chung/09-xuat-excel-hoan-tat.png)
![Nội dung file Excel](minh-chung/16-noi-dung-file-excel.png)

## 4. Celery Beat và tính idempotent

Beat chạy mỗi phút (demo). Lần đầu gửi email cho manager và admin; các lần sau worker ghi
`overdue_already_sent_today` và trả `{'overdue': 2985, 'sent': 0}`.

![Email nhắc ticket quá hạn](minh-chung/11-email-nhac-qua-han.png)
![Log Celery Beat](minh-chung/14-celery-beat-log.png)
![Log Celery worker](minh-chung/13-celery-worker-log.png)

## 5. API: tắt thông báo và xuất Excel

Khách tắt thông báo → nhân viên đổi trạng thái → worker trả `'opt-out'`, không gửi. Bật lại → có email.

![Gọi API bằng JWT](minh-chung/15-api-opt-out-va-xuat-excel.png)

## 6. Cache

![Đo thời gian trước / sau cache](minh-chung/17-do-thoi-gian-cache.png)
![Trang thống kê](minh-chung/10-trang-thong-ke.png)
![Redis: broker, key cache, dấu đã gửi email](minh-chung/12-docker-redis-mailpit.png)

## 7. Độ ổn định và chất lượng

![Tắt Redis: request vẫn thành công](minh-chung/21-redis-chet-request-van-chay.png)
![Test tuần 8](minh-chung/18-pytest-tuan-8.png)
![Toàn bộ test và coverage](minh-chung/19-pytest-toan-bo-va-coverage.png)
![ruff, mypy, schema](minh-chung/20-ruff-mypy-schema.png)
