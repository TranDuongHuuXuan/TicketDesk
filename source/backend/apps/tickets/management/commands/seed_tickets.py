"""Bulk-create a large volume of tickets (and comments) for performance work.

    python manage.py seed_tickets --count 10000
    python manage.py seed_tickets --count 10000 --clear   # remove earlier seeded tickets first

Uses bulk_create in batches, so 10,000 tickets take a few seconds instead of
10,000 separate INSERTs. Seeded tickets are tagged with the "[seed]" title prefix.
"""

import random
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.tickets.models import Category, Comment, Ticket

SEED_PREFIX = "[seed]"
CATEGORIES = ["Phần cứng", "Phần mềm", "Mạng", "Tài khoản"]
SUBJECTS = ["Máy tính", "Máy in", "Email", "VPN", "Wifi", "Phần mềm kế toán", "Màn hình", "Ổ cứng"]
PROBLEMS = ["không hoạt động", "chạy chậm", "báo lỗi", "mất kết nối", "cần cài đặt lại"]


class Command(BaseCommand):
    help = "Tạo nhiều ticket mẫu (mặc định 10.000) để đo hiệu năng truy vấn."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=10_000)
        parser.add_argument("--comments", type=int, default=2, help="Bình luận tối đa mỗi ticket.")
        parser.add_argument("--clear", action="store_true", help="Xoá ticket [seed] cũ trước.")
        parser.add_argument("--seed", type=int, default=42, help="Random seed để tái lập dữ liệu.")

    def handle(self, *args, count, comments, clear, seed, **options):
        if count < 1:
            raise CommandError("--count phải lớn hơn 0.")
        rng = random.Random(seed)

        with transaction.atomic():
            if clear:
                deleted, _ = Ticket.objects.filter(title__startswith=SEED_PREFIX).delete()
                self.stdout.write(f"Đã xoá {deleted} bản ghi seed cũ.")

            categories = [Category.objects.get_or_create(name=n)[0] for n in CATEGORIES]
            requesters = self._users(User.Role.REQUESTER, "seed_customer", 20)
            agents = self._users(User.Role.SUPPORT_AGENT, "seed_agent", 5)
            now = timezone.now()

            tickets = []
            for i in range(count):
                status = rng.choices(
                    Ticket.Status.values, weights=[30, 30, 25, 15]
                )[0]
                tickets.append(
                    Ticket(
                        title=f"{SEED_PREFIX} {rng.choice(SUBJECTS)} {rng.choice(PROBLEMS)} #{i}",
                        description="Dữ liệu mẫu sinh tự động để đo hiệu năng.",
                        category=rng.choice(categories),
                        created_by=rng.choice(requesters),
                        assignee=None if status == Ticket.Status.NEW else rng.choice(agents),
                        status=status,
                        priority=rng.choice(Ticket.Priority.values),
                    )
                )
            # PostgreSQL returns the new primary keys from bulk_create.
            created = Ticket.objects.bulk_create(tickets, batch_size=1000)

            # auto_now_add ignores values passed to the constructor, so spread created_at
            # over the last 6 months with one bulk UPDATE per batch.
            for ticket in created:
                ticket.created_at = now - timedelta(minutes=rng.randint(0, 60 * 24 * 180))
                ticket.updated_at = ticket.created_at + timedelta(hours=rng.randint(0, 72))
            Ticket.objects.bulk_update(created, ["created_at", "updated_at"], batch_size=1000)

            comment_rows = []
            authors = requesters + agents
            for ticket in created:
                for _ in range(rng.randint(0, comments)):
                    comment_rows.append(
                        Comment(ticket=ticket, author=rng.choice(authors), content="Bình luận mẫu.")
                    )
            Comment.objects.bulk_create(comment_rows, batch_size=2000)

        if connection.vendor == "postgresql":
            # Refresh planner statistics so EXPLAIN reflects the new row counts.
            with connection.cursor() as cursor:
                cursor.execute("ANALYZE tickets_ticket")
                cursor.execute("ANALYZE tickets_comment")

        self.stdout.write(
            self.style.SUCCESS(f"Đã tạo {len(created)} ticket và {len(comment_rows)} bình luận.")
        )

    @staticmethod
    def _users(role, prefix, amount):
        existing = list(User.objects.filter(username__startswith=prefix, role=role))
        missing = [
            User(username=f"{prefix}{n}", role=role, email=f"{prefix}{n}@ticketdesk.local")
            for n in range(len(existing) + 1, amount + 1)
        ]
        for user in missing:
            user.set_unusable_password()
        User.objects.bulk_create(missing)
        return list(User.objects.filter(username__startswith=prefix, role=role))
