#!/bin/sh
# Chạy các bước của job "lint" và "test" trong .github/workflows/ci.yml, trên Linux, trước khi push.
#
# Từ thư mục gốc repo (PowerShell hoặc bash):
#   docker network create ci-local
#   docker run -d --name ci-postgres --network ci-local -e POSTGRES_DB=ticketdesk \
#     -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres postgres:16
#   docker run --rm --network ci-local -v "${PWD}:/repo" -e POSTGRES_HOST=ci-postgres python:3.11 sh /repo/scripts/ci-local.sh
#   docker rm -f ci-postgres; docker network rm ci-local
set -e
export PIP_DISABLE_PIP_VERSION_CHECK=1
export DJANGO_SECRET_KEY="${DJANGO_SECRET_KEY:-ci-only-not-a-real-secret-key-0123456789}"
export POSTGRES_HOST="${POSTGRES_HOST:-localhost}" POSTGRES_PORT="${POSTGRES_PORT:-5432}"
export POSTGRES_DB="${POSTGRES_DB:-ticketdesk}" POSTGRES_USER="${POSTGRES_USER:-postgres}"
export POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-postgres}"

cd "$(dirname "$0")/../source/backend"
step() { echo "+ $*"; "$@"; }

python --version
echo "+ pip install -r requirements-dev.txt"
pip install -q --root-user-action=ignore -r requirements-dev.txt
step ruff check .
step ruff format --check .
step mypy .
step python manage.py makemigrations --check --dry-run --settings=config.settings.test
echo "+ pytest --cov"
# Không pipe pytest vào tail: pipe làm mất exit code → test lỗi mà script vẫn in OK (sửa ở tuần 11).
pytest -p no:cacheprovider --cov --cov-report= > /tmp/pytest.log 2>&1 || { cat /tmp/pytest.log; exit 1; }
tail -n 1 /tmp/pytest.log
coverage report | tail -n 1
echo "CI (lint + test): OK"
