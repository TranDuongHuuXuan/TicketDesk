# Báo cáo tuần 6 — REST API với Django REST Framework

Thực tập sinh: Trần Dương Hữu Xuân · Dự án: TicketDesk · Rainscales

## Tuần này em làm gì

Khung API (DRF, JWT, Swagger, ViewSet ticket, phân quyền theo vai trò) em đã làm từ tuần 4, nên tuần này em
không làm lại từ đầu mà so từng mục của giáo trình với code hiện có và làm phần còn thiếu:

- **Serializer và validation**: thêm serializer cho Category và Comment. API tạo / sửa ticket giờ kiểm tra tiêu đề
  tối thiểu 5 ký tự và mô tả không rỗng, cùng quy tắc với form web để hai bên không lệch nhau.
- **django-filter**: thay đoạn lọc viết tay khoảng 40 dòng trong `get_queryset` bằng `TicketFilter`. Lọc theo
  trạng thái, mức ưu tiên (số hoặc tên), danh mục, người xử lý, người tạo, ticket chưa gán, khoảng ngày tạo.
  Giá trị sai trả 400 kèm tên trường.
- **API cho mọi thực thể**: thêm `/api/categories/` (mọi người xem, quản lý thêm / sửa / xóa; danh mục đang có
  ticket không xóa được → 409) và `/api/tickets/{id}/comments/` (ai xem được ticket thì đọc và viết được bình
  luận; người viết lấy từ token).
- **Custom action**: thêm `close` cho nhân viên được gán và quản lý. Đóng ticket đã đóng, hoặc gán ticket đã
  đóng, giờ trả **409** kèm `"code": "ticket_closed"` thay vì 400 như trước.
- **Tài liệu**: Swagger tự sinh bằng drf-spectacular, em sửa hết 9 cảnh báo khi sinh schema. Làm bộ request
  Bruno gồm 40 request chia 5 thư mục, mỗi request có test tự kiểm tra mã trạng thái.
- **Kiểm tra bảo mật** (IDOR, thiếu token, dữ liệu sai) và **đối chiếu với đặc tả tuần 3**.

## Kiểm tra bảo mật

Em chạy server với dữ liệu mẫu và gọi thật bằng curl, đăng nhập bằng `customer1`:

| Kịch bản | Kết quả |
|---|---|
| Không gửi token / token giả | 401 |
| Đọc, sửa, xóa, xem bình luận ticket #10 của `customer2` | 404 cả bốn |
| Danh sách ticket | `customer1` thấy 2, `manager` thấy 10.005 |
| Tiêu đề 3 ký tự, JSON hỏng, tự đặt `status: CLOSED`, lọc `status=DONE` | 400, có tên trường lỗi |
| Khách hàng tạo danh mục, khách hàng tự đóng ticket | 403 |

Ngoài ra có test quét hết 14 endpoint cần đăng nhập khi không có token, và quét mọi endpoint gắn với một ticket
khi đổi id sang ticket người khác. Sau mỗi lần thử, test kiểm tra lại database xem dữ liệu của người khác có
bị đổi không. Em không tìm thấy lỗi nào. Chi tiết ở `docs/week-06/02_KIEM_TRA_BAO_MAT.md`.

## Đối chiếu với đặc tả tuần 3

Cả 11 endpoint trong đặc tả đều có tương ứng, trừ đăng ký đã bỏ theo góp ý tuần 5. `mine` và `queue` gộp vào
`GET /api/tickets/` vì kết quả đã tự giới hạn theo vai trò. Các câu hỏi phân quyền còn để ngỏ ở tuần 3 (ai được
tạo ticket, nhân viên thấy gì, 403 hay 404…) giờ đã chốt và có test giữ.

Chỗ còn lệch lớn nhất là định dạng lỗi: đặc tả muốn mọi lỗi dạng `{"detail", "code"}`, còn lỗi validation em
đang để dạng theo từng trường của DRF vì client cần biết trường nào sai. Em cần anh/chị mentor quyết định có
thống nhất không. Chi tiết ở `docs/week-06/03_DOI_CHIEU_DAC_TA.md`.

## Những điều em học được

- Lọc trong `get_queryset` và permission là hai việc khác nhau. Action `list` không gọi
  `has_object_permission`, nên nếu chỉ viết permission thì danh sách vẫn lộ hết ticket.
- Bộ lọc chạy sau `get_queryset`, nên khách hàng gửi `?created_by=<id người khác>` chỉ nhận danh sách rỗng chứ
  không thấy thêm gì. Em viết test riêng cho trường hợp này.
- 404 và 403 có ý nghĩa khác nhau: 404 khi người dùng không được biết ticket tồn tại, 403 khi thấy ticket nhưng
  không được làm hành động đó.
- Viết test bị lỗi trùng khoá vì data migration tuần 5 đã tạo sẵn danh mục "Phần cứng", "Phần mềm". Em đổi sang
  `get_or_create` trong test.
- drf-spectacular cảnh báo khi `SerializerMethodField` không có kiểu trả về, và khi view lấy id từ URL trong
  `get_queryset` (lúc sinh schema không có URL thật). Sửa bằng type hint và kiểm tra `swagger_fake_view`.

## Kiểm thử

93 test chạy trên PostgreSQL, đều đạt (tuần trước 68). Tuần này thêm 25 test trong
`apps/tickets/test_week06_api.py`: bộ lọc, API danh mục, API bình luận, action `close`, và 9 test kiểm tra bảo
mật. Sửa 1 test cũ: gán ticket đã đóng giờ kỳ vọng 409.

## Câu hỏi kiểm tra cuối tuần

Em trả lời 6 câu trong `docs/week-06/04_CAU_HOI_KIEM_TRA.md`, có ví dụ từ code TicketDesk.

## Tuần sau

Testing và chất lượng code. Hiện test đang viết bằng `unittest` của Django, nên tuần 7 em sẽ chuyển sang
pytest-django với factory_boy, viết test từ các kịch bản Given/When/Then của tuần 2, đo coverage (mục tiêu ≥ 70%
phần nghiệp vụ), thêm ruff và mypy, review PR của bạn cùng nhóm. Nếu mentor đồng ý thì em thống nhất luôn định
dạng lỗi API.
