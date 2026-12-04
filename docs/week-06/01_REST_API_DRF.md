# Tuần 06 — REST API với Django REST Framework

Mục tiêu tuần: xây API an toàn, có tài liệu, để frontend và đối tác gọi được từ bên ngoài.

Phần lớn khung API (DRF, JWT, Swagger, ViewSet ticket, phân quyền theo vai trò) đã làm từ tuần 4.
Tuần này hoàn thiện những phần giáo trình yêu cầu mà còn thiếu:

| Việc | Trạng thái đầu tuần | Sau tuần 6 |
|---|---|---|
| Serializer + validation | Có cho Ticket, Attachment | Thêm Category, Comment; tiêu đề ≥ 5 ký tự, mô tả không rỗng (giống form web) |
| Lọc danh sách | Viết tay trong `get_queryset` | **django-filter** (`TicketFilter`), giá trị sai trả 400 theo từng trường |
| CRUD cho mọi thực thể | Chỉ Ticket, Attachment | Thêm **Category** (`/api/categories/`) và **Comment** (`/api/tickets/{id}/comments/`) |
| Custom action | `assign`, `status` | Thêm **`close`**; gán / đóng ticket đã đóng trả **409** `ticket_closed` |
| Tài liệu API | Swagger UI | Swagger sạch cảnh báo + **bộ request Bruno** (`docs/week-06/Minh chứng/`) |
| Kiểm tra bảo mật | Một vài test | 9 test riêng: IDOR, thiếu token, token sai, dữ liệu sai (xem `02_KIEM_TRA_BAO_MAT.md`) |

## 1. Cấu hình

```python
# config/settings/base.py
INSTALLED_APPS += ["rest_framework", "django_filters", "drf_spectacular", ...]
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",  # cho trang web gọi API cùng trình duyệt
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
}
SIMPLE_JWT = {"ACCESS_TOKEN_LIFETIME": timedelta(minutes=15), "REFRESH_TOKEN_LIFETIME": timedelta(days=1)}
```

Thư viện mới: `django-filter==25.2` (đã thêm vào `requirements.txt`).

## 2. Danh sách endpoint

| Method | Endpoint | Ai được gọi | Ghi chú |
|---|---|---|---|
| POST | `/api/auth/login/` | Công khai | Trả `access` (15 phút) + `refresh` (1 ngày) |
| POST | `/api/auth/refresh/` | Có refresh token | Đổi lấy access token mới |
| POST | `/api/auth/logout/` | Có refresh token | Đưa refresh token vào blacklist |
| GET | `/api/auth/me/` | Đã đăng nhập | Thông tin tài khoản hiện tại |
| GET | `/api/auth/users/` | Admin | Danh sách tài khoản |
| GET | `/api/tickets/` | Đã đăng nhập | Khách: ticket của mình · Nhân viên: ticket được gán · Quản lý: tất cả |
| POST | `/api/tickets/` | Khách hàng, quản lý | Người tạo lấy từ token; không gửi được `status`, `created_by` |
| GET | `/api/tickets/{id}/` | Người xem được ticket | Không thấy được → 404 |
| PUT/PATCH | `/api/tickets/{id}/` | Theo vai trò | Khách: tiêu đề, mô tả, danh mục · Nhân viên: trạng thái, ưu tiên · Quản lý: tất cả |
| DELETE | `/api/tickets/{id}/` | Quản lý | Xóa cả file đính kèm sau khi commit |
| PATCH | `/api/tickets/{id}/assign/` | Quản lý | Chỉ gán cho nhân viên hỗ trợ đang hoạt động; ticket đã đóng → 409 |
| PATCH | `/api/tickets/{id}/status/` | Nhân viên được gán, quản lý | |
| POST | `/api/tickets/{id}/close/` | Nhân viên được gán, quản lý | **Mới.** Đã đóng → 409 `ticket_closed` |
| GET | `/api/tickets/stats/` | Quản lý | Thống kê (tuần 5) |
| GET/POST | `/api/tickets/{id}/comments/` | Người xem được ticket | **Mới.** Người viết lấy từ token; cũ trước, mới sau |
| GET/POST | `/api/tickets/{id}/attachments/` | Người tạo, nhân viên được gán, quản lý | Tuần 4 |
| GET/DELETE | `/api/tickets/{id}/attachments/{aid}/` | Như trên; xóa: người tải lên hoặc quản lý | Tuần 4 |
| GET | `/api/categories/` | Đã đăng nhập | **Mới.** Kèm `ticket_count` |
| POST/PUT/PATCH/DELETE | `/api/categories/…` | Quản lý | **Mới.** Danh mục đang có ticket → 409 `category_in_use` |
| GET | `/api/docs/`, `/api/redoc/`, `/api/schema/` | Công khai | Swagger UI, ReDoc, OpenAPI |

## 3. Serializer và validation

Serializer làm hai việc: chuyển model thành JSON khi đọc, và kiểm tra dữ liệu gửi lên trước khi lưu.

- **Tách serializer theo hành động**: `TicketCreateSerializer` chỉ nhận `title`, `description`, `category`;
  `TicketUpdateSerializer` tự bỏ các trường người dùng không được sửa theo vai trò; `TicketReadSerializer`
  dùng để trả về.
- **Trường không được gửi**: khi tạo ticket mà gửi `status` hay `created_by` thì trả 400 kèm tên trường,
  không im lặng bỏ qua — để client biết mình đang gửi sai.
- **Trường chỉ đọc** (`read_only_fields`): `CommentSerializer` có `author`, `ticket` chỉ đọc; client gửi kèm
  cũng bị bỏ qua, người viết luôn là người đang đăng nhập.
