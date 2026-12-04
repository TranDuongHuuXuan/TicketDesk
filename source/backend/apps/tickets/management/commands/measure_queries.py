"""Measure query count and time before/after the week-5 optimisations.

    python manage.py measure_queries               # N+1 scenarios + real endpoints
    python manage.py measure_queries --explain     # also EXPLAIN ANALYZE with/without indexes

Prints Markdown tables that can be pasted into the optimisation report.
Run after `seed_tickets --count 10000` so the numbers are meaningful.
"""

import time

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import Count, Prefetch, Q
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.accounts.models import User
from apps.tickets.models import Comment, Ticket
from apps.tickets.stats import OPEN_STATUSES

ROWS = 50


def _measure(func, repeat=3):
    """Return (queries, best time in ms) for func()."""
    best = None
    queries = 0
    for _ in range(repeat):
        with CaptureQueriesContext(connection) as ctx:
            start = time.perf_counter()
            func()
            elapsed = (time.perf_counter() - start) * 1000
        queries = len(ctx.captured_queries)
        best = elapsed if best is None else min(best, elapsed)
    return queries, best


# --- Scenario 1: list rows showing category / creator / assignee -----------------
def list_naive():
    for t in Ticket.objects.all()[:ROWS]:
        (t.category.name, t.created_by.username, t.assignee and t.assignee.username)


def list_optimised():
    for t in Ticket.objects.select_related("category", "created_by", "assignee")[:ROWS]:
        (t.category.name, t.created_by.username, t.assignee and t.assignee.username)


# --- Scenario 2: comment count column --------------------------------------------
def count_naive():
    for t in Ticket.objects.all()[:ROWS]:
        t.comments.count()


def count_optimised():
    for t in Ticket.objects.annotate(comment_count=Count("comments"))[:ROWS]:
        t.comment_count


# --- Scenario 3: comments with their author (detail / API serializer) -------------
def comments_naive():
    for t in Ticket.objects.all()[:ROWS]:
        for c in t.comments.all():
            c.author.username


def comments_prefetch_only():
    for t in Ticket.objects.prefetch_related("comments")[:ROWS]:
        for c in t.comments.all():
            c.author.username


def comments_optimised():
    qs = Ticket.objects.prefetch_related(
        Prefetch("comments", queryset=Comment.objects.select_related("author"))
    )
    for t in qs[:ROWS]:
        for c in t.comments.all():
            c.author.username


# --- Scenario 4: workload per agent on the stats page ----------------------------
def workload_naive():
    for agent in User.objects.filter(role=User.Role.SUPPORT_AGENT):
        Ticket.objects.filter(assignee=agent, status__in=OPEN_STATUSES).count()
        Ticket.objects.filter(assignee=agent).count()


def workload_optimised():
    list(
        User.objects.filter(role=User.Role.SUPPORT_AGENT).annotate(
            total=Count("assigned_tickets"),
            open_count=Count(
                "assigned_tickets", filter=Q(assigned_tickets__status__in=OPEN_STATUSES)
            ),
        )
    )


SCENARIOS = [
    (
        "1. Danh sách 50 ticket + category/người tạo/người xử lý",
        list_naive,
        list_optimised,
        "select_related",
    ),
    ("2. Cột số bình luận của 50 ticket", count_naive, count_optimised, "annotate(Count)"),
    (
        "3. Bình luận + tác giả của 50 ticket",
        comments_naive,
        comments_optimised,
        "Prefetch + select_related",
    ),
    ("4. Khối lượng việc theo nhân viên", workload_naive, workload_optimised, "annotate(filter=Q)"),
]


def _busiest_creator():
    row = Ticket.objects.values("created_by").annotate(total=Count("id")).order_by("-total").first()
    if row is None:
        raise CommandError("Chưa có ticket. Chạy `python manage.py seed_tickets` trước.")
    return row["created_by"]


