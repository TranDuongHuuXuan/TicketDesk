import os
from datetime import timedelta
from pathlib import Path

import environ
from celery.schedules import crontab

# Settings shared by every environment; dev.py and prod.py import from here.

# config/settings/base.py -> parents[2] is source/backend
BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    POSTGRES_PORT=(int, 5432),
)
# Load the backend-local .env when present, otherwise use the project-root .env.
ENV_FILE = BASE_DIR / ".env"
if not ENV_FILE.exists():
    ENV_FILE = BASE_DIR.parent.parent / ".env"
environ.Env.read_env(ENV_FILE)

DEBUG = env("DJANGO_DEBUG")
SECRET_KEY = env("DJANGO_SECRET_KEY")

ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "config.apps.ConfigConfig",
    "rest_framework",
    "django_filters",
    "storages",
    "drf_spectacular",
    "drf_spectacular_sidecar",
    "rest_framework_simplejwt.token_blacklist",
    "apps.accounts.apps.AccountsConfig",
    "apps.tickets.apps.TicketsConfig",
    "apps.comments.apps.CommentsConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "config.context_processors.environment",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB"),
        "USER": env("POSTGRES_USER"),
        "PASSWORD": env("POSTGRES_PASSWORD"),
        "HOST": env("POSTGRES_HOST", default="localhost"),
        "PORT": env("POSTGRES_PORT"),
    }
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

LANGUAGE_CODE = "vi"
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]  # htmx.min.js được tự host, không phụ thuộc CDN

# Web (session) authentication for the server-rendered pages.
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "tickets:list"
LOGOUT_REDIRECT_URL = "login"
MEDIA_URL = env("MEDIA_URL", default="/media/")
MEDIA_ROOT = Path(env("MEDIA_ROOT", default=str(BASE_DIR / "media")))
USE_S3 = env.bool("USE_S3", default=False)

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
if USE_S3:
    STORAGES["default"] = {"BACKEND": "apps.tickets.storage.TicketDeskS3Storage"}
    AWS_ACCESS_KEY_ID = env("AWS_ACCESS_KEY_ID")
    AWS_SECRET_ACCESS_KEY = env("AWS_SECRET_ACCESS_KEY")
    AWS_STORAGE_BUCKET_NAME = env("AWS_STORAGE_BUCKET_NAME")
    AWS_S3_REGION_NAME = env("AWS_S3_REGION_NAME", default="us-east-1")
    AWS_S3_ENDPOINT_URL = env("AWS_S3_ENDPOINT_URL", default=None)
    AWS_S3_PUBLIC_ENDPOINT_URL = env("AWS_S3_PUBLIC_ENDPOINT_URL", default=None)
    AWS_QUERYSTRING_AUTH = env.bool("AWS_QUERYSTRING_AUTH", default=True)
    AWS_QUERYSTRING_EXPIRE = env.int("AWS_QUERYSTRING_EXPIRE", default=3600)
    AWS_S3_FILE_OVERWRITE = False
    AWS_DEFAULT_ACL = "private"
    AWS_S3_ADDRESSING_STYLE = "path"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        # Lets a user logged in on the web pages call the API from the same browser.
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    # Tuần 6: lọc (django-filter), tìm kiếm, sắp xếp dùng chung cho các API danh sách.
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
}

