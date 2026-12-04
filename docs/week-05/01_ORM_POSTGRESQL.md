# Tuần 05 — ORM nâng cao và PostgreSQL

Ghi chú kỹ thuật tuần 5. Báo cáo số liệu nằm ở `02_OPTIMIZATION_REPORT.md`.

## 1. Đối chiếu yêu cầu giáo trình

| Yêu cầu Tuần 05 | Trạng thái | Vị trí |
|---|---|---|
| PostgreSQL chạy bằng Docker | Xong | `docker-compose.yml` (dịch vụ `db`, postgres:16, cổng 5433) |
| TicketDesk chạy trên PostgreSQL (thay SQLite) | Xong | `config/settings/base.py` → `DATABASES` dùng `django.db.backends.postgresql` |
| QuerySet: filter, exclude, Q, F, order_by | Xong | `apps/tickets/stats.py`, `views.py` (lọc + tìm kiếm bằng `Q`) |
| annotate, aggregate, values — trang thống kê | Xong | `/tickets/stats/` và `GET /api/tickets/stats/` |
| Seed ~10.000 ticket | Xong | `python manage.py seed_tickets --count 10000` |
| django-debug-toolbar | Xong | chỉ bật trong `config/settings/dev.py` |
| Tìm và sửa ≥ 3 chỗ N+1 | Xong (4 chỗ) | xem `02_OPTIMIZATION_REPORT.md` |
| Thêm index, đo EXPLAIN | Xong | migration `0003_week05_indexes_constraints`, `measure_queries --explain` |
| Unique/Check constraint ở database | Xong | `ticket_title_not_empty`, `ticket_priority_valid`; `Category.name` unique |
| `transaction.atomic`, `select_for_update` | Xong | `apps/tickets/services.py` → `assign_ticket`, `change_status`, `add_comment`, `delete_ticket` |
| Data migration | Xong | `apps/tickets/migrations/0004_default_categories.py` |
| Báo cáo số query / thời gian trước–sau | Xong | `02_OPTIMIZATION_REPORT.md` |

## 2. Chạy PostgreSQL và psql

```powershell
# từ thư mục gốc dự án
docker compose up -d db
docker compose exec db psql -U <POSTGRES_USER> -d <POSTGRES_DB>   # giá trị lấy từ .env
```

Một số lệnh psql đã dùng:

```sql
\dt                                  -- liệt kê bảng
\d tickets_ticket                    -- cấu trúc bảng, index, constraint
SELECT status, COUNT(*) FROM tickets_ticket GROUP BY status;
SELECT u.username, COUNT(t.id)
FROM accounts_user u LEFT JOIN tickets_ticket t ON t.assignee_id = u.id
WHERE u.role = 'SUPPORT_AGENT' GROUP BY u.username ORDER BY 2 DESC;
```

## 3. Trang thống kê (annotate / aggregate)

`apps/tickets/stats.py` → `ticket_statistics()` — 5 query cố định, không phụ thuộc số ticket
(có test `assertNumQueries(5)`):

| Số liệu | Kỹ thuật ORM |
|---|---|
| Tổng, đang mở, mở chưa gán, “cần xử lý gấp”, thời gian xử lý TB | 1 `aggregate()` với nhiều `Count(filter=Q(...))`, `Avg(F("updated_at") - F("created_at"))` |
| Theo trạng thái / ưu tiên | `values("status").annotate(total=Count("id"))` → `GROUP BY` |
| Theo danh mục | `Category.objects.annotate(total=Count("tickets"))` → `LEFT JOIN` + `GROUP BY` |
| Theo nhân viên (đang mở / đã xử lý / tổng) | `User.objects.annotate(open_count=Count("assigned_tickets", filter=Q(...)))` |

“Cần xử lý gấp” = `status=NEW` và (`created_at` quá 3 ngày hoặc ưu tiên Cao) — ví dụ kết hợp `Q & (Q | Q)`.

## 4. Service layer: transaction và khoá dòng

```python
@transaction.atomic
def assign_ticket(ticket_id: int, agent: User) -> Ticket:
    if agent.role != User.Role.SUPPORT_AGENT or not agent.is_active:
        raise InvalidAssigneeError(...)
    ticket = Ticket.objects.select_for_update().get(pk=ticket_id)   # khoá dòng
    if ticket.status == Ticket.Status.CLOSED:
        raise TicketClosedError("Ticket đã đóng, không thể gán.")
    ticket.assignee = agent
    if ticket.status == Ticket.Status.NEW:
        ticket.status = Ticket.Status.IN_PROGRESS
    ticket.save(update_fields=[...])                                # chỉ UPDATE cột thay đổi
    return ticket
```

- Web (`TicketAssignView`) và API (`PATCH /api/tickets/{id}/assign/`) cùng gọi hàm này → quy tắc nằm một chỗ.
  API trả 400 khi gán ticket đã đóng.
