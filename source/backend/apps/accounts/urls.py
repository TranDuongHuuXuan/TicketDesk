from django.urls import path
from .views import (
    LegacyRefreshTokenView,
    LoginView,
    LogoutView,
    RefreshTokenView,
    UserListView,
    UserProfileView,
)


urlpatterns = [
    path("login/", LoginView.as_view(), name="token_obtain_pair"),
    path("refresh/", RefreshTokenView.as_view(), name="token_refresh"),
    # Keep the pre-existing URL working for clients already using it.
    path("token/refresh/", LegacyRefreshTokenView.as_view(), name="token_refresh_legacy"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("users/", UserListView.as_view(), name="user-list"),
    path("me/", UserProfileView.as_view(), name="user-profile"),
]
