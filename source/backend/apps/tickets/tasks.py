"""Tác vụ nền của TicketDesk (tuần 8), chạy bởi Celery worker.

Nguyên tắc chung:
- Task chỉ nhận id (số), không nhận object: tham số đi qua Redis dưới dạng JSON, và object
  có thể đã cũ khi worker chạy. Task tự đọc lại dữ liệu mới nhất từ database.
- Task được gọi trong transaction.on_commit (xem enqueue): worker không chạy trước khi
  dữ liệu được commit, và không chạy nếu transaction bị rollback.
- Task idempotent: chạy lại (retry, worker chết giữa chừng với acks_late) không gửi trùng
  email / không ghi đè file đã xong.
"""

import logging
import time
from smtplib import SMTPException

from celery import shared_task
from celery.signals import task_failure
from django.conf import settings
from django.core.cache import cache
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User

from .models import Ticket, TicketExport

logger = logging.getLogger(__name__)

SENT_MARK_TTL = 60 * 60 * 24  # 1 ngày: đủ lâu để mọi lần retry / giao lại đều thấy dấu "đã gửi"


# --------------------------------------------------------------------------- tiện ích
def enqueue(task, *args):
    """Đưa task vào hàng đợi SAU KHI transaction commit.

    Nếu Redis không kết nối được, chỉ ghi log lỗi chứ không làm hỏng request của người dùng
    (dữ liệu đã lưu xong; mất một email thông báo ít tệ hơn trả lỗi 500).
    """

    def _send():
        try:
            task.delay(*args)
        except Exception:
            logger.exception("enqueue_failed", extra={"task": task.name, "task_args": args})

    transaction.on_commit(_send)


def can_receive_email(user):
    return bool(user and user.is_active and user.email and user.email_notifications)


def ticket_url(ticket_id):
    return settings.SITE_URL.rstrip("/") + reverse("tickets:detail", kwargs={"pk": ticket_id})


def send_once(task_id, *, subject, to, template, context):
    """Gửi email một lần cho mỗi task_id. Trả về False nếu đã gửi trước đó."""
    mark = f"email-sent:{task_id}"
    if cache.get(mark):
        logger.info("email_skipped_duplicate", extra={"task_id": task_id, "to": to})
        return False
    text = render_to_string(f"emails/{template}.txt", context)
    html = render_to_string(f"emails/{template}.html", context)
    message = EmailMultiAlternatives(subject=subject, body=text, to=to)
    message.attach_alternative(html, "text/html")
    message.send()  # lỗi SMTP → exception → Celery retry (autoretry_for)
    cache.set(mark, 1, SENT_MARK_TTL)
    return True


EMAIL_RETRY = {
    # Lỗi mạng / SMTP tạm thời: thử lại sau 2, 4, 8… giây (tối đa 10 phút), tối đa 5 lần.
    "autoretry_for": (SMTPException, OSError),
    "retry_backoff": 2,
    "retry_backoff_max": 600,
    "retry_jitter": True,
    "max_retries": 5,
}


# --------------------------------------------------------------------------- email
@shared_task(bind=True, **EMAIL_RETRY)
def notify_status_changed(self, ticket_id: int, old_status: str, new_status: str) -> str:
    """Email cho người gửi ticket khi trạng thái thay đổi (US-10)."""
    started = time.monotonic()
    ticket = Ticket.objects.select_related("created_by").filter(pk=ticket_id).first()
    if ticket is None:  # ticket đã bị xoá trước khi worker chạy: không có gì để báo
        logger.info("notify_skipped_missing_ticket", extra={"ticket_id": ticket_id})
        return "missing"
    recipient = ticket.created_by
    if not can_receive_email(recipient):  # AC10-2: người nhận tắt thông báo
        logger.info(
            "notify_skipped_opt_out", extra={"ticket_id": ticket_id, "user_id": recipient.pk}
        )
        return "opt-out"

    labels = dict(Ticket.Status.choices)
    context = {
        "ticket": ticket,
        "user": recipient,
        "old_status": labels.get(old_status, old_status),
        "new_status": labels.get(new_status, new_status),
        "url": ticket_url(ticket.pk),
    }
    sent = send_once(
        self.request.id,
        subject=f"[TicketDesk] #{ticket.pk} chuyển sang {context['new_status']}",
        to=[recipient.email],
        template="status_changed",
        context=context,
    )
    logger.info(
        "notify_status_sent" if sent else "notify_status_duplicate",
        extra={
            "ticket_id": ticket_id,
            "from_status": old_status,
            "to_status": new_status,
            "to": recipient.email,
            "task_id": self.request.id,
            "duration_ms": round((time.monotonic() - started) * 1000, 1),
        },
    )
    return "sent" if sent else "duplicate"


