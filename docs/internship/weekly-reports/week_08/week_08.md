# Báo cáo tuần 8 — Tác vụ nền và tích hợp

Thực tập sinh: Trần Dương Hữu Xuân · Dự án: TicketDesk · Rainscales

## Tuần này em làm gì

- **Celery + Redis**: thêm Redis và Mailpit vào `docker-compose.yml`, cấu hình Celery (giới hạn thời gian,
  `acks_late`, không dùng result backend). Worker chạy trên Windows với `--pool=solo`.
- **Email thông báo** khi ticket đổi trạng thái và khi nhân viên được gán, gửi nền qua Celery, gọi trong
  `transaction.on_commit`, retry khi lỗi SMTP, không gửi trùng. Người dùng tắt được email → hoàn thành **US-10**
  (2 tiêu chí đang bị bỏ qua ở tuần 7).
- **Xuất Excel chạy nền**: nút "Xuất Excel" theo bộ lọc đang chọn, trang tự cập nhật bằng HTMX, tải `.xlsx` khi
  xong; API `/api/exports/` trả 202 rồi hỏi trạng thái.
- **Celery Beat** gửi quản lý danh sách ticket quá hạn lúc 8:00 mỗi ngày, chỉ một lần mỗi ngày.
- **Cache trang thống kê** trong Redis, tự xoá khi dữ liệu đổi; đo lại thời gian phản hồi.
- **Logging có cấu trúc** (JSON) cho log nghiệp vụ, ghi lỗi task tập trung.
- **Chụp minh chứng** từ lần chạy thật: 21 ảnh + file Excel trong `docs/week-08/minh-chung/`.

## Kết quả và minh chứng

| Yêu cầu tuần 8 | Kết quả | Minh chứng |
|---|---|---|
| Worker nhận và chạy task | 4 task, log `received` / `succeeded` | [log worker](../../../week-08/minh-chung/13-celery-worker-log.png) |
| Email hiện trong Mailpit | 3 email cho một luồng tạo → gán → giải quyết ticket | [hộp thư](../../../week-08/minh-chung/04-mailpit-hop-thu.png), [email](../../../week-08/minh-chung/05-email-doi-trang-thai.png) |
| File Excel tải được | 966 ticket trong ~0,4 giây | [hoàn tất](../../../week-08/minh-chung/09-xuat-excel-hoan-tat.png), [file .xlsx](../../../week-08/minh-chung/ticketdesk-tickets-5.xlsx) |
| Beat nhắc ticket quá hạn | Email "2985 ticket cần xử lý gấp", các lần sau `sent: 0` | [email](../../../week-08/minh-chung/11-email-nhac-qua-han.png), [log Beat](../../../week-08/minh-chung/14-celery-beat-log.png) |
| Thời gian trước / sau cache | Web 42,9 → 30,9 ms; API 54,5 → 24,7 ms; 7 → 2 query | [số đo](../../../week-08/minh-chung/17-do-thoi-gian-cache.png) |
| Chạy nền ổn định | Tắt Redis: đổi trạng thái vẫn thành công; 208 test đạt, coverage 95% | [Redis chết](../../../week-08/minh-chung/21-redis-chet-request-van-chay.png), [pytest](../../../week-08/minh-chung/19-pytest-toan-bo-va-coverage.png) |

Bảng đối chiếu đầy đủ từng yêu cầu: `docs/week-08/02_MINH_CHUNG.md`.

## Điều em học được

**Chạy thật tìm ra lỗi mà test không thấy.** Khi thử tắt Redis, việc đổi trạng thái ticket bị lỗi vì signal xoá
cache thống kê gọi Redis. Test không phát hiện được vì môi trường test dùng cache trong bộ nhớ. Em sửa để cache
là phần phụ: lỗi thì ghi log và tính thẳng từ database, rồi thêm test giả lập cache lỗi.

**Idempotent không tự có.** Celery có thể chạy lại task (retry, worker chết, Beat gọi trùng), nên mỗi task phải tự
chống làm trùng: đánh dấu đã gửi theo `task_id`, `cache.add` theo ngày, bỏ qua export đã xong. Log thật cho thấy
Beat gọi mỗi phút nhưng chỉ lần đầu gửi email.

**Cache chỉ đáng làm khi đo được.** Trang thống kê nhanh hơn 1,4–2,2 lần, không nhiều như em nghĩ, vì tuần 5 đã
tối ưu query. Phần khó của cache là xoá đúng lúc: mỗi lần đăng nhập Django lưu `last_login`, nếu không bỏ qua thì
cache bị xoá liên tục.

**Đặt logic gửi email ở signal.** Ticket bị sửa từ ba nơi (service, form web, serializer API). Đặt ở `post_save` thì
không đường nào quên gửi; còn `bulk_create` không phát signal nên lệnh seed 10.000 ticket không gửi 10.000 email.

**Windows**: Celery không chạy prefork được, phải `--pool=solo`; kết nối bị từ chối mất khoảng 1 giây mỗi lần thử,
nên phải đặt timeout ngắn và dùng `127.0.0.1` thay `localhost`.

## Cần mentor góp ý

1. Khi Redis chết, email của thay đổi đó bị mất (chỉ có log). Có cần lưu lại để gửi bù không (outbox trong
   database)?
2. 3 câu hỏi về quy tắc nghiệp vụ từ tuần 7 vẫn chờ chốt.

## Tài liệu

- `docs/week-08/01_TAC_VU_NEN_VA_TICH_HOP.md` — thiết kế và cách làm
- `docs/week-08/02_MINH_CHUNG.md` — đối chiếu yêu cầu với ảnh chụp, log, file
- `docs/week-08/03_CAU_HOI_KIEM_TRA.md` — trả lời 6 câu hỏi cuối tuần
