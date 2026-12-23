"""Gửi một lỗi thử lên Sentry để kiểm tra kết nối và cảnh báo (tuần 11).

    docker compose exec web python manage.py sentry_check

Dùng lệnh thay vì một URL cố ý gây lỗi: URL đó ai cũng gọi được, sẽ làm đầy Sentry.
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class SentryCheckError(Exception):
    """Lỗi giả, chỉ để thử Sentry."""


class Command(BaseCommand):
    help = "Gửi một lỗi thử lên Sentry (cần SENTRY_DSN)."

    def handle(self, *args, **options):
        if not getattr(settings, "SENTRY_DSN", ""):
            raise CommandError("Chưa cấu hình SENTRY_DSN — Sentry chưa được bật.")

        import sentry_sdk

        try:
            raise SentryCheckError("TicketDesk: lỗi thử từ manage.py sentry_check")
        except SentryCheckError as exc:
            event_id = sentry_sdk.capture_exception(exc)
        sentry_sdk.flush(timeout=10)
        self.stdout.write(self.style.SUCCESS(f"Đã gửi lỗi thử lên Sentry, event id: {event_id}"))
