from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ("id", "username", "email", "role", "email_notifications", "is_active")
    list_filter = ("role", "is_active", "is_staff", "is_superuser")
    search_fields = ("username", "email", "first_name", "last_name")
    ordering = ("id",)
    fieldsets = (
        *(DjangoUserAdmin.fieldsets or ()),
        ("TicketDesk", {"fields": ("role", "email_notifications")}),
    )
    add_fieldsets = (*DjangoUserAdmin.add_fieldsets, ("TicketDesk", {"fields": ("role",)}))