@shared_task(bind=True, **EMAIL_RETRY)
def notify_assigned(self, ticket_id: int, agent_id: int) -> str:
    """Email cho nhân viên hỗ trợ khi được gán một ticket."""
    ticket = Ticket.objects.select_related("assignee", "category").filter(pk=ticket_id).first()
    if ticket is None or ticket.assignee_id != agent_id:
        # Đã bị xoá hoặc đã gán cho người khác trước khi worker chạy: không báo thông tin cũ.
        logger.info("notify_assigned_stale", extra={"ticket_id": ticket_id, "agent_id": agent_id})
        return "stale"
    agent = ticket.assignee
    if agent is None or not can_receive_email(agent):
        logger.info("notify_skipped_opt_out", extra={"ticket_id": ticket_id, "user_id": agent_id})
        return "opt-out"
    sent = send_once(
        self.request.id,
        subject=f"[TicketDesk] Bạn được gán ticket #{ticket.pk}",
        to=[agent.email],
        template="assigned",
        context={"ticket": ticket, "user": agent, "url": ticket_url(ticket.pk)},
    )
    logger.info(
        "notify_assigned_sent" if sent else "notify_assigned_duplicate",
        extra={"ticket_id": ticket_id, "to": agent.email, "task_id": self.request.id},
    )
    return "sent" if sent else "duplicate"


# --------------------------------------------------------------------------- định kỳ
REMINDER_LIST_LIMIT = 20


@shared_task(bind=True, **EMAIL_RETRY)
def remind_overdue_tickets(self) -> dict:
    """Chạy hằng ngày (Celery Beat): gửi quản lý danh sách ticket quá hạn.

    Idempotent theo ngày: Beat có thể gọi trùng (2 tiến trình beat, chạy tay thêm một lần…),
    nhưng mỗi ngày chỉ gửi một lần nhờ cache.add() — thao tác nguyên tử trên Redis.
    """
    from .stats import overdue_q

    today = timezone.localdate().isoformat()
    overdue = Ticket.objects.filter(overdue_q()).select_related("category")
    total = overdue.count()
    if total == 0:
        logger.info("overdue_none", extra={"date": today})
        return {"overdue": 0, "sent": 0}
    if not cache.add(f"overdue-reminder:{today}", self.request.id, SENT_MARK_TTL):
        logger.info("overdue_already_sent_today", extra={"date": today, "overdue": total})
        return {"overdue": total, "sent": 0}

    managers = [
        user
        for user in User.objects.filter(role__in=(User.Role.MANAGER, User.Role.ADMIN))
        if can_receive_email(user)
    ]
    tickets = list(overdue.order_by("-priority", "created_at")[:REMINDER_LIST_LIMIT])
    rows = [{"ticket": t, "url": ticket_url(t.pk)} for t in tickets]
    context = {"rows": rows, "total": total, "more": total - len(rows), "date": today}
    for manager in managers:
        send_once(
            f"{self.request.id}:{manager.pk}",
            subject=f"[TicketDesk] {total} ticket cần xử lý gấp ({today})",
            to=[manager.email],
            template="overdue_digest",
            context={**context, "user": manager},
        )
    logger.info(
        "overdue_reminder_sent",
        extra={"date": today, "overdue": total, "recipients": len(managers)},
    )
    return {"overdue": total, "sent": len(managers)}


# --------------------------------------------------------------------------- xuất Excel
@shared_task(bind=True)
def export_tickets_excel(self, export_id: int) -> str:
    """Ghi danh sách ticket (theo quyền và bộ lọc của người yêu cầu) ra file .xlsx.

    Không tự retry: xuất file tốn tài nguyên, lỗi thì đánh dấu FAILED để người dùng thử lại.
    Idempotent: export đã DONE thì bỏ qua (task bị giao lại sau khi đã xong).
    """
    from .exports import build_workbook

    export = TicketExport.objects.select_related("requested_by").filter(pk=export_id).first()
    if export is None or export.status == TicketExport.Status.DONE:
        return "skipped"
    started = time.monotonic()
    TicketExport.objects.filter(pk=export_id).update(status=TicketExport.Status.RUNNING)
    try:
        content, row_count = build_workbook(export.requested_by, export.params)
        export.file.save(f"tickets-{export.pk}.xlsx", content, save=False)
        export.row_count = row_count
        export.status = TicketExport.Status.DONE
        export.error = ""
    except Exception as exc:
        export.status = TicketExport.Status.FAILED
        export.error = str(exc)[:500]
        logger.exception("export_failed", extra={"export_id": export_id})
    export.finished_at = timezone.now()
    export.save(update_fields=["file", "row_count", "status", "error", "finished_at"])
    logger.info(
        "export_finished",
        extra={
            "export_id": export_id,
            "status": export.status,
            "rows": export.row_count,
            "duration_ms": round((time.monotonic() - started) * 1000, 1),
            "task_id": self.request.id,
        },
    )
    return export.status


# --------------------------------------------------------------------------- lỗi tập trung
@task_failure.connect
def log_task_failure(sender=None, task_id=None, exception=None, args=None, **kwargs):
    """Mọi task hỏng hẳn (hết lượt retry hoặc lỗi không retry) đều ghi một dòng log chung."""
    logger.error(
        "task_failed",
        extra={
            "task": getattr(sender, "name", str(sender)),
            "task_id": task_id,
            "task_args": args,
            "error": repr(exception),
        },
    )
