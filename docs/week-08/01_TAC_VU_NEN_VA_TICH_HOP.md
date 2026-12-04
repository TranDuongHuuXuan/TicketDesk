# Tuần 08 — Tác vụ nền và tích hợp

Mục tiêu tuần: xử lý việc chạy lâu, việc định kỳ và tích hợp với hệ thống ngoài.

| Việc | Đầu tuần | Sau tuần 8 |
|---|---|---|
| Tác vụ nền | Không có, mọi việc chạy trong request | Celery 5.7 + Redis 7, 4 task |
| Email | Chưa cấu hình | Email HTML + text khi đổi trạng thái / được gán, xem bằng Mailpit |
| US-10 (thông báo) | Test bị `skip` | Đạt cả 2 tiêu chí; người dùng tắt được email |
| Xuất Excel | Không có | Chạy nền, trang web tự cập nhật bằng HTMX, API `/api/exports/` |
| Việc định kỳ | Không có | Celery Beat gửi quản lý danh sách ticket quá hạn lúc 8:00 |
| Cache | Không có | Thống kê cache trong Redis, tự xoá khi dữ liệu đổi; nhanh hơn 1,4–2,2 lần |
| Logging | `print` / một logger khởi động | Log JSON có cấu trúc cho nghiệp vụ, log lỗi task tập trung |
| File đính kèm | Đã có (tuần 4–5): kiểm tra đuôi, ≤ 5 MB, ảnh thật, S3/MinIO | Giữ nguyên, có test từ tuần 7 |
| Test | 182 (1 skip) | 212 (208 đạt, 4 xfail có chủ đích, 0 skip) · coverage 95% |

Minh chứng (ảnh chụp, log, file Excel): [02_MINH_CHUNG.md](02_MINH_CHUNG.md).

## 1. Hạ tầng

```yaml
# docker-compose.yml (thêm)
redis:   { image: redis:7-alpine,        ports: ["6379:6379"] }   # db 0: broker · db 1: cache
mailpit: { image: axllent/mailpit:v1.27,  ports: ["1025:1025", "8025:8025"] }
```

```powershell
docker compose up -d redis mailpit
cd source/backend
venv\Scripts\pip install -r requirements.txt               # celery[redis], redis, openpyxl
venv\Scripts\celery -A config worker -l info --pool=solo   # Windows không hỗ trợ prefork → solo
venv\Scripts\celery -A config beat -l info
```

`config/celery.py` tạo app Celery đọc mọi setting `CELERY_*` từ Django; `config/__init__.py` nạp app khi Django
khởi động. Settings quan trọng (`config/settings/base.py`):

| Setting | Giá trị | Vì sao |
|---|---|---|
| `CELERY_BROKER_URL` | `redis://…/0` | Hàng đợi task |
| (không có result backend) | | Không task nào trả kết quả cho người gọi; trạng thái xuất Excel lưu ở bảng `TicketExport` |
| `CELERY_TASK_TIME_LIMIT` / `SOFT_TIME_LIMIT` | 120 / 100 giây | Task treo không giữ worker mãi |
| `CELERY_TASK_ACKS_LATE` | `True` | Worker chết giữa chừng → task được giao lại → **task phải idempotent** |
| `CELERY_TASK_PUBLISH_RETRY_POLICY` | tối đa 2 lần, ~1 giây | Redis chết lúc gửi task → không treo request lâu; `enqueue` ghi log, request vẫn thành công |
| `EMAIL_TIMEOUT` | 10 giây | SMTP treo thì báo lỗi để retry, không treo worker |
| `CACHES` | Redis db 1, prefix `ticketdesk` | Tách khỏi broker |

Settings test (`config/settings/test.py`): `CELERY_TASK_ALWAYS_EAGER=True` (task chạy ngay trong test, không cần
Redis), cache `LocMemCache`, email `locmem`.

## 2. Email thông báo khi đổi trạng thái (US-10)

**Bắt sự kiện ở đâu?** Ticket bị sửa từ ba nơi: service (`assign_ticket`, `close_ticket`, `change_status`), form
web và serializer API. Cả ba đều gọi `save()`, nên em đặt logic ở signal `post_save`
([`signals.py`](../../source/backend/apps/tickets/signals.py)). `Ticket.from_db()` nhớ trạng thái và người xử lý
lúc đọc từ database để signal biết cái gì vừa đổi.

```python
@receiver(post_save, sender=Ticket)
def ticket_saved(sender, instance, created, raw=False, **kwargs):
    invalidate_stats()                                          # xoá cache thống kê
    if not created and old_status and instance.status != old_status:
        enqueue(notify_status_changed, instance.pk, old_status, instance.status)
    if instance.assignee_id and instance.assignee_id != old_assignee:
        enqueue(notify_assigned, instance.pk, instance.assignee_id)
```

