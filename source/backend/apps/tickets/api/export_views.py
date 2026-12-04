"""API xuất danh sách ticket ra Excel, chạy nền (tuần 8).

POST /api/exports/               → 202, tạo yêu cầu, task chạy nền
GET  /api/exports/               → các lần xuất của tôi
GET  /api/exports/{id}/          → trạng thái (PENDING / RUNNING / DONE / FAILED)
GET  /api/exports/{id}/download/ → file .xlsx khi DONE
"""

from django.http import FileResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.reverse import reverse
from rest_framework.views import APIView

from ..exports import FILTER_KEYS, filter_tickets
from ..models import TicketExport
from ..tasks import enqueue, export_tickets_excel

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class ExportRequestSerializer(serializers.Serializer):
    """Bộ lọc giống GET /api/tickets/ (thêm `search`). Bỏ trống = mọi ticket tôi được thấy."""

    status = serializers.CharField(required=False, allow_blank=True)
    priority = serializers.CharField(required=False, allow_blank=True)
    category = serializers.IntegerField(required=False)
    assignee = serializers.IntegerField(required=False)
    created_by = serializers.IntegerField(required=False)
    unassigned = serializers.BooleanField(required=False)
    created_after = serializers.DateField(required=False)
    created_before = serializers.DateField(required=False)
    search = serializers.CharField(required=False, allow_blank=True, max_length=200)

    def validate(self, attrs):
        params = {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in attrs.items()}
        try:  # kiểm tra ngay bằng chính bộ lọc mà task sẽ dùng → lỗi trả 400 thay vì FAILED
            filter_tickets(self.context["request"].user, params).exists()
        except ValueError as exc:
            raise serializers.ValidationError(exc.args[0]) from exc
        return params


class ExportSerializer(serializers.ModelSerializer):
    status_url = serializers.SerializerMethodField()
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = TicketExport
        fields = (
            "id",
            "status",
            "params",
            "row_count",
            "error",
            "created_at",
            "finished_at",
            "status_url",
            "download_url",
        )
        read_only_fields = fields

    def get_status_url(self, obj) -> str:
        return reverse("export-detail", args=[obj.pk], request=self.context.get("request"))

    def get_download_url(self, obj) -> str | None:
        if obj.status != TicketExport.Status.DONE:
            return None
        return reverse("export-download", args=[obj.pk], request=self.context.get("request"))


def my_exports(user):
    return TicketExport.objects.filter(requested_by=user)


class ExportListCreateView(APIView):
    @extend_schema(
        tags=["Exports"],
        summary="List my Excel exports",
        responses={200: ExportSerializer(many=True)},
    )
    def get(self, request):
        exports = my_exports(request.user)[:20]
        return Response(ExportSerializer(exports, many=True, context={"request": request}).data)

    @extend_schema(
        tags=["Exports"],
        summary="Request an Excel export (runs in the background)",
        description=(
            "Returns 202 immediately. Poll `status_url` until `status` is DONE, "
            f"then download from `download_url`. Accepted filters: {sorted(FILTER_KEYS)} + search."
        ),
        request=ExportRequestSerializer,
        responses={
            202: ExportSerializer,
            400: OpenApiResponse(description="Invalid filter value."),
        },
    )
    def post(self, request):
        serializer = ExportRequestSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        export = TicketExport.objects.create(
            requested_by=request.user, params=serializer.validated_data
        )
        enqueue(export_tickets_excel, export.pk)  # chạy sau khi export được commit
        data = ExportSerializer(export, context={"request": request}).data
        return Response(data, status=status.HTTP_202_ACCEPTED)


class ExportDetailView(APIView):
    @extend_schema(
        tags=["Exports"],
        summary="Export status",
        responses={200: ExportSerializer, 404: OpenApiResponse(description="Not found.")},
    )
    def get(self, request, pk):
        export = get_object_or_404(my_exports(request.user), pk=pk)
        return Response(ExportSerializer(export, context={"request": request}).data)


class ExportDownloadView(APIView):
    @extend_schema(
        tags=["Exports"],
        summary="Download the finished .xlsx file",
        responses={
            200: OpenApiResponse(
                response={"type": "string", "format": "binary"}, description="Excel file."
            ),
            404: OpenApiResponse(description="Not found."),
            409: OpenApiResponse(description="Export is not finished (code: export_not_ready)."),
        },
    )
    def get(self, request, pk):
        export = get_object_or_404(my_exports(request.user), pk=pk)
        return download_response(export)


def download_response(export):
    if export.status != TicketExport.Status.DONE or not export.file:
        return Response(
            {"detail": "File chưa xuất xong.", "code": "export_not_ready", "status": export.status},
            status=status.HTTP_409_CONFLICT,
        )
    return FileResponse(
        export.file.open("rb"),
        as_attachment=True,
        filename=f"ticketdesk-tickets-{export.pk}.xlsx",
        # Khai báo rõ: trên Windows, mimetypes có thể không biết đuôi .xlsx → octet-stream.
        content_type=XLSX_MIME,
    )
