#!/bin/sh
# Chạy trước lệnh chính của container (Gunicorn / Celery). Tuần 10.
set -e

# Chỉ container web bật RUN_MIGRATIONS=1, để worker và beat không chạy migrate cùng lúc.
if [ "${RUN_MIGRATIONS:-0}" = "1" ]; then
  echo "[entrypoint] python manage.py migrate"
  python manage.py migrate --noinput
fi

# Dữ liệu mẫu cho máy demo (tài khoản admin / manager / agent1 / customer1).
# KHÔNG bật ở production: tài khoản mẫu dùng mật khẩu ai cũng biết.
if [ "${SEED_DEMO:-0}" = "1" ]; then
  echo "[entrypoint] python manage.py seed_demo"
  python manage.py seed_demo
fi

exec "$@"
