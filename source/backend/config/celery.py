"""Celery app của TicketDesk (tuần 8).

Chạy worker (terminal riêng, ở source/backend):
    celery -A config worker -l info --pool=solo      # Windows: prefork không hỗ trợ, dùng solo
Chạy lịch định kỳ:
    celery -A config beat -l info
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("ticketdesk")
# Mọi setting có tiền tố CELERY_ trong Django settings (CELERY_BROKER_URL…).
app.config_from_object("django.conf:settings", namespace="CELERY")
# Tự tìm tasks.py trong các app đã cài.
app.autodiscover_tasks()
