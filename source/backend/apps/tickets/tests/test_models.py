"""Test tầng model: giá trị mặc định, ràng buộc CSDL, quan hệ khi xóa, validator.

Mỗi test theo mẫu AAA: Arrange (chuẩn bị) – Act (hành động) – Assert (kiểm tra).
"""

from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.utils import timezone

from apps.accounts.models import User
from apps.tickets.models import Attachment, Comment, Ticket
from apps.tickets.validators import MAX_ATTACHMENT_SIZE

from .factories import (
    AttachmentFactory,
    CategoryFactory,
    CommentFactory,
    TicketFactory,
    UserFactory,
)

pytestmark = pytest.mark.django_db


class TestUser:
    def test_new_user_is_requester_by_default(self):
        user = User.objects.create_user(username="moi", password="x")

        assert user.role == User.Role.REQUESTER

    def test_str_shows_username_and_role(self):
        user = UserFactory(username="nv01", agent=True)

        assert str(user) == "nv01 (SUPPORT_AGENT)"


class TestTicketDefaults:
    def test_new_ticket_is_new_and_medium_priority(self):
        ticket = TicketFactory()

        assert ticket.status == Ticket.Status.NEW
        assert ticket.priority == Ticket.Priority.MEDIUM
        assert ticket.assignee is None

    def test_str_contains_id_and_title(self):
        ticket = TicketFactory(title="Máy in hỏng")

        assert str(ticket) == f"#{ticket.pk} Máy in hỏng"

    @pytest.mark.parametrize(
        ("status", "expected"),
        [
            (Ticket.Status.NEW, False),
            (Ticket.Status.IN_PROGRESS, False),
            (Ticket.Status.RESOLVED, False),
            (Ticket.Status.CLOSED, True),
        ],
    )
    def test_is_closed_only_for_closed_status(self, status, expected):
        ticket = TicketFactory.build(status=status)

        assert ticket.is_closed is expected

    def test_newest_ticket_comes_first(self):
        # Đặt giờ cụ thể: hai ticket tạo liền nhau có thể trùng created_at → test chập chờn.
        older, newer = TicketFactory(), TicketFactory()
        Ticket.objects.filter(pk=older.pk).update(created_at=timezone.now() - timedelta(hours=1))

        assert list(Ticket.objects.filter(pk__in=[older.pk, newer.pk])) == [newer, older]


class TestTicketDatabaseConstraints:
    """Ràng buộc nằm ở PostgreSQL: dù code nào ghi sai thì CSDL vẫn chặn."""

    def test_empty_title_is_rejected_by_database(self):
        with pytest.raises(IntegrityError), transaction.atomic():
            TicketFactory(title="")

    @pytest.mark.parametrize("priority", [0, 4, -1])
    def test_priority_outside_1_to_3_is_rejected_by_database(self, priority):
        with pytest.raises(IntegrityError), transaction.atomic():
            TicketFactory(priority=priority)


class TestDeleteBehaviour:
    def test_category_in_use_cannot_be_deleted(self):
        ticket = TicketFactory()

        with pytest.raises(ProtectedError):
            ticket.category.delete()

    def test_unused_category_can_be_deleted(self):
        category = CategoryFactory()

        category.delete()

        assert not type(category).objects.filter(pk=category.pk).exists()

    def test_deleting_agent_keeps_ticket_but_unassigns_it(self):
        ticket = TicketFactory(assigned=True)
        agent = ticket.assignee

        agent.delete()

        ticket.refresh_from_db()
        assert ticket.assignee is None

    def test_deleting_ticket_deletes_its_comments(self):
        comment = CommentFactory()

        comment.ticket.delete()

        assert not Comment.objects.filter(pk=comment.pk).exists()


class TestCommentAndAttachment:
    def test_comments_are_ordered_oldest_first(self):
        ticket = TicketFactory()
        second = CommentFactory(ticket=ticket)
        first = CommentFactory(ticket=ticket)
        Comment.objects.filter(pk=first.pk).update(created_at=timezone.now() - timedelta(hours=1))

        assert list(ticket.comments.all()) == [first, second]

    def test_comment_default_author_is_ticket_creator(self):
        comment = CommentFactory()

        assert comment.author == comment.ticket.created_by
        assert str(comment) == f"Comment #{comment.pk} on ticket #{comment.ticket_id}"

    def test_valid_attachment_passes_validation(self):
        attachment = AttachmentFactory.build(ticket=TicketFactory())

        attachment.full_clean()  # không ném lỗi

    def test_attachment_with_forbidden_extension_is_invalid(self):
        attachment = AttachmentFactory.build(
            ticket=TicketFactory(),
            file=SimpleUploadedFile("virus.exe", b"MZ"),
        )

        with pytest.raises(ValidationError) as exc:
            attachment.full_clean()

        assert "file" in exc.value.message_dict

    def test_attachment_larger_than_5mb_is_invalid(self):
        big = SimpleUploadedFile("lon.pdf", b"0" * (MAX_ATTACHMENT_SIZE + 1))
        attachment = AttachmentFactory.build(ticket=TicketFactory(), file=big)

        with pytest.raises(ValidationError) as exc:
            attachment.full_clean()

        assert "file" in exc.value.message_dict

    def test_attachment_str(self):
        attachment = AttachmentFactory()

        assert str(attachment) == f"Attachment #{attachment.pk} on ticket #{attachment.ticket_id}"
        assert attachment.file_type == Attachment.FileType.DOCUMENT
