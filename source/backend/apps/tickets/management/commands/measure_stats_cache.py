"""Đo thời gian phản hồi trang thống kê khi KHÔNG có và CÓ cache (tuần 8).

    python manage.py measure_stats_cache [--runs 20]

Gọi thật qua Django test Client (đăng nhập quản lý) trên database và Redis đang dùng.
"Không cache": xoá key trước mỗi lần gọi → lần nào cũng tính lại 5 query GROUP BY.
"Có cache": key đã có sẵn → đọc từ Redis.
"""

import statistics
import time

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, reset_queries
from django.test import Client
from django.test.utils import override_settings

from apps.accounts.models import User
from apps.tickets.models import Ticket
from apps.tickets.stats import invalidate_stats

ENDPOINTS = [
    ("Trang web /tickets/stats/", "/tickets/stats/"),
    ("API /api/tickets/stats/", "/api/tickets/stats/"),
]


class Command(BaseCommand):
    help = "Đo thời gian phản hồi trang thống kê trước / sau cache."

    def add_arguments(self, parser):
        parser.add_argument("--runs", type=int, default=20)

    def handle(self, *args, runs, **options):
        manager = User.objects.filter(role=User.Role.MANAGER, is_active=True).first()
        if manager is None:
            raise CommandError(
                "Chưa có tài khoản quản lý. Chạy `python manage.py seed_demo` trước."
            )
        client = Client(HTTP_HOST="127.0.0.1")  # host nằm trong ALLOWED_HOSTS
        client.force_login(manager)
        out = self.stdout.write
        out(f"Dữ liệu: {Ticket.objects.count()} ticket · {runs} lần gọi mỗi trường hợp\n")
        out(
            "| Endpoint | Không cache: ms (TB / min–max) | Query "
            "| Có cache: ms (TB / min–max) | Query | Nhanh hơn |"
        )
        out("|---|---|---|---|---|---|")
        with override_settings(DEBUG=True):  # để connection.queries đếm được query
            for title, url in ENDPOINTS:
                cold = self._measure(client, url, runs, clear=True)
                warm = self._measure(client, url, runs, clear=False)
                out(
                    f"| {title} | {self._fmt(cold)} | {cold['queries']} "
                    f"| {self._fmt(warm)} | {warm['queries']} | {cold['avg'] / warm['avg']:.1f}× |"
                )
        out("\nQuery = số câu SQL của MỘT lần gọi (kể cả session/đăng nhập).")

    @staticmethod
    def _fmt(result):
        return f"{result['avg']:.1f} ({result['min']:.1f}–{result['max']:.1f})"

    def _measure(self, client, url, runs, clear):
        client.get(url)  # làm nóng (nạp template, kết nối Redis/DB)
        timings, queries = [], 0
        for _ in range(runs):
            if clear:
                invalidate_stats()
            reset_queries()
            started = time.perf_counter()
            response = client.get(url)
            timings.append((time.perf_counter() - started) * 1000)
            queries = len(connection.queries)
            if response.status_code != 200:
                raise CommandError(f"{url} trả {response.status_code}")
        return {
            "avg": statistics.mean(timings),
            "min": min(timings),
            "max": max(timings),
            "queries": queries,
        }
