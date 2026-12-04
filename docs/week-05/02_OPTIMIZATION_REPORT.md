# Báo cáo tối ưu truy vấn — Tuần 05

## Môi trường đo

- PostgreSQL 16 (Docker, `localhost:5433`), Django 5.2, Python 3.11, máy dev Windows.
- Dữ liệu: 10.005 ticket, 10.093 bình luận, 4 danh mục, 20 khách hàng + 5 nhân viên seed.
- Lệnh tái lập:

```powershell
cd source/backend
python manage.py seed_demo
python manage.py seed_tickets --count 10000
python manage.py measure_queries --explain
```

`measure_queries` đếm query bằng `CaptureQueriesContext`, lấy thời gian tốt nhất trong 3 lần chạy.
Trên trình duyệt, django-debug-toolbar (panel SQL) cho cùng kết quả: số query, câu SQL trùng lặp
(“similar/duplicated queries”) và nút EXPLAIN cho từng câu.

## 1. Sửa lỗi N+1 (4 chỗ)

| Kịch bản | Trước (query / ms) | Sau (query / ms) | Cách sửa | Áp dụng ở |
|---|---|---|---|---|
| 1. Danh sách 50 ticket + danh mục / người tạo / người xử lý | 136 / 137.2 | 1 / 4.7 | `select_related("category", "created_by", "assignee")` | `TicketQuerysetMixin`, API `get_queryset`, admin `list_select_related` |
| 2. Cột “số bình luận” của 50 ticket | 51 / 53.3 | 1 / 2.2 | `annotate(comment_count=Count("comments"))` | `TicketListView` |
| 3. Bình luận + tác giả của 50 ticket | 94 / 105.1 | 2 / 6.9 | `Prefetch("comments", queryset=Comment.objects.select_related("author"))` | `TicketDetailView`, API serializer |
| 4. Khối lượng việc theo nhân viên | 15 / 17.3 | 1 / 4.7 | `annotate(open_count=Count(..., filter=Q(...)))` | `stats.py` |

Ghi chú kịch bản 3: chỉ dùng `prefetch_related("comments")` mà quên `select_related("author")` vẫn
còn 45 query / 49.0 ms — prefetch gom được bình luận nhưng mỗi bình luận vẫn tự query tác giả.
Đây là lỗi N+1 “ẩn” dễ bỏ sót nhất.

Cách nhận ra N+1: debug-toolbar hiển thị cùng một câu `SELECT ... FROM accounts_user WHERE id = %s`
lặp lại hàng chục lần với tham số khác nhau.

## 2. Số query của các trang thật (sau tối ưu)

| Endpoint (đăng nhập manager) | HTTP | Số query | Thời gian (ms) |
|---|---|---|---|
| Trang web `/tickets/` (20 dòng/trang) | 200 | 4 | 45.2 |
| Trang web `/tickets/stats/` | 200 | 7 | 27.3 |
| API `GET /api/tickets/?page_size=50` (kèm comments + attachments) | 200 | 6 | 20.6 |
| API `GET /api/tickets/stats/` | 200 | 7 | 25.3 |

Số query không tăng theo số dòng — được khoá bằng test:

- `test_list_page_query_count_does_not_grow_with_rows` (`assertNumQueries(4)` với 17 ticket),
- `test_statistics_use_fixed_number_of_queries` (`assertNumQueries(5)`).

Trang `/tickets/`: session + user + `COUNT(*)` cho phân trang + 1 query dữ liệu. Trang stats: session +
user + 5 query thống kê.

## 3. Index và EXPLAIN ANALYZE

Index thêm trong migration `0003_week05_indexes_constraints`. Để so sánh, `measure_queries --explain`
xoá index bên trong một transaction rồi rollback (DDL của PostgreSQL có transaction), nên không
ảnh hưởng database thật.

### 3.1 Ticket của một khách hàng, mới nhất trước — `(created_by, created_at DESC)`

Khách hàng có nhiều ticket nhất: 546 ticket (~5% bảng).

| | Kế hoạch | Dòng bị lọc bỏ | Execution time |
|---|---|---|---|
| Không có index | `Index Scan Backward using ticket_created_idx` + `Filter: created_by_id = 32` | 614 | 0.441 ms |
| Có index | `Index Scan using ticket_creator_created_idx`, `Index Cond: created_by_id = 32` | 0 | 0.053 ms |

Nhanh hơn ~8 lần: index ghép trả đúng 20 dòng đã sắp xếp sẵn, không phải đọc rồi bỏ 614 dòng.
Lợi ích tăng theo kích thước bảng (với 1 triệu ticket, số dòng bị bỏ tăng tương ứng).

### 3.2 Ticket trạng thái NEW, mới nhất trước — `(status, created_at DESC)`

NEW chiếm 3.018 / 10.005 dòng (30%).

| | Kế hoạch | Execution time |
|---|---|---|
| Không có index | `Index Scan Backward using ticket_created_idx` + `Filter: status = 'NEW'` (bỏ 53 dòng) | 0.077 ms |
| Có index | `Index Scan using ticket_status_created_idx` | 0.171 ms |

Nhận xét: ở 10k dòng, với điều kiện ít chọn lọc (30%), planner đọc theo `created_at` rồi
lọc cũng chỉ bỏ ~53 dòng để có 20 kết quả, nên index ghép không mang lại lợi ích đo được (chênh lệch
nằm trong sai số cache). Index này vẫn được giữ vì:

- nó thay thế index đơn `status` cũ (không tốn thêm index),
- nó có lợi khi trạng thái hiếm (ví dụ RESOLVED/CLOSED sau vài năm chiếm đa số, NEW chỉ còn vài %),
- nó phục vụ `COUNT(*) ... WHERE status = ...` của trang thống kê.

Không phải index nào cũng giúp, nên phải đo bằng EXPLAIN rồi mới quyết định. Index nào cũng tốn
thêm dung lượng và làm INSERT/UPDATE chậm hơn một chút.

### 3.3 Chạy ANALYZE sau khi nạp dữ liệu lớn

Lần đo đầu ngay sau `bulk_create`, planner ước lượng `rows=31` trong khi thực tế 3.018 dòng (thống kê
cũ), dẫn tới chọn kế hoạch kém (Bitmap Heap Scan + Sort). Sau `ANALYZE tickets_ticket` ước lượng đúng
(`rows=3018`). `seed_tickets` giờ tự chạy `ANALYZE` sau khi seed.

## 4. Các tối ưu khác

- `save(update_fields=[...])` trong service: chỉ UPDATE cột thay đổi.
- `assign_ticket` dùng `select_for_update()` trong `transaction.atomic` — tránh hai quản lý gán đè nhau.
- Seed bằng `bulk_create(batch_size=1000)`: 10.000 ticket + 10.000 bình luận trong ~6 giây.
- Trang thống kê dùng `aggregate` nhiều chỉ số trong một câu SELECT thay vì nhiều `count()`.

## 5. Việc còn lại

- API list trả `file_size` của attachment bằng `attachment.file.size`; với `USE_S3=True` mỗi file là một
  request HEAD tới MinIO (N+1 ở tầng storage, không phải DB). Nên lưu `size` vào cột của model khi upload.
- Tìm kiếm `icontains` trên `title/description` sẽ quét toàn bảng khi dữ liệu lớn; giải pháp tương lai là
  PostgreSQL full-text search (`SearchVector` + GIN index) hoặc `pg_trgm`.
