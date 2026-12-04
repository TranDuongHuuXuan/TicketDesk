# Báo cáo tuần 5 — ORM nâng cao và PostgreSQL

Thực tập sinh: Trần Dương Hữu Xuân · Dự án: TicketDesk · Rainscales

## Tuần này em làm gì

Đầu tuần em ôn SQL trên SQLBolt (SELECT, JOIN, GROUP BY) và tập dùng psql với PostgreSQL chạy trong Docker.
TicketDesk đã chạy trên PostgreSQL từ trước nên em không phải chuyển từ SQLite.

Phần còn lại của tuần:

- Trang thống kê cho quản lý (`/tickets/stats/`): số ticket theo trạng thái, mức ưu tiên, danh mục, theo từng
  nhân viên, số ticket đang mở mà chưa gán, thời gian xử lý trung bình. Tất cả dùng `aggregate` và `annotate`,
  cả trang chỉ tốn 5 query dù có bao nhiêu ticket.
- Lệnh `seed_tickets --count 10000` để có dữ liệu đủ lớn mà đo. Lệnh dùng `bulk_create` nên tạo 10.000 ticket
  và khoảng 10.000 bình luận mất chừng 6 giây.
- Cài django-debug-toolbar (chỉ bật ở môi trường dev) để xem mỗi trang chạy bao nhiêu câu SQL.
- Tìm và sửa 4 chỗ N+1, thêm index, so sánh EXPLAIN ANALYZE khi có và không có index.
- Chuyển việc gán ticket sang `services.py`, dùng `transaction.atomic` và `select_for_update`, để hai quản lý
  gán cùng lúc thì không ghi đè lên nhau. Không cho gán ticket đã đóng. Ticket mới thì tự chuyển sang
  "đang xử lý" khi được gán.
- Thêm ràng buộc ở database: tiêu đề không được rỗng, mức ưu tiên chỉ là 1, 2 hoặc 3.
- Một data migration tạo sẵn 4 danh mục mặc định.

## Kết quả đo

Đo trên 10.005 ticket, mỗi kịch bản lấy 50 ticket, thời gian là lần nhanh nhất trong 3 lần chạy.

| Chỗ bị N+1 | Trước | Sau | Cách sửa |
|---|---|---|---|
| Danh sách ticket kèm danh mục, người tạo, người xử lý | 136 query, 137 ms | 1 query, 4.7 ms | select_related |
| Cột số bình luận | 51 query, 53 ms | 1 query, 2.2 ms | annotate(Count) |
| Bình luận kèm tên người viết | 94 query, 105 ms | 2 query, 6.9 ms | Prefetch + select_related |
| Số việc của từng nhân viên | 15 query, 17 ms | 1 query, 4.7 ms | annotate có filter |

Với index thì kết quả không như em nghĩ. Index `(created_by, created_at)` giúp rõ khi lọc ticket của một khách
hàng: từ 0.44 ms xuống 0.05 ms, vì không phải đọc rồi bỏ 614 dòng. Còn index `(status, created_at)` gần như
không có tác dụng khi lọc ticket mới, vì ticket mới chiếm 30% bảng và PostgreSQL đọc theo ngày tạo rồi lọc
cũng đủ nhanh. Em vẫn giữ index này vì nó thay cho index `status` cũ, không phải thêm index mới.

Chi tiết và bản EXPLAIN đầy đủ ở `docs/week-05/02_OPTIMIZATION_REPORT.md`. Có thể đo lại bằng
`python manage.py measure_queries --explain`.

## Những điều em học được

- Dùng `prefetch_related("comments")` mà quên `select_related("author")` bên trong thì vẫn còn N+1
  (45 query). Lỗi này em chỉ thấy khi nhìn số query trên debug-toolbar.
- Nạp nhiều dữ liệu xong phải chạy `ANALYZE`. Lần đo đầu PostgreSQL ước lượng chỉ có 31 dòng trong khi
  thực tế là 3.018, nên chọn kế hoạch chạy kém. Giờ lệnh seed tự chạy `ANALYZE`.
- `auto_now_add` bỏ qua giá trị mình truyền vào, nên muốn rải ngày tạo cho dữ liệu mẫu phải `bulk_update` sau.
- Console Windows không in được tiếng Việt. Lỗi in ra nằm trong transaction nên làm rollback cả lệnh seed.
  Em sửa `manage.py` cho xuất UTF-8.

## Kiểm thử

68 test chạy trên PostgreSQL, đều đạt. Tuần này thêm test cho service gán ticket, ràng buộc database, số liệu
thống kê, lệnh seed, và test giữ cho số query của trang danh sách và trang thống kê không tăng theo số dòng.

## Tuần sau

REST API với DRF. Phần lớn em đã làm trước nên tuần 6 em sẽ tập trung vào django-filter, bộ request Bruno,
kiểm tra bảo mật (truy cập ticket của người khác, thiếu token, dữ liệu sai) và so lại với đặc tả tuần 3.
