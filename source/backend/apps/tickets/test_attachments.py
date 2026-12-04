import io
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image
from rest_framework.test import APIClient

from apps.tickets.models import Category, Ticket

User = get_user_model()


class TicketAttachmentAPITests(TestCase):
    def setUp(self):
        self.temp_media = tempfile.TemporaryDirectory()
        self.settings_override = override_settings(USE_S3=False, MEDIA_ROOT=self.temp_media.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.addCleanup(self.temp_media.cleanup)

        self.creator = User.objects.create_user(username="creator", password="test-password")
        self.assignee = User.objects.create_user(
            username="assignee",
            password="test-password",
            role=User.Role.SUPPORT_AGENT,
        )
        self.other_user = User.objects.create_user(username="other", password="test-password")
        self.manager = User.objects.create_user(
            username="manager",
            password="test-password",
            role=User.Role.MANAGER,
        )
        category = Category.objects.create(name="General")
        self.ticket = Ticket.objects.create(
            title="Printer issue",
            description="Printer is offline.",
            category=category,
            created_by=self.creator,
            assignee=self.assignee,
        )
        Ticket.objects.create(
            title="Other issue",
            description="Private ticket.",
            category=category,
            created_by=self.other_user,
        )
        self.url = reverse("ticket-attachments", kwargs={"ticket_id": self.ticket.pk})

    @staticmethod
    def valid_png():
        image = Image.new("RGB", (2, 2), color="red")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        buffer.seek(0)
        return SimpleUploadedFile("proof.png", buffer.read(), content_type="image/png")

    def test_creator_can_upload_valid_image_and_file_is_saved_locally(self):
        client = APIClient()
        client.force_authenticate(self.creator)

        response = client.post(
            self.url,
            {"file": self.valid_png(), "file_type": "image"},
            format="multipart",
        )

        self.assertEqual(response.status_code, 201)
        stored_file = Path(self.temp_media.name) / "attachments"
        self.assertTrue(stored_file.exists())
        self.assertIn("file_url", response.data[0])

    def test_creator_can_upload_multiple_supported_files_in_one_request(self):
        client = APIClient()
        client.force_authenticate(self.creator)

        response = client.post(
            self.url,
            {"files": [self.valid_png(), self.valid_png()]},
            format="multipart",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.data), 2)

    def test_rejects_file_over_five_megabytes(self):
        client = APIClient()
        client.force_authenticate(self.creator)
        upload = SimpleUploadedFile("large.pdf", b"x" * (5 * 1024 * 1024 + 1))

        response = client.post(
            self.url,
            {"file": upload, "file_type": "document"},
            format="multipart",
        )

        self.assertEqual(response.status_code, 400)

    def test_rejects_disallowed_extension(self):
        client = APIClient()
        client.force_authenticate(self.creator)
        upload = SimpleUploadedFile("malware.exe", b"not executable")

        response = client.post(
            self.url,
            {"file": upload, "file_type": "document"},
            format="multipart",
        )

        self.assertEqual(response.status_code, 400)

    def test_rejects_fake_image(self):
        client = APIClient()
        client.force_authenticate(self.creator)
        upload = SimpleUploadedFile("fake.png", b"plain text", content_type="image/png")

        response = client.post(self.url, {"file": upload, "file_type": "image"}, format="multipart")

        self.assertEqual(response.status_code, 400)

    def test_assignee_can_view_and_upload(self):
        # Spec (docs/week-04/03_TICKET_REST_API.md): anyone who can access the ticket may upload.
        client = APIClient()
        client.force_authenticate(self.assignee)

        self.assertEqual(client.get(self.url).status_code, 200)
        response = client.post(
            self.url,
            {"file": self.valid_png(), "file_type": "image"},
            format="multipart",
        )
        self.assertEqual(response.status_code, 201)

    def test_unrelated_user_cannot_view_ticket_attachments(self):
        client = APIClient()
        client.force_authenticate(self.other_user)

        response = client.get(self.url)

        self.assertEqual(response.status_code, 404)

    def test_manager_can_upload_to_ticket(self):
        client = APIClient()
        client.force_authenticate(self.manager)

        response = client.post(
            self.url,
            {"file": self.valid_png(), "file_type": "image"},
            format="multipart",
        )

        self.assertEqual(response.status_code, 201)
