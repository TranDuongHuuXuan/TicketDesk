"""Custom template tag / filter cho giao diện ticket (tuần 9).

Dùng: {% load ticket_ui %}
    {% status_badge ticket %}           → <span class="badge NEW">New</span>
    {% if ticket|is_overdue %}…{% endif %}
    {{ ticket.created_at|time_ago }}     → "3 giờ trước"
    <a {% nav_current request "tickets:list" "tickets:detail" %}>  → aria-current="page"
"""

from django import template
from django.utils import timezone
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from ..stats import is_overdue as _is_overdue

register = template.Library()


@register.simple_tag
def status_badge(ticket):
    """Nhãn trạng thái dùng chung cho bảng, trang chi tiết và thẻ trên điện thoại."""
    return format_html(
        '<span class="badge {}">{}</span>', ticket.status, ticket.get_status_display()
    )


@register.filter
def is_overdue(ticket):
    return _is_overdue(ticket)


_UNITS = [
    (60 * 60 * 24 * 365, "năm"),
    (60 * 60 * 24 * 30, "tháng"),
    (60 * 60 * 24 * 7, "tuần"),
    (60 * 60 * 24, "ngày"),
    (60 * 60, "giờ"),
    (60, "phút"),
]


@register.filter
def time_ago(value, now=None):
    """Thời gian tương đối tiếng Việt: "vừa xong", "5 phút trước", "2 ngày trước"."""
    if not value:
        return ""
    seconds = int(((now or timezone.now()) - value).total_seconds())
    if seconds < 60:
        return "vừa xong"
    for size, unit in _UNITS:
        if seconds >= size:
            return f"{seconds // size} {unit} trước"
    return "vừa xong"  # pragma: no cover


@register.simple_tag
def nav_current(request, *view_names):
    """Đánh dấu mục menu của trang đang xem (in đậm + báo cho trình đọc màn hình).

    So theo tên view chứ không theo tiền tố URL: /tickets/stats/ cũng bắt đầu bằng /tickets/.
    """
    match = getattr(request, "resolver_match", None)
    if match and match.view_name in view_names:
        return mark_safe('aria-current="page"')  # noqa: S308 — chuỗi cố định, không có dữ liệu người dùng
    return ""
