"""Test tầng nghiệp vụ (apps/tickets/services.py và stats.py) theo mẫu AAA.

Service là nơi chứa quy tắc nghiệp vụ nên được test trực tiếp, không qua HTTP:
nhanh hơn và khi hỏng biết ngay quy tắc nào sai.
"""

import logging
from datetime import timedelta
from unittest import mock

import pytest
from django.utils import timezone

from apps.tickets import services
from apps.tickets.models import Ticket
from apps.tickets.services import (
    InvalidAssigneeError,
    TicketClosedError,
    add_comment,
    assign_ticket,
    change_status,
    close_ticket,
    delete_ticket,
)
from apps.tickets.stats import ticket_statistics

from .factories import AttachmentFactory, CategoryFactory, TicketFactory, UserFactory

pytestmark = pytest.mark.django_db


class TestAssignTicket:
    def test_assign_sets_agent_and_moves_new_ticket_to_in_progress(self):
        ticket = TicketFactory()  # Arrange
        agent = UserFactory(agent=True)

        result = assign_ticket(ticket.pk, agent)  # Act

        assert result.assignee == agent  # Assert
        assert result.status == Ticket.Status.IN_PROGRESS
        ticket.refresh_from_db()
        assert ticket.assignee == agent  # đã lưu xuống CSDL, không chỉ trên object

    def test_reassign_does_not_change_non_new_status(self):
        ticket = TicketFactory(status=Ticket.Status.RESOLVED)

        result = assign_ticket(ticket.pk, UserFactory(agent=True))

        assert result.status == Ticket.Status.RESOLVED

    def test_cannot_assign_closed_ticket(self):
        ticket = TicketFactory(closed=True)

        with pytest.raises(TicketClosedError):
            assign_ticket(ticket.pk, UserFactory(agent=True))

        ticket.refresh_from_db()
        assert ticket.assignee is None

    @pytest.mark.parametrize(
        "assignee_kwargs",
        [
            {},  # khách hàng
            {"manager": True},
            {"admin": True},
            {"agent": True, "is_active": False},  # nhân viên đã nghỉ
        ],
        ids=["requester", "manager", "admin", "inactive-agent"],
    )
    def test_only_active_support_agent_can_receive_ticket(self, assignee_kwargs):
        ticket = TicketFactory()

        with pytest.raises(InvalidAssigneeError):
            assign_ticket(ticket.pk, UserFactory(**assignee_kwargs))

        ticket.refresh_from_db()
        assert ticket.assignee is None
        assert ticket.status == Ticket.Status.NEW

    def test_missing_ticket_raises_does_not_exist(self):
        with pytest.raises(Ticket.DoesNotExist):
            assign_ticket(999_999, UserFactory(agent=True))


class TestCloseAndStatus:
    def test_close_sets_status_closed(self):
        ticket = TicketFactory(assigned=True)

        result = close_ticket(ticket.pk)

        assert result.status == Ticket.Status.CLOSED

    def test_closing_twice_raises_instead_of_silently_passing(self):
        ticket = TicketFactory(closed=True)

        with pytest.raises(TicketClosedError):
            close_ticket(ticket.pk)

    def test_change_status_saves_new_status(self):
        ticket = TicketFactory(assigned=True)

        change_status(ticket.pk, Ticket.Status.RESOLVED)

        ticket.refresh_from_db()
        assert ticket.status == Ticket.Status.RESOLVED


class TestAddComment:
    def test_comment_is_attached_to_ticket_and_bumps_updated_at(self):
        ticket = TicketFactory()
        Ticket.objects.filter(pk=ticket.pk).update(updated_at=timezone.now() - timedelta(days=1))
        author = UserFactory(agent=True)

        comment = add_comment(ticket, author, "Đã kiểm tra, đang thay mực.")

        ticket.refresh_from_db()
        assert comment.ticket == ticket
        assert comment.author == author
        assert ticket.updated_at == comment.created_at


class TestDeleteTicket:
    def test_attachment_files_are_deleted_only_after_commit(
        self, django_capture_on_commit_callbacks
    ):
        attachment = AttachmentFactory()
        storage, name = attachment.file.storage, attachment.file.name
        assert storage.exists(name)

        with django_capture_on_commit_callbacks(execute=True) as callbacks:
            delete_ticket(attachment.ticket)

        assert len(callbacks) == 1
        assert not storage.exists(name)
        assert not Ticket.objects.filter(pk=attachment.ticket_id).exists()

    def test_storage_error_is_logged_not_raised(self, caplog):
        # Mock: giả lập kho file (S3) bị lỗi mạng — không thể/không nên tạo lỗi thật.
        broken_storage = mock.Mock()
        broken_storage.delete.side_effect = OSError("S3 timeout")

        with caplog.at_level(logging.ERROR, logger="apps.tickets.services"):
            services._delete_stored_file(broken_storage, "attachments/a.pdf")

        broken_storage.delete.assert_called_once_with("attachments/a.pdf")
        assert "attachments/a.pdf" in caplog.text


class TestTicketStatistics:
    def test_counts_by_status_and_open_unassigned(self):
        TicketFactory.create_batch(2)  # NEW, chưa gán
        TicketFactory(assigned=True)  # IN_PROGRESS
        TicketFactory(closed=True)

        stats = ticket_statistics()

        assert stats["totals"]["total"] == 4
        assert stats["totals"]["open"] == 3
        assert stats["totals"]["unassigned"] == 2
        by_status = {row["status"]: row["total"] for row in stats["by_status"]}
        assert by_status == {"NEW": 2, "IN_PROGRESS": 1, "CLOSED": 1}

    def test_overdue_means_new_for_over_3_days_or_new_high_priority(self):
        old = TicketFactory()
        Ticket.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=4))
        TicketFactory(priority=Ticket.Priority.HIGH)  # mới nhưng ưu tiên cao
        TicketFactory()  # mới, bình thường → không quá hạn
        TicketFactory(priority=Ticket.Priority.HIGH, assigned=True)  # đã xử lý → không tính

        stats = ticket_statistics()

        assert stats["totals"]["overdue"] == 2

    def test_agent_workload_counts_open_and_resolved(self):
        agent = UserFactory(username="nv-thongke", agent=True)
        TicketFactory.create_batch(2, assigned=True, assignee=agent)
        TicketFactory(assignee=agent, status=Ticket.Status.RESOLVED)

        stats = ticket_statistics()

        row = next(r for r in stats["by_assignee"] if r["username"] == "nv-thongke")
        assert (row["total"], row["open_count"], row["resolved_count"]) == (3, 2, 1)

    def test_empty_category_is_listed_with_zero(self):
        CategoryFactory(name="Danh mục trống")

        stats = ticket_statistics()

        row = next(r for r in stats["by_category"] if r["name"] == "Danh mục trống")
        assert row["total"] == 0

    def test_no_resolved_ticket_gives_no_average(self):
        TicketFactory()

        assert ticket_statistics()["totals"]["avg_resolution_hours"] is None

    def test_stats_cost_fixed_number_of_queries(self, django_assert_max_num_queries):
        TicketFactory.create_batch(5, assigned=True)

        with django_assert_max_num_queries(5):
            ticket_statistics()
