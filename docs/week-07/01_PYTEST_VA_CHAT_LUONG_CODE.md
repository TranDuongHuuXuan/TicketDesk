# Tuần 07 — Testing và chất lượng code

Mục tiêu tuần: viết test có giá trị và giữ code sạch bằng công cụ tự động.

Dự án đã có 93 test viết bằng `unittest`/`TestCase` của Django từ tuần 4–6. Tuần này không viết lại các test đó
mà chuyển sang chạy bằng **pytest**, thêm **factory_boy** và bộ test mới theo mẫu **AAA**, nối từng test với
**tiêu chí nghiệm thu tuần 2**, rồi đưa **ruff, mypy, coverage, pre-commit** vào dự án.

| Việc | Đầu tuần | Sau tuần 7 |
|---|---|---|
| Cách chạy test | `python manage.py test` (≈ 56–92 giây) | `pytest` (≈ 12 giây), cách cũ vẫn chạy được |
| Dữ liệu test | Tạo tay trong `setUpTestData` | `factory_boy` + `Faker` (`apps/tickets/tests/factories.py`) |
| Số test | 93 | 182 (177 đạt, 4 xfail có chủ đích, 1 skip) |
| Nối test với tiêu chí nghiệm thu | Chưa có | `test_acceptance.py`, bảng ở `02_TEST_TU_TIEU_CHI_NGHIEM_THU.md` |
| Coverage | Chưa đo | **94%** toàn bộ, **98%** phần nghiệp vụ (yêu cầu ≥ 70%) |
| Linter / formatter | Không có | `ruff` sạch (69 lỗi → 0), toàn bộ code đã format |
| Kiểm tra kiểu | Không có | `mypy` + django-stubs sạch (19 lỗi ở code ứng dụng → 0) |
| Kiểm tra trước commit | Không có | `pre-commit`: ruff + các hook cơ bản |

## 1. Cài đặt

```powershell
cd source/backend
venv\Scripts\pip install -r requirements-dev.txt
```

`requirements-dev.txt` chứa công cụ chỉ dùng khi phát triển (pytest, pytest-django, pytest-cov, factory-boy,
Faker, ruff, mypy, django-stubs, djangorestframework-stubs, pre-commit). `requirements.txt` cho production
không đổi.

## 2. Cấu hình

**`config/settings/test.py`** — settings riêng khi chạy test:

```python
from .base import *  # noqa: F401,F403

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # test chạy nhanh
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"       # không gửi mail thật
USE_S3 = False                                                        # không ghi lên S3/MinIO thật
MEDIA_ROOT = Path(tempfile.gettempdir()) / "ticketdesk-test-media"
```

Vẫn dùng PostgreSQL như dev (không đổi sang SQLite) để test bắt được lỗi phụ thuộc CSDL: `CheckConstraint`,
`select_for_update`, `on_delete=PROTECT`. Giáo trình có `CELERY_TASK_ALWAYS_EAGER`, nhưng dự án chưa dùng Celery
(tuần 8) nên chưa thêm.

**`pyproject.toml`** — cấu hình chung cho pytest, coverage, ruff, mypy:

```toml
[tool.pytest.ini_options]
DJANGO_SETTINGS_MODULE = "config.settings.test"
python_files = ["test_*.py", "tests.py"]
addopts = "-q --reuse-db"

[tool.coverage.run]
source = ["apps"]
branch = true                       # đo cả nhánh if/else, không chỉ dòng
omit = ["*/migrations/*", "*/tests/*", "*/test_*.py", "*/management/commands/*"]
```

**`conftest.py`** — fixture dùng chung: `api`, `api_as(user)`, `requester`, `agent`, `manager`, `ticket`,
`assigned_ticket`…

## 3. Factory thay cho dữ liệu cứng

```python
# apps/tickets/tests/factories.py
class UserFactory(factory.django.DjangoModelFactory):
    username = factory.Sequence(lambda n: f"user{n}")
    role = User.Role.REQUESTER
    password = factory.django.Password(PASSWORD)

    class Params:
        agent = factory.Trait(role=User.Role.SUPPORT_AGENT)
        manager = factory.Trait(role=User.Role.MANAGER)


class TicketFactory(factory.django.DjangoModelFactory):
    title = factory.Faker("sentence", nb_words=5, locale="vi_VN")
    category = factory.SubFactory(CategoryFactory)
    created_by = factory.SubFactory(UserFactory)

    class Params:
        assigned = factory.Trait(assignee=factory.SubFactory(UserFactory, agent=True),
                                 status=Ticket.Status.IN_PROGRESS)
        closed = factory.Trait(status=Ticket.Status.CLOSED)
```

