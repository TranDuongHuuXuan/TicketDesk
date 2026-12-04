from django.contrib import admin

from .models import Attachment, Category, Comment, Ticket


@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    list_display = ("id", "ticket", "file_type", "uploaded_by", "created_at")
    list_filter = ("file_type", "created_at")
    search_fields = ("ticket__title", "uploaded_by__username", "file")
    list_select_related = ("ticket", "uploaded_by")
    ordering = ("-created_at",)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)
    ordering = ("name",)


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "status",
        "priority",
        "category",
        "created_by",
        "assignee",
        "created_at",
    )
    list_filter = ("status", "priority", "category")
    search_fields = (
        "title",
        "description",
        "created_by__username",
        "assignee__username",
    )
    list_select_related = ("category", "created_by", "assignee")
    autocomplete_fields = ("assignee", "created_by", "category")
    ordering = ("-created_at",)
    list_per_page = 50


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("id", "ticket", "author", "created_at")
    list_filter = ("created_at",)
    search_fields = ("content", "ticket__title", "author__username")
    list_select_related = ("ticket", "author")
    ordering = ("created_at",)
