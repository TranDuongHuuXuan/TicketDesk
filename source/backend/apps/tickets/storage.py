"""S3-compatible private storage with browser-reachable presigned URLs."""

import posixpath

import boto3
from botocore.config import Config
from django.conf import settings
from storages.backends.s3boto3 import S3Boto3Storage


class TicketDeskS3Storage(S3Boto3Storage):
    """Use the Docker endpoint for storage operations and optionally another URL host."""

    def url(self, name, parameters=None, expire=None, http_method=None):
        public_endpoint = getattr(settings, "AWS_S3_PUBLIC_ENDPOINT_URL", None)
        if not public_endpoint or not settings.AWS_QUERYSTRING_AUTH:
            return super().url(name, parameters, expire, http_method)

        client = boto3.client(
            "s3",
            endpoint_url=public_endpoint,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            region_name=settings.AWS_S3_REGION_NAME,
            config=Config(s3={"addressing_style": "path"}, signature_version="s3v4"),
        )
        key = posixpath.normpath(name).lstrip("/")
        return client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket_name, "Key": key, **(parameters or {})},
            ExpiresIn=expire or settings.AWS_QUERYSTRING_EXPIRE,
            HttpMethod=http_method or "GET",
        )
