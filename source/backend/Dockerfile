# TicketDesk — image chạy production (tuần 10).
#
# Nhiều stage:
#   builder  cài thư viện Python vào /opt/venv (pip, file tạm, cache build ở lại stage này)
#   runtime  chỉ chép /opt/venv + code → image nhỏ hơn, không có công cụ build, chạy bằng user thường
#
# Build:  docker build -t ticketdesk ./source/backend
# Một image dùng cho cả web (Gunicorn), worker và beat (Celery) — chỉ khác lệnh chạy.

FROM python:3.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

# ---------------------------------------------------------------- builder
FROM base AS builder
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
# Chép requirements trước code: đổi code không làm cài lại thư viện (tận dụng cache layer).
COPY requirements.txt .
RUN pip install -r requirements.txt

# ---------------------------------------------------------------- runtime
FROM base AS runtime
RUN useradd --create-home --uid 1000 app
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" \
    DJANGO_SETTINGS_MODULE=config.settings.prod

COPY --chown=app:app . .

# Gom file static lúc build (WhiteNoise phục vụ). Biến giả chỉ để nạp settings, không dùng khi chạy.
RUN DJANGO_SECRET_KEY=build-only DJANGO_ALLOWED_HOSTS=localhost \
    POSTGRES_DB=build POSTGRES_USER=build POSTGRES_PASSWORD=build \
    python manage.py collectstatic --noinput \
 && sed -i 's/\r$//' docker-entrypoint.sh && chmod +x docker-entrypoint.sh \
 && mkdir -p /app/media && chown -R app:app /app/media /app/staticfiles

# Tuần 11: commit của image (CI truyền vào) → Sentry ghi lỗi theo phiên bản, dễ biết bản nào gây lỗi.
# Đặt gần cuối để đổi commit không làm build lại các layer phía trên.
ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION}

USER app
EXPOSE 8000
ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "60", "--access-logfile", "-"]
