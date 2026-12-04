# Tuần 06 — Đối chiếu API thực tế với đặc tả tuần 3

Đặc tả gốc: `docs/week-03/03_API_SPECIFICATION.md`. Đặc tả viết khi phạm vi MVP còn hẹp (chỉ user, ticket,
bình luận) và còn nhiều câu hỏi phân quyền chưa chốt. Từ tuần 4 phạm vi mở rộng theo giáo trình (danh mục, mức
ưu tiên, gán người xử lý, file đính kèm, thống kê), nên có chỗ lệch là có chủ đích.

## 1. Từng endpoint trong đặc tả

| # | Đặc tả tuần 3 | Thực tế tuần 6 | Khớp? | Ghi chú |
|---:|---|---|---|---|
| 1 | `POST /api/auth/register/` | Không có | Bỏ có chủ đích | Theo góp ý mentor tuần 5: helpdesk nội bộ, ADMIN cấp tài khoản |
| 2 | `POST /api/auth/login/` | Như đặc tả | ✅ | 200 / 401 |
| 3 | `POST /api/auth/token/refresh/` | `/api/auth/refresh/` | ✅ (đổi đường dẫn) | Đường dẫn cũ vẫn chạy (ẩn khỏi Swagger) |
| 4 | `GET /api/auth/me/` | Như đặc tả | ✅ | |
| 5 | `POST /api/tickets/` | Như đặc tả | ✅ | Thêm `title`, `category`; người tạo lấy từ token như đặc tả yêu cầu |
| 6 | `GET /api/tickets/mine/` | `GET /api/tickets/` | Gộp | Một endpoint, kết quả tự giới hạn theo vai trò |
| 7 | `GET /api/tickets/queue/` | `GET /api/tickets/` | Gộp | Nhân viên: ticket được gán; `?unassigned=true` cho quản lý xem hàng chờ |
| 8 | `GET /api/tickets/{id}/` | Như đặc tả | ✅ | Chốt: ticket không được thấy → **404** |
| 9 | `PATCH /api/tickets/{id}/status/` | Như đặc tả | ✅ | Nhân viên được gán hoặc quản lý |
| 10 | `GET /api/tickets/{id}/comments/` | Như đặc tả | ✅ | Mới làm tuần 6, cũ trước mới sau, phân trang 20 |
| 11 | `POST /api/tickets/{id}/comments/` | Như đặc tả | ✅ | Mới làm tuần 6; trường `content` (đặc tả ghi `body`) |

Endpoint có thêm ngoài đặc tả: `PUT/PATCH/DELETE /api/tickets/{id}/`, `assign`, `close`, `stats`,
`/api/categories/`, file đính kèm, `logout`, `users`.

## 2. Các câu hỏi còn để ngỏ ở mục 9 của đặc tả — đã chốt thế nào

| Câu hỏi | Quyết định |
|---|---|
| Vai trò nào được tạo ticket? | Khách hàng và quản lý (`TicketPermission.has_permission`) |
| Hàng chờ của nhân viên là gì? | Ticket được gán cho chính nhân viên đó; quản lý xem ticket chưa gán bằng `?unassigned=true` |
| Quản lý / Admin xem được tất cả? | Có (`is_manager`) |
| Nhân viên thấy / sửa ticket nào? | Chỉ ticket được gán; chỉ sửa trạng thái và mức ưu tiên |
| Ai đổi trạng thái? | Nhân viên được gán và quản lý; chưa ràng buộc thứ tự chuyển trạng thái |
| Bình luận ở mọi trạng thái? | Có, giống trang web; ai xem được ticket thì bình luận được |
| 403 hay 404 cho ticket không được thấy? | **404**; 403 chỉ dùng khi thấy ticket nhưng không được làm hành động đó |
| Refresh token có thu hồi được? | Có: `logout` đưa refresh token vào blacklist |
| Sắp xếp mặc định, cỡ trang? | Mới nhất trước; 10 / trang (bình luận 20), tối đa 100, vượt quá thì tự giới hạn ở 100 |

## 3. Chỗ còn lệch

| Chỗ lệch | Đặc tả | Thực tế | Hướng xử lý |
|---|---|---|---|
| Định dạng lỗi | Mọi lỗi dạng `{"detail", "code"}` | Lỗi nghiệp vụ 409 đúng dạng này; lỗi validation giữ dạng của DRF theo từng trường (`{"title": [...]}`) | Giữ dạng theo trường vì client cần biết trường nào sai. Nếu mentor muốn thống nhất, viết `EXCEPTION_HANDLER` riêng ở tuần 7 |
| Cỡ trang mặc định | 20 | 10 (ticket) | Giữ 10 vì trang web cũng 10 dòng; client tự đặt `page_size` |
| Tên trường bình luận | `body`, `author_id` | `content`, `author` (object) | Theo model đã có từ tuần 4 |
| Biểu diễn ticket | `requester_id`, không có tiêu đề | `created_by` (object), `title`, `priority`, `category`, `assignee`, kèm bình luận và file | Phạm vi mở rộng từ tuần 4 |
| Luật chuyển trạng thái | Chưa định nghĩa | Chỉ chặn: đóng ticket đã đóng, gán ticket đã đóng (409) | Cần chốt với mentor: có cho mở lại ticket đã đóng không |

## 4. Kết luận

Tất cả luồng trong đặc tả đều có endpoint tương ứng (trừ đăng ký đã bỏ có chủ đích). Các câu hỏi phân quyền
còn mở ở tuần 3 đã được chốt và có test giữ. Chỗ lệch lớn nhất là định dạng lỗi validation — cần mentor quyết
định có thống nhất hay không.
