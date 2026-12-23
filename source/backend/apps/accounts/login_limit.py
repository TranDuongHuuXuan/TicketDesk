"""Giới hạn số lần đăng nhập sai (tuần 11), dùng chung cho trang web và API JWT.

Đếm lần **sai** chứ không đếm mọi request: người dùng gõ đúng không bao giờ bị chặn, còn kẻ dò
mật khẩu bị chặn sau vài lần. Hai bộ đếm, cùng một cửa sổ thời gian (mặc định 15 phút):

- theo (IP, tên đăng nhập): sai ``LOGIN_FAILURE_LIMIT`` lần (mặc định 5) → khoá cặp đó;
- theo IP: sai ``LOGIN_FAILURE_IP_LIMIT`` lần (mặc định 20) → khoá IP, chặn kiểu thử một mật khẩu
  cho rất nhiều tên đăng nhập.

Không khoá theo tên đăng nhập một mình: nếu làm vậy, người ngoài chỉ cần gõ sai 5 lần là khoá được
tài khoản của người khác.

Bộ đếm nằm trong cache (Redis ở production). Redis chết thì **cho qua** và ghi log, không làm
hỏng trang đăng nhập — cùng cách xử lý với cache thống kê ở tuần 8.
"""

from __future__ import annotations

import hashlib
import logging

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger("apps.accounts.login_limit")

KEY_PREFIX = "login-fail"


def client_ip(request) -> str:
    """IP thật của người dùng.

    Chạy sau Nginx thì REMOTE_ADDR là IP của Nginx/Docker, nên phải đọc X-Forwarded-For.
    Chỉ tin đúng ``TRUSTED_PROXY_COUNT`` proxy của mình: lấy phần tử thứ N tính từ cuối, vì các
    phần tử phía trước do client tự gửi lên và có thể giả mạo. Cùng cách DRF làm với NUM_PROXIES.
    """
    proxies = getattr(settings, "TRUSTED_PROXY_COUNT", 0)
    remote_addr = request.META.get("REMOTE_ADDR", "") or "unknown"
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if proxies and forwarded:
        addrs = [a.strip() for a in forwarded.split(",") if a.strip()]
        if addrs:
            return addrs[-min(proxies, len(addrs))]
    return remote_addr


def _username_hash(username: str) -> str:
    # Băm để khoá cache không chứa tên đăng nhập thô và luôn hợp lệ dù tên có ký tự lạ.
    return hashlib.sha256(username.strip().lower().encode()).hexdigest()[:16]


def _keys(request, username: str) -> tuple[str, str]:
    ip = client_ip(request)
    return f"{KEY_PREFIX}:ip:{ip}", f"{KEY_PREFIX}:pair:{ip}:{_username_hash(username)}"


def is_blocked(request, username: str) -> bool:
    ip_key, pair_key = _keys(request, username)
    try:
        counts = cache.get_many([ip_key, pair_key])
    except Exception:
        logger.warning("login_limit_cache_unavailable", extra={"action": "check"})
        return False
    return counts.get(pair_key, 0) >= settings.LOGIN_FAILURE_LIMIT or (
        counts.get(ip_key, 0) >= settings.LOGIN_FAILURE_IP_LIMIT
    )


def register_failure(request, username: str) -> None:
    window = settings.LOGIN_FAILURE_WINDOW
    try:
        for key in _keys(request, username):
            # add() chỉ đặt khi chưa có → cửa sổ tính từ lần sai đầu tiên; incr() không gia hạn.
            cache.add(key, 0, timeout=window)
            try:
                cache.incr(key)
            except ValueError:  # khoá vừa hết hạn giữa add() và incr()
                cache.set(key, 1, timeout=window)
    except Exception:
        logger.warning("login_limit_cache_unavailable", extra={"action": "register"})
        return
    if is_blocked(request, username):
        logger.warning(
            "login_blocked",
            extra={"ip": client_ip(request), "username_hash": _username_hash(username)},
        )


def reset(request, username: str) -> None:
    """Đăng nhập đúng → xoá bộ đếm của cặp (IP, tên). Bộ đếm theo IP giữ nguyên."""
    _, pair_key = _keys(request, username)
    try:
        cache.delete(pair_key)
    except Exception:
        logger.warning("login_limit_cache_unavailable", extra={"action": "reset"})


BLOCKED_MESSAGE = "Bạn đã đăng nhập sai quá nhiều lần. Vui lòng thử lại sau {minutes} phút."


def blocked_message() -> str:
    return BLOCKED_MESSAGE.format(minutes=max(1, settings.LOGIN_FAILURE_WINDOW // 60))
