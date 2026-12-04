# ADR 002: Store ticket attachments in MinIO using S3 storage

## Status

Accepted

## Context

TicketDesk needs to store ticket images, audio, and documents. Keeping all uploaded files on
the Django host complicates deployment and backup. The project already has a MinIO instance
for Kidspeak, so operating a second object-storage service is unnecessary. The Kidspeak data
must remain isolated from TicketDesk data.

## Decision

Use `django-storages` with its S3-compatible backend for attachments when `USE_S3=True`. Use a
dedicated private `ticketdesk-media` bucket and a distinct `ticketdesk-app` access key. Attach
that account to a custom policy scoped to the TicketDesk bucket only. Keep Django's normal
filesystem storage when `USE_S3=False`, selected through environment settings.

The storage backend uses the configured internal S3 endpoint for file operations. When the
MinIO service is addressed through Docker DNS, `AWS_S3_PUBLIC_ENDPOINT_URL` can be set to a
browser-reachable endpoint for signing download URLs. Presigned links expire after one hour
by default (`AWS_QUERYSTRING_EXPIRE=3600`).

## Consequences

- Switching between local disk, MinIO, and a compatible S3 service is configuration-driven.
- TicketDesk files and credentials are isolated from the `kidspeak-media` bucket.
- Presigned URLs expire, so clients must request a fresh URL after expiry.
- MinIO credentials must be stored outside source control and rotated independently.
- A host-run Django process must use an endpoint reachable from Windows, such as
  `http://localhost:9000`; a container can use `http://media:9000` on `kidspeak-net`.
- The bucket needs its own backup and retention policy. The current implementation does not
  delete old objects by lifecycle rule.
