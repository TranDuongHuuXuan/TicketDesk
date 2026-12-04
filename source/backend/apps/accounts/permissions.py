from rest_framework.permissions import BasePermission


def is_account_admin(user):
    """Chỉ ADMIN (hoặc superuser) được xem và cấp tài khoản."""
    return bool(
        user
        and user.is_authenticated
        and (user.is_superuser or getattr(user, "role", None) == "ADMIN")
    )


class IsUserDirectoryAdmin(BasePermission):
    message = "Only administrators may view the user list."

    def has_permission(self, request, view):
        return is_account_admin(request.user)
