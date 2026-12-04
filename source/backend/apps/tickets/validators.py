from django.core.exceptions import ValidationError

MAX_ATTACHMENT_SIZE = 5 * 1024 * 1024
ALLOWED_ATTACHMENT_EXTENSIONS = (
    "png",
    "jpg",
    "jpeg",
    "webp",
    "mp3",
    "wav",
    "ogg",
    "pdf",
    "docx",
)


def validate_file_size(uploaded_file):
    if uploaded_file.size > MAX_ATTACHMENT_SIZE:
        raise ValidationError("File size must not exceed 5 MB.")
