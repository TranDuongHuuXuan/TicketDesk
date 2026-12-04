from django.urls import path
from rest_framework.routers import DefaultRouter

from .ticket_views import TicketViewSet
from .views import TicketAttachmentDetailView, TicketAttachmentListCreateView

router = DefaultRouter()
router.register("", TicketViewSet, basename="ticket")

urlpatterns = [
    path(
        "<int:ticket_id>/attachments/<int:attachment_id>/",
        TicketAttachmentDetailView.as_view(),
        name="ticket-attachment-detail",
    ),
    path(
        "<int:ticket_id>/attachments/",
        TicketAttachmentListCreateView.as_view(),
        name="ticket-attachments",
    ),
] + router.urls
