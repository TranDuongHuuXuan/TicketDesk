"""Settings dùng khi chạy test (tuần 7).

pytest đọc file này qua pyproject.toml. Vẫn dùng PostgreSQL thật như dev để test
bắt được lỗi phụ thuộc CSDL (CheckConstraint, select_for_update…).
"""

import tempfile
from pathlib import Path

from .base import *  # noqa: F401,F403

DEBUG = False

# Hasher mặc định (PBKDF2) cố tình chậm để chống dò mật khẩu; trong test chỉ cần nhanh.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Email được giữ trong django.core.mail.outbox, không gửi ra ngoài.
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Test không bao giờ ghi file lên S3/MinIO thật hay vào thư mục media của dev.
USE_S3 = False
MEDIA_ROOT = Path(tempfile.gettempdir()) / "ticketdesk-test-media"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

ENABLE_DEBUG_TOOLBAR = False
