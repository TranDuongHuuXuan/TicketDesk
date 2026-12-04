# Tuần 06 — Kiểm tra bảo mật API

Kiểm tra theo yêu cầu thứ 6 của giáo trình: IDOR, thiếu token, dữ liệu sai. Làm hai cách:

1. **Test tự động** — `apps/tickets/test_week06_api.py`, lớp `SecurityCheckTests` (9 test) cùng các test phân
   quyền ở `CategoryAPITests`, `CommentAPITests`, `CloseActionTests`.
2. **Gọi thật bằng curl** trên server dev với dữ liệu mẫu (`seed_demo` + 10.000 ticket của tuần 5),
   ngày 04/12/2026. Cùng các kịch bản này có trong `docs/week-06/Minh chứng/05-Security`.

Tài khoản: `customer1`, `customer2` (khách hàng), `agent1` (nhân viên hỗ trợ), `manager` (quản lý).

## 1. IDOR — đổi id trong URL để truy cập dữ liệu người khác

`customer1` dùng token của mình, đổi id sang ticket **#10 của `customer2`**:

| Request | Kỳ vọng | Kết quả |
|---|---|---|
| `GET /api/tickets/10/` | 404 | **404** |
| `PATCH /api/tickets/10/` `{"title": "Bi sua trom"}` | 404 | **404** |
| `DELETE /api/tickets/10/` | 404 | **404** |
| `GET /api/tickets/10/comments/` | 404 | **404** |

Test tự động còn quét **mọi endpoint gắn với một ticket** (chi tiết, sửa, xóa, đổi trạng thái, gán, đóng, đọc
và viết bình luận, file đính kèm) cho cả khách hàng và nhân viên không được gán: tất cả trả 404, và sau đó
kiểm tra lại database thấy ticket của người khác **không đổi** (tiêu đề giữ nguyên, không có bình luận lạ).

Trả **404 chứ không phải 403** vì ticket đã bị lọc khỏi queryset — với người này, ticket đó "không tồn tại".
Trả 403 sẽ xác nhận ticket #10 có thật, giúp kẻ xấu dò được id.

Danh sách cũng không lộ dữ liệu: `customer1` gọi `GET /api/tickets/` nhận **2** ticket (của mình) trong khi
`manager` nhận **10.005**. Lọc `?created_by=<id khách khác>` vẫn trả danh sách rỗng, vì bộ lọc chạy sau khi
queryset đã giới hạn theo người dùng.

## 2. Thiếu token / token sai

| Request | Kỳ vọng | Kết quả |
|---|---|---|
| `GET /api/tickets/` không có header `Authorization` | 401 | **401** |
| `GET /api/tickets/` với `Bearer abc.def.ghi` | 401 | **401** |

Test tự động thử **14 endpoint cần đăng nhập** không kèm token: đều 401 và không có dữ liệu nào bị thay đổi.
Thêm các header sai: `Bearer not-a-jwt`, `Bearer ` (rỗng), `Token abc`, `Bearer a.b.c` → đều 401.
Dùng **refresh token** thay access token → 401 (simplejwt kiểm tra loại token).

## 3. Dữ liệu sai

| Request | Kỳ vọng | Kết quả |
|---|---|---|
| Tạo ticket, tiêu đề `"abc"` | 400 | **400** `{"title": ["Tiêu đề tối thiểu 5 ký tự."]}` |
| Tạo ticket, JSON hỏng `{"title":` | 400 | **400** |
| Tạo ticket kèm `"status": "CLOSED"` | 400 | **400** `{"status": ["This field cannot be supplied when creating a ticket."]}` |
| Lọc `?status=DONE` | 400 | **400** `{"status": ["Hãy chọn một lựa chọn hợp lệ. ..."]}` |

Test tự động thêm: mô tả chỉ có khoảng trắng, danh mục không tồn tại, thiếu danh mục, giả mạo `created_by`,
bình luận rỗng / quá 5000 ký tự, mức ưu tiên `9` hoặc `urgent`, ngày sai định dạng, id danh mục là chữ —
tất cả 400 kèm tên trường lỗi, và **không ticket nào được tạo**.

## 4. Leo thang quyền

| Hành động | Kỳ vọng | Kết quả |
|---|---|---|
| Khách hàng tạo danh mục `POST /api/categories/` | 403 | **403** |
| Khách hàng đóng ticket của chính mình `POST /api/tickets/7/close/` | 403 | **403** |
| Nhân viên sửa tiêu đề ticket được gán | 400 (trường không được phép) | **400** (test) |
| Nhân viên gán ticket cho người khác | 403 | **403** (test) |
| Gửi `author` / `ticket` khi bình luận | Bị bỏ qua | Người viết vẫn là người đăng nhập (test) |

Ở đây dùng **403** vì người dùng *thấy được* ticket nhưng không có quyền làm hành động đó — không có gì để giấu.

## 5. Kết luận

- Không tìm thấy lỗi IDOR, thiếu xác thực hay nhận dữ liệu sai trên các endpoint hiện có.
- Một thay đổi hành vi so với tuần 4: gán ticket đã đóng trả **409** `ticket_closed` (trước đây 400), vì đây là
  xung đột trạng thái nghiệp vụ chứ không phải dữ liệu gửi lên sai.
- Còn để ngỏ: chưa giới hạn số lần đăng nhập sai (rate limit / throttling) — chưa có trong yêu cầu tuần 6, ghi lại
  để làm cùng phần vận hành (tuần 11).
