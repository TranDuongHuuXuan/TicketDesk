# Tuần 4: giao diện web Django + HTMX

Giao diện TicketDesk là Django template, class-based view và form, đăng nhập bằng session. HTMX dùng cho
những chỗ chỉ cần thay một phần trang. Trước đây giao diện là SPA Vue, lý do đổi xem ở
`docs/adr/003-giao-dien-django-htmx.md`.

## Settings

```
config/settings/
  base.py   phần dùng chung: apps, database PostgreSQL, DRF, JWT, storage
  dev.py    DEBUG bật, django-debug-toolbar (tự tắt khi chạy test)
  prod.py   DEBUG tắt, bắt buộc khai báo DJANGO_ALLOWED_HOSTS, cookie Secure
```

`manage.py` mặc định dùng `dev`, còn `wsgi.py` và `asgi.py` mặc định dùng `prod`. Muốn đổi thì đặt
biến `DJANGO_SETTINGS_MODULE`.

## Các trang

| URL | Việc | Ai dùng được |
|---|---|---|
| `/accounts/login/`, `/accounts/logout/` | Đăng nhập, đăng xuất (logout là POST) | Mọi người |
| `/tickets/` | Danh sách, lọc theo từ khoá, trạng thái, ưu tiên; 20 dòng một trang | Đã đăng nhập |
| `/tickets/new/` | Tạo ticket | Khách hàng, quản lý |
| `/tickets/<id>/` | Chi tiết, bình luận, đổi trạng thái, gán người xử lý | Ai xem được ticket |
| `/tickets/<id>/edit/` | Sửa ticket | Người tạo (khi chưa đóng), nhân viên được gán, quản lý |
| `/tickets/<id>/delete/` | Xoá | Quản lý |
| `/tickets/stats/` | Thống kê (tuần 5) | Quản lý |
| `/accounts/users/` | Danh sách tài khoản, cấp mới, khoá/mở khoá | Admin |

Không có trang đăng ký. TicketDesk dùng nội bộ, nên tài khoản do admin cấp ở `/accounts/users/new/`, kèm
vai trò. Khi ai đó nghỉ việc thì admin khoá tài khoản thay vì xoá, để giữ lại lịch sử ticket.

## Phân quyền

Web và API dùng chung hàm `visible_tickets_for(user)`:

- khách hàng chỉ thấy ticket mình tạo,
- nhân viên hỗ trợ chỉ thấy ticket được gán cho mình,
- quản lý và admin thấy tất cả.

Hàm này được gọi trong `get_queryset` của mọi view, nên gõ thẳng URL ticket của người khác sẽ nhận 404.

Form sửa khác nhau theo vai trò. Khách hàng sửa tiêu đề, mô tả, danh mục, ưu tiên. Nhân viên chỉ sửa trạng
thái và ưu tiên. Quản lý sửa được hết. Khách hàng có cố gửi thêm `status=CLOSED` thì cũng bị bỏ qua vì form
của họ không có trường đó.

## HTMX dùng ở đâu

`htmx.min.js` 2.0.4 nằm trong `static/js/`. CSRF token gắn sẵn ở thẻ body:

```html
<body hx-headers='{"X-CSRFToken": "{{ csrf_token }}"}'>
```

View kiểm tra header `HX-Request`. Có header thì trả partial, không có thì trả cả trang như bình thường,
nên trình duyệt tắt JavaScript vẫn dùng được.

| Thao tác | Request | Phần được thay |
|---|---|---|
| Gõ từ khoá, đổi bộ lọc, chuyển trang | `hx-get` tới `/tickets/`, đợi 300 ms sau khi gõ, cập nhật URL | `_ticket_table.html` |
| Gửi bình luận | `hx-post` tới `/tickets/<id>/` | `_comments.html` |
| Đổi trạng thái | `hx-post` tới `/tickets/<id>/status/` | `_ticket_summary.html` |
| Gán người xử lý | `hx-post` tới `/tickets/<id>/assign/` | `_ticket_summary.html` (lỗi hiện ngay trong khối) |
| Khoá/mở khoá tài khoản | `hx-post` tới `/accounts/users/<id>/toggle-active/` | một dòng `_account_row.html` |

Ví dụ form lọc:

```html
<form method="get"
      hx-get="{% url 'tickets:list' %}"
      hx-target="#ticket-table"
      hx-push-url="true"
      hx-trigger="input changed delay:300ms from:#id_q, change from:select, submit">
```

Phía view:

```python
def get_template_names(self):
    if is_htmx(self.request):
        return ["tickets/_ticket_table.html"]
    return [self.template_name]
```

## Dữ liệu mẫu

```powershell
cd source/backend
python manage.py migrate
python manage.py seed_demo
```

Tạo các tài khoản admin, manager, agent1, agent2, customer1, customer2, mật khẩu `Demo@12345` (chỉ dùng ở
máy local, đổi được bằng `--password`). Chạy lại nhiều lần không bị trùng.

## Test

- `apps/tickets/test_web_views.py`: các trang ticket, phân quyền, và các request HTMX chỉ nhận partial.
- `apps/accounts/test_web_accounts.py`: chỉ admin vào được trang tài khoản, cấp tài khoản có vai trò, khoá
  tài khoản bằng HTMX, không tự khoá chính mình.
- `apps/accounts/tests.py`: `/api/auth/register/` trả 404.

## Câu hỏi cuối tuần

1. makemigrations và migrate khác nhau thế nào?
   `makemigrations` so model với các file migration đã có rồi sinh file mới, chưa đụng tới database.
   `migrate` mới chạy các file chưa áp vào database và ghi lại trong bảng `django_migrations`.

2. Chọn `on_delete` cho Ticket thế nào?
   `category` để PROTECT vì không muốn xoá danh mục khi còn ticket. `assignee` để SET_NULL để nhân viên
   nghỉ thì ticket quay về chưa gán. `created_by` đang để CASCADE, nhưng vì giờ admin khoá tài khoản chứ
   không xoá nên thực tế ticket không bị mất.

3. `auto_now` và `auto_now_add`?
   `auto_now_add` ghi thời điểm tạo một lần. `auto_now` ghi lại mỗi lần `save()`. Cả hai đều bỏ qua giá trị
   mình tự truyền vào lúc tạo.

4. CSRF token để làm gì?
   Để trang web khác không giả mạo được request POST thay người dùng. Form nào POST cũng phải có token.
   Với HTMX thì token được gửi qua header `X-CSRFToken`.

5. Sao phải lọc trong `get_queryset` mà không chỉ ẩn nút?
   Ẩn nút thì người dùng vẫn gõ được URL. Lọc ở queryset thì dữ liệu không được trả về, kết quả là 404.

6. Khi nào dùng function-based view, khi nào dùng class-based view?
   CRUD bình thường thì dùng generic CBV cho đỡ lặp code. Luồng xử lý đặc biệt, ngắn thì FBV hoặc `View`
   đơn giản dễ đọc hơn, ví dụ `TicketStatusView` và `AccountToggleActiveView` chỉ có một hàm `post`.
