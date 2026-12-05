# Tuần 09 — Câu hỏi kiểm tra cuối tuần

Thực tập sinh: Trần Dương Hữu Xuân · Chủ đề: Frontend căn bản

Câu trả lời có ví dụ lấy từ code TicketDesk.

---

## Câu 1. `{% block %}` và `{% include %}` khác nhau thế nào?

| | `{% block %}` | `{% include %}` |
|---|---|---|
| Cơ chế | Kế thừa: trang con `{% extends "base.html" %}` rồi **ghi đè** vùng cha để trống | **Chèn** nguyên một template khác vào chỗ đang đứng |
| Hướng | Con điền vào khung của cha | Cha (hoặc bất kỳ trang nào) gọi mảnh nhỏ |
| TicketDesk | `base.html` có `{% block content %}`, `{% block title %}`, `{% block extra_js %}`; trang thống kê ghi đè `extra_js` để nạp `stats-live.js` | `ticket_list.html` include `_ticket_table.html`; `ticket_detail.html` include `_ticket_summary.html`, `_comments.html` |

Tách mảnh bằng `include` còn có lợi cho HTMX: view trả **riêng** `_ticket_table.html` khi request có
`HX-Request`, cùng một file dùng cho cả trang đầy đủ lẫn phần thay thế.

## Câu 2. Vì sao request HTMX cũng cần CSRF token?

HTMX gửi `POST` như một form bình thường, kèm cookie đăng nhập. Nếu không có token, trang độc hại ở tên miền khác
có thể khiến trình duyệt của nhân viên gửi `POST /tickets/12/status/` mà họ không biết (tấn công CSRF). Django từ
chối mọi request thay đổi dữ liệu không có token đúng.

TicketDesk gửi token cho mọi request HTMX một lần ở `base.html`:

```html
<body hx-headers='{"X-CSRFToken": "{{ csrf_token }}"}'>
```

Có test kiểm tra header này luôn có trên trang. Ngược lại, `fetch` GET ở trang thống kê không cần token vì GET
không thay đổi dữ liệu.

## Câu 3. `hx-target` và `hx-swap` dùng để làm gì?

- `hx-target`: chọn **phần tử nhận** HTML server trả về (mặc định là chính phần tử phát request).
- `hx-swap`: chọn **cách chèn**: `innerHTML` (mặc định, thay nội dung bên trong), `outerHTML` (thay cả phần tử),
  `beforeend`, `afterbegin`…

Trong TicketDesk:

| Chỗ | `hx-target` | `hx-swap` | Vì sao |
|---|---|---|---|
| Ô tìm kiếm | `#ticket-table` | `innerHTML` | Giữ khung, thay bảng bên trong |
| Đổi trạng thái / gán | `#ticket-summary` | `outerHTML` | Server trả lại cả khối (kể cả thẻ `<article id="ticket-summary">`) |
| Dòng xuất Excel (tuần 8) | chính dòng `<tr>` | `outerHTML` | Dòng tự thay chính nó mỗi 2 giây tới khi xong |

## Câu 4. Thẻ meta viewport có tác dụng gì?

```html
<meta name="viewport" content="width=device-width, initial-scale=1">
```

Không có thẻ này, trình duyệt điện thoại giả vờ màn hình rộng ~980px rồi thu nhỏ cả trang — chữ bé tí, và các quy
tắc `@media (max-width: 640px)` **không bao giờ chạy** vì trình duyệt nghĩ màn hình rộng 980px. Có thẻ này thì bề
rộng trang = bề rộng thật của điện thoại (390px ở ảnh minh chứng), giao diện responsive mới hoạt động.

## Câu 5. Khi nào nên dùng SPA (React/Vue) thay vì template + HTMX?

**Nên SPA khi:** giao diện có nhiều trạng thái phức tạp ở phía client (kéo thả, sửa nhiều thứ cùng lúc rồi mới
lưu, cộng tác thời gian thực), cần chạy offline, hoặc cùng một API phục vụ cả web lẫn app di động.

**Template + HTMX đủ khi:** trang quản trị / CRUD / danh sách – chi tiết – form, như TicketDesk. Ưu điểm:

- một nơi render (server), quyền truy cập kiểm tra ở một chỗ (`get_queryset`);
- không có bước build JS, không phải đồng bộ trạng thái giữa client và server;
- tuần này chỉ cần khoảng 80 dòng JS tự viết (menu và `fetch` thống kê).

TicketDesk vẫn có REST API (tuần 6) nên sau này muốn làm app di động hay SPA thì gọi API đó, không phải viết lại
backend.

## Câu 6. HTML ngữ nghĩa (semantic) mang lại lợi ích gì?

- **Trình đọc màn hình** hiểu cấu trúc trang: nhảy thẳng tới `<main>`, `<nav aria-label="Điều hướng chính">`,
  đọc `<time datetime>` đúng ngày.
- **Công cụ tìm kiếm** hiểu phần nào là nội dung chính.
- **Code dễ đọc** hơn rừng `<div>`; ít phải thêm `role`/`aria` thủ công.

Tuần này TicketDesk dùng `<header>`, `<nav>`, `<main id="content">`, `<footer>`, `<article>` cho ticket và từng bình
luận, `<section>` cho khối bình luận, `<time datetime="…">` cho ngày giờ, `<th scope="col">`, `role="search"` cho
bộ lọc, và link "Bỏ qua tới nội dung chính" cho người dùng bàn phím.
