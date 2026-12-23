from .base import *  # noqa: F401,F403
from .base import MIDDLEWARE, REST_FRAMEWORK, STORAGES, env

DEBUG = False
ENABLE_DEBUG_TOOLBAR = False

# Production must declare its hosts explicitly.
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])

# Cookie chỉ gửi qua HTTPS. Mặc định bật; chạy thử bằng Docker trên máy local (http://localhost)
# thì đặt DJANGO_SECURE_COOKIES=False và DJANGO_SECURE_SSL_REDIRECT=False
# (docker-compose.yml đã đặt sẵn).
SESSION_COOKIE_SECURE = env.bool("DJANGO_SECURE_COOKIES", default=True)
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
# Tuần 11: HSTS — trình duyệt nhớ "site này chỉ dùng HTTPS" trong N giây. Chỉ gửi kèm response
# HTTPS nên chạy thử http://localhost không bị ảnh hưởng. Bắt đầu 1 giờ (giáo trình); chạy ổn
# định rồi mới tăng lên 1 năm (31536000) vì HSTS đã gửi thì không rút lại được.
SECURE_HSTS_SECONDS = env.int("DJANGO_SECURE_HSTS_SECONDS", default=3600)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool("DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", default=True)
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# security.W021 nhắc bật SECURE_HSTS_PRELOAD (đưa tên miền vào danh sách cứng của trình duyệt).
# Cố ý không bật: preload cần max-age ≥ 1 năm, phải đăng ký với hstspreload.org và gần như không
# gỡ ra được — không hợp với tên miền thực tập / portfolio. Lý do ghi ở docs/week-11.
SILENCED_SYSTEM_CHECKS = ["security.W021"]

# Tuần 11: chạy sau Nginx (1 proxy) → lấy IP thật từ X-Forwarded-For. Xem base.py.
TRUSTED_PROXY_COUNT = env.int("TRUSTED_PROXY_COUNT", default=0)
REST_FRAMEWORK = {**REST_FRAMEWORK, "NUM_PROXIES": TRUSTED_PROXY_COUNT}

# Tuần 10: WhiteNoise phục vụ file static ngay trong Gunicorn (không cần nginx cho dự án nhỏ).
# Chỉ bật ở production: dev / test chưa chạy collectstatic nên chưa có thư mục staticfiles.
MIDDLEWARE = [
    MIDDLEWARE[0],  # SecurityMiddleware luôn đứng đầu
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[1:],
]

# Tuần 10: file static nén sẵn (gzip) + tên có mã băm (cache lâu dài), WhiteNoise phục vụ.
STORAGES = {
    **STORAGES,
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# ---------------------------------------------------------------------------
# Tuần 11: Sentry — lỗi 500 ở web và task lỗi ở Celery được gửi về Sentry, có cảnh báo qua email.
# Không có SENTRY_DSN (máy local, CI) thì không bật gì cả.
# ---------------------------------------------------------------------------
SENTRY_DSN = env("SENTRY_DSN", default="")
if SENTRY_DSN:
    import sentry_sdk

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=env("SENTRY_ENVIRONMENT", default="production"),
        # Phiên bản = commit của image (CI truyền vào lúc build) → biết lỗi bắt đầu từ bản nào.
        release=env("APP_VERSION", default=None),
        traces_sample_rate=env.float("SENTRY_TRACES_SAMPLE_RATE", default=0.1),
        # Không gửi thông tin người dùng (id, email, IP) và không gửi nội dung form/JSON (có mật
        # khẩu lúc đăng nhập) lên dịch vụ bên ngoài. sentry-sdk 3.x thay send_default_pii bằng
        # data_collection.
        data_collection={"user_info": False, "http_bodies": []},
    )