- `add_comment` tạo comment và cập nhật `updated_at` của ticket trong cùng transaction.
- `delete_ticket` xoá file đính kèm trong `transaction.on_commit` — chỉ xoá file khi DB đã commit thành công.

## 5. Ràng buộc và index (migration 0003)

```python
indexes = [
    models.Index(fields=["status", "-created_at"], name="ticket_status_created_idx"),
    models.Index(fields=["created_by", "-created_at"], name="ticket_creator_created_idx"),
    models.Index(fields=["assignee", "status"], name="ticket_assignee_status_idx"),
    models.Index(fields=["priority"], name="ticket_priority_idx"),
    models.Index(fields=["created_at"], name="ticket_created_idx"),
]
constraints = [
    models.CheckConstraint(condition=~models.Q(title=""), name="ticket_title_not_empty"),
    models.CheckConstraint(condition=models.Q(priority__in=[1, 2, 3]), name="ticket_priority_valid"),
]
```

- Index đơn `status` cũ được thay bằng index ghép `(status, created_at DESC)` — vẫn phục vụ được
  `WHERE status = ...` vì `status` là cột đầu.
- Comment có thêm index `(ticket, created_at)` cho truy vấn “bình luận của ticket theo thứ tự thời gian”.
- Constraint được PostgreSQL kiểm tra trực tiếp: insert tiêu đề rỗng hoặc priority = 9 → `IntegrityError`
  (có test `ConstraintTests`), kể cả khi ai đó bỏ qua form/serializer.

## 6. Data migration (0004)

`0004_default_categories.py` dùng `RunPython` + `apps.get_model("tickets", "Category")` (model lịch sử,
không import trực tiếp) để tạo 4 danh mục mặc định: Phần cứng, Phần mềm, Mạng, Tài khoản. Hàm reverse
chỉ xoá danh mục mặc định chưa có ticket nào dùng (vì `category` là PROTECT).

## 7. Seed dữ liệu lớn

```powershell
python manage.py seed_demo                    # tài khoản demo theo vai trò
python manage.py seed_tickets --count 10000   # ~6 giây trên máy dev
python manage.py seed_tickets --count 10000 --clear   # xoá ticket [seed] cũ rồi tạo lại
python manage.py measure_queries --explain    # đo trước/sau + EXPLAIN ANALYZE
```

`seed_tickets` dùng `bulk_create(batch_size=1000)` thay vì 10.000 lệnh INSERT riêng, rải `created_at`
trong 6 tháng bằng `bulk_update` (vì `auto_now_add` bỏ qua giá trị truyền vào), tạo thêm ~10.000 bình
luận, rồi chạy `ANALYZE` để planner của PostgreSQL có thống kê mới. Ticket seed có tiền tố `[seed]`.

## 8. Câu hỏi kiểm tra cuối tuần

1. “QuerySet lazy” nghĩa là gì? Tạo hoặc nối `filter()` không chạy SQL. SQL chỉ chạy khi cần dữ liệu:
   lặp, `list()`, `len()`, `bool()`, cắt có bước, in ra. Ví dụ trong `TicketListView.get_queryset`
   nối nhiều `filter()` nhưng chỉ tốn 1 query khi template lặp qua danh sách.
2. select_related vs prefetch_related? `select_related` dùng JOIN trong 1 query, cho ForeignKey /
   OneToOne (category, created_by, assignee). `prefetch_related` chạy query riêng rồi ghép trong Python,
   cho quan hệ ngược / ManyToMany (comments, attachments). Kết hợp được: `Prefetch("comments",
   queryset=Comment.objects.select_related("author"))`.
3. Khi nào thêm index, cái giá là gì? Khi cột thường nằm trong WHERE / ORDER BY / JOIN trên bảng lớn
   và điều kiện lọc đủ chọn lọc. Giá: tốn dung lượng, làm chậm INSERT/UPDATE. Đo thực tế ở báo cáo:
   index `(status, created_at)` gần như không giúp khi `status=NEW` chiếm 30% bảng 10k dòng, nhưng
   index `(created_by, created_at)` giúp rõ khi lọc theo 1 khách hàng (~5%).
4. transaction.atomic và select_for_update trong assign_ticket? `atomic` đảm bảo các bước cùng thành
   công hoặc cùng huỷ. `select_for_update` khoá dòng ticket đến hết transaction, nên hai quản lý gán
   cùng lúc sẽ chạy tuần tự, không ghi đè nhau (race condition).
5. F() dùng khi nào? Khi cần tham chiếu giá trị cột ngay trong database (cộng dồn, so sánh/tính
   hiệu hai cột) mà không kéo về Python — ví dụ `F("updated_at") - F("created_at")` để tính thời gian xử lý
   trung bình, hoặc `update(priority=F("priority") + 1)`.
6. save(update_fields=[...]) có lợi gì? Chỉ UPDATE các cột chỉ định: nhanh hơn và không ghi đè cột
   khác mà request khác vừa sửa. Lưu ý phải thêm `updated_at` vào danh sách thì `auto_now` mới được ghi.
