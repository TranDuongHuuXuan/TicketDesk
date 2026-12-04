# Tuần 07 — Câu hỏi kiểm tra cuối tuần

Thực tập sinh: Trần Dương Hữu Xuân · Chủ đề: Testing và chất lượng code

Câu trả lời có ví dụ lấy từ code TicketDesk.

---

## Câu 1. Mẫu AAA trong test là gì?

Ba bước của một test, viết theo đúng thứ tự và tách nhau bằng dòng trống:

- **Arrange** — chuẩn bị dữ liệu, trạng thái ban đầu.
- **Act** — gọi **một** hành động cần kiểm tra.
- **Assert** — kiểm tra kết quả.

```python
def test_cannot_assign_closed_ticket(self):
    ticket = TicketFactory(closed=True)                       # Arrange

    with pytest.raises(TicketClosedError):                    # Act + Assert (ngoại lệ)
        assign_ticket(ticket.pk, UserFactory(agent=True))

    ticket.refresh_from_db()                                  # Assert thêm: CSDL không đổi
    assert ticket.assignee is None
```

Lợi ích: nhìn vào là biết test đang kiểm tra hành động gì; nếu phần Act có nhiều hành động thì đó là dấu hiệu
nên tách thành nhiều test.

## Câu 2. Vì sao dùng factory_boy thay cho fixture JSON?

| Fixture JSON | factory_boy |
|---|---|
| Dữ liệu cố định trong file, dùng chung cho mọi test | Mỗi test tự tạo đúng dữ liệu nó cần |
| Thêm trường bắt buộc vào model → sửa tay mọi bản ghi trong JSON | Sửa một chỗ trong factory |
| Đọc test không thấy dữ liệu, phải mở file JSON | `TicketFactory(closed=True)` — đọc là hiểu |
| Khóa ngoại phải ghi id bằng tay | `SubFactory` tự tạo category, người tạo |

Trong TicketDesk, `Trait` giúp test ngắn: `UserFactory(agent=True, is_active=False)` thay vì ghi đủ
username, email, role, is_active, mật khẩu.

## Câu 3. Coverage 100% có nghĩa là không còn bug không?

**Không.** Coverage chỉ cho biết dòng nào **đã chạy** khi test, không cho biết đã **kiểm tra đúng kết quả**
hay đủ trường hợp.

Ví dụ thật trong tuần này: coverage của TicketDesk là 94%, `services.py` 100%. Nhưng khi viết test từ tiêu chí
nghiệm thu, 4 kịch bản vẫn chưa đáp ứng — ví dụ API vẫn nhận bình luận trên ticket đã đóng. Dòng
`add_comment` đã được chạy (nên được tính coverage), chỉ là chưa ai hỏi "ticket đóng thì sao?".

Một test chạy qua code mà không có `assert` cũng làm coverage tăng. Vì vậy coverage là chỉ số phụ: con số thấp
cho biết chắc chắn còn chỗ chưa test, con số cao không chứng minh điều gì.

## Câu 4. Khi nào nên dùng mock?

Khi code gọi tới thứ **bên ngoài**, chậm, không ổn định hoặc khó tạo ra tình huống cần test: email, API đối
tác, S3, thời gian hiện tại, lỗi mạng.

Trong TicketDesk:

```python
# Giả lập S3 lỗi mạng: không thể (và không nên) làm S3 thật hỏng để test.
broken_storage = mock.Mock()
broken_storage.delete.side_effect = OSError("S3 timeout")
services._delete_stored_file(broken_storage, "attachments/a.pdf")   # không được ném lỗi, chỉ ghi log
```

```python
# Giả lập lỗi khi lưu file thứ 2 trong lần upload nhiều file → kiểm tra rollback và dọn file.
with mock.patch.object(Attachment, "save", save_then_fail): ...
```

**Không** mock chính code đang test (mock `assign_ticket` khi test `assign_ticket` thì test vô nghĩa), và không
mock CSDL — dự án dùng PostgreSQL thật trong test để bắt lỗi ràng buộc. Khi thứ bên ngoài chạy được tại chỗ thì
không cần mock: test `storage.py` gọi boto3 thật vì việc ký URL không cần mạng.

## Câu 5. Vì sao test settings dùng `MD5PasswordHasher`?

Hasher mặc định của Django (PBKDF2) **cố tình chậm** — băm hàng trăm nghìn vòng — để kẻ trộm database khó dò
mật khẩu. Trong test, mỗi lần tạo user hay đăng nhập đều phải băm, nên bộ test bị chậm theo mà không được lợi gì
(mật khẩu test không cần bảo vệ).

`config/settings/test.py` dùng MD5 (nhanh). Đo thật trên TicketDesk:

| Cách chạy | Settings | Thời gian (93 test cũ) |
|---|---|---|
| `manage.py test` | `dev` (PBKDF2) | ≈ 56–92 giây |
| `pytest` | `test` (MD5) | ≈ 5 giây (cả 182 test ≈ 12 giây) |

MD5 chỉ được dùng trong settings test, **không bao giờ** ở dev/production.

## Câu 6. Một test tốt có đặc điểm gì?

- **Nhanh** — chạy cả bộ trong vài giây thì mới chạy thường xuyên.
- **Độc lập** — không phụ thuộc thứ tự chạy hay dữ liệu test khác để lại; mỗi test tự tạo dữ liệu bằng factory.
- **Lặp lại được** — chạy 100 lần cho cùng kết quả. Tuần này đã sửa 2 test có thể chập chờn vì hai bản ghi tạo
  liền nhau trùng `created_at` → đặt thời gian cụ thể.
- **Tự kiểm tra** — pass/fail rõ ràng bằng `assert`, không cần người đọc log.
- **Tên mô tả hành vi** — `test_only_active_support_agent_can_receive_ticket`.
- **Mỗi test một ý** — nhiều bộ dữ liệu cho cùng một ý thì dùng `parametrize`.
- **Bắt được lỗi thật** — đi ra từ tiêu chí nghiệm thu, và đã được kiểm chứng là sẽ đỏ khi code sai.
