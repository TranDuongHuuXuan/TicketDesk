"""Test tuần 8: email thông báo, xuất Excel, nhắc ticket quá hạn, cache, logging.

Trong test, Celery chạy "eager" (ngay trong tiến trình, không cần Redis/worker) và email
được giữ trong django.core.mail.outbox (config/settings/test.py).
"""

import json
import logging
from datetime import timedelta
from io import BytesIO
from smtplib import SMTPServerDisconnected
from unittest import mock

import pytest
from django.conf import settings
from django.core import mail
from django.core.cache import cache
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from apps.tickets import tasks
from apps.tickets.models import Ticket, TicketExport
from apps.tickets.services import assign_ticket, change_status
from apps.tickets.stats import cached_ticket_statistics
from config.celery import app as celery_app
from config.log_format import JsonFormatter

from .factories import TicketFactory, UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def run_on_commit(django_capture_on_commit_callbacks):
    """Chạy các callback on_commit (nơi task được đưa vào hàng đợi) như khi commit thật."""
    return lambda: django_capture_on_commit_callbacks(execute=True)


# --------------------------------------------------------------------------- email
class TestStatusChangedEmail:
    def test_status_change_emails_ticket_owner(self, run_on_commit, requester):
        ticket = TicketFactory(created_by=requester, title="Máy in kẹt giấy")

        with run_on_commit():
            change_status(ticket.pk, Ticket.Status.RESOLVED)

        assert len(mail.outbox) == 1
        email = mail.outbox[0]
        assert email.to == [requester.email]
        assert email.subject == f"[TicketDesk] #{ticket.pk} chuyển sang Resolved"
        assert "New → Resolved" in email.body
        assert f"/tickets/{ticket.pk}/" in email.body
        assert email.alternatives[0][1] == "text/html"

    def test_status_change_through_api_also_emails(self, run_on_commit, api_as, agent):
        ticket = TicketFactory(assignee=agent, assigned=True)

        with run_on_commit():
            resp = api_as(agent).patch(
                f"/api/tickets/{ticket.pk}/status/", {"status": "RESOLVED"}, format="json"
            )

        assert resp.status_code == 200
        assert [m.to for m in mail.outbox] == [[ticket.created_by.email]]

    def test_saving_without_status_change_sends_nothing(self, run_on_commit):
        ticket = Ticket.objects.get(pk=TicketFactory().pk)

        with run_on_commit():
            ticket.title = "Đổi tiêu đề thôi"
            ticket.save()

        assert mail.outbox == []

    def test_rolled_back_change_sends_nothing(self, run_on_commit):
        ticket = TicketFactory()

        with run_on_commit() as callbacks:
            with pytest.raises(RuntimeError), transaction.atomic():
                change_status(ticket.pk, Ticket.Status.CLOSED)
                raise RuntimeError("lỗi sau khi đổi trạng thái → rollback")

        assert callbacks == []  # on_commit không bao giờ chạy → task không được gửi
        assert mail.outbox == []

    def test_same_task_delivered_twice_sends_one_email(self):
        ticket = TicketFactory()
        args = (ticket.pk, "NEW", "IN_PROGRESS")

        first = tasks.notify_status_changed.apply(args=args, task_id="task-cố-định")
        second = tasks.notify_status_changed.apply(args=args, task_id="task-cố-định")

        assert (first.result, second.result) == ("sent", "duplicate")
        assert len(mail.outbox) == 1

    def test_smtp_error_is_retried_then_succeeds(self):
        ticket = TicketFactory()
        with mock.patch(
            "django.core.mail.EmailMultiAlternatives.send",
            side_effect=[SMTPServerDisconnected("mất kết nối"), 1],
        ) as send:
            # throw=False: để Celery (eager) tự chạy lần thử lại thay vì ném Retry ra test.
            result = tasks.notify_status_changed.apply(
                args=(ticket.pk, "NEW", "RESOLVED"), task_id="t-smtp", throw=False
            )

        assert send.call_count == 2  # lần 1 lỗi SMTP → retry → lần 2 gửi được
        assert result.result == "sent"
        assert cache.get("email-sent:t-smtp") == 1

    def test_deleted_ticket_is_skipped(self):
        result = tasks.notify_status_changed.apply(args=(999_999, "NEW", "CLOSED"))

        assert result.result == "missing"
        assert mail.outbox == []


