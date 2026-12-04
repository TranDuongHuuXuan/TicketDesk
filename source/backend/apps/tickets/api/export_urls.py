from django.urls import path

from .export_views import ExportDetailView, ExportDownloadView, ExportListCreateView

urlpatterns = [
    path("", ExportListCreateView.as_view(), name="export-list"),
    path("<int:pk>/", ExportDetailView.as_view(), name="export-detail"),
    path("<int:pk>/download/", ExportDownloadView.as_view(), name="export-download"),
]
