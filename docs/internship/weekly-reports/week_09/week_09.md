# Báo cáo tuần 9 — Frontend căn bản

Thực tập sinh: Trần Dương Hữu Xuân · Dự án: TicketDesk · Rainscales

## Tuần này em làm gì

Từ tuần 4–5 em đã làm giao diện bằng Django template + HTMX, nên tuần này em so từng yêu cầu của giáo trình với
giao diện hiện có, chụp lại trên kích thước điện thoại để tìm chỗ chưa ổn, rồi làm phần còn thiếu:

- **Wireframe** 5 màn hình chính (đăng nhập, danh sách, chi tiết, tạo ticket, thống kê) cho desktop và điện thoại.
  Tuần 3 em chỉ làm thiết kế database và API nên chưa có wireframe; em vẽ bổ sung và đối chiếu với giao diện thật.
- **CSS** tách khỏi `base.html` thành `static/css/app.css`: Flexbox cho thanh menu và form, Grid cho thẻ số liệu và
  bộ lọc, `@media (max-width: 640px)` cho điện thoại. Em giữ CSS tự viết thay vì Bootstrap / Tailwind.
- **Điện thoại**: menu thu vào nút ☰; bảng ticket 9 cột thành danh sách thẻ, ẩn cột phụ; bộ lọc 2 cột; ô nhập
  chữ 16px để iPhone không tự phóng to; nút to dễ bấm.
- **HTML ngữ nghĩa**: `article`, `section`, `footer`, `time`, `aria-*`, link "bỏ qua tới nội dung chính".
- **Custom template tag / filter**: `status_badge`, `is_overdue`, `time_ago`, `nav_current`.
- **JavaScript cơ bản**: menu điện thoại (DOM, sự kiện) và trang thống kê tự cập nhật bằng `fetch`.

## Kết quả và minh chứng

| Yêu cầu tuần 9 | Kết quả | Minh chứng |
|---|---|---|
| Layout chung toàn site | `base.html` + `app.css` | [desktop](../../../week-09/minh-chung/sau/desktop-2-danh-sach.png) |
| 5 màn hình theo wireframe | Wireframe + giao diện desktop và điện thoại | [wireframe](../../../week-09/wireframes/), [giao diện](../../../week-09/minh-chung/sau/) |
| Tìm kiếm động (HTMX) | Gõ → 1 request nền, chỉ bảng thay đổi, không tải lại trang | [ảnh](../../../week-09/minh-chung/13-htmx-tim-kiem-dong.png), [log](../../../week-09/minh-chung/16-log-tuong-tac.png) |
| Đổi trạng thái không tải lại trang | `POST …/status/` + CSRF | [ảnh](../../../week-09/minh-chung/14-htmx-doi-trang-thai.png) |
| Hiển thị tốt trên điện thoại | Trước / sau ở 390×844 | [danh sách](../../../week-09/minh-chung/17-so-sanh-danh-sach.png), [chi tiết](../../../week-09/minh-chung/18-so-sanh-chi-tiet.png), [menu](../../../week-09/minh-chung/12-dien-thoai-menu-mo.png) |
| JavaScript với fetch | Thống kê cập nhật mỗi 30 giây / khi bấm | [ảnh](../../../week-09/minh-chung/15-fetch-thong-ke.png) |
| Kiểm thử | 236 test đạt, coverage 95%, ruff / mypy sạch | [ảnh](../../../week-09/minh-chung/20-pytest-coverage-ruff-mypy.png) |

Bảng đối chiếu đầy đủ: `docs/week-09/02_MINH_CHUNG.md`.

## Điều em học được

**Chụp trên điện thoại trước khi sửa.** Trên màn hình máy tính giao diện trông ổn, nhưng chụp ở 390px mới thấy bảng
9 cột bị bóp, tiêu đề xuống dòng từng chữ, menu chiếm nửa màn hình, và ô chọn nhân viên hiện chuỗi kỹ thuật
`agent1 (SUPPORT_AGENT)`. Em giữ ảnh "trước" để so sánh.

**Bảng trên điện thoại không nhất thiết phải cuộn ngang.** Dùng `display: block` cho từng dòng và
`content: attr(data-label)` để hiện tên cột ngay cạnh giá trị: không cần sửa HTML cho hai giao diện, chỉ thêm
`data-label` vào ô.

**Một quy tắc nghiệp vụ, một chỗ.** "Ticket cần xử lý gấp" đã có ở thống kê (tuần 5) và email nhắc (tuần 8). Filter
`is_overdue` gọi lại cùng hàm, có test so sánh kết quả với truy vấn database để hai bên không lệch nhau.

**Test giữ hợp đồng giữa JavaScript và API.** `stats-live.js` đọc `data.totals[...]` theo tên trong `data-stat`. Nếu ai
đổi tên trường ở API, JS sẽ âm thầm hiện số cũ; em viết test so tên `data-stat` với JSON thật của API.

**Đo "không tải lại trang" cho đúng.** Ban đầu em đếm sự kiện navigation của Playwright thì ra 2 lần cho ô tìm kiếm,
vì HTMX đổi URL bằng `history.pushState`. Em đổi sang gắn một biến JS vào trang trước khi thao tác: biến còn nguyên
nghĩa là trang không tải lại.

## Việc còn lại

Flexbox Froggy và Grid Garden (yêu cầu Thứ 2): em chơi trên trình duyệt, chụp màn cuối và lưu vào
`docs/week-09/minh-chung/css-games/` trước khi nộp.

## Tài liệu

- `docs/week-09/01_GIAO_DIEN.md` — cách làm
- `docs/week-09/02_MINH_CHUNG.md` — đối chiếu yêu cầu với ảnh chụp
- `docs/week-09/03_CAU_HOI_KIEM_TRA.md` — trả lời 6 câu hỏi cuối tuần
- `docs/week-09/wireframes/` — wireframe (file HTML nguồn + ảnh)