class TestAssignedEmail:
    def test_new_assignee_is_emailed(self, run_on_commit, agent):
        ticket = TicketFactory()

        with run_on_commit():
            assign_ticket(ticket.pk, agent)

        recipients = sorted(m.to[0] for m in mail.outbox)
        # Nhân viên được gán + người gửi (trạng thái NEW → IN_PROGRESS).
        assert recipients == sorted([agent.email, ticket.created_by.email])
        assert any(
            m.subject == f"[TicketDesk] Bạn được gán ticket #{ticket.pk}" for m in mail.outbox
        )

    def test_stale_assignment_is_not_announced(self, agent, other_agent):
        ticket = TicketFactory(assignee=other_agent, assigned=True)

        result = tasks.notify_assigned.apply(args=(ticket.pk, agent.pk))

        assert result.result == "stale"
        assert mail.outbox == []


class TestEnqueue:
    def test_broker_down_does_not_break_the_request(self, run_on_commit, caplog):
        ticket = TicketFactory()
        with (
            mock.patch.object(
                tasks.notify_status_changed, "delay", side_effect=ConnectionError("redis down")
            ),
            caplog.at_level(logging.ERROR, logger="apps.tickets.tasks"),
            run_on_commit(),
        ):
            change_status(ticket.pk, Ticket.Status.RESOLVED)  # không ném lỗi

        ticket.refresh_from_db()
        assert ticket.status == Ticket.Status.RESOLVED
        assert "enqueue_failed" in caplog.text


# --------------------------------------------------------------------------- định kỳ
class TestOverdueReminder:
    def make_overdue(self, n):
        tickets = TicketFactory.create_batch(n)
        Ticket.objects.filter(pk__in=[t.pk for t in tickets]).update(
            created_at=timezone.now() - timedelta(days=5)
        )

    def test_managers_receive_one_digest_per_day(self, manager):
        self.make_overdue(3)
        UserFactory(manager=True, email_notifications=False)  # tắt thông báo

        first = tasks.remind_overdue_tickets.apply().result
        second = tasks.remind_overdue_tickets.apply().result  # beat gọi trùng trong ngày

        assert first == {"overdue": 3, "sent": 1}
        assert second == {"overdue": 3, "sent": 0}
        assert [m.to for m in mail.outbox] == [[manager.email]]
        assert "3 ticket cần xử lý gấp" in mail.outbox[0].subject

    def test_nothing_overdue_sends_nothing(self, manager):
        TicketFactory()

        assert tasks.remind_overdue_tickets.apply().result == {"overdue": 0, "sent": 0}
        assert mail.outbox == []

    def test_beat_schedule_points_to_a_registered_task(self):
        entry = settings.CELERY_BEAT_SCHEDULE["nhac-ticket-qua-han"]

        assert entry["task"] in celery_app.tasks
        assert (entry["schedule"].hour, entry["schedule"].minute) == ({8}, {0})


# --------------------------------------------------------------------------- xuất Excel
class TestExcelExport:
    def test_export_flow_request_poll_download(self, run_on_commit, api_as, requester):
        TicketFactory.create_batch(3, created_by=requester)
        TicketFactory(created_by=requester, closed=True)
        TicketFactory()  # của người khác → không được xuất
        client = api_as(requester)

        with run_on_commit():
            created = client.post("/api/exports/", {"status": "NEW"}, format="json")

        assert created.status_code == 202
        status = client.get(created.data["status_url"]).data
        assert (status["status"], status["row_count"]) == ("DONE", 3)

        resp = client.get(status["download_url"])
        assert resp.status_code == 200
        sheet = load_workbook(BytesIO(b"".join(resp.streaming_content))).active
        rows = list(sheet.iter_rows(values_only=True))
        assert rows[0][:3] == ("Mã", "Tiêu đề", "Trạng thái")
        assert len(rows) == 4 and {r[2] for r in rows[1:]} == {"New"}

    def test_invalid_filter_is_rejected_before_queueing(self, api_as, requester):
        resp = api_as(requester).post("/api/exports/", {"priority": "9"}, format="json")

        assert resp.status_code == 400
        assert not TicketExport.objects.exists()

    def test_download_before_done_returns_409(self, api_as, requester):
        export = TicketExport.objects.create(requested_by=requester)

        resp = api_as(requester).get(f"/api/exports/{export.pk}/download/")

        assert resp.status_code == 409
        assert resp.data["code"] == "export_not_ready"

    def test_other_users_export_is_404(self, api_as, requester, other_requester):
        export = TicketExport.objects.create(requested_by=requester)

        assert api_as(other_requester).get(f"/api/exports/{export.pk}/").status_code == 404

    def test_finished_export_is_not_rebuilt(self, requester):
        export = TicketExport.objects.create(
            requested_by=requester, status=TicketExport.Status.DONE, row_count=7
        )

        assert tasks.export_tickets_excel.apply(args=(export.pk,)).result == "skipped"
        export.refresh_from_db()
        assert export.row_count == 7

    def test_failure_is_recorded_not_raised(self, requester):
        export = TicketExport.objects.create(requested_by=requester)
        with mock.patch("apps.tickets.exports.build_workbook", side_effect=OSError("đầy đĩa")):
            tasks.export_tickets_excel.apply(args=(export.pk,))

        export.refresh_from_db()
        assert export.status == TicketExport.Status.FAILED
        assert "đầy đĩa" in export.error

    def test_web_button_creates_export_and_lists_it(self, client, run_on_commit, requester):
        TicketFactory(created_by=requester, title="Máy in kẹt giấy")
        client.force_login(requester)

        with run_on_commit():
            resp = client.post(reverse("tickets:exports"), {"q": "máy in", "status": ""})

        assert resp.status_code == 302
        export = TicketExport.objects.get()
        assert (export.params, export.status, export.row_count) == ({"search": "máy in"}, "DONE", 1)
        page = client.get(reverse("tickets:exports")).content.decode()
        assert "Tải .xlsx" in page

    def test_htmx_row_keeps_polling_until_finished(self, client, requester):
        export = TicketExport.objects.create(requested_by=requester)
        client.force_login(requester)
        url = reverse("tickets:export-status", args=[export.pk])

        running = client.get(url).content.decode()
        TicketExport.objects.filter(pk=export.pk).update(status=TicketExport.Status.DONE)
        finished = client.get(url).content.decode()

        assert 'hx-trigger="every 2s"' in running
        assert "hx-trigger" not in finished  # xong rồi thì dừng gọi lại

    def test_web_download_before_done_redirects_with_message(self, client, requester):
        export = TicketExport.objects.create(requested_by=requester)
        client.force_login(requester)

        resp = client.get(reverse("tickets:export-download", args=[export.pk]), follow=True)

        assert resp.redirect_chain[-1][0] == reverse("tickets:exports")
        assert "File chưa xuất xong." in resp.content.decode()


