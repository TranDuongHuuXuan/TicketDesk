# TicketDesk Custom User, JWT và Swagger

## 1. Mục tiêu

TicketDesk dùng custom user model `accounts.User` và Django REST Framework (DRF) để cung cấp API xác thực. JWT được phát hành bằng Simple JWT. Tài liệu OpenAPI được tạo bởi `drf-spectacular`, hiển thị dưới dạng Swagger UI và ReDoc.

Swagger UI là công cụ xem và gửi thử request API trong môi trường phát triển. Nó không thay thế việc xác thực và phân quyền mà backend thực hiện.

## 2. Custom User

Model `User` trong `apps/accounts/models.py` kế thừa `AbstractUser` và bổ sung `role`. Các role đang có là `REQUESTER`, `SUPPORT_AGENT`, `MANAGER` và `ADMIN`. Không có đăng ký công khai: TicketDesk là helpdesk nội bộ, người dùng ADMIN cấp tài khoản và chọn vai trò ở trang `/accounts/users/` (cập nhật sau góp ý của mentor).

`AUTH_USER_MODEL = "accounts.User"` trong `config/settings/base.py` yêu cầu Django sử dụng model này thay cho user mặc định. Khi lấy user trong code runtime, dùng `get_user_model()`.

Mật khẩu được lưu bằng cơ chế hashing của Django thông qua `User.objects.create_user()`. API không trả mật khẩu trong response.

## 3. Cấu hình JWT

DRF dùng `JWTAuthentication` và yêu cầu đăng nhập mặc định. Endpoint đăng nhập, làm mới token và logout đặt `AllowAny` vì chúng nhận credential trong request body. Endpoint `/api/auth/me/` yêu cầu `IsAuthenticated` và access token hợp lệ.

Access token có thời hạn 15 phút; refresh token có thời hạn 1 ngày. Logout đưa refresh token vào blacklist. Điều này thu hồi refresh token; access token đã phát hành vẫn có thể dùng đến khi hết hạn.

Ứng dụng `rest_framework_simplejwt.token_blacklist` được bật để lưu token bị thu hồi. Chạy migration sau khi bật ứng dụng này:

```powershell
cd source\backend
.\venv\Scripts\python.exe manage.py migrate
```

## 4. Cài đặt và cấu hình Swagger

Dependencies `drf-spectacular` và `drf-spectacular-sidecar` được khai báo trong `source/backend/requirements.txt`. Sidecar phục vụ file JavaScript/CSS Swagger và ReDoc cục bộ, nên giao diện không cần tải asset từ CDN. Cài toàn bộ backend dependencies bằng:

```powershell
cd source\backend
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

`config/settings/base.py` đăng ký `drf_spectacular` và `drf_spectacular_sidecar`, đặt `DEFAULT_SCHEMA_CLASS` thành `drf_spectacular.openapi.AutoSchema`, cấu hình UI dùng `SIDECAR`, và khai báo tiêu đề `TicketDesk API`, mô tả `Ticket Management System REST API`, phiên bản `1.0.0`. `STATIC_URL` dùng đường dẫn `/static/` để asset cục bộ tải đúng từ các URL lồng nhau như `/api/docs/`.

OpenAPI dùng HTTP Bearer với định dạng JWT. Chỉ endpoint `/api/auth/me/` bắt buộc Bearer token; các endpoint credential khác là public. Schema không chứa `SECRET_KEY`, mật khẩu database hay token thật.

## 5. Chạy và mở tài liệu API

Khởi động PostgreSQL theo hướng dẫn trong README local, sau đó:

```powershell
cd source\backend
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py runserver
```

Mở các địa chỉ sau:

| URL | Nội dung |
|---|---|
| `http://127.0.0.1:8000/api/docs/` | Swagger UI, có thể gửi request API |
| `http://127.0.0.1:8000/api/schema/` | OpenAPI Schema |
| `http://127.0.0.1:8000/api/redoc/` | ReDoc |

Schema có thể kiểm tra và validate bằng:

```powershell
.\venv\Scripts\python.exe manage.py spectacular --validate --file openapi.yaml
```

## 6. Authentication endpoints

### Đăng nhập

`POST /api/auth/login/` — không cần token.

Request:

```json
{
  "username": "customer01",
  "password": "StrongPassword123!"
}
```

Thành công trả `200 OK` gồm access và refresh token:

