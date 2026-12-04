"""Dựng file Excel danh sách ticket (tuần 8), gọi từ task export_tickets_excel."""

from io import BytesIO

from django.core.files.base import ContentFile
from django.db.models import Q
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill

from .api.filters import TicketFilter
from .api.permissions import visible_tickets_for

COLUMNS = [
    ("Mã", 8),
    ("Tiêu đề", 45),
    ("Trạng thái", 14),
    ("Ưu tiên", 10),
    ("Danh mục", 18),
    ("Người gửi", 16),
    ("Người xử lý", 16),
    ("Ngày tạo", 18),
    ("Cập nhật", 18),
]
# Các khoá bộ lọc nhận được — trùng tên với query param của GET /api/tickets/.
FILTER_KEYS = {
    "status",
    "priority",
    "category",
    "assignee",
    "created_by",
    "unassigned",
    "created_after",
    "created_before",
}


def filter_tickets(user, params):
    """Ticket người dùng được thấy, áp bộ lọc giống API danh sách. Bộ lọc sai → ValueError."""
    queryset = visible_tickets_for(user)
    filterset = TicketFilter(
        data={k: v for k, v in params.items() if k in FILTER_KEYS and v not in ("", None)},
        queryset=queryset,
    )
    if not filterset.is_valid():
        raise ValueError(dict(filterset.errors))
    queryset = filterset.qs
    search = (params.get("search") or "").strip()
    if search:
        queryset = queryset.filter(Q(title__icontains=search) | Q(description__icontains=search))
    return queryset


def _local(dt):
    # Excel không hiểu múi giờ: đổi sang giờ Việt Nam rồi bỏ tzinfo.
    return timezone.localtime(dt).replace(tzinfo=None) if dt else None


def build_workbook(user, params):
    queryset = (
        filter_tickets(user, params)
        .select_related("category", "created_by", "assignee")
        .order_by("-created_at")
    )
    workbook = Workbook(write_only=True)  # ghi từng dòng, không giữ cả bảng trong bộ nhớ
    sheet = workbook.create_sheet("Tickets")
    for index, (_, width) in enumerate(COLUMNS):
        sheet.column_dimensions[chr(ord("A") + index)].width = width
    sheet.freeze_panes = "A2"

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="2F5597")
    header = []
    for title, _ in COLUMNS:
        cell = WriteOnlyCell(sheet, value=title)
        cell.font, cell.fill = header_font, header_fill
        header.append(cell)
    sheet.append(header)

    def date_cell(value):
        cell = WriteOnlyCell(sheet, value=_local(value))
        cell.number_format = "dd/mm/yyyy hh:mm"
        return cell

    count = 0
    for ticket in queryset.iterator(chunk_size=2000):
        sheet.append(
            [
                ticket.pk,
                ticket.title,
                ticket.get_status_display(),
                ticket.get_priority_display(),
                ticket.category.name,
                ticket.created_by.username,
                ticket.assignee.username if ticket.assignee else "",
                date_cell(ticket.created_at),
                date_cell(ticket.updated_at),
            ]
        )
        count += 1

    buffer = BytesIO()
    workbook.save(buffer)
    return ContentFile(buffer.getvalue()), count
