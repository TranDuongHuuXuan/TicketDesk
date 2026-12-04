"""Ticket statistics computed in the database (week 5: annotate / aggregate).

Every number here comes from a GROUP BY or an aggregate query; nothing loops over
tickets in Python. The whole report costs a fixed number of queries no matter how
many tickets exist (see test_stats.py).
"""

from datetime import timedelta

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.utils import timezone

from apps.accounts.models import User

from .models import Category, Ticket

OPEN_STATUSES = (Ticket.Status.NEW, Ticket.Status.IN_PROGRESS)
OVERDUE_AFTER = timedelta(days=3)


def _labelled(rows, key, choices):
    labels = dict(choices)
    return [{**row, "label": str(labels.get(row[key], row[key]))} for row in rows]


def ticket_statistics():
    tickets = Ticket.objects.all()
    overdue_before = timezone.now() - OVERDUE_AFTER

    # 1 query: several aggregates in a single SELECT.
    totals = tickets.aggregate(
        total=Count("id"),
        open=Count("id", filter=Q(status__in=OPEN_STATUSES)),
        unassigned=Count("id", filter=Q(assignee__isnull=True, status__in=OPEN_STATUSES)),
        # "New for more than 3 days, or high priority and still new" (Q objects combined with |).
        overdue=Count(
            "id",
            filter=Q(status=Ticket.Status.NEW)
            & (Q(created_at__lt=overdue_before) | Q(priority=Ticket.Priority.HIGH)),
        ),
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