```json
{
  "access": "ACCESS_TOKEN",
  "refresh": "REFRESH_TOKEN"
}
```

Thông tin đăng nhập sai hoặc tài khoản inactive trả `401 Unauthorized`.

### Làm mới access token

`POST /api/auth/refresh/` — không cần access token; gửi refresh token trong body.

```json
{
  "refresh": "REFRESH_TOKEN"
}
```

Thành công trả `200 OK` với access token mới. Refresh token không hợp lệ, hết hạn hoặc đã bị blacklist trả `401 Unauthorized`. URL cũ `/api/auth/token/refresh/` vẫn được giữ làm alias tương thích.

### Lấy user hiện tại

`GET /api/auth/me/` — yêu cầu access token:

```http
Authorization: Bearer ACCESS_TOKEN
```

Thành công trả `200 OK` với `id`, `username`, `email` và `role`. Thiếu token, token sai hoặc hết hạn trả `401 Unauthorized`.

### Logout

`POST /api/auth/logout/` — gửi refresh token để blacklist; endpoint không yêu cầu access token:

```json
{
  "refresh": "REFRESH_TOKEN"
}
```

Thành công trả `200 OK`:

```json
{
  "detail": "Refresh token revoked."
}
```

Token không hợp lệ, hết hạn hoặc đã bị thu hồi trả `400 Bad Request`. Sau logout, refresh token không thể dùng để lấy access token mới.

## 7. Kiểm thử luồng trong Swagger UI

1. Mở `/api/docs/`.
2. Tạo tài khoản thử ở `/accounts/users/new/` (đăng nhập bằng tài khoản ADMIN), hoặc dùng tài khoản từ `seed_demo`.
3. Gọi `POST /api/auth/login/`; sao chép giá trị `access` từ response.
4. Nhấn **Authorize** và dán access token vào ô Bearer JWT. Với HTTP Bearer scheme, chỉ dán token; Swagger UI tự thêm tiền tố `Bearer`.
5. Gọi `GET /api/auth/me/`; kiểm tra response user.
6. Thử `/api/auth/me/` khi chưa Authorize hoặc với token sai; kết quả phải là `401`.
7. Dùng refresh token từ login tại `POST /api/auth/refresh/`; kiểm tra access token mới.
8. Gửi cùng refresh token tới `POST /api/auth/logout/`, rồi gọi refresh lại với token đó; token đã blacklist phải bị từ chối.

Swagger dùng token thật trong phiên trình duyệt để gửi request. Không chụp hoặc chia sẻ ảnh có token thật; hãy dùng tài khoản thử nghiệm và che token trước khi đưa ảnh vào báo cáo.

## 8. Kiểm thử tự động

Chạy test auth và các trang schema:

```powershell
cd source\backend
.\venv\Scripts\python.exe manage.py test apps.accounts
.\venv\Scripts\python.exe manage.py spectacular --validate --file openapi.yaml
```

Test kiểm tra không còn endpoint đăng ký công khai (404), login hợp lệ/sai, tài khoản inactive, JWT `/me/`, refresh, blacklist khi logout và các trang OpenAPI/Swagger/ReDoc.

## 9. Ảnh minh chứng

Ảnh chụp Swagger UI local, không chứa token thật:

![TicketDesk Swagger UI với các Authentication endpoints và nút Authorize](screenshots/swagger-ui.png)

Ảnh có danh sách Authentication endpoints và nút Authorize; chỉ `/api/auth/me/` được đánh dấu cần Bearer token. Khi chụp thêm ảnh thao tác `/me/`, hãy dùng tài khoản thử nghiệm và che token trước khi đưa ảnh vào báo cáo.

## 10. Lỗi thường gặp

- **Không kết nối được PostgreSQL:** kiểm tra Docker đang chạy, host/port/user/password trong `.env`, rồi chạy `manage.py migrate`.
- **`401` ở `/me/`:** dùng access token chưa hết hạn; refresh token không dùng thay cho access token ở header.
- **`401` khi refresh sau logout:** đây là kết quả đúng vì refresh token đã bị blacklist.
- **Không mở được Swagger:** kiểm tra server đang chạy và dùng đúng URL `/api/docs/`.
- **Schema validation báo lỗi:** chạy `manage.py spectacular --validate` để xem view/schema nào cần cập nhật.
