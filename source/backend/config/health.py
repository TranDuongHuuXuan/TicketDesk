"""Endpoint kiểm tra sức khoẻ cho Docker healthcheck / load balancer (tuần 10).

GET /healthz/ → 200 {"status": "ok"} khi kết nối được database, 503 khi không.
Không cần đăng nhập, không trả thông tin nhạy cảm.
"""

from django.db import connection
from django.http import JsonResponse


def healthz(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        return JsonResponse({"status": "error", "database": "unavailable"}, status=503)
    return JsonResponse({"status": "ok", "database": "ok"})
