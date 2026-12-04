# Tuần 07 — Code review

Bài tập: review 2 PR của bạn cùng nhóm. File này gồm checklist dùng khi review, mẫu ghi góp ý, và phần
tự review code của chính mình trong tuần.

## 1. Checklist khi đọc một PR

**Đúng yêu cầu**
- [ ] PR làm đúng tiêu chí nghiệm thu / mô tả của task chưa?
- [ ] Có test cho trường hợp lỗi (dữ liệu sai, không có quyền, đối tượng không tồn tại) chưa, hay chỉ test đường
      đi thuận lợi?

**An toàn**
- [ ] Dữ liệu có được lọc theo quyền người dùng (`get_queryset`) không? Đổi id trong URL có xem được của người
      khác không (IDOR)?
- [ ] Có secret, mật khẩu, token nằm trong code / commit không?
- [ ] Trường người dùng không được tự sửa (`status`, `created_by`, `author`) có bị chặn không?

**Hiệu năng**
- [ ] Có N+1 query không (vòng lặp gọi `obj.relation.field` mà không `select_related` / `prefetch_related`)?

**Dễ đọc, dễ bảo trì**
- [ ] Tên biến / hàm nói rõ ý nghĩa chưa?
- [ ] Hàm có quá dài (> 40 dòng) hoặc làm quá nhiều việc không?
- [ ] Có `print`, code chết, code bị comment-out, `TODO` bỏ quên không?
- [ ] `ruff check`, `ruff format --check`, `mypy`, `pytest` có chạy xanh không?

## 2. Mẫu góp ý

Mỗi góp ý gồm **vấn đề → vì sao → đề xuất**, và ghi rõ mức độ:

- **[Bắt buộc]** — phải sửa trước khi merge (bug, lỗ hổng, sai yêu cầu).
- **[Gợi ý]** — nên sửa, nhưng tác giả có thể giữ nếu có lý do.
- **[Hỏi]** — chưa hiểu, cần tác giả giải thích.

Ví dụ:

> **[Bắt buộc]** `views.py` dòng 42 — `Ticket.objects.get(pk=pk)` không lọc theo người dùng.
> **Vì sao:** khách hàng đổi id trên URL là đọc được ticket của người khác (IDOR).
> **Đề xuất:** dùng `get_object_or_404(visible_tickets_for(request.user), pk=pk)` và thêm test
> "khách hàng đọc ticket người khác nhận 404".

> **[Gợi ý]** `list_tickets()` dòng 80–95 — vòng lặp gọi `ticket.category.name` cho mỗi dòng.
> **Vì sao:** 50 ticket = 51 query (N+1).
> **Đề xuất:** thêm `.select_related("category")` vào queryset; có thể giữ bằng `django_assert_num_queries`.

Khi **nhận** review: trả lời từng góp ý (đã sửa ở commit nào / vì sao giữ nguyên), không tự bấm "Resolve" góp ý
của người khác khi chưa thống nhất.

## 3. Ghi nhận 2 PR đã review

> Phần này thực tập sinh tự điền sau khi review PR của bạn cùng nhóm.

| | PR 1 | PR 2 |
|---|---|---|
| Link PR | | |
| Tác giả | | |
| Số góp ý (bắt buộc / gợi ý / hỏi) | | |
| Góp ý quan trọng nhất | | |
| Tác giả đã sửa? | | |

## 4. Tự review code của mình trong tuần 7

Công cụ tự động (ruff, mypy) đóng vai "người review đầu tiên". Những gì chúng tìm ra trong code từ tuần 4–6:

| Mức | Chỗ | Vấn đề → vì sao → đề xuất (đã làm) |
|---|---|---|
| Bắt buộc | `measure_queries._busiest_creator()` | `.first()` trả `None` khi bảng rỗng → `TypeError` khó hiểu → kiểm tra và báo `CommandError` |
| Bắt buộc | `measure_queries` (B023) | Hàm định nghĩa trong vòng lặp dùng biến vòng lặp `status` → dễ thành bug khi hàm được gọi muộn → truyền qua tham số mặc định |
| Gợi ý | `LogoutSerializer` | Ghi token vào `self.context` (vốn là dữ liệu view truyền vào) → luồng dữ liệu ngược, khó theo dõi → dùng thuộc tính `refresh_token` |
| Gợi ý | `AccountToggleActiveView` | Gắn thuộc tính lạ `ticket_count` lên object → template phụ thuộc vào chuyện "ai đó đã gắn" → `annotate` giống trang danh sách |
| Gợi ý | `services.delete_ticket` | `lambda s=storage, n=name:` khó đọc → `functools.partial` |
| Gợi ý | Toàn dự án | 6 import thừa, 8 chỗ import sai thứ tự, 47 dòng quá dài → `ruff --fix` + `ruff format` |

Test tuần 7 cũng là một dạng review: viết test từ tiêu chí nghiệm thu đã tìm ra 4 kịch bản hệ thống chưa đáp
ứng (xem `02_TEST_TU_TIEU_CHI_NGHIEM_THU.md`), điều mà coverage 94% không cho thấy.

## 5. Test tốt / test tồi (rút ra khi viết)

| Test tồi | Test tốt |
|---|---|
| `test_1`, `test_ticket` | `test_cannot_assign_closed_ticket` — đọc tên là biết hành vi |
| Một test kiểm tra 5 việc | Mỗi test một ý; dùng `parametrize` cho nhiều bộ dữ liệu cùng ý |
| Chỉ kiểm tra `status_code == 200` | Kiểm tra cả dữ liệu trả về **và** trạng thái CSDL sau đó |
| Hai ticket tạo liền nhau rồi kiểm tra thứ tự theo `created_at` | Đặt `created_at` cụ thể — tránh test chập chờn (đồng hồ Windows có độ phân giải thấp) |
| Phụ thuộc dữ liệu từ test chạy trước | Mỗi test tự tạo dữ liệu bằng factory, chạy riêng lẻ vẫn đúng |
| Mock chính hàm đang test | Chỉ mock thứ bên ngoài: S3 lỗi mạng, lỗi lưu giữa chừng |
| Test luôn xanh dù code sai | Thử làm code sai (hoặc `--runxfail`) để chắc test thật sự bắt được lỗi |
