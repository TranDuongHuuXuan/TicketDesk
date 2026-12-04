# Báo cáo tuần 7 — Testing và chất lượng code

Thực tập sinh: Trần Dương Hữu Xuân · Dự án: TicketDesk · Rainscales

## Tuần này em làm gì

Từ tuần 4–6 dự án đã có 93 test viết bằng `TestCase` của Django. Tuần này em không viết lại các test đó mà
đưa dự án lên bộ công cụ test và kiểm tra chất lượng của giáo trình:

- **pytest + pytest-django**: thêm `config/settings/test.py` (MD5 hasher, email trong bộ nhớ, không ghi file lên
  S3 thật) và `pyproject.toml`. pytest chạy được luôn 93 test cũ, thời gian giảm từ khoảng 56–92 giây xuống
  khoảng 5 giây nhờ hasher nhanh.
- **factory_boy + Faker**: factory cho User, Category, Ticket, Comment, Attachment, có `Trait` như
  `UserFactory(agent=True)`, `TicketFactory(closed=True)`.
- **89 test mới theo mẫu AAA**: tầng model (ràng buộc CSDL, `on_delete`, validator file), tầng service
  (gán, đóng, đổi trạng thái, bình luận, xóa ticket, thống kê), API file đính kèm, và S3 storage.
- **Test từ tiêu chí nghiệm thu tuần 2**: 35 test trong `test_acceptance.py`, mỗi test gắn mã tiêu chí.
- **Coverage, ruff, mypy, pre-commit**: đo coverage, sửa hết lỗi ruff và mypy, cài hook chạy trước mỗi commit.

## Kết quả

| Chỉ số | Đầu tuần | Cuối tuần |
|---|---|---|
| Số test | 93 | 182 (177 đạt, 4 xfail có chủ đích, 1 skip) |
| Thời gian chạy | ≈ 56–92 giây | ≈ 12 giây |
| Coverage toàn bộ | chưa đo (đo được 89%) | 94% |
| Coverage phần nghiệp vụ | — | 98% (yêu cầu ≥ 70%) |
| Lỗi ruff | 69 | 0 |
| Lỗi mypy (code ứng dụng) | 19 | 0 |

## Điều em học được

**Test từ tiêu chí nghiệm thu tìm ra thứ coverage không thấy.** Coverage đã 89% từ đầu tuần, nhưng khi viết test
theo từng tiêu chí Given/When/Then, em thấy 4 kịch bản hệ thống chưa đáp ứng:

1. API vẫn nhận bình luận trên ticket đã đóng (AC04-2).
2. Ticket đã đóng vẫn mở lại được về NEW (AC06-2).
3. Thống kê chưa chọn được khoảng thời gian (AC12-1), nên cũng chưa kiểm tra khoảng thời gian sai (AC12-2).

Đây là quy tắc nghiệp vụ chưa được chốt, nên em không tự đặt luật mà đánh dấu test `xfail(strict=True)`: bộ test
vẫn xanh, khoảng trống được ghi ngay trong code, và khi có người cài đặt tính năng thì test sẽ tự báo để gỡ
`xfail`. Em đã chạy `--runxfail` để chắc 4 test hỏng đúng lý do chứ không phải viết sai.

**Công cụ tự động là người review đầu tiên.** mypy tìm ra một hàm sẽ ném `TypeError` khi bảng rỗng; ruff tìm ra
một hàm định nghĩa trong vòng lặp dùng biến vòng lặp. Cả hai đều đã sửa, các thay đổi khác chỉ làm code rõ
hơn mà không đổi hành vi (177 test vẫn xanh, schema OpenAPI vẫn hợp lệ).

**Test chập chờn.** Hai test kiểm tra thứ tự theo `created_at` có thể sai ngẫu nhiên vì trên Windows hai bản ghi
tạo liền nhau có thể trùng thời điểm. Em sửa bằng cách đặt thời gian cụ thể.

## Cần mentor chốt

1. Ticket đã đóng có nhận bình luận không?
2. Luật chuyển trạng thái: có cho mở lại ticket đã đóng không, ai được mở lại?
3. Trang thống kê có cần lọc theo khoảng ngày không?

## Việc còn lại

- Review 2 PR của bạn cùng nhóm (checklist và mẫu góp ý ở `docs/week-07/03_CODE_REVIEW.md`).
- Khi mentor chốt các quy tắc trên: sửa `services.py` và gỡ `xfail` tương ứng.

## Tài liệu chi tiết

- `docs/week-07/01_PYTEST_VA_CHAT_LUONG_CODE.md` — cấu hình, cách chạy, coverage, ruff, mypy, pre-commit
- `docs/week-07/02_TEST_TU_TIEU_CHI_NGHIEM_THU.md` — bảng nối 23 tiêu chí với test
- `docs/week-07/03_CODE_REVIEW.md` — checklist, mẫu góp ý, tự review
- `docs/week-07/04_CAU_HOI_KIEM_TRA.md` — trả lời 6 câu hỏi cuối tuần
