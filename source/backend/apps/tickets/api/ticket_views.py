from django.db.models import Prefetch
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.response import Response

from .. import services
from ..models import Comment, Ticket
from ..stats import ticket_statistics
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
    filter_backends = (SearchFilter, OrderingFilter)
    search_fields = ("title", "description", "category__name")
    ordering_fields = ("created_at", "updated_at", "priority")
    ordering = ("-created_at",)

    def get_queryset(self):
        queryset = visible_tickets_for(self.request.user).select_related(
            "category", "created_by", "assignee"
        ).prefetch_related(
            Prefetch("comments", queryset=Comment.objects.select_related("author")),
            "attachments",
        )
        if self.action != "list":
            return queryset

        params = self.request.query_params

        if "status" in params:
            value = params["status"].strip().replace("-", "_").upper()
            valid_statuses = {choice for choice, _label in Ticket.Status.choices}
            if value not in valid_statuses:
                raise ValidationError({"status": "Unsupported ticket status."})
            queryset = queryset.filter(status=value)

        if "priority" in params:
            raw_priority = params["priority"].strip().upper()
            priority_names = {label.upper(): value for value, label in Ticket.Priority.choices}
            if raw_priority in priority_names:
                priority = priority_names[raw_priority]
            else:
                try:
                    priority = int(raw_priority)
                except ValueError as exc:
                    raise ValidationError(
                        {"priority": "Priority must be 1, 2, or 3."}
                    ) from exc
            valid_priorities = {value for value, _label in Ticket.Priority.choices}
            if priority not in valid_priorities:
                raise ValidationError({"priority": "Priority must be 1, 2, or 3."})
            queryset = queryset.filter(priority=priority)

        for parameter, field in (
            ("category", "category_id"),
            ("assignee", "assignee_id"),
            ("created_by", "created_by_id"),
        ):
            if parameter in params:
                try:
                    identifier = int(params[parameter])
                except ValueError as exc:
                    raise ValidationError({parameter: "A numeric ID is required."}) from exc
                queryset = queryset.filter(**{field: identifier})

        return queryset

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
            400: OpenApiResponse(description="The assignee must be a support agent."),
            403: OpenApiResponse(description="Manager permission required."),
            404: OpenApiResponse(description="Ticket not found."),
        },
    )
    @action(detail=True, methods=["patch"], url_path="assign")
    def assign(self, request, pk=None):
        ticket = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            ticket = services.assign_ticket(ticket.pk, serializer.validated_data["assignee"])
        except services.TicketServiceError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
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
        description="Counts by status, priority, category and assignee, computed with annotate/aggregate.",
        responses={200: OpenApiResponse(description="Statistics object."), 403: OpenApiResponse()},
    )
    @action(detail=False, methods=["get"], url_path="stats")
    def stats(self, request):
        if not is_manager(request.user):
            raise PermissionDenied("Manager permission required.")
        return Response(ticket_statistics())

    @extend_schema(
        tags=["Tickets"],
        summary="List tickets visible to the current user",
        parameters=[
            OpenApiParameter("status", str, description="NEW, IN_PROGRESS, RESOLVED, or CLOSED."),
            OpenApiParameter(
                "priority",
                str,
                description="Priority 1, 2, or 3 (also LOW/MEDIUM/HIGH).",
            ),
            OpenApiParameter("category", int, description="Filter by category ID."),
            OpenApiParameter("assignee", int, description="Filter by assignee user ID."),
            OpenApiParameter("created_by", int, description="Filter by creator user ID."),
            OpenApiParameter(
                "search", str, description="Search title, description, or category name."
            ),
            OpenApiParameter(
                "ordering",
                str,
                description="created_at, updated_at, or priority; prefix - for descending.",
            ),
            OpenApiParameter("page", int),
            OpenApiParameter("page_size", int, description="Maximum 100."),
        ],
        responses={200: TicketReadSerializer(many=True)},
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