# --------------------------------------------------------------------------- cache
class TestStatsCache:
    def test_second_call_hits_cache(self, django_assert_num_queries):
        TicketFactory.create_batch(2)
        cached_ticket_statistics()  # lần đầu: tính và lưu cache

        with django_assert_num_queries(0):
            stats = cached_ticket_statistics()

        assert stats["totals"]["total"] == 2

    def test_cache_is_invalidated_when_ticket_changes(self):
        TicketFactory()
        assert cached_ticket_statistics()["totals"]["total"] == 1

        TicketFactory()  # post_save → xoá cache

        assert cached_ticket_statistics()["totals"]["total"] == 2

    def test_login_does_not_invalidate(self, client, manager, django_assert_num_queries):
        cached_ticket_statistics()
        client.login(username=manager.username, password="Test@12345")  # lưu last_login

        with django_assert_num_queries(0):
            cached_ticket_statistics()

    def test_redis_down_does_not_break_saving_ticket(self, caplog):
        # Lỗi thật tìm ra khi tắt Redis lúc chạy thử: signal xoá cache ném ConnectionError
        # làm hỏng cả thao tác đổi trạng thái. Cache là phần phụ → chỉ ghi log.
        ticket = TicketFactory()
        with (
            mock.patch("apps.tickets.stats.cache.delete", side_effect=ConnectionError("down")),
            caplog.at_level(logging.WARNING, logger="apps.tickets.stats"),
        ):
            change_status(ticket.pk, Ticket.Status.RESOLVED)

        ticket.refresh_from_db()
        assert ticket.status == Ticket.Status.RESOLVED
        assert "stats_cache_invalidate_failed" in caplog.text

    def test_redis_down_falls_back_to_database(self):
        TicketFactory()
        with mock.patch("apps.tickets.stats.cache.get_or_set", side_effect=ConnectionError("down")):
            stats = cached_ticket_statistics()

        assert stats["totals"]["total"] == 1


# --------------------------------------------------------------------------- logging
class TestStructuredLogging:
    def test_log_line_is_json_with_extra_fields(self):
        record = logging.LogRecord(
            "apps.tickets.tasks", logging.INFO, "", 0, "notify_sent", None, None
        )
        record.ticket_id = 12

        data = json.loads(JsonFormatter().format(record))

        assert data["event"] == "notify_sent"
        assert data["ticket_id"] == 12
        assert data["level"] == "INFO"

    def test_failed_task_is_logged_centrally(self, caplog):
        with caplog.at_level(logging.ERROR, logger="apps.tickets.tasks"):
            tasks.log_task_failure(
                sender=tasks.export_tickets_excel,
                task_id="t1",
                exception=ValueError("x"),
                args=(1,),
            )

        assert "task_failed" in caplog.text