**`enqueue` = `transaction.on_commit` + bắt lỗi broker:**

```python
def enqueue(task, *args):
    def _send():
        try:
            task.delay(*args)
        except Exception:
            logger.exception("enqueue_failed", extra={"task": task.name, "task_args": args})
    transaction.on_commit(_send)
```

**Task** ([`tasks.py`](../../source/backend/apps/tickets/tasks.py)) chỉ nhận id, tự đọc lại ticket:

```python
@shared_task(bind=True, autoretry_for=(SMTPException, OSError), retry_backoff=2,
             retry_backoff_max=600, retry_jitter=True, max_retries=5)
def notify_status_changed(self, ticket_id, old_status, new_status):
    ticket = Ticket.objects.select_related("created_by").filter(pk=ticket_id).first()
    if ticket is None:                              # bị xoá trước khi worker chạy
        return "missing"
    if not can_receive_email(ticket.created_by):    # AC10-2: đã tắt thông báo
        return "opt-out"
    sent = send_once(self.request.id, ...)          # idempotent
```

- **Idempotent:** `send_once` đánh dấu `email-sent:<task_id>` trong Redis sau khi gửi. Retry hay giao lại (cùng
  `task_id`) thấy dấu → không gửi lại. Test: chạy cùng task 2 lần → 1 email.
- **Retry:** lỗi SMTP → thử lại sau 2, 4, 8… giây (có jitter), tối đa 5 lần, trần 10 phút.
- **Tắt thông báo:** `User.email_notifications` (mặc định bật), đổi bằng `PATCH /api/auth/me/`.
- **Email:** template `templates/emails/*.txt` + `*.html`, có mã ticket và link tới ticket.
- Thêm `notify_assigned`: báo nhân viên khi được gán; nếu ticket đã bị gán cho người khác trước khi worker chạy
  thì bỏ qua (không báo thông tin cũ).

## 3. Xuất báo cáo Excel chạy nền

Model `TicketExport` (PENDING → RUNNING → DONE / FAILED) lưu người yêu cầu, bộ lọc, file, số dòng, lỗi.

| Kênh | Luồng |
|---|---|
| Web | Danh sách ticket → nút **Xuất Excel** (lấy bộ lọc đang chọn) → trang `/tickets/exports/`; dòng chưa xong tự gọi lại mỗi 2 giây bằng HTMX (`hx-trigger="every 2s"`), xong thì dừng và hiện nút **Tải .xlsx** |
| API | `POST /api/exports/` → **202** + `status_url` → `GET /api/exports/{id}/` tới khi `DONE` → `GET …/download/` |

- Bộ lọc dùng lại `TicketFilter` của tuần 6 và `visible_tickets_for(user)`: khách hàng chỉ xuất ticket của mình.
  Bộ lọc sai bị chặn **trước** khi tạo task (400), không để task chạy rồi FAILED.
- `openpyxl` chế độ `write_only` + `queryset.iterator(chunk_size=2000)`: không giữ cả bảng trong bộ nhớ. Cột ngày
  đổi sang giờ Việt Nam, định dạng `dd/mm/yyyy hh:mm`.
- Không tự retry (tốn tài nguyên); lỗi → `FAILED` + thông báo. Export đã `DONE` thì task bỏ qua (idempotent).
- Chỉ người yêu cầu xem / tải được export của mình (người khác → 404). Tải khi chưa xong → 409 `export_not_ready`.
- Kết quả thật: 966 ticket (New + ưu tiên Cao) → file .xlsx trong ~0,4 giây.

## 4. Celery Beat: nhắc ticket quá hạn

```python
CELERY_BEAT_SCHEDULE = {
    "nhac-ticket-qua-han": {
        "task": "apps.tickets.tasks.remind_overdue_tickets",
        "schedule": crontab(minute=0, hour=8),   # từ OVERDUE_REMINDER_CRON="0 8 * * *"
    },
}
```

Task gửi quản lý / admin (đang bật thông báo) danh sách 20 ticket quá hạn đầu tiên và tổng số. Định nghĩa "quá
hạn" dùng chung với trang thống kê (`stats.overdue_q()`): mới quá 3 ngày, hoặc ưu tiên Cao mà vẫn mới.

**Idempotent theo ngày:** `cache.add("overdue-reminder:<ngày>")` là thao tác nguyên tử trên Redis — Beat gọi trùng
(chạy 2 tiến trình beat, chạy tay thêm một lần) thì chỉ lần đầu gửi. Lúc demo em đặt
`OVERDUE_REMINDER_CRON="*/1 * * * *"`: phút đầu gửi 2 email, các phút sau log `overdue_already_sent_today`.

