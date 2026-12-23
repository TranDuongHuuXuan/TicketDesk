"""Kiểm tra riêng của TicketDesk cho ``manage.py check --deploy`` (tuần 11).

Django đã kiểm tra SECRET_KEY ngắn / bắt đầu bằng "django-insecure-". Ở đây bắt thêm các giá trị
mẫu có trong repo (docker-compose.yml, .env.example, CI) — những chuỗi đó ai đọc repo cũng biết,
dùng trên server thật thì ai cũng ký được session và JWT giả.
"""

import os

from django.conf import settings
from django.core import checks

# Chuỗi chỉ xuất hiện trong secret mẫu của repo.
PLACEHOLDER_MARKERS = (
    "change-me",
    "thay-bang",
    "not-for-production",
    "not-a-real-secret",
    "build-only",
)


@checks.register(checks.Tags.security, deploy=True)
def check_secret_key_not_placeholder(app_configs, **kwargs):
    secret = str(getattr(settings, "SECRET_KEY", "")).lower()
    if any(marker in secret for marker in PLACEHOLDER_MARKERS):
        return [
            checks.Error(
                "DJANGO_SECRET_KEY đang là giá trị mẫu lấy từ repo.",
                hint='Tạo secret mới: python -c "import secrets; print(secrets.token_urlsafe(50))"',
                id="ticketdesk.E001",
            )
        ]
    return []


@checks.register(checks.Tags.security, deploy=True)
def check_demo_accounts_off(app_configs, **kwargs):
    if os.environ.get("SEED_DEMO", "0") == "1":
        return [
            checks.Warning(
                "SEED_DEMO=1: container web sẽ tạo tài khoản mẫu với mật khẩu ai cũng biết.",
                hint="Đặt SEED_DEMO=0 trên production.",
                id="ticketdesk.W001",
            )
        ]
    return []
