from django.urls import path

from . import web_views

app_name = "accounts"

urlpatterns = [
    path("", web_views.AccountListView.as_view(), name="list"),
    path("new/", web_views.AccountCreateView.as_view(), name="create"),
    path(
        "<int:pk>/toggle-active/", web_views.AccountToggleActiveView.as_view(), name="toggle-active"
    ),
]
