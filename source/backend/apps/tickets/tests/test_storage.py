"""Test TicketDeskS3Storage.url(): link tải file phải dùng địa chỉ trình duyệt truy cập được.

boto3 tự ký URL ngay trên máy (không gọi mạng), nên test chạy được mà không cần MinIO/S3.
"""

from urllib.parse import parse_qs, urlparse

import pytest

from apps.tickets.storage import TicketDeskS3Storage


@pytest.fixture
def s3_settings(settings):
    settings.AWS_ACCESS_KEY_ID = "test-key"
    settings.AWS_SECRET_ACCESS_KEY = "test-secret"
    settings.AWS_STORAGE_BUCKET_NAME = "ticketdesk"
    settings.AWS_S3_REGION_NAME = "us-east-1"
    settings.AWS_S3_ENDPOINT_URL = "http://minio:9000"  # tên host trong mạng Docker
    settings.AWS_S3_ADDRESSING_STYLE = "path"
    settings.AWS_QUERYSTRING_AUTH = True
    settings.AWS_QUERYSTRING_EXPIRE = 600
    return settings


def make_storage():
    return TicketDeskS3Storage()


def test_presigned_url_uses_public_endpoint(s3_settings):
    s3_settings.AWS_S3_PUBLIC_ENDPOINT_URL = "http://localhost:9000"

    url = make_storage().url("attachments/2026/12/bao-loi.pdf")

    parsed = urlparse(url)
    assert f"{parsed.scheme}://{parsed.netloc}" == "http://localhost:9000"
    assert parsed.path == "/ticketdesk/attachments/2026/12/bao-loi.pdf"
    query = parse_qs(parsed.query)
    assert query["X-Amz-Expires"] == ["600"]
    assert "X-Amz-Signature" in query


def test_path_is_normalised_before_signing(s3_settings):
    s3_settings.AWS_S3_PUBLIC_ENDPOINT_URL = "http://localhost:9000"

    url = make_storage().url("/attachments/./a.pdf", expire=60)

    parsed = urlparse(url)
    assert parsed.path == "/ticketdesk/attachments/a.pdf"
    assert parse_qs(parsed.query)["X-Amz-Expires"] == ["60"]


def test_without_public_endpoint_falls_back_to_internal_endpoint(s3_settings):
    s3_settings.AWS_S3_PUBLIC_ENDPOINT_URL = None

    url = make_storage().url("attachments/a.pdf")

    assert urlparse(url).netloc == "minio:9000"
