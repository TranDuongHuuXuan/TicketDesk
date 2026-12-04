from django.db.models import Prefetch
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.response import Response

from .. import services
from ..models import Comment
from ..stats import cached_ticket_statistics
from .filters import TicketFilter
from .pagination import TicketPagination
from .permissions import TicketPermission, is_manager, visible_tickets_for
from .ticket_serializers import (
    TicketAssignSerializer,
    TicketCreateSerializer,
    TicketReadSerializer,
    TicketStatusSerializer,
    TicketUpdateSerializer,
)


class TicketViewSet(viewsets.ModelViewSet):
    permission_classes = (TicketPermission,)
    pagination_class = TicketPagination
    # Tuần 6: lọc bằng django-filter (TicketFilter), tìm kiếm và sắp xếp bằng backend của DRF.
    filter_backends = (DjangoFilterBackend, SearchFilter, OrderingFilter)
    filterset_class = TicketFilter
    search_fields = ("title", "description", "category__name")
    ordering_fields = ("created_at", "updated_at", "priority")
    ordering = ("-created_at",)

    def get_queryset(self):
        """Lớp bảo vệ thứ nhất: chỉ ticket người dùng được thấy.

        Ticket của người khác không có trong queryset nên get_object() trả 404 (chống IDOR),
        và action list cũng không lộ ticket của người khác.
        """
        return (
            visible_tickets_for(self.request.user)
            .select_related("category", "created_by", "assignee")
            .prefetch_related(
                Prefetch("comments", queryset=Comment.objects.select_related("author")),
                "attachments",
            )
        )

    def get_serializer_class(self):
        if self.action == "create":
            return TicketCreateSerializer
        if self.action in ("update", "partial_update"):
            return TicketUpdateSerializer
        if self.action == "assign":
            return TicketAssignSerializer
        if self.action == "status":
            return TicketStatusSerializer
        return TicketReadSerializer

    @staticmethod
    def _conflict(exc):
        return Response(
            {"detail": str(exc), "code": "ticket_closed"}, status=status.HTTP_409_CONFLICT
        )

    @extend_schema(
        tags=["Tickets"],
        summary="Create a ticket",
        request=TicketCreateSerializer,
        responses={
            201: TicketReadSerializer,
            400: OpenApiResponse(description="Validation failed."),
        },
    )
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = serializer.save(created_by=request.user)
        output = TicketReadSerializer(ticket, context=self.get_serializer_context())
        return Response(output.data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=["Tickets"],
        summary="Replace or partially update an authorized ticket",
        request=TicketUpdateSerializer,
        responses={
            200: TicketReadSerializer,
            400: OpenApiResponse(description="Validation failed or protected field supplied."),
            403: OpenApiResponse(description="Permission denied."),
            404: OpenApiResponse(description="Ticket not found."),
        },
    )
    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        ticket = self.get_object()
        serializer = self.get_serializer(ticket, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        ticket = serializer.save()
        return Response(TicketReadSerializer(ticket, context=self.get_serializer_context()).data)

    def perform_destroy(self, instance):
        services.delete_ticket(instance)

    @extend_schema(
        tags=["Tickets"],
        summary="Assign a ticket to a support agent",
        request=TicketAssignSerializer,
        responses={
            200: TicketReadSerializer,
            400: OpenApiResponse(description="The assignee must be an active support agent."),
            403: OpenApiResponse(description="Manager permission required."),
            404: OpenApiResponse(description="Ticket not found."),
            409: OpenApiResponse(description="Ticket is closed (code: ticket_closed)."),
        },
    )
    @action(detail=True, methods=["patch"], url_path="assign")
    def assign(self, request, pk=None):
        ticket = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            ticket = services.assign_ticket(ticket.pk, serializer.validated_data["assignee"])
        except services.TicketClosedError as exc:
            return self._conflict(exc)
        except services.TicketServiceError as exc:
            raise ValidationError({"assignee": [str(exc)]}) from exc
        return Response(self._read(ticket.pk))

    @extend_schema(
        tags=["Tickets"],
        summary="Close a ticket",
        description="Manager, or the support agent assigned to the ticket.",
        request=None,
        responses={
            200: TicketReadSerializer,
            403: OpenApiResponse(description="Only an assigned agent or manager may close."),
            404: OpenApiResponse(description="Ticket not found."),
            409: OpenApiResponse(description="Ticket is already closed (code: ticket_closed)."),
        },
    )
    @action(detail=True, methods=["post"], url_path="close")
    def close(self, request, pk=None):
        ticket = self.get_object()
        try:
            ticket = services.close_ticket(ticket.pk)
        except services.TicketClosedError as exc:
            return self._conflict(exc)
        return Response(self._read(ticket.pk))

    @extend_schema(
        tags=["Tickets"],
        summary="Update a ticket status",
        request=TicketStatusSerializer,
        responses={
            200: TicketReadSerializer,
            400: OpenApiResponse(description="Unsupported status."),
            403: OpenApiResponse(
                description="Only an assigned agent or manager may update status."
            ),
            404: OpenApiResponse(description="Ticket not found."),
        },
    )
    @action(detail=True, methods=["patch"], url_path="status")
    def status(self, request, pk=None):
        ticket = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = services.change_status(ticket.pk, serializer.validated_data["status"])
        return Response(self._read(ticket.pk))

    def _read(self, pk):
        """Re-read a ticket with its relations prefetched for the response."""
        ticket = self.get_queryset().get(pk=pk)
        return TicketReadSerializer(ticket, context=self.get_serializer_context()).data

    @extend_schema(
        tags=["Tickets"],
        summary="Ticket statistics (manager only)",
        description=(
            "Counts by status, priority, category and assignee, computed with annotate/aggregate."
        ),
        responses={200: OpenApiResponse(description="Statistics object."), 403: OpenApiResponse()},
    )
    @action(detail=False, methods=["get"], url_path="stats")
    def stats(self, request):
        if not is_manager(request.user):
            raise PermissionDenied("Manager permission required.")
        return Response(cached_ticket_statistics())

    @extend_schema(
        tags=["Tickets"],
        summary="List tickets visible to the current user",
        description=(
            "Requester: own tickets. Support agent: assigned tickets. Manager/Admin: all. "
            "Filters (status, priority, category, assignee, created_by, unassigned, "
            "created_after, created_before) come from django-filter; invalid values return 400."
        ),
        parameters=[
            OpenApiParameter("page_size", int, description="Default 10, maximum 100."),
        ],
        responses={200: TicketReadSerializer(many=True)},
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)
