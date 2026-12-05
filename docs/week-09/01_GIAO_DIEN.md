# Tuần 09 — Frontend căn bản

Mục tiêu tuần: giao diện dùng được bằng Django template, không cần SPA.

Từ tuần 4–5 TicketDesk đã chuyển giao diện sang Django template + HTMX, nên tuần này em rà lại từng yêu cầu của
giáo trình và làm phần còn thiếu:

| Việc | Đầu tuần | Sau tuần 9 |
|---|---|---|
| Wireframe | Không có (tuần 3 chỉ có database, API) | 5 màn hình, desktop + điện thoại ([wireframes/](wireframes/)) |
| CSS | ~40 dòng viết thẳng trong `base.html` | `static/css/app.css`: Flexbox, Grid, `@media` cho điện thoại |
| Điện thoại | Bảng 9 cột bị bóp, cuộn ngang; menu chiếm nửa màn hình | Bảng thành thẻ, menu thu gọn ☰, ô nhập 16px, nút to |
| HTML ngữ nghĩa | `header`, `nav`, `main` | Thêm `article`, `section`, `footer`, `time`, `aria-*`, link "bỏ qua tới nội dung" |
| Template tag / filter | Chưa có | `status_badge`, `is_overdue`, `time_ago`, `nav_current` |
| JavaScript | Chỉ có HTMX | `app.js` (menu: DOM + sự kiện), `stats-live.js` (`fetch` API thống kê) |
| HTMX | Tìm kiếm / lọc, đổi trạng thái, gán, bình luận | Giữ nguyên, thêm minh chứng "không tải lại trang" |
| Test | 208 đạt | 236 đạt (+28 test tuần 9), coverage 95% |

Minh chứng: [02_MINH_CHUNG.md](02_MINH_CHUNG.md).

## 1. Bootstrap hay Tailwind?

Giáo trình cho chọn một trong hai. Em **giữ CSS tự viết** vì:

- giao diện chỉ khoảng 10 màn hình, `app.css` khoảng 130 dòng là đủ;
- không phụ thuộc CDN (HTMX cũng tự host từ tuần 4), chạy được cả khi mạng nội bộ chặn internet;
- tuần này mục tiêu là hiểu Flexbox / Grid / `@media`, viết tay giúp thấy rõ từng quy tắc.

Nếu sau này giao diện lớn hơn nhiều, Bootstrap là lựa chọn nhanh nhất vì không cần bước build.

## 2. Template kế thừa

```
base.html                      khung chung: <header> + <nav>, messages, <main>, <footer>
├── tickets/ticket_list.html   {% block content %} + include _ticket_table.html (HTMX thay riêng bảng)
├── tickets/ticket_detail.html include _ticket_summary.html, _comments.html (HTMX thay từng khối)
├── tickets/ticket_form.html
├── tickets/ticket_stats.html  {% block extra_js %} nạp stats-live.js
└── registration/login.html
```

`base.html` có thêm `{% block extra_head %}` và `{% block extra_js %}` để trang con nạp script riêng.
`<body hx-headers='{"X-CSRFToken": "{{ csrf_token }}"}'>` gửi CSRF token trong mọi request HTMX.

## 3. Flexbox, Grid và responsive

```css
.site-header .bar { display: flex; gap: 16px; align-items: center; }            /* thanh menu */
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); } /* thẻ số liệu */

@media (max-width: 640px) {
  .site-nav { display: none; } .site-nav.open { display: flex; }   /* menu ☰ */
  .filters { display: grid; grid-template-columns: 1fr 1fr; }      /* bộ lọc 2 cột */
  .table-cards thead { display: none; }                            /* bảng → thẻ */
  .table-cards td::before { content: attr(data-label); }           /* nhãn cột lấy từ HTML */
  .table-cards .col-optional { display: none; }                    /* ẩn cột phụ */
  input, select, textarea { font-size: 16px; }                      /* iPhone không tự phóng to */
}
```

