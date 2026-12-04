"""API danh mục và bình luận (tuần 6): hoàn thiện CRUD cho mọi thực thể của TicketDesk."""

from django.db.models import Count, ProtectedError
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import generics, status, viewsets
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAuthenticated
from rest_framework.response import Response

from .. import services
from ..models import Category, Comment
from .pagination import TicketPagination
from .permissions import is_manager, visible_tickets_for
from .ticket_serializers import CategorySerializer, CommentSerializer


class IsManagerOrReadOnly(BasePermission):
    """Mọi người đã đăng nhập xem được; chỉ quản lý thêm / sửa / xóa."""

    message = "Manager permission required."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return request.method in SAFE_METHODS or is_manager(request.user)


@extend_schema_view(
    list=extend_schema(tags=["Categories"], summary="List categories (with ticket count)"),
    retrieve=extend_schema(tags=["Categories"], summary="Category detail"),
    create=extend_schema(tags=["Categories"], summary="Create a category (manager)"),
    update=extend_schema(tags=["Categories"], summary="Rename a category (manager)"),
    partial_update=extend_schema(tags=["Categories"], summary="Rename a category (manager)"),
    destroy=extend_schema(
        tags=["Categories"],
        summary="Delete a category (manager)",
        responses={
            204: OpenApiResponse(description="Deleted."),
            403: OpenApiResponse(description="Manager permission required."),
            409: OpenApiResponse(description="Category still has tickets (code: category_in_use)."),
        },
    ),
)
class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = (IsManagerOrReadOnly,)
    pagination_class = TicketPagination
    filter_backends = (SearchFilter, OrderingFilter)
    search_fields = ("name",)
    ordering_fields = ("name", "ticket_count")
    ordering = ("name",)

    def get_queryset(self):
        return Category.objects.annotate(ticket_count=Count("tickets"))

    def destroy(self, request, *args, **kwargs):
        category = self.get_object()
        try:
            category.delete()
        except ProtectedError:
            # Ticket.category dùng on_delete=PROTECT: không xóa danh mục đang được dùng
            return Response(
                {"detail": "Danh mục đang có ticket, không thể xóa.", "code": "category_in_use"},
                status=status.HTTP_409_CONFLICT,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class CommentPagination(TicketPagination):
    page_size = 20


class TicketCommentListCreateView(generics.ListCreateAPIView):
    """Bình luận của một ticket. Ai xem được ticket thì đọc và viết được bình luận
    (giống trang web). Ticket không thấy được → 404."""

    serializer_class = CommentSerializer
    permission_classes = (IsAuthenticated,)
    pagination_class = CommentPagination

    def get_ticket(self):
        # Lớp bảo vệ: chỉ tìm trong ticket người dùng được thấy → chống IDOR
        return get_object_or_404(
            visible_tickets_for(self.request.user), pk=self.kwargs["ticket_id"]
        )

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # drf-spectacular sinh schema
            return Comment.objects.none()
        return (
            Comment.objects.filter(ticket=self.get_ticket())
            .select_related("author")
            .order_by("created_at", "id")
        )

    @extend_schema(
        tags=["Comments"],
        summary="List comments of a ticket (oldest first)",
        responses={
            200: CommentSerializer(many=True),
            401: OpenApiResponse(description="Authentication required."),
            404: OpenApiResponse(description="Ticket not found or not visible to this user."),
        },
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        tags=["Comments"],
        summary="Add a comment to a ticket",
        description=(
            "The author is always the authenticated user; "
            "`author`/`ticket` in the body are ignored."
        ),
        responses={
            201: CommentSerializer,
            400: OpenApiResponse(description="Empty or too long content."),
            401: OpenApiResponse(description="Authentication required."),
            404: OpenApiResponse(description="Ticket not found or not visible to this user."),
        },
    )
    def post(self, request, *args, **kwargs):
        ticket = self.get_ticket()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = services.add_comment(ticket, request.user, serializer.validated_data["content"])
        return Response(self.get_serializer(comment).data, status=status.HTTP_201_CREATED)
