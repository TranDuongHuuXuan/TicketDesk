# Ticket REST API

Base URL: `http://127.0.0.1:8000/api/tickets/`. All endpoints require a JWT access token
except the OpenAPI documentation endpoints.

## Ticket endpoints

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/api/tickets/` | Requester sees own; agent sees assigned; manager/admin sees all |
| POST | `/api/tickets/` | Requester or manager/admin |
| GET | `/api/tickets/{id}/` | Same ticket visibility rules as list |
| PUT/PATCH | `/api/tickets/{id}/` | Requester edits own details; assigned agent edits status/priority; manager/admin edits ticket fields |
| DELETE | `/api/tickets/{id}/` | Manager/admin |
| PATCH | `/api/tickets/{id}/assign/` | Manager/admin; assignee must have SUPPORT_AGENT role. A `NEW` ticket moves to `IN_PROGRESS`; a `CLOSED` ticket returns 400 (week 5, `services.assign_ticket` with `select_for_update`) |
| PATCH | `/api/tickets/{id}/status/` | Assigned support agent or manager/admin |
| GET | `/api/tickets/stats/` | Manager/admin; counts by status, priority, category and assignee (week 5) |

Use the header `Authorization: Bearer <access-token>`. Since week 5 the API also accepts the
Django session cookie, so a user logged in on the web pages can call it from the same browser. Ticket create accepts `title`,
`description`, and `category` (category ID). The API assigns `created_by` from the JWT and
uses model defaults for status and priority. Clients cannot set creator, assignee, status, or
priority during creation.

List query parameters:

- `status`: `new`, `in_progress`, `resolved`, or `closed` (case-insensitive).
- `priority`: `1`, `2`, `3`, or `LOW`, `MEDIUM`, `HIGH`.
- `category`, `assignee`, `created_by`: numeric IDs; visibility is still role-scoped.
- `search`: searches title, description, and category name.
- `ordering`: `created_at`, `updated_at`, or `priority`; prefix `-` for descending.
- `page` and `page_size`: page size defaults to 10 and is capped at 100.

`PATCH /api/tickets/{id}/assign/` body:

```json
{"assignee": 4}
```

`PATCH /api/tickets/{id}/status/` body:

```json
{"status": "IN_PROGRESS"}
```

## Attachments

- `GET /api/tickets/{id}/attachments/`: list metadata for a visible ticket.
- `POST /api/tickets/{id}/attachments/`: multipart upload; send up to five repeated `files` fields.
- `GET /api/tickets/{id}/attachments/{attachment_id}/`: download after ticket access is checked.
- `DELETE /api/tickets/{id}/attachments/{attachment_id}/`: uploader or manager/admin.

The currently implemented Attachment model supports images (PNG/JPG/JPEG/WebP), audio
(MP3/WAV/OGG), and documents (PDF/DOCX), with a 5 MB per-file limit. Video and the broader
format-specific size limits in the requested specification require an approved model/validator
change and migration; they are not silently enabled by this API implementation.

Open Swagger UI at `/api/docs/`. Obtain an access token through the existing login endpoint,
click **Authorize**, and enter the token as a Bearer token.
