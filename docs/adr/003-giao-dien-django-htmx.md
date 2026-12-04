# ADR 003: Giao diện dùng Django template + HTMX, bỏ Vue SPA

## Trạng thái

Đã chấp nhận (tuần 5, sau góp ý của mentor).

## Bối cảnh

Giáo trình chọn stack Django + HTMX cho phần giao diện. Ở các tuần trước em dựng một SPA bằng
Vue 3 + Vite trong `source/frontend`, gọi REST API bằng JWT. Mentor nhận xét đây là lệch stack.

Nhìn lại thì SPA làm dự án nặng thêm mà không được gì nhiều cho bài toán này:

- Phải duy trì hai dự án (Django và Node), hai bộ build, cấu hình CORS và lưu JWT ở trình duyệt.
- Phân quyền và validate phải viết hai lần (Vue và Django) hoặc chỉ dựa vào API.
- Các màn hình của TicketDesk đều là danh sách, form, chi tiết. Không có màn nào cần trạng thái phức tạp phía client.

## Quyết định

- Giao diện viết bằng Django template, class-based view và form, đăng nhập bằng session.
- Những chỗ cần cập nhật một phần trang (lọc danh sách, bình luận, đổi trạng thái, gán người xử lý,
  khoá tài khoản) dùng HTMX. View trả về partial khi request có header `HX-Request`, còn lại trả cả trang,
  nên tắt JavaScript vẫn dùng được.
- `htmx.min.js` (2.0.4) được tự host trong `source/backend/static/js/`, không phụ thuộc CDN.
- CSRF: `<body hx-headers='{"X-CSRFToken": ...}'>` để mọi request HTMX đều kèm token.
- REST API + JWT vẫn giữ (nội dung tuần 6) để tích hợp và kiểm thử bằng Swagger/Bruno, không dùng cho giao diện.
- Bỏ `django-cors-headers` vì không còn frontend chạy ở origin khác.
- Thư mục `source/frontend` (Vue) không còn dùng và sẽ được xoá khỏi repo.

## Hệ quả

- Chỉ còn một dự án cần chạy, deploy và test. Test giao diện viết bằng Django test client.
- Quy tắc phân quyền nằm một chỗ (`visible_tickets_for`, `services.py`), web và API dùng chung.
- Nếu sau này cần app mobile hoặc SPA thật thì vẫn còn REST API.
