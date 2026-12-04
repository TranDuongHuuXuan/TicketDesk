# Tuần 08 — Câu hỏi kiểm tra cuối tuần

Thực tập sinh: Trần Dương Hữu Xuân · Chủ đề: Tác vụ nền và tích hợp

Câu trả lời có ví dụ lấy từ code TicketDesk.

---

## Câu 1. Vì sao gọi task trong `transaction.on_commit`?

Nếu gọi `task.delay()` ngay trong transaction, worker có thể nhận task **trước** khi transaction commit:

- worker đọc database và **chưa thấy** dữ liệu mới (ví dụ `TicketExport` chưa tồn tại → task không tìm thấy);
- hoặc transaction **bị rollback** sau đó, nhưng email "đã chuyển sang Resolved" vẫn được gửi cho một thay đổi
  không hề xảy ra.

`on_commit` chỉ gửi task sau khi commit thành công, và bỏ hẳn nếu rollback. TicketDesk gói việc này trong
`enqueue()`:

```python
def enqueue(task, *args):
    def _send():
        try:
            task.delay(*args)
        except Exception:
            logger.exception("enqueue_failed", ...)   # Redis chết: không làm hỏng request
    transaction.on_commit(_send)
```

Có test kiểm tra: đổi trạng thái trong một `atomic()` rồi ném lỗi → không có callback nào chạy, không có email.

## Câu 2. Task "idempotent" là gì? Vì sao cần?

Idempotent: chạy **nhiều lần** cho cùng kết quả như chạy **một lần**.

Celery có thể chạy lại một task: retry khi lỗi SMTP, hoặc worker chết giữa chừng (TicketDesk bật `acks_late`
nên task sẽ được giao lại), hoặc Beat gọi trùng. Nếu task không idempotent, người dùng nhận email trùng — tệ hơn
nữa nếu task là trừ tiền.

Cách TicketDesk làm:

| Task | Cách đảm bảo |
|---|---|
| `notify_status_changed`, `notify_assigned` | Sau khi gửi, đánh dấu `email-sent:<task_id>` trong Redis; chạy lại cùng `task_id` thấy dấu → bỏ qua |
| `remind_overdue_tickets` | `cache.add("overdue-reminder:<ngày>")` — nguyên tử: chỉ lần đầu trong ngày gửi. Log thật: các phút sau trả `sent: 0` |
| `export_tickets_excel` | Export đã `DONE` thì không làm lại |

Giới hạn: nếu worker chết **giữa** lúc gửi email xong và lúc ghi dấu, email có thể bị gửi lại một lần
("at-least-once"). Muốn tuyệt đối thì phải có bảng ghi nhận trong database cùng transaction.

## Câu 3. Broker và result backend khác nhau thế nào?

| | Broker | Result backend |
|---|---|---|
| Chứa gì | Hàng đợi task **chờ chạy** | Kết quả / trạng thái task **sau khi chạy** |
| Bắt buộc? | Có | Không |
| TicketDesk | Redis db 0 | **Không dùng** (`results: disabled://` trong log worker) |

TicketDesk không cần result backend vì không ai chờ giá trị trả về của task: trạng thái xuất Excel lưu ở bảng
`TicketExport` (người dùng hỏi qua `GET /api/exports/{id}/`), email thì chỉ cần log.

## Câu 4. Vì sao task nhận `ticket_id` thay vì cả đối tượng `Ticket`?

- Tham số đi qua broker dưới dạng JSON — đối tượng Django không serialize được (hoặc serialize ra một bản chụp
  rất lớn).
- Đối tượng có thể **đã cũ** khi worker chạy (vài giây hay vài phút sau, khi hàng đợi dài). Truyền id và đọc lại
  từ database để có dữ liệu mới nhất.

Ví dụ trong `notify_assigned`: đọc lại ticket, nếu người xử lý **đã đổi** sang người khác trước khi worker chạy thì
bỏ qua, không báo thông tin cũ. Nếu ticket đã bị xoá thì trả `"missing"` thay vì lỗi.

## Câu 5. Khi nào KHÔNG nên dùng cache?

- Dữ liệu cần **chính xác tức thời**: quyền truy cập, số dư, trạng thái ticket ở trang chi tiết.
- Dữ liệu **riêng từng người**, khó đặt key và dễ lộ dữ liệu người này cho người khác nếu đặt key sai.
- **Chưa đo** được là chậm: cache thêm độ phức tạp (xoá cache khi nào, dữ liệu cũ, Redis chết).

TicketDesk chỉ cache **trang thống kê**: đọc nhiều, tính trên toàn bảng, chấp nhận trễ vài phút, giống nhau cho mọi
quản lý. Đo thật: nhanh hơn 1,4–2,2 lần, không lớn vì tuần 5 đã tối ưu query. Và cache phải không bao giờ làm hỏng
chức năng chính: em đã gặp lỗi Redis chết làm hỏng việc đổi trạng thái, và đã sửa để cache lỗi thì tính thẳng từ
database.

## Câu 6. Vì sao không lưu file đính kèm trong database?

- Database phình to → backup, restore, sao chép chậm; mỗi lần đọc file tốn bộ nhớ và kết nối database.
- Không phục vụ file trực tiếp được (CDN, link có chữ ký, tải từng phần).

TicketDesk lưu file trên đĩa hoặc S3/MinIO (`django-storages`), database chỉ giữ đường dẫn. File Excel xuất ra
cũng vậy: `TicketExport.file` là `FileField` (`exports/%Y/%m/`).
