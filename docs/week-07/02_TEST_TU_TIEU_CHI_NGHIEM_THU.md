# Tuần 07 — Test đi ra từ tiêu chí nghiệm thu tuần 2

Nguồn: `docs/ACCEPTANCE_CRITERIA.md` (12 user story, 23 tiêu chí Given/When/Then).
Test: `source/backend/apps/tickets/tests/test_acceptance.py` — mỗi class là một user story, tên test bắt đầu
bằng mã tiêu chí `acXX_Y` (story XX, tiêu chí thứ Y).

Ký hiệu: ✅ đạt · ⚠️ chưa đáp ứng, test đánh dấu `xfail(strict=True)` · ⏭️ ngoài phạm vi, `skip`.

## 1. Bảng đối chiếu

| Tiêu chí | Nội dung tóm tắt | Test | Kết quả |
|---|---|---|---|
| AC01-1 | Nhập đủ trường → tạo ticket | `test_ac01_1_valid_ticket_is_created_and_returned` | ✅ 201, người tạo lấy từ token, trạng thái NEW |
| AC01-2 | Thiếu trường bắt buộc → chỉ rõ trường, không tạo | `test_ac01_2_missing_required_field_...` (×3: title, description, category) | ✅ 400 có tên trường, CSDL không có ticket |
| AC02-1 | Tạo xong có mã tham chiếu | `test_ac02_1_created_ticket_has_reference_that_opens_it` | ✅ mã = `id`, dùng mã mở được đúng ticket |
| AC03-1 | Chủ ticket xem được trạng thái | `test_ac03_1_owner_sees_current_status` | ✅ |
| AC03-2 | Ticket ngoài phạm vi → không lộ nội dung | `test_ac03_2_other_customer_gets_404_without_content`, `test_ac03_2_anonymous_gets_401` | ✅ 404 không chứa tiêu đề; chưa đăng nhập 401 |
| AC04-1 | Bổ sung thông tin vào ticket đang mở | `test_ac04_1_owner_adds_info_to_open_ticket` | ✅ |
| AC04-2 | Ticket không cho bổ sung → từ chối | `test_ac04_2_closed_ticket_does_not_accept_more_info` | ⚠️ API vẫn nhận bình luận trên ticket **CLOSED** (201) |
| AC05-1 | Nhân viên thấy hàng đợi của mình kèm trạng thái | `test_ac05_1_agent_sees_only_assigned_tickets_with_status` | ✅ chỉ ticket được gán |
| AC05-2 | Hàng đợi trống → thông báo dễ hiểu | `test_ac05_2_empty_queue_shows_clear_message` | ✅ trang web hiện "Không có ticket nào." |
| AC06-1 | Nhân viên được gán đổi trạng thái | `test_ac06_1_assigned_agent_updates_status` | ✅ |
| AC06-2 | Chuyển trạng thái không hợp lệ → từ chối, giải thích | `test_ac06_2_unknown_status_is_rejected` | ✅ 400 `status` |
| | | `test_ac06_2_closing_a_closed_ticket_is_rejected_with_reason` | ✅ 409 `ticket_closed` |
| | | `test_ac06_2_customer_cannot_change_status` | ✅ 403 |
| | | `test_ac06_2_reopening_closed_ticket_is_not_allowed` | ⚠️ CLOSED → NEW vẫn được chấp nhận (200) |
| AC07-1 | Phản hồi của nhân viên hiển thị cho người gửi | `test_ac07_1_agent_reply_is_visible_to_ticket_owner` | ✅ |
| AC07-2 | Phản hồi rỗng → không tạo, chỉ rõ vấn đề | `test_ac07_2_empty_reply_is_rejected_with_reason` (×2: `""`, `"   "`) | ✅ 400 `content` |
| AC08-1 | Phân loại ticket | `test_ac08_1_manager_sets_category` | ✅ |
| AC08-2 | Danh mục không hợp lệ → yêu cầu chọn lại | `test_ac08_2_invalid_category_is_rejected` | ✅ 400 `category` |
| AC09-1 | Quản lý gán cho nhân viên đang hoạt động | `test_ac09_1_manager_assigns_active_agent` | ✅ |
| AC09-2 | Người nhận không đủ điều kiện → từ chối, nêu lý do | `test_ac09_2_ineligible_assignee_...` (×3: khách hàng, quản lý, nhân viên đã khóa), `test_ac09_2_agent_cannot_assign` | ✅ 400 `assignee`; nhân viên tự gán 403 |
| AC10-1/2 | Thông báo khi có sự kiện | `TestUS10Notifications` | ⏭️ chưa có chức năng thông báo — dự kiến tuần 8 (tác vụ nền) |
| AC11-1 | Tìm/lọc: vừa khớp tiêu chí, vừa trong phạm vi được xem | `test_ac11_1_results_match_criteria_and_visibility`, `test_ac11_1_invalid_filter_value_is_rejected` | ✅ ticket khớp nhưng của người khác không lộ; giá trị lọc sai 400 |
| AC11-2 | Không có kết quả → thông báo | `test_ac11_2_no_result_shows_message` | ✅ "Không có ticket nào." |
| AC12-1 | Quản lý xem số ticket theo trạng thái | `test_ac12_1_manager_sees_counts_by_status`, `test_ac12_1_non_manager_cannot_see_overview` | ✅; nhân viên 403 |
| | … trong khoảng thời gian chọn | `test_ac12_1_overview_respects_date_range` | ⚠️ thống kê chưa nhận khoảng thời gian |
| AC12-2 | Khoảng thời gian sai → chỉ rõ cần sửa | `test_ac12_2_invalid_date_range_is_rejected` | ⚠️ chưa kiểm tra (vì chưa có tham số) |

