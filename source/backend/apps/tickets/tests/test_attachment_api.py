"""Test API file đính kèm: tải về, xóa (phân quyền), upload nhiều file và rollback khi lỗi."""

from unittest import mock

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.tickets.models import Attachment

from .factories import AttachmentFactory

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    """Mỗi test ghi file vào thư mục tạm riêng, pytest tự dọn sau khi chạy."""
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def url(ticket, attachment=None):
    base = f"/api/tickets/{ticket.pk}/attachments/"
    return f"{base}{attachment.pk}/" if attachment else base


def pdf(name="bao-loi.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4 test", content_type="application/pdf")


class TestDownload:
    def test_owner_downloads_file_as_attachment(self, api_as, ticket):
        attachment = AttachmentFactory(ticket=ticket)

        resp = api_as(ticket.created_by).get(url(ticket, attachment))

        assert resp.status_code == 200
        assert b"".join(resp.streaming_content) == b"%PDF-1.4 test"
        assert resp["Content-Disposition"].startswith("attachment;")

    def test_other_customer_gets_404(self, api_as, other_requester, ticket):
        attachment = AttachmentFactory(ticket=ticket)

        assert api_as(other_requester).get(url(ticket, attachment)).status_code == 404

    def test_attachment_of_another_ticket_gets_404(self, api_as, ticket):
        foreign = AttachmentFactory()  # file của ticket khác

        assert api_as(ticket.created_by).get(url(ticket, foreign)).status_code == 404


class TestDelete:
    def test_uploader_deletes_and_file_is_removed_after_commit(
        self, api_as, ticket, django_capture_on_commit_callbacks
    ):
        attachment = AttachmentFactory(ticket=ticket)
        storage, name = attachment.file.storage, attachment.file.name

        with django_capture_on_commit_callbacks(execute=True):
            resp = api_as(ticket.created_by).delete(url(ticket, attachment))

        assert resp.status_code == 204
        assert not Attachment.objects.filter(pk=attachment.pk).exists()
        assert not storage.exists(name)

    def test_assignee_cannot_delete_file_uploaded_by_customer(self, api_as, assigned_ticket):
        attachment = AttachmentFactory(ticket=assigned_ticket)

        resp = api_as(assigned_ticket.assignee).delete(url(assigned_ticket, attachment))

        assert resp.status_code == 403
        assert Attachment.objects.filter(pk=attachment.pk).exists()

    def test_manager_can_delete_any_file(self, api_as, manager, ticket):
        attachment = AttachmentFactory(ticket=ticket)

        assert api_as(manager).delete(url(ticket, attachment)).status_code == 204


class TestBatchUpload:
    def test_file_type_is_detected_from_extension(self, api_as, ticket):
        files = [
            SimpleUploadedFile("ghi-am.mp3", b"ID3 audio", content_type="audio/mpeg"),
            pdf(),
        ]

        resp = api_as(ticket.created_by).post(url(ticket), {"files": files}, format="multipart")

        assert resp.status_code == 201
        assert sorted(row["file_type"] for row in resp.data) == ["audio", "document"]

    def test_failure_mid_batch_saves_nothing_and_cleans_up_files(self, api_as, ticket, media_root):
        real_save = Attachment.save
        calls = {"n": 0}

        def save_then_fail(self, *args, **kwargs):
            # Mock: file thứ 2 lỗi khi lưu (giả lập CSDL/kho file trục trặc giữa chừng).
            calls["n"] += 1
            if calls["n"] == 2:
                raise RuntimeError("storage down")
            return real_save(self, *args, **kwargs)

        with (
            mock.patch.object(Attachment, "save", save_then_fail),
            pytest.raises(RuntimeError),
        ):
            api_as(ticket.created_by).post(
                url(ticket), {"files": [pdf("a.pdf"), pdf("b.pdf")]}, format="multipart"
            )

        assert not Attachment.objects.exists()  # transaction.atomic đã rollback
        assert [p for p in media_root.rglob("*") if p.is_file()] == []  # file đã lưu bị xóa