- **Validate theo trường**: `validate_title` (≥ 5 ký tự, tự cắt khoảng trắng), `validate_description`,
  `CategorySerializer.validate_name` (không trùng, không phân biệt hoa thường), `validate_content` (≤ 5000 ký tự).
  Quy tắc tiêu đề dùng chung với form web để web và API không lệch nhau.

## 4. Lọc, tìm kiếm, sắp xếp, phân trang

```
GET /api/tickets/?status=in-progress&priority=high&category=2&unassigned=true
                 &created_after=2026-12-01&created_before=2026-12-04
                 &search=máy in&ordering=-priority&page=2&page_size=20
```

| Tham số | Nguồn | Ví dụ |
|---|---|---|
| `status` | django-filter (`TicketFilter`) | `new`, `IN_PROGRESS`, `in-progress` |
| `priority` | django-filter | `3` hoặc `high` |
| `category`, `assignee`, `created_by` | django-filter | ID số |
| `unassigned` | django-filter | `true` |
| `created_after`, `created_before` | django-filter | `YYYY-MM-DD` |
| `search` | `SearchFilter` | tìm trong tiêu đề, mô tả, tên danh mục |
| `ordering` | `OrderingFilter` | `created_at`, `updated_at`, `priority`, thêm `-` để giảm dần |
| `page`, `page_size` | `PageNumberPagination` | mặc định 10, tối đa 100 (bình luận: 20) |

Bộ lọc luôn chạy **sau** `get_queryset()` đã giới hạn theo người dùng, nên lọc không bao giờ làm lộ thêm dữ liệu:
khách hàng gửi `?created_by=<id khách khác>` chỉ nhận danh sách rỗng.

Giá trị sai trả 400 theo đúng trường, ví dụ `?status=DONE`:

```json
{"status": ["Hãy chọn một lựa chọn hợp lệ. DONE không phải là một trong các lựa chọn khả thi."]}
```

## 5. Xác thực và phân quyền

Hai lớp bảo vệ:

1. **`get_queryset()`** — chỉ trả dữ liệu người dùng được thấy (`visible_tickets_for(user)`). Ticket của người
   khác không có trong queryset nên `get_object()` trả **404**, và action `list` (không gọi
   `has_object_permission`) cũng không lộ dữ liệu.
2. **`TicketPermission`** — `has_permission` kiểm tra ở mức view (ai được tạo ticket),
   `has_object_permission` kiểm tra từng hành động trên một ticket (khách không được đổi trạng thái, đóng hay
   gán; nhân viên chỉ đổi trạng thái / đóng ticket được gán).

Lỗi nghiệp vụ từ `services.py` được chuyển thành mã HTTP rõ ràng:

```python
@action(detail=True, methods=["post"], url_path="close")
def close(self, request, pk=None):
    ticket = self.get_object()
    try:
        ticket = services.close_ticket(ticket.pk)   # select_for_update + kiểm tra đã đóng
    except services.TicketClosedError as exc:
        return Response({"detail": str(exc), "code": "ticket_closed"}, status=409)
    return Response(self._read(ticket.pk))
```

## 6. Tài liệu API và bộ request

- Swagger UI: `http://127.0.0.1:8000/api/docs/` — bấm **Authorize**, dán access token. Schema sinh bằng
  drf-spectacular, `manage.py spectacular --validate` không còn cảnh báo (đã thêm type hint cho các trường
  `SerializerMethodField` và `swagger_fake_view` cho view lồng theo ticket).
- Bruno: mở thư mục `docs/week-06/Minh chứng/` bằng Bruno, chọn môi trường **local**, chạy lần lượt:

| Thư mục | Nội dung |
|---|---|
| `01-Auth` | Đăng nhập 3 vai trò (tự lưu token vào biến môi trường), lấy id nhân viên, refresh, sai mật khẩu |
| `02-Tickets` | Tạo → xem → sửa → gán → đổi trạng thái → đóng → đóng lần nữa (409) → gán ticket đã đóng (409) → thống kê |
| `03-Comments` | Thêm, xem, bình luận rỗng (400) |
| `04-Categories` | Xem, khách tạo (403), quản lý tạo, xóa danh mục đang dùng (409) |
| `05-Security` | Khách khác tạo ticket, rồi khách 1 thử đọc / sửa / xóa / bình luận (404); thiếu token, token giả (401); dữ liệu sai (400) |

Mỗi request có khối `tests` tự kiểm tra mã trạng thái. Tài khoản lấy từ `python manage.py seed_demo`
(mật khẩu `Demo@12345`).

## 7. File đã thay đổi

| File | Thay đổi |
|---|---|
| `apps/tickets/api/filters.py` | Mới: `TicketFilter` (django-filter) |
| `apps/tickets/api/resource_views.py` | Mới: `CategoryViewSet`, `TicketCommentListCreateView` |
| `apps/tickets/api/ticket_views.py` | Dùng `DjangoFilterBackend`, bỏ lọc viết tay; thêm action `close`; 409 khi gán ticket đã đóng |
| `apps/tickets/api/ticket_serializers.py` | Validate tiêu đề / mô tả; thêm `CategorySerializer`, `CommentSerializer` |
| `apps/tickets/api/permissions.py` | Nhân viên được gán được gọi `close` |
| `apps/tickets/api/urls.py`, `config/urls.py` | Route bình luận và `/api/categories/` |
| `apps/tickets/services.py` | Thêm `close_ticket()` |
| `config/settings/base.py`, `requirements.txt` | `django_filters`, `DEFAULT_FILTER_BACKENDS` |
| `apps/tickets/test_week06_api.py` | Mới: 25 test |
| `apps/tickets/test_ticket_api.py` | Gán ticket đã đóng: kỳ vọng 409 thay vì 400 |
| `docs/week-06/Minh chứng/` | Mới: 40 request Bruno |
