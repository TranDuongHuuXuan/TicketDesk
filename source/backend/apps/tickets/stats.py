"""Ticket statistics computed in the database (week 5: annotate / aggregate).

Every number here comes from a GROUP BY or an aggregate query; nothing loops over
tickets in Python. The whole report costs a fixed number of queries no matter how
many tickets exist (see test_stats.py).
"""

import logging
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.utils import timezone

from apps.accounts.models import User

from .models import Category, Ticket

OPEN_STATUSES = (Ticket.Status.NEW, Ticket.Status.IN_PROGRESS)
OVERDUE_AFTER = timedelta(days=3)
STATS_CACHE_KEY = "stats:tickets:v1"
logger = logging.getLogger(__name__)


def overdue_q(now=None):
    """Ticket "cần xử lý gấp": mới quá 3 ngày, hoặc ưu tiên cao mà vẫn mới.

    Dùng chung cho trang thống kê và task nhắc việc (tasks.remind_overdue_tickets).
    """
    overdue_before = (now or timezone.now()) - OVERDUE_AFTER
    return Q(status=Ticket.Status.NEW) & (
        Q(created_at__lt=overdue_before) | Q(priority=Ticket.Priority.HIGH)
    )


def _labelled(rows, key, choices):
    labels = dict(choices)
    return [{**row, "label": str(labels.get(row[key], row[key]))} for row in rows]


def is_overdue(ticket, now=None):
    """Cùng quy tắc với overdue_q(), nhưng cho một ticket đã nạp (dùng trong template)."""
    if ticket.status != Ticket.Status.NEW:
        return False
    overdue_before = (now or timezone.now()) - OVERDUE_AFTER
    return ticket.priority == Ticket.Priority.HIGH or ticket.created_at < overdue_before


def ticket_statistics():
    tickets = Ticket.objects.all()

    # 1 query: several aggregates in a single SELECT.
    totals = tickets.aggregate(
        total=Count("id"),
        open=Count("id", filter=Q(status__in=OPEN_STATUSES)),
        unassigned=Count("id", filter=Q(assignee__isnull=True, status__in=OPEN_STATUSES)),
        # "New for more than 3 days, or high priority and still new" (Q objects combined with |).
        overdue=Count("id", filter=overdue_q()),
        avg_resolution=Avg(
            ExpressionWrapper(F("updated_at") - F("created_at"), output_field=DurationField()),
            filter=Q(status__in=(Ticket.Status.RESOLVED, Ticket.Status.CLOSED)),
        ),
    )
    avg = totals.pop("avg_resolution")
    totals["avg_resolution_hours"] = round(avg.total_seconds() / 3600, 1) if avg else None

    # 1 query each: GROUP BY status / priority.
    by_status = _labelled(
        list(tickets.values("status").annotate(total=Count("id")).order_by("status")),
        "status",
        Ticket.Status.choices,
    )
    by_priority = _labelled(
        list(tickets.values("priority").annotate(total=Count("id")).order_by("-priority")),
        "priority",
        Ticket.Priority.choices,
    )

    # 1 query: categories with their ticket counts (LEFT JOIN + GROUP BY).
    by_category = list(
        Category.objects.annotate(total=Count("tickets"))
        .values("id", "name", "total")
        .order_by("-total", "name")
    )

    # 1 query: workload per agent; conditional counts instead of one query per agent.
    assigned = "assigned_tickets"
    by_assignee = list(
        User.objects.filter(role=User.Role.SUPPORT_AGENT, is_active=True)
        .annotate(
            total=Count(assigned),
            open_count=Count(assigned, filter=Q(assigned_tickets__status__in=OPEN_STATUSES)),
            resolved_count=Count(
                assigned,
                filter=Q(
                    assigned_tickets__status__in=(Ticket.Status.RESOLVED, Ticket.Status.CLOSED)
                ),
            ),
        )
        .values("id", "username", "total", "open_count", "resolved_count")
        .order_by("-open_count", "username")
    )

    return {
        "totals": totals,
        "by_status": by_status,
        "by_priority": by_priority,
        "by_category": by_category,
        "by_assignee": by_assignee,
    }


# --- Tuần 8: cache ----------------------------------------------------------
# Thống kê đọc nhiều, tính tốn 5 query GROUP BY trên toàn bảng, chấp nhận trễ vài phút
# → hợp để cache. Cache bị xoá ngay khi ticket / danh mục / nhân viên thay đổi
# (apps/tickets/signals.py), TIMEOUT chỉ là lưới an toàn nếu có chỗ quên xoá.


# Cache là phần phụ: Redis chết thì tính thẳng từ database và ghi log, KHÔNG làm hỏng
# request (đổi trạng thái ticket gọi invalidate_stats() qua signal).


def cached_ticket_statistics():
    try:
        return cache.get_or_set(
            STATS_CACHE_KEY, ticket_statistics, timeout=settings.STATS_CACHE_TIMEOUT
        )
    except Exception:
        logger.warning("stats_cache_unavailable", exc_info=True)
        return ticket_statistics()


def invalidate_stats():
    try:
        cache.delete(STATS_CACHE_KEY)
    except Exception:
        # Không xoá được: số liệu cũ tối đa STATS_CACHE_TIMEOUT (5 phút) sau khi Redis sống lại.
        logger.warning("stats_cache_invalidate_failed", exc_info=True)
