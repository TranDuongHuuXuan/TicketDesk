from rest_framework.permissions import BasePermission

from apps.accounts.models import User


def is_manager(user):
    return bool(
        user.is_authenticated
        and (user.is_superuser or user.role in (User.Role.MANAGER, User.Role.ADMIN))
    )


def visible_tickets_for(user):
    from ..models import Ticket

    if is_manager(user):
        return Ticket.objects.all()
    if not user.is_authenticated:
        return Ticket.objects.none()
    if user.role == User.Role.REQUESTER:
        return Ticket.objects.filter(created_by=user)
    if user.role == User.Role.SUPPORT_AGENT:
        return Ticket.objects.filter(assignee=user)
    return Ticket.objects.none()


class TicketPermission(BasePermission):
    """Enforce role rules for ticket actions at both view and object level."""

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if view.action == "create":
            return is_manager(user) or user.role == User.Role.REQUESTER
        return True

    def has_object_permission(self, request, view, obj):
        user = request.user
        if is_manager(user):
            return True
        if user.role == User.Role.REQUESTER:
            return obj.created_by_id == user.id and view.action in {
                "retrieve",
                "update",
                "partial_update",
            }
        if user.role == User.Role.SUPPORT_AGENT:
            return obj.assignee_id == user.id and view.action in {
                "retrieve",
                "update",
                "partial_update",
                "status",
                "close",
            }
        return False