Bảng ticket trên điện thoại: thay vì cuộn ngang 9 cột, mỗi dòng thành một thẻ, mỗi ô hiện nhãn cột từ
`data-label` trong HTML. Ẩn 2 cột ít quan trọng (người tạo, số bình luận). Ticket cần xử lý gấp có viền cam.

## 4. Custom template tag / filter

[`apps/tickets/templatetags/ticket_ui.py`](../../source/backend/apps/tickets/templatetags/ticket_ui.py):

| Tag / filter | Dùng ở đâu | Vì sao |
|---|---|---|
| `{% status_badge ticket %}` | Bảng, trang chi tiết | Một chỗ duy nhất quyết định nhãn trạng thái trông thế nào |
| `ticket\|is_overdue` | Viền cam + nhãn "Gấp" | Dùng **chung quy tắc** với thống kê và email nhắc của tuần 8 (`stats.is_overdue`); có test so sánh kết quả với truy vấn database |
| `created_at\|time_ago` | Bảng, bình luận, "cập nhật …" | "3 giờ trước" dễ đọc hơn ngày giờ đầy đủ; giờ đầy đủ vẫn có trong `<time title>` |
| `{% nav_current request "tickets:stats" %}` | Menu | In đậm mục đang xem + `aria-current="page"`; so theo tên view vì `/tickets/stats/` cũng bắt đầu bằng `/tickets/` |

## 5. HTMX

Giữ nguyên từ tuần 4–5, minh chứng lần này đo bằng Playwright (biến JS gắn vào trang còn nguyên = không tải lại):

| Tương tác | Request nền | Tải lại trang? |
|---|---|---|
| Gõ "máy chiếu" vào ô tìm kiếm (chờ 300ms) | `GET /tickets/?q=…` + `HX-Request: true`, server trả **chỉ phần bảng** | Không; URL vẫn cập nhật (`hx-push-url`) |
| Nhân viên đổi trạng thái | `POST /tickets/10011/status/` + CSRF, server trả khối thông tin ticket | Không |

## 6. JavaScript cơ bản

- [`static/js/app.js`](../../source/backend/static/js/app.js): nút ☰ mở / đóng menu (`addEventListener`,
  `classList.toggle`), cập nhật `aria-expanded`, phím Esc đóng menu.
- [`static/js/stats-live.js`](../../source/backend/static/js/stats-live.js): `fetch("/api/tickets/stats/")` khi
  bấm "Làm mới" và tự động mỗi 30 giây (bỏ qua khi tab bị ẩn); cập nhật các ô `data-stat`, số nào đổi thì nhấp
  nháy; lỗi mạng thì báo "số liệu có thể đã cũ". API nhận phiên đăng nhập của trình duyệt (SessionAuthentication),
  GET không cần CSRF.
- Có test kiểm tra **mọi `data-stat` trên trang đều có trong JSON của API**: đổi tên trường ở API thì test đỏ,
  không để JS âm thầm hỏng.

## 7. Sửa thêm khi kiểm tra trên điện thoại

- Ô "Gán cho" hiện `agent1 (SUPPORT_AGENT)` (chuỗi kỹ thuật của `User.__str__`) → hiện "Họ tên (username)".
- Ô "Danh mục" hiện `---------` → "— Chọn danh mục —".
- Trình duyệt báo 404 `/favicon.ico` ở mọi trang → thêm favicon SVG.

## 8. Việc thực tập sinh tự làm

Flexbox Froggy và Grid Garden (Thứ 2): chơi trên trình duyệt, chụp màn hình màn cuối, lưu vào
`docs/week-09/minh-chung/css-games/`.

## 9. Kiểm thử

```
python -m pytest
236 passed, 4 xfailed
```

28 test mới trong `apps/tickets/tests/test_week09.py`: tag / filter (kể cả `is_overdue` khớp với truy vấn
database), layout chung (viewport, link bỏ qua, landmark, nút menu, CSRF cho HTMX), mục menu đang xem, file tĩnh
tồn tại, quy tắc `@media`, mỗi ô bảng có `data-label`, HTMX trả về chỉ phần bảng, hợp đồng `data-stat` ↔ API.
`ticket_ui.py` coverage 100%; ruff, mypy sạch.