**Tổng: 23 tiêu chí → 17 đạt đầy đủ · 2 đạt một phần (AC06-2: chặn trạng thái lạ / đóng lần 2 / khách hàng,
nhưng chưa chặn mở lại ticket đã đóng; AC12-1: có số theo trạng thái nhưng chưa chọn được khoảng thời gian) ·
2 chưa đáp ứng (AC04-2, AC12-2) · 2 ngoài phạm vi (AC10-1, AC10-2).**

## 2. Vì sao dùng `xfail(strict=True)` thay vì sửa code ngay

Bốn khoảng trống đều là **quy tắc nghiệp vụ chưa được chốt** (tiêu chí tuần 2 ghi rõ "cần định nghĩa cùng
stakeholder"; đối chiếu đặc tả tuần 6 cũng nêu luật chuyển trạng thái là việc cần hỏi mentor). Thực tập sinh tự
đặt luật thì có thể sai ý khách hàng.

`xfail(strict=True)` cho phép:

- bộ test vẫn **xanh** (khoảng trống đã biết, không phải lỗi mới);
- khoảng trống được ghi **ngay trong code**, kèm lý do, và in ra mỗi lần chạy `pytest -rx`;
- khi ai đó cài đặt tính năng, test sẽ **XPASS → báo đỏ** (vì `strict=True`), nhắc gỡ `xfail` để test trở
  thành test bảo vệ bình thường.

Đã kiểm tra chéo bằng `pytest --runxfail`: cả 4 test hỏng **đúng lý do** (API trả 201/200 ở chỗ tiêu chí yêu
cầu từ chối), không phải do test viết sai.

## 3. Câu hỏi cần mentor chốt

1. Ticket **CLOSED** có nhận bình luận / bổ sung thông tin không? Nếu không: trả 409 `ticket_closed` giống
   gán/đóng ticket đã đóng?
2. **Luật chuyển trạng thái**: có cho mở lại ticket đã đóng không? Ai được mở lại (người gửi, nhân viên, chỉ quản
   lý)? Có được nhảy NEW → RESOLVED không?
3. Trang **thống kê** cần lọc theo khoảng ngày tạo không? Nếu có, dùng lại tên tham số
   `created_after` / `created_before` như bộ lọc danh sách ticket.

Khi có câu trả lời: sửa `services.py` (và form web) theo quy tắc, gỡ `xfail` tương ứng — test đã viết sẵn.
