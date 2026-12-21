from .base import *  # noqa: F401,F403
from .base import MIDDLEWARE, STORAGES, env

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
SECURE_HSTS_SECONDS = env.int("DJANGO_SECURE_HSTS_SECONDS", default=0)
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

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
