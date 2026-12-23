# Bảng màu giao diện (tone indigo)

Toàn bộ màu nằm trong biến CSS ở `:root` của `source/backend/static/css/app.css`.
Template chỉ dùng class (`badge`, `prio`, `card is-warn`…), không còn style màu viết thẳng.

## Biến màu

| Biến | Giá trị | Dùng cho |
|---|---|---|
| `--accent` | `#4338ca` (indigo-700) | Nút chính, link, mục menu đang chọn, viền trên thẻ số liệu |
| `--accent-hover` | `#3730a3` | Nút/link khi rê chuột |
| `--accent-soft` | `#eef2ff` | Nền nhạt khi hover nút phụ |
| `--header` | `#312e81` (indigo-900) | Thanh đầu trang |
| `--header-link` | `#c7d2fe` | Chữ menu trên nền header |
| `--fg` | `#1e293b` | Chữ chính |
| `--muted` | `#5b6b7f` | Chữ phụ, tiêu đề cột bảng |
| `--bg` / `--surface` | `#f6f7fb` / `#fff` | Nền trang / nền thẻ |
| `--line` | `#e2e8f0` | Đường kẻ bảng, viền thẻ |
| `--input-line` | `#7c8a9e` | Viền ô nhập |
| `--danger` | `#b91c1c` | Nút xoá, lỗi |
| `--ok` | `#166534` | Thông báo thành công |
| `--warn` | `#c2410c` | Số "cần xử lý gấp" |

## Badge trạng thái

| Trạng thái | Chữ | Nền |
|---|---|---|
| New | `#1d4ed8` | `#dbeafe` |
| In progress | `#92400e` | `#fef3c7` |
| Resolved / Export DONE | `#166534` | `#dcfce7` |
| Closed | `#475569` | `#f1f5f9` |
| Gấp (quá hạn) | `#9a3412` | `#ffedd5` |
| Export FAILED | `#991b1b` | `#fee2e2` |
| Export PENDING/RUNNING | `#3730a3` | `#e0e7ff` |

Mức ưu tiên hiển thị bằng chấm màu trước chữ: Low xám, Medium cam, High đỏ đậm.

## Độ tương phản (WCAG 2.1)

Mọi cặp chữ/nền ở trên đạt **AA ≥ 4.5:1** cho chữ thường (chữ trắng trên `--accent`, `--header-link` trên `--header`, chữ badge trên nền badge, `--muted` trên `--bg`).
Viền ô nhập `--input-line` trên nền trắng đạt **3.5:1**, trên mức 3:1 bắt buộc cho thành phần giao diện.
Ô đang focus có vòng `--accent-ring`; người dùng bật "giảm chuyển động" sẽ không thấy hiệu ứng chuyển.

## Trước / sau

| | Trước | Sau |
|---|---|---|
| Danh sách | ![](minh-chung/giao-dien/truoc/desktop-2-danh-sach.png) | ![](minh-chung/giao-dien/sau/desktop-2-danh-sach.png) |
| Thống kê | ![](minh-chung/giao-dien/truoc/desktop-4-thong-ke.png) | ![](minh-chung/giao-dien/sau/desktop-4-thong-ke.png) |
| Điện thoại | ![](minh-chung/giao-dien/truoc/phone-2-danh-sach.png) | ![](minh-chung/giao-dien/sau/phone-2-danh-sach.png) |

Ảnh khác (sau): `minh-chung/giao-dien/sau/` gồm đăng nhập, chi tiết ticket, menu điện thoại khi mở.

Email thông báo (`templates/emails/`) và favicon cũng đổi sang `#4338ca` cho đồng bộ.
