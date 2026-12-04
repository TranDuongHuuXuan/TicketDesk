from pathlib import Path

from django.conf import settings
from PIL import Image, UnidentifiedImageError
from rest_framework import serializers

from ..models import Attachment
from ..validators import ALLOWED_ATTACHMENT_EXTENSIONS, MAX_ATTACHMENT_SIZE

IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
AUDIO_EXTENSIONS = {"mp3", "wav", "ogg"}
DOCUMENT_EXTENSIONS = {"pdf", "docx"}


class AttachmentCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attachment
        fields = ("file", "file_type")

    def validate_file(self, uploaded_file):
        extension = Path(uploaded_file.name).suffix.lower().lstrip(".")
        if extension not in ALLOWED_ATTACHMENT_EXTENSIONS:
            raise serializers.ValidationError("This file extension is not allowed.")
        if uploaded_file.size > MAX_ATTACHMENT_SIZE:
            raise serializers.ValidationError("File size must not exceed 5 MB.")

        if extension in IMAGE_EXTENSIONS:
            try:
                uploaded_file.seek(0)
                with Image.open(uploaded_file) as image:
                    image.verify()
            except (UnidentifiedImageError, OSError, ValueError) as exc:
                raise serializers.ValidationError("The uploaded image is invalid.") from exc
            finally:
                uploaded_file.seek(0)
        return uploaded_file

    def validate(self, attrs):
        extension = Path(attrs["file"].name).suffix.lower().lstrip(".")
        allowed_by_type = {
            "image": IMAGE_EXTENSIONS,
            "audio": AUDIO_EXTENSIONS,
            "document": DOCUMENT_EXTENSIONS,
        }
        if extension not in allowed_by_type[attrs["file_type"]]:
            raise serializers.ValidationError(
                {"file_type": "The selected file type does not match the file extension."}
            )
        return attrs


class AttachmentBatchUploadSerializer(serializers.Serializer):
    files = serializers.ListField(
        child=serializers.FileField(),
        allow_empty=False,
        max_length=5,
    )


class AttachmentSerializer(serializers.ModelSerializer):
    original_name = serializers.SerializerMethodField()
    file_size = serializers.SerializerMethodField()
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = Attachment
        fields = (
            "id",
            "ticket",
            "original_name",
            "file_type",
            "file_size",
            "file_url",
            "uploaded_by",
            "created_at",
        )
        read_only_fields = fields

    def get_original_name(self, attachment) -> str:
        return attachment.file.name.rsplit("/", 1)[-1]

    def get_file_size(self, attachment) -> int:
        return attachment.file.size

    def get_file_url(self, attachment) -> str:
        url = attachment.file.url
        request = self.context.get("request")
        if not settings.USE_S3 and request:
            return request.build_absolute_uri(url)
        return url