Trong test chỉ ghi điều quan trọng với kịch bản: `TicketFactory(closed=True)`, `UserFactory(agent=True,
is_active=False)`. Có thêm `CommentFactory` và `AttachmentFactory`.

## 4. Cấu trúc test

```
source/backend/
├── conftest.py                          fixture dùng chung
└── apps/tickets/tests/
    ├── factories.py
    ├── test_models.py                   23 test — mặc định, ràng buộc CSDL, on_delete, validator file
    ├── test_services.py                 20 test — assign/close/status/comment/delete, thống kê
    ├── test_acceptance.py               35 test — theo tiêu chí nghiệm thu US-01 … US-12
    ├── test_attachment_api.py            8 test — tải về, xóa, upload nhiều file và rollback
    └── test_storage.py                   3 test — URL có chữ ký của S3/MinIO
```

Các file `test_*.py` cũ (tuần 4–6) giữ nguyên, pytest chạy chúng cùng lúc.

Ví dụ mẫu AAA:

```python
def test_assign_sets_agent_and_moves_new_ticket_to_in_progress(self):
    ticket = TicketFactory()                         # Arrange
    agent = UserFactory(agent=True)

    result = assign_ticket(ticket.pk, agent)         # Act

    assert result.assignee == agent                  # Assert
    assert result.status == Ticket.Status.IN_PROGRESS
```

Kỹ thuật dùng thêm: `@pytest.mark.parametrize` (một test, nhiều bộ dữ liệu — ví dụ 4 loại người không được nhận
ticket), `django_capture_on_commit_callbacks` (kiểm tra file chỉ bị xóa **sau** khi commit),
`django_assert_max_num_queries` (thống kê không vượt 5 query), `caplog` (lỗi kho file được ghi log chứ không
làm hỏng request), `unittest.mock` (giả lập S3 lỗi, giả lập lỗi giữa chừng khi upload nhiều file).

## 5. Chạy

```powershell
cd source/backend
venv\Scripts\python -m pytest                                    # toàn bộ
venv\Scripts\python -m pytest apps/tickets/tests/test_services.py # một file
venv\Scripts\python -m pytest -k assign                          # theo tên
venv\Scripts\python -m pytest --cov --cov-report=term-missing     # kèm coverage
venv\Scripts\python -m pytest -rxs                               # in lý do xfail / skip
```

Kết quả:

```
177 passed, 1 skipped, 4 xfailed in 11.88s
```

pytest nhanh hơn `manage.py test` chủ yếu nhờ `MD5PasswordHasher`: mỗi lần tạo user hoặc đăng nhập, hasher
mặc định (PBKDF2) cố tình băm hàng trăm nghìn vòng.

Lưu ý: `--reuse-db` giữ database test giữa các lần chạy. Nếu sau đó chạy `manage.py test`, Django sẽ hỏi có xóa
database cũ không → dùng `manage.py test --noinput`. Khi đổi migration, chạy `pytest --create-db` một lần.

## 6. Coverage

| Phần | Coverage |
|---|---|
| `services.py`, `stats.py`, `models.py`, `validators.py`, `api/filters.py`, `storage.py` | 100% |
| `api/permissions.py` | 92% |
| **Phần nghiệp vụ** (8 file trên + permissions của accounts) | **98%** |
| **Toàn bộ `apps/`** | **94%** (đầu tuần 89%) |

Những chỗ coverage tăng rõ nhất: `storage.py` 0% → 100%, `api/views.py` (file đính kèm) 63% → 94%,
`services.py` 91% → 100%.

Coverage chỉ là chỉ số phụ: con số 94% không chứng minh hệ thống đúng. Điều quan trọng hơn là test đi ra từ
tiêu chí nghiệm thu (xem `02_TEST_TU_TIEU_CHI_NGHIEM_THU.md`) — và chính các test đó đã chỉ ra 4 tiêu chí hệ
thống chưa đáp ứng, dù coverage đã cao.

