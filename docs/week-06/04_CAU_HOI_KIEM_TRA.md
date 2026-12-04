# Tuần 06 — Câu hỏi kiểm tra cuối tuần

Thực tập sinh: Trần Dương Hữu Xuân · Chủ đề: REST API với Django REST Framework

Câu trả lời có ví dụ lấy từ code TicketDesk.

---

## Câu 1. `has_permission` và `has_object_permission` khác nhau thế nào?

- **`has_permission(request, view)`** chạy cho **mọi request** tới view, trước khi lấy bất kỳ đối tượng nào.
  Dùng cho quyền ở mức "có được gọi loại hành động này không", ví dụ ai được tạo ticket.
- **`has_object_permission(request, view, obj)`** chỉ chạy khi view gọi `get_object()` cho **một đối tượng cụ
  thể** (retrieve, update, destroy, các custom action `detail=True`). Dùng cho quyền "với ticket này thì được làm
  gì".

Trong TicketDesk (`apps/tickets/api/permissions.py`):

```python
class TicketPermission(BasePermission):
    def has_permission(self, request, view):
        if view.action == "create":               # chưa có ticket nào cả
            return is_manager(user) or user.role == User.Role.REQUESTER
        return True

    def has_object_permission(self, request, view, obj):
        if user.role == User.Role.SUPPORT_AGENT:  # đã có ticket cụ thể
            return obj.assignee_id == user.id and view.action in {"retrieve", "status", "close", ...}
```

Lưu ý: action `list` và `create` **không** gọi `has_object_permission`.

## Câu 2. Vì sao vẫn phải lọc `get_queryset` dù đã có permission?

Vì action `list` không gọi `has_object_permission` cho từng phần tử. Nếu `get_queryset` trả
`Ticket.objects.all()`, khách hàng gọi `GET /api/tickets/` sẽ thấy **toàn bộ** ticket của công ty, dù
permission viết đúng đến đâu.

TicketDesk lọc ngay từ đầu:

```python
def get_queryset(self):
    return visible_tickets_for(self.request.user)   # khách: của mình · nhân viên: được gán · quản lý: tất cả
```

Lọc queryset còn có lợi thứ hai: `get_object()` tìm trong queryset đã lọc, nên đổi id trong URL sang ticket
người khác sẽ ra 404 (chống IDOR). Kiểm tra thật: `customer1` nhận 2 ticket, `manager` nhận 10.005.

Có thể hiểu là hai lớp bảo vệ: **queryset quyết định "thấy gì"**, **permission quyết định "được làm gì"** với
cái đã thấy.

## Câu 3. Access token và refresh token khác nhau thế nào?

| | Access token | Refresh token |
|---|---|---|
| Dùng để | Gọi API (`Authorization: Bearer <access>`) | Xin access token mới (`POST /api/auth/refresh/`) |
| Thời hạn trong TicketDesk | 15 phút | 1 ngày |
| Gửi kèm | Mọi request | Chỉ khi refresh hoặc logout |
| Bị lộ thì | Kẻ xấu dùng được tối đa 15 phút | Nguy hiểm hơn → có thể thu hồi bằng `logout` (blacklist) |

Access token ngắn hạn để giảm thiệt hại khi lộ; refresh token dài hạn để người dùng không phải đăng nhập lại
liên tục. Hai loại không thay thế nhau được: test `test_real_jwt_flow_and_refresh_token_cannot_be_used_as_access`
dùng refresh token để gọi `/api/tickets/` và nhận 401.

## Câu 4. `read_only_fields` trong serializer để làm gì?

Đánh dấu trường **chỉ trả về khi đọc, bỏ qua khi client gửi lên**. Dùng cho trường người dùng không được tự
đặt: id, ngày tạo, người viết, trạng thái…

```python
class CommentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = ("id", "ticket", "author", "content", "created_at")
        read_only_fields = ("id", "ticket", "author", "created_at")
```

Khách gửi `{"content": "...", "author": <id quản lý>}` thì `author` bị bỏ qua, người viết vẫn là người đăng
nhập (có test).

Với trường quan trọng hơn như `status`, `created_by` khi tạo ticket, TicketDesk chọn chặt hơn: **trả 400 kèm
tên trường** thay vì im lặng bỏ qua, để client biết mình gửi sai.

## Câu 5. Tại sao khách hàng đọc ticket của người khác nhận 404 chứ không phải 403?

Vì queryset đã lọc nên với khách hàng đó, ticket của người khác **không tồn tại** — `get_object()` không tìm thấy
nên trả 404 một cách tự nhiên.

Trả 404 còn tránh lộ thông tin: nếu trả 403, kẻ xấu biết chắc ticket #10 có thật, có thể dò lần lượt id để đếm
số ticket của công ty hoặc tìm id đáng chú ý. Với 404, ticket không có và ticket không được xem trông giống
hệt nhau.

TicketDesk dùng **403** khi người dùng *thấy được* ticket nhưng không được làm hành động đó (khách hàng đóng
ticket của chính mình) — lúc này không có gì cần giấu.

## Câu 6. Những HTTP method nào là idempotent?

Idempotent: gọi một lần hay nhiều lần **cùng một request** thì trạng thái server cuối cùng như nhau.

| Method | Idempotent? | Ví dụ TicketDesk |
|---|---|---|
| GET, HEAD, OPTIONS | Có (và không đổi dữ liệu) | `GET /api/tickets/` |
| PUT | Có | Gửi lại cùng nội dung ticket, kết quả không đổi |
| DELETE | Có | Xóa lần 2 trả 404 nhưng trạng thái server vẫn là "đã xóa" |
| POST | Không | Gửi `POST /api/tickets/` hai lần tạo **hai** ticket |
| PATCH | Tuỳ cách cài đặt | `PATCH .../status/ {"status": "RESOLVED"}` là idempotent; còn kiểu "tăng thêm 1" thì không |

Lưu ý: idempotent nói về **trạng thái server**, không phải mã trả về giống nhau. Ví dụ `POST
/api/tickets/{id}/close/` trong TicketDesk: lần đầu 200, lần sau 409 — trạng thái vẫn là "đã đóng", nhưng vì là
POST nên vẫn xếp vào loại không idempotent theo chuẩn HTTP.
