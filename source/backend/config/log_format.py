"""Logging có cấu trúc (tuần 8): mỗi dòng log là một object JSON.

Thay vì "Đã gửi email cho ticket 12", log ghi
    {"time": "...", "level": "INFO", "logger": "apps.tickets.tasks",
     "event": "notify_sent", "ticket_id": 12, "task_id": "..."}
nên tìm kiếm / lọc / đếm được bằng công cụ (grep, jq, Loki, ELK…).
Thông tin thêm truyền qua extra={...}: logger.info("notify_sent", extra={"ticket_id": 12}).
"""

import json
import logging
from datetime import UTC, datetime

# Thuộc tính có sẵn của LogRecord, không phải dữ liệu do mình truyền qua extra.
_STANDARD_ATTRS = set(logging.LogRecord("", 0, "", 0, "", None, None).__dict__) | {
    "message",
    "asctime",
    "taskName",
}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key not in _STANDARD_ATTRS and not key.startswith("_"):
                data[key] = value
        if record.exc_info:
            data["exc"] = self.formatException(record.exc_info)
        return json.dumps(data, ensure_ascii=False, default=str)
