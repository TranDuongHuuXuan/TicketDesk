from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from django.views.generic import RedirectView
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from apps.accounts.web_views import RateLimitedLoginView
from apps.tickets.api.urls import category_router
from config.health import healthz

urlpatterns = [
    path("healthz/", healthz, name="healthz"),
    path("", RedirectView.as_view(pattern_name="tickets:list", permanent=False)),
    path("admin/", admin.site.urls),
    # Giao diện web: Django template + HTMX, đăng nhập bằng session.
    path("accounts/login/", RateLimitedLoginView.as_view(), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="web-logout"),
    path("accounts/users/", include("apps.accounts.web_urls")),
    path("tickets/", include("apps.tickets.urls")),
    # REST API (JWT), dùng cho tích hợp/kiểm thử, không phải cho SPA.
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/tickets/", include("apps.tickets.api.urls")),
    path("api/exports/", include("apps.tickets.api.export_urls")),
    path("api/categories/", include(category_router.urls)),
]

if settings.DEBUG and not settings.USE_S3:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

if getattr(settings, "ENABLE_DEBUG_TOOLBAR", False):
    from debug_toolbar.toolbar import debug_toolbar_urls

    urlpatterns += debug_toolbar_urls()