## 5. Cache trang thống kê

```python
def cached_ticket_statistics():
    return cache.get_or_set(STATS_CACHE_KEY, ticket_statistics, timeout=settings.STATS_CACHE_TIMEOUT)

def invalidate_stats():
    cache.delete(STATS_CACHE_KEY)
```

- **Xoá cache khi dữ liệu đổi** bằng signal: lưu / xoá Ticket, Category, User. Bỏ qua lần lưu chỉ cập nhật
  `last_login` (mỗi lần đăng nhập) — nếu không, trang thống kê gần như không bao giờ trúng cache.
- TIMEOUT 5 phút chỉ là lưới an toàn: `bulk_create` / `queryset.update()` không phát signal.
- Đo bằng `python manage.py measure_stats_cache --runs 20` trên 10.006 ticket, Redis thật:

| Endpoint | Không cache | Có cache | Nhanh hơn | Query |
|---|---|---|---|---|
| `/tickets/stats/` (web) | 42,9 ms | 30,9 ms | 1,4× | 7 → 2 |
| `/api/tickets/stats/` | 54,5 ms | 24,7 ms | 2,2× | 7 → 2 |

2 query còn lại là đọc session / người dùng đăng nhập. Mức tăng tốc không lớn vì tuần 5 đã tối ưu thống kê còn
5 query GROUP BY có index; phần lớn thời gian còn lại là render template / JSON và xác thực.

## 6. Khi Redis chết

Chạy thử với Redis bị tắt, em tìm ra một **lỗi thật**: đổi trạng thái ticket báo `ConnectionError` sau 4,2 giây,
vì signal xoá cache thống kê gọi Redis. Test không bắt được vì môi trường test dùng cache trong bộ nhớ.

Cách sửa: coi cache là phần phụ.

- `invalidate_stats()` / `cached_ticket_statistics()` bắt lỗi, ghi log `stats_cache_*`, tính thẳng từ database.
- `enqueue()` bắt lỗi broker, ghi log `enqueue_failed` (email đó bị mất, có log để biết).
- Timeout kết nối 1 giây cho cache và broker; dùng `127.0.0.1` thay `localhost` (Windows thử IPv6 trước).

Kết quả đo lại: đổi trạng thái **thành công** sau 3,3 giây (trước đó lỗi sau 4,2 giây), có 2 dòng log cảnh báo.
Thêm 2 test giả lập cache lỗi để lỗi này không quay lại.

## 7. Logging có cấu trúc

`config/log_format.py` — `JsonFormatter`: mỗi dòng log là một JSON, thông tin thêm truyền qua `extra`:

```json
{"time": "2026-12-04T10:38:53.161+00:00", "level": "INFO", "logger": "apps.tickets.tasks",
 "event": "export_finished", "export_id": 1, "status": "DONE", "rows": 966, "duration_ms": 391.0}
```

Lọc được bằng công cụ (`jq 'select(.event=="notify_skipped_opt_out")'`) thay vì đọc câu chữ. Log nội bộ của Celery
(received / succeeded / retry) để Celery tự định dạng. Lỗi tập trung: signal `task_failure` ghi một dòng
`task_failed` cho mọi task hỏng hẳn.

## 8. File đính kèm

Đã làm từ tuần 4–5 và đủ yêu cầu của tuần 8: `FileExtensionValidator` (png, jpg, jpeg, webp, mp3, wav, ogg, pdf,
docx), giới hạn 5 MB ở cả model và serializer, kiểm tra ảnh thật bằng Pillow, lưu trên đĩa hoặc S3/MinIO
(django-storages) với link có chữ ký, file chỉ bị xoá sau khi transaction commit. Test ở
`apps/tickets/test_attachments.py` và `apps/tickets/tests/test_attachment_api.py`.

## 9. Kiểm thử

```
python -m pytest
208 passed, 4 xfailed in 11.08s
```

29 test mới trong `apps/tickets/tests/test_week08.py` + 2 test nghiệm thu US-10 (thay test bị `skip` của tuần 7):
email khi đổi trạng thái (service và API), không gửi khi trạng thái không đổi, không gửi khi rollback, chạy trùng
task → 1 email, lỗi SMTP → retry rồi gửi được, nhắc quá hạn 1 lần / ngày, luồng xuất Excel đầy đủ, cache trúng
(0 query) và bị xoá khi ticket đổi, broker / cache chết không làm hỏng request, log JSON.

Coverage: `tasks.py` 98%, `exports.py` 100%, `export_views.py` 97%, `signals.py` 90%, toàn bộ 95%. ruff, mypy,
drf-spectacular: không lỗi, không cảnh báo.
