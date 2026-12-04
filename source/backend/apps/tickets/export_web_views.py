"""Trang web xuất Excel (tuần 8): bấm nút → yêu cầu chạy nền → trang tự cập nhật bằng HTMX."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from .api.export_views import download_response
from .forms import TicketFilterForm
from .models import TicketExport
from .tasks import enqueue, export_tickets_excel


def my_exports(user):
    return TicketExport.objects.filter(requested_by=user)


class ExportListView(LoginRequiredMixin, View):
    def get(self, request):
        return render(
            request, "tickets/export_list.html", {"exports": my_exports(request.user)[:20]}
        )

    def post(self, request):
        """Xuất theo bộ lọc đang chọn ở trang danh sách (q, status, priority)."""
        form = TicketFilterForm(request.POST)
        params = {}
        if form.is_valid():
            data = form.cleaned_data
            params = {
                "search": data["q"] or "",
                "status": data["status"] or "",
                "priority": data["priority"] or "",
            }
            params = {k: v for k, v in params.items() if v != ""}
        export = TicketExport.objects.create(requested_by=request.user, params=params)
        enqueue(export_tickets_excel, export.pk)
        messages.success(request, f"Đã nhận yêu cầu xuất Excel #{export.pk}, file đang được tạo.")
        return redirect("tickets:exports")


class ExportStatusView(LoginRequiredMixin, View):
    """Một dòng của bảng; HTMX gọi lại mỗi 2 giây cho tới khi xong (xem _export_row.html)."""

    def get(self, request, pk):
        export = get_object_or_404(my_exports(request.user), pk=pk)
        return render(request, "tickets/_export_row.html", {"export": export})


class ExportDownloadView(LoginRequiredMixin, View):
    def get(self, request, pk):
        export = get_object_or_404(my_exports(request.user), pk=pk)
        response = download_response(export)
        if isinstance(response, HttpResponse) and response.status_code == 409:
            messages.error(request, "File chưa xuất xong.")
            return redirect("tickets:exports")
        return response
