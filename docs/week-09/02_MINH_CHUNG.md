# Tuần 09 — Minh chứng

Ảnh chụp ngày 05/12/2026 bằng Playwright điều khiển Chrome trên server dev thật (PostgreSQL 10.006 ticket).
Điện thoại: 390×844 (cỡ iPhone 12–14), desktop: 1280×860. Ảnh dạng terminal là log thật hiển thị lại.
Thư mục: [`minh-chung/`](minh-chung/) · wireframe: [`wireframes/`](wireframes/).

## 1. Đối chiếu yêu cầu tuần 9 với kết quả

| Yêu cầu (theo giáo trình) | Kết quả | Minh chứng |
|---|---|---|
| **Thứ 2** — HTML ngữ nghĩa, Flexbox, Grid | `header/nav/main/article/section/footer/time`, link bỏ qua; Flexbox cho menu / form, Grid cho thẻ số liệu và bộ lọc | [app.css](../../source/backend/static/css/app.css) · [base.html](../../source/backend/templates/base.html) |
| **Thứ 2** — Flexbox Froggy, Grid Garden | Thực tập sinh tự chơi | `minh-chung/css-games/` (tự bổ sung) |
| **Thứ 3** — Layout chung cho toàn site | `base.html`: navbar, messages, footer, block `extra_js`; chọn CSS tự viết (lý do ở 01) | [desktop: danh sách](minh-chung/sau/desktop-2-danh-sach.png) · [desktop: thống kê](minh-chung/sau/desktop-5-thong-ke.png) |
| **Thứ 4** — 3 màn hình chính theo wireframe | Wireframe 5 màn hình (vẽ bổ sung) + giao diện thật tương ứng | [wireframe danh sách](wireframes/wireframe-2-danh-sach.png) · [chi tiết](wireframes/wireframe-3-chi-tiet.png) · [tạo ticket](wireframes/wireframe-4-tao-ticket.png) |
| **Thứ 5** — Tìm kiếm động (HTMX) | Gõ → chỉ bảng được thay, không tải lại trang, URL cập nhật | [13 tìm kiếm động](minh-chung/13-htmx-tim-kiem-dong.png) · [16 log request](minh-chung/16-log-tuong-tac.png) |
| **Thứ 5** — Đổi trạng thái không tải lại trang | `POST …/status/` + CSRF, chỉ khối thông tin được thay | [14 đổi trạng thái](minh-chung/14-htmx-doi-trang-thai.png) · [16 log](minh-chung/16-log-tuong-tac.png) |
| **Thứ 5** — Responsive | `@media (max-width: 640px)`: menu ☰, bảng → thẻ, bộ lọc 2 cột, ô nhập 16px | [17 so sánh danh sách](minh-chung/17-so-sanh-danh-sach.png) · [18 so sánh chi tiết](minh-chung/18-so-sanh-chi-tiet.png) |
| **Thứ 6** — Kiểm tra trên điện thoại | 5 màn hình chụp ở 390×844, trước và sau | [trước](minh-chung/truoc/) · [sau](minh-chung/sau/) · [11 menu đóng](minh-chung/11-dien-thoai-menu-dong.png) · [12 menu mở](minh-chung/12-dien-thoai-menu-mo.png) |
| **Thứ 6** — JavaScript cơ bản với fetch | Trang thống kê gọi `/api/tickets/stats/` khi bấm và mỗi 30 giây | [15 fetch](minh-chung/15-fetch-thong-ke.png) · [16 log: `GET /api/tickets/stats/ -> 200 [fetch()]`](minh-chung/16-log-tuong-tac.png) |
| **Thứ 6** — Giao diện 5 màn hình dùng được | Đăng nhập, danh sách, chi tiết, tạo ticket, thống kê — desktop và điện thoại | [sau/](minh-chung/sau/) |
| **Bài học** — custom tag / filter | `status_badge`, `is_overdue`, `time_ago`, `nav_current` (coverage 100%) | [ticket_ui.py](../../source/backend/apps/tickets/templatetags/ticket_ui.py) · [19 test](minh-chung/19-pytest-tuan-9.png) |
| **Bài tập 1** — 5 màn hình theo wireframe | Hoàn thành | mục 2 bên dưới |
| **Bài tập 2** — Lọc, tìm kiếm động bằng HTMX | Hoàn thành | [13](minh-chung/13-htmx-tim-kiem-dong.png) |
| **Bài tập 3** — Hiển thị tốt trên điện thoại | Hoàn thành | [17](minh-chung/17-so-sanh-danh-sach.png) · [18](minh-chung/18-so-sanh-chi-tiet.png) |
| Chất lượng | 236 test đạt, coverage 95%, ruff / mypy sạch | [20](minh-chung/20-pytest-coverage-ruff-mypy.png) |
| **Câu hỏi kiểm tra** (6 câu) | Đã trả lời | [03_CAU_HOI_KIEM_TRA.md](03_CAU_HOI_KIEM_TRA.md) |

## 2. Wireframe và giao diện thật

| Màn hình | Wireframe | Desktop | Điện thoại |
|---|---|---|---|
| 1. Đăng nhập | [ảnh](wireframes/wireframe-1-dang-nhap.png) | [ảnh](minh-chung/sau/desktop-1-dang-nhap.png) | [ảnh](minh-chung/sau/dien-thoai-1-dang-nhap.png) |
| 2. Danh sách | [ảnh](wireframes/wireframe-2-danh-sach.png) | [ảnh](minh-chung/sau/desktop-2-danh-sach.png) | [ảnh](minh-chung/sau/dien-thoai-2-danh-sach.png) |
| 3. Chi tiết | [ảnh](wireframes/wireframe-3-chi-tiet.png) | [ảnh](minh-chung/sau/desktop-3-chi-tiet.png) | [ảnh](minh-chung/sau/dien-thoai-3-chi-tiet.png) |
| 4. Tạo ticket | [ảnh](wireframes/wireframe-4-tao-ticket.png) | [ảnh](minh-chung/sau/desktop-4-tao-ticket.png) | [ảnh](minh-chung/sau/dien-thoai-4-tao-ticket.png) |
| 5. Thống kê | [ảnh](wireframes/wireframe-5-thong-ke.png) | [ảnh](minh-chung/sau/desktop-5-thong-ke.png) | [ảnh](minh-chung/sau/dien-thoai-5-thong-ke.png) |

![Wireframe danh sách](wireframes/wireframe-2-danh-sach.png)
![Wireframe chi tiết](wireframes/wireframe-3-chi-tiet.png)

## 3. Trước và sau trên điện thoại

![So sánh danh sách](minh-chung/17-so-sanh-danh-sach.png)
![So sánh chi tiết](minh-chung/18-so-sanh-chi-tiet.png)

## 4. Menu thu gọn

![Menu đóng](minh-chung/11-dien-thoai-menu-dong.png)
![Menu mở](minh-chung/12-dien-thoai-menu-mo.png)

## 5. HTMX và fetch — không tải lại trang

![Tìm kiếm động](minh-chung/13-htmx-tim-kiem-dong.png)
![Đổi trạng thái](minh-chung/14-htmx-doi-trang-thai.png)
![fetch thống kê](minh-chung/15-fetch-thong-ke.png)
![Log request mạng](minh-chung/16-log-tuong-tac.png)

## 6. Kiểm thử

![Test tuần 9](minh-chung/19-pytest-tuan-9.png)
![Toàn bộ test, coverage, ruff, mypy](minh-chung/20-pytest-coverage-ruff-mypy.png)
