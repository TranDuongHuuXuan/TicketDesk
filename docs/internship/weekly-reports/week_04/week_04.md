# Báo cáo tuần 4 — Django core

Thực tập sinh: Trần Dương Hữu Xuân · Dự án: TicketDesk · Rainscales

## Tuần này em làm gì

Thứ 2 và thứ 3 em làm lại tutorial chính thức của Django (polls app, 8 phần) rồi mới quay về TicketDesk.
Làm xong tutorial em mới hiểu tại sao cấu trúc project lại chia `config/` và `apps/`.

Sau đó em dựng phần lõi của TicketDesk:

- Tách settings thành `base.py`, `dev.py`, `prod.py`. Biến môi trường đọc bằng django-environ.
- Custom User có trường `role` với 4 vai trò: khách hàng (REQUESTER), nhân viên hỗ trợ, quản lý, admin.
  Em làm cái này ngay từ đầu vì đổi user model sau khi đã có dữ liệu rất khó.
- Model Category, Ticket, Comment. `category` để PROTECT (không xoá được danh mục còn ticket),
  `assignee` để SET_NULL (nhân viên nghỉ thì ticket về trạng thái chưa gán), comment xoá theo ticket.
- Đăng ký các model vào Django admin, kể cả User có sửa được role.
- Các trang web cho ticket: danh sách có lọc và phân trang, xem chi tiết, tạo, sửa, xoá, bình luận.
  Em dùng class-based view (ListView, DetailView, CreateView, UpdateView, DeleteView).
- Đăng nhập và đăng xuất bằng view có sẵn của Django.
- Lệnh `python manage.py seed_demo` tạo tài khoản mẫu cho từng vai trò và vài ticket để demo.

Phân quyền em đặt trong `get_queryset`. Khách hàng chỉ lấy được ticket mình tạo, nhân viên chỉ thấy ticket
được gán, quản lý thấy hết. Nếu khách hàng gõ thẳng URL ticket của người khác thì nhận 404, vì ticket đó
không bao giờ được truy vấn ra. Form sửa cũng khác theo vai trò: khách hàng không có ô trạng thái, nhân viên
chỉ sửa được trạng thái và mức ưu tiên.

Ngoài ra em đã làm trước REST API cho ticket và đăng nhập JWT (nội dung tuần 6), có Swagger ở `/api/docs/`.

## Sửa theo góp ý của mentor

Mentor nhận xét em làm đúng đề nhưng có ba chỗ chưa ổn. Em đã sửa như sau.

1. Lệch stack. Em làm giao diện bằng Vue + Vite (SPA) trong khi giáo trình dùng Django + HTMX. Em chuyển
   toàn bộ giao diện về Django template. Những chỗ cần cập nhật một phần trang thì dùng HTMX: gõ từ khoá lọc
   danh sách, gửi bình luận, đổi trạng thái, gán người xử lý. Bỏ luôn cấu hình CORS vì không còn frontend
   riêng. Lý do và hệ quả em ghi ở `docs/adr/003-giao-dien-django-htmx.md`.
2. Màn Register sai nghiệp vụ. TicketDesk là helpdesk nội bộ. Khách hàng là nhân viên các phòng ban nên
   không có chuyện người ngoài tự tạo tài khoản. Em đã xoá API `/api/auth/register/` và màn đăng ký. Thay vào
   đó, tài khoản ADMIN cấp tài khoản và chọn vai trò ở trang `/accounts/users/`, và khoá tài khoản khi người
   dùng nghỉ việc.
3. Văn phong giống văn mẫu. Em viết lại các báo cáo và tài liệu cho ngắn gọn, nói cụ thể việc đã làm.

## Lỗi em tự phát hiện

- API đọc ticket bị lỗi `'PKOnlyObject' object has no attribute 'name'`. Nguyên nhân là DRF chỉ truyền id
  cho field quan hệ để tối ưu, trong khi em cần cả tên danh mục. Sửa bằng cách tắt
  `use_pk_only_optimization` trong `CategoryRelatedField`. Lỗi này làm 8 test API hỏng mà trước đó em không để ý.
- Test tệp đính kèm tạo "người được gán" nhưng lại để vai trò khách hàng, nên test sai từ dữ liệu. Em đã sửa lại.

## Kiểm thử

Test chạy bằng `python manage.py test apps` trên PostgreSQL. Phần giao diện web có test cho các trường hợp:
chưa đăng nhập bị chuyển về trang login, khách hàng không xem được ticket của người khác, khách hàng không
tự đổi trạng thái được, chỉ quản lý được xoá và gán, các request HTMX chỉ nhận lại phần HTML cần thay.

Tài liệu chi tiết: `docs/week-04/04_DJANGO_WEB_CRUD.md` (có trả lời câu hỏi cuối tuần).

## Vướng mắc

- Django 5 không cho đăng xuất bằng GET nữa, nên nút đăng xuất phải là form POST có CSRF token.
- Em mất khá lâu mới hiểu ẩn nút trên giao diện không phải là phân quyền.

## Tuần sau

ORM nâng cao và PostgreSQL: trang thống kê, seed 10.000 ticket, tìm và sửa N+1, thêm index, đo bằng EXPLAIN.
