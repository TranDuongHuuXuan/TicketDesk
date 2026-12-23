"""Docker healthcheck cho production (tuần 11). Không import Django → chạy nhanh, tốn ít RAM.

Healthcheck của tuần 10 gọi thẳng http://127.0.0.1:8000/healthz/. Trên production cách đó hỏng vì:
- SECURE_SSL_REDIRECT=True → Django trả 301 sang https://127.0.0.1:8000 (không có HTTPS trong
  container);
- ALLOWED_HOSTS chỉ có tên miền thật → Host "127.0.0.1" bị trả 400.
Nên gửi kèm Host là tên miền đầu tiên trong DJANGO_ALLOWED_HOSTS và X-Forwarded-Proto: https,
giống hệt request Nginx chuyển vào.

Thoát mã 0 = khoẻ, 1 = không khoẻ.
"""

import os
import sys
import urllib.request

URL = "http://127.0.0.1:8000/healthz/"


def build_request() -> urllib.request.Request:
    hosts = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",") if h.strip()]
    host = (hosts[0].lstrip(".") if hosts else "") or "localhost"  # ".example.com" → "example.com"
    if host == "*":
        host = "localhost"
    return urllib.request.Request(URL, headers={"Host": host, "X-Forwarded-Proto": "https"})


def main() -> int:
    try:
        with urllib.request.urlopen(build_request(), timeout=3) as resp:  # noqa: S310  # URL cố định
            return 0 if resp.status == 200 else 1
    except Exception as exc:  # 503 (DB chết), 400, timeout… đều là không khoẻ
        print(f"healthcheck failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