SPECTACULAR_SETTINGS = {
    "TITLE": "TicketDesk API",
    "DESCRIPTION": "Ticket Management System REST API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SERVE_PERMISSIONS": ["rest_framework.permissions.AllowAny"],
    "SERVE_AUTHENTICATION": [],
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "REDOC_DIST": "SIDECAR",
    # Tuần 8: Ticket.status và TicketExport.status đều tên "status" → đặt tên enum riêng.
    "ENUM_NAME_OVERRIDES": {
        "TicketStatusEnum": "apps.tickets.models.Ticket.Status",
        "ExportStatusEnum": "apps.tickets.models.TicketExport.Status",
    },
    "APPEND_COMPONENTS": {
        "securitySchemes": {
            "jwtAuth": {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "JWT",
            },
        },
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# ---------------------------------------------------------------------------
# Tuần 8: tác vụ nền, email, cache, logging
# ---------------------------------------------------------------------------
# 127.0.0.1 thay vì localhost: trên Windows "localhost" thử cả IPv6 (::1) trước,
# nên khi Redis chết phải chờ gấp đôi.
REDIS_URL = env("REDIS_URL", default="redis://127.0.0.1:6379")

# Celery: Redis db 0 làm broker. Không cần result backend vì không task nào
# trả kết quả cho người gọi (trạng thái xuất Excel lưu trong bảng TicketExport).
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default=f"{REDIS_URL}/0")
CELERY_TASK_TIME_LIMIT = 120  # giây: quá thì worker giết task
CELERY_TASK_SOFT_TIME_LIMIT = 100  # giây: báo SoftTimeLimitExceeded để task tự dọn dẹp
CELERY_TASK_ACKS_LATE = True  # worker chết giữa chừng → task được giao lại (task phải idempotent)
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
# Redis không kết nối được lúc gửi task: chờ tối đa 1 giây, thử lại 1 lần rồi báo lỗi,
# tránh request của người dùng bị treo lâu (lỗi được enqueue() ghi log, xem tasks.py).
CELERY_BROKER_CONNECTION_TIMEOUT = 1  # mặc định 4 giây
CELERY_TASK_PUBLISH_RETRY_POLICY = {
    "max_retries": 1,
    "interval_start": 0,
    "interval_step": 0.2,
    "interval_max": 0.2,
}
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_ALWAYS_EAGER = env.bool("CELERY_TASK_ALWAYS_EAGER", default=False)

# Lịch định kỳ (Celery Beat). Cron 5 trường "phút giờ ngày tháng thứ";
# mặc định 8:00 sáng mỗi ngày, đổi được qua biến môi trường để demo.
OVERDUE_REMINDER_CRON = env("OVERDUE_REMINDER_CRON", default="0 8 * * *")
_cron = OVERDUE_REMINDER_CRON.split()
CELERY_BEAT_SCHEDULE = {
    "nhac-ticket-qua-han": {
        "task": "apps.tickets.tasks.remind_overdue_tickets",
        "schedule": crontab(
            minute=_cron[0],
            hour=_cron[1],
            day_of_month=_cron[2],
            month_of_year=_cron[3],
            day_of_week=_cron[4],
        ),
    },
}

# Email: ở local gửi tới Mailpit (SMTP giả, xem tại http://localhost:8025).
EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", default="localhost")
EMAIL_PORT = env.int("EMAIL_PORT", default=1025)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=False)
EMAIL_TIMEOUT = 10  # giây: SMTP treo thì báo lỗi để task retry, không treo worker
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="TicketDesk <no-reply@ticketdesk.local>")
# Đường dẫn tuyệt đối trong email (email không biết domain của request).
SITE_URL = env("SITE_URL", default="http://127.0.0.1:8000")

# Cache: Redis db 1 (tách khỏi broker để xoá cache không đụng hàng đợi task).
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("CACHE_URL", default=f"{REDIS_URL}/1"),
        "KEY_PREFIX": "ticketdesk",
        "TIMEOUT": 300,
        # Redis chết: báo lỗi sau 1 giây thay vì treo request (xem stats.invalidate_stats).
        "OPTIONS": {"socket_connect_timeout": 1, "socket_timeout": 1},
    }
}
STATS_CACHE_TIMEOUT = 300  # giây: thống kê chấp nhận trễ tối đa 5 phút

# Logging có cấu trúc: mỗi dòng là một JSON (config/log_format.py).
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": "config.log_format.JsonFormatter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json"}},
    "loggers": {
        # Log nghiệp vụ của mình: JSON. Log nội bộ của Celery (received / succeeded / retry)
        # để Celery tự định dạng, worker in ra cùng chỗ.
        "apps": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}

# ---------------------------------------------------------------------------
# Tuần 11: vận hành
# ---------------------------------------------------------------------------
# Số proxy của mình đứng trước Django (Nginx = 1). Dùng để lấy IP thật từ X-Forwarded-For
# (giới hạn đăng nhập sai, log). Để 0 khi không có proxy: khi đó header này do client tự gửi,
# tin vào là bị giả IP.
TRUSTED_PROXY_COUNT = env.int("TRUSTED_PROXY_COUNT", default=0)
REST_FRAMEWORK["NUM_PROXIES"] = TRUSTED_PROXY_COUNT  # DRF throttling dùng cùng quy tắc

# Giới hạn đăng nhập sai (apps/accounts/login_limit.py), cho cả trang web và API JWT.
LOGIN_FAILURE_LIMIT = env.int("LOGIN_FAILURE_LIMIT", default=5)  # mỗi cặp (IP, tên đăng nhập)
LOGIN_FAILURE_IP_LIMIT = env.int("LOGIN_FAILURE_IP_LIMIT", default=20)  # mỗi IP, mọi tên
LOGIN_FAILURE_WINDOW = env.int("LOGIN_FAILURE_WINDOW", default=15 * 60)  # giây
