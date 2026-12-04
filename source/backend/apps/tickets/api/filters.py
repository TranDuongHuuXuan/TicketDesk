"""Bộ lọc danh sách ticket bằng django-filter (tuần 6).

Thay cho phần lọc viết tay trong get_queryset ở tuần 4. Giá trị sai (trạng thái lạ,
mức ưu tiên ngoài 1–3, id không phải số, ngày sai định dạng) trả 400 kèm tên trường lỗi.
"""

import django_filters
from django import forms

from ..models import Ticket


class StatusField(forms.ChoiceField):
    """Nhận cả "resolved", "in-progress", "IN_PROGRESS"."""

    def to_python(self, value):
        value = super().to_python(value)
        return value.strip().replace("-", "_").upper() if value else value


class PriorityField(forms.TypedChoiceField):
    """Nhận số 1–3 hoặc tên LOW / MEDIUM / HIGH (không phân biệt hoa thường)."""

    def to_python(self, value):
        value = super().to_python(value)
        if not value:
            return value
        names = {label.upper(): str(number) for number, label in Ticket.Priority.choices}
        return names.get(value.strip().upper(), value.strip())


class StatusFilter(django_filters.ChoiceFilter):
    field_class = StatusField


class PriorityFilter(django_filters.TypedChoiceFilter):
    field_class = PriorityField


class TicketFilter(django_filters.FilterSet):
    status = StatusFilter(
        choices=Ticket.Status.choices,
        help_text="NEW, IN_PROGRESS, RESOLVED hoặc CLOSED (không phân biệt hoa thường).",
    )
    priority = PriorityFilter(
        choices=Ticket.Priority.choices,
        coerce=int,
        help_text="1, 2, 3 hoặc LOW / MEDIUM / HIGH.",
    )
    category = django_filters.NumberFilter(field_name="category_id", help_text="ID danh mục.")
    assignee = django_filters.NumberFilter(field_name="assignee_id", help_text="ID người xử lý.")
    created_by = django_filters.NumberFilter(field_name="created_by_id", help_text="ID người tạo.")
    unassigned = django_filters.BooleanFilter(
        field_name="assignee", lookup_expr="isnull", help_text="true: chỉ ticket chưa gán."
    )
    created_after = django_filters.DateFilter(
        field_name="created_at", lookup_expr="date__gte", help_text="Tạo từ ngày (YYYY-MM-DD)."
    )
    created_before = django_filters.DateFilter(
        field_name="created_at", lookup_expr="date__lte", help_text="Tạo đến ngày (YYYY-MM-DD)."
    )

    class Meta:
        model = Ticket
        fields: list[str] = []  # mọi bộ lọc khai báo ở trên