EXPLAIN_CASES = [
    (
        "Ticket NEW, mới nhất trước (LIMIT 20)",
        lambda: Ticket.objects.filter(status=Ticket.Status.NEW).order_by("-created_at")[:20],
        ["ticket_status_created_idx"],
    ),
    (
        "Ticket của khách hàng có nhiều ticket nhất, mới nhất trước (LIMIT 20)",
        lambda: Ticket.objects.filter(created_by_id=_busiest_creator()).order_by("-created_at")[
            :20
        ],
        ["ticket_creator_created_idx"],
    ),
]


class Command(BaseCommand):
    help = "Đo số query và thời gian trước/sau tối ưu; tuỳ chọn EXPLAIN ANALYZE."

    def add_arguments(self, parser):
        parser.add_argument("--explain", action="store_true")

    def handle(self, *args, explain, **options):
        total = Ticket.objects.count()
        if total == 0:
            raise CommandError("Chưa có ticket. Chạy `python manage.py seed_tickets` trước.")
        out = self.stdout.write
        out(
            f"Dữ liệu: {total} ticket, {Comment.objects.count()} bình luận, "
            f"DB = {connection.vendor}\n"
        )

        out("| Kịch bản | Trước (query / ms) | Sau (query / ms) | Cách sửa |")
        out("|---|---|---|---|")
        for title, before, after, fix in SCENARIOS:
            q1, t1 = _measure(before)
            q2, t2 = _measure(after)
            out(f"| {title} | {q1} / {t1:.1f} | {q2} / {t2:.1f} | {fix} |")
        q, t = _measure(comments_prefetch_only)
        out(
            "\nGhi chú: chỉ prefetch_related('comments') (thiếu select_related author): "
            f"{q} query / {t:.1f} ms"
        )

        self._endpoints()
        if explain:
            self._explain()

    def _endpoints(self):
        manager = User.objects.filter(
            Q(role=User.Role.MANAGER) | Q(is_superuser=True), is_active=True
        ).first()
        if manager is None:
            self.stdout.write("\n(Bỏ qua đo endpoint: chưa có tài khoản manager — chạy seed_demo.)")
            return
        # Host must be in ALLOWED_HOSTS; a non-internal REMOTE_ADDR keeps the debug
        # toolbar out of the measurement.
        client = Client(HTTP_HOST="localhost", REMOTE_ADDR="10.0.0.1")
        client.force_login(manager)
        pages = [
            ("Trang web /tickets/ (20 dòng)", reverse("tickets:list")),
            ("Trang web /tickets/stats/", reverse("tickets:stats")),
            ("API GET /api/tickets/?page_size=50", reverse("ticket-list") + "?page_size=50"),
            ("API GET /api/tickets/stats/", reverse("ticket-stats")),
        ]
        self.stdout.write("\n| Endpoint (đăng nhập manager) | HTTP | Số query | Thời gian (ms) |")
        self.stdout.write("|---|---|---|---|")
        for title, url in pages:
            status: dict[str, int] = {}

            def call(url=url, status=status):
                status["code"] = client.get(url).status_code

            queries, elapsed = _measure(call)
            self.stdout.write(f"| {title} | {status['code']} | {queries} | {elapsed:.1f} |")

    def _explain(self):
        if connection.vendor != "postgresql":
            self.stdout.write("\nEXPLAIN chỉ hỗ trợ PostgreSQL.")
            return
        for title, make_qs, indexes in EXPLAIN_CASES:
            self.stdout.write(f"\n### {title}\n\nCó index:\n```")
            self.stdout.write(make_qs().explain(analyze=True))
            self.stdout.write("```\n\nKhông có index ({}):\n```".format(", ".join(indexes)))
            # PostgreSQL DDL is transactional: drop the index, explain, then roll back.
            try:
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        for name in indexes:
                            cursor.execute(f'DROP INDEX "{name}"')
                    self.stdout.write(make_qs().explain(analyze=True))
                    raise _Rollback
            except _Rollback:
                pass
            self.stdout.write("```")


class _Rollback(Exception):
    pass