## 7. ruff

```powershell
venv\Scripts\ruff check .        # lint
venv\Scripts\ruff format .       # format
```

Bộ quy tắc: `E/F` (lỗi cơ bản), `I` (thứ tự import), `B` (bug hay gặp), `UP` (cú pháp mới), `DJ` (quy ước
Django), `S` (bảo mật cơ bản). Lần chạy đầu: **69 lỗi**, 25 file chưa format.

| Lỗi | Số lượng | Xử lý |
|---|---|---|
| E501 dòng quá 100 ký tự | 47 | `ruff format` tự xuống dòng; 5 chuỗi dài tách tay |
| I001 import sai thứ tự | 8 | `ruff check --fix` |
| F401 import không dùng | 6 | `--fix` (file rỗng của app `comments`, `Ticket` thừa trong `ticket_views.py`) |
| B018 biểu thức "vô dụng" | 6 | Bỏ qua cho `measure_queries.py`: cố ý đọc thuộc tính để đếm query N+1 |
| B023 hàm trong vòng lặp dùng biến vòng lặp | 1 | Sửa: truyền `status` vào hàm qua tham số mặc định |
| S311 `random` không an toàn cho mật mã | 1 | Bỏ qua cho lệnh seed: chỉ sinh dữ liệu demo |

Kết quả: `All checks passed!`

## 8. mypy

```powershell
venv\Scripts\mypy .
```

Dùng `django-stubs` và `djangorestframework-stubs` để mypy hiểu model, queryset, view. Test được loại khỏi
mypy (stub không mô tả được `APIClient`, `resp.data` → hàng trăm lỗi giả); test đã có ruff và bản thân việc chạy
xanh.

19 lỗi ở code ứng dụng, đáng chú ý:

| Chỗ | Vấn đề | Sửa |
|---|---|---|
| `measure_queries._busiest_creator()` | `.first()` có thể trả `None` → `TypeError` khi bảng rỗng | Kiểm tra `None`, báo `CommandError` rõ ràng |
| `services.delete_ticket` | `lambda s=storage, n=name: ...` khó đọc, mypy không suy ra kiểu | `functools.partial(_delete_stored_file, storage, name)` |
| `LogoutSerializer` | Ghi vào `self.context` (stub khai báo chỉ đọc) để truyền token sang view | Lưu vào thuộc tính `serializer.refresh_token` |
| `AccountToggleActiveView` | Gắn thuộc tính lạ `account.ticket_count` | Đọc lại bằng `annotate(ticket_count=...)` như trang danh sách |
| `admin.py` | `fieldsets + (...)` khi `fieldsets` có thể là `None` | Gộp bằng unpack `(*fieldsets, ...)` |
| Mixin web view, `self.object` | Stub không biết `request` / `object` | Khai báo kiểu ở class, `cast(User, ...)` sau `LoginRequiredMixin` |
| `extend_schema(auth=[{...}])`, `permission_classes` của simplejwt | Stub chặt hơn thực tế | `# type: ignore[...]` kèm lý do |

Kết quả: `Success: no issues found in 55 source files`. Mọi thay đổi đều không đổi hành vi — 177 test vẫn xanh,
schema OpenAPI vẫn hợp lệ.

## 9. pre-commit

```powershell
# ở thư mục gốc repo, cài một lần
source\backend\venv\Scripts\pre-commit install
# chạy tay cho mọi file
source\backend\venv\Scripts\pre-commit run --all-files
```

Mỗi lần `git commit`, các hook chạy trên file thay đổi trong `source/backend/`: xóa khoảng trắng cuối dòng,
thêm dòng trống cuối file, kiểm tra YAML/TOML, chặn file > 1 MB, chặn private key, chặn dấu xung đột merge,
`ruff check --fix`, `ruff format`. Hook sửa file thì commit dừng lại để mình xem và `git add` lại.

Không đưa mypy và pytest vào pre-commit vì cần PostgreSQL và mất vài giây mỗi lần commit — chạy tay trước khi
tạo PR (hoặc đưa vào CI sau này).
