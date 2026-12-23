"""Test tuần 10: settings production, /healthz/, và các file đóng gói (Dockerfile, compose, CI).

Các file hạ tầng không chạy được trong pytest, nhưng những quy tắc quan trọng của chúng
kiểm tra được: không chạy bằng root, không đưa .env vào image, web phải khoẻ trước khi
worker chạy…
"""

import importlib
from pathlib import Path
from unittest import mock

import pytest
import yaml
from django.urls import reverse

BACKEND = Path(__file__).resolve().parents[3]  # source/backend
REPO = BACKEND.parents[1]

pytestmark = pytest.mark.django_db


# --------------------------------------------------------------------------- /healthz/
class TestHealthz:
    def test_ok_without_login(self, client):
        resp = client.get(reverse("healthz"))

        assert resp.status_code == 200
        assert resp.json() == {"status": "ok", "database": "ok"}

    def test_503_when_database_is_down(self, client):
        with mock.patch("config.health.connection.cursor", side_effect=OSError("db down")):
            resp = client.get(reverse("healthz"))

        assert resp.status_code == 503
        assert resp.json()["database"] == "unavailable"


# --------------------------------------------------------------------------- settings prod
def load_prod(monkeypatch, **env):
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "ticketdesk.example.com")
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    import config.settings.prod as prod

    return importlib.reload(prod)


class TestProdSettings:
    def test_secure_by_default(self, monkeypatch):
        monkeypatch.delenv("DJANGO_SECURE_COOKIES", raising=False)
        monkeypatch.delenv("DJANGO_SECURE_SSL_REDIRECT", raising=False)

        prod = load_prod(monkeypatch)

        assert prod.DEBUG is False
        assert prod.SESSION_COOKIE_SECURE is True and prod.CSRF_COOKIE_SECURE is True
        assert prod.SECURE_SSL_REDIRECT is True
        assert prod.ALLOWED_HOSTS == ["ticketdesk.example.com"]

    def test_local_docker_can_turn_https_off(self, monkeypatch):
        prod = load_prod(
            monkeypatch, DJANGO_SECURE_COOKIES="False", DJANGO_SECURE_SSL_REDIRECT="False"
        )

        assert prod.SESSION_COOKIE_SECURE is False and prod.SECURE_SSL_REDIRECT is False

    def test_whitenoise_right_after_security_middleware(self, monkeypatch):
        prod = load_prod(monkeypatch)

        assert prod.MIDDLEWARE[:2] == [
            "django.middleware.security.SecurityMiddleware",
            "whitenoise.middleware.WhiteNoiseMiddleware",
        ]
        assert "whitenoise" in prod.STORAGES["staticfiles"]["BACKEND"]
        assert prod.STORAGES["default"]["BACKEND"].endswith("FileSystemStorage")


# --------------------------------------------------------------------------- Dockerfile
class TestDockerfile:
    dockerfile = (BACKEND / "Dockerfile").read_text(encoding="utf-8")

    def test_multi_stage_and_non_root(self):
        assert "AS builder" in self.dockerfile and "AS runtime" in self.dockerfile
        assert "COPY --from=builder /opt/venv /opt/venv" in self.dockerfile
        assert "\nUSER app\n" in self.dockerfile

    def test_requirements_copied_before_code_for_layer_cache(self):
        assert self.dockerfile.index("COPY requirements.txt") < self.dockerfile.index(
            "COPY --chown"
        )

    def test_runs_gunicorn_and_collects_static(self):
        assert "collectstatic --noinput" in self.dockerfile
        assert '"gunicorn", "config.wsgi:application"' in self.dockerfile

    def test_dockerignore_keeps_secrets_and_venv_out(self):
        ignored = (BACKEND / ".dockerignore").read_text(encoding="utf-8").split()

        for entry in (".env", "venv/", "media/", "**/__pycache__/"):
            assert entry in ignored, entry

    def test_entrypoint_uses_unix_line_endings(self):
        raw = (BACKEND / "docker-entrypoint.sh").read_bytes()

        assert raw.startswith(b"#!/bin/sh\n") and b"\r\n" not in raw
        assert b'exec "$@"' in raw


# --------------------------------------------------------------------------- docker compose
class TestCompose:
    compose = yaml.safe_load((REPO / "docker-compose.yml").read_text(encoding="utf-8"))

    def test_whole_system_is_defined(self):
        assert {"web", "worker", "beat", "db", "redis", "mailpit"} <= set(self.compose["services"])

    def test_web_waits_for_healthy_db_and_has_healthcheck(self):
        web = self.compose["services"]["web"]

        assert web["depends_on"]["db"]["condition"] == "service_healthy"
        assert "/healthz/" in " ".join(web["healthcheck"]["test"])
        assert web["environment"]["RUN_MIGRATIONS"] == "1"

    def test_worker_and_beat_wait_for_migrated_web(self):
        for name in ("worker", "beat"):
            service = self.compose["services"][name]
            assert service["depends_on"]["web"]["condition"] == "service_healthy", name
            assert "RUN_MIGRATIONS" not in service["environment"], name  # chỉ web migrate

    def test_data_lives_in_named_volumes(self):
        assert "postgres_data:/var/lib/postgresql/data" in self.compose["services"]["db"]["volumes"]
        assert "media:/app/media" in self.compose["services"]["worker"]["volumes"]
        assert "media:/app/media" in self.compose["services"]["web"]["volumes"]

    def test_containers_talk_by_service_name(self):
        env = self.compose["services"]["web"]["environment"]

        assert env["POSTGRES_HOST"] == "db" and env["REDIS_URL"] == "redis://redis:6379"


# --------------------------------------------------------------------------- CI
class TestCiWorkflow:
    workflow = yaml.safe_load((REPO / ".github/workflows/ci.yml").read_text(encoding="utf-8"))

    def test_runs_on_every_pull_request(self):
        assert "pull_request" in self.workflow[True]  # YAML đọc khoá "on" thành True

    def test_lint_test_compose_then_publish(self):
        jobs = self.workflow["jobs"]

        # Tuần 11 thêm job deploy (chạy sau publish, xem test_week11.TestCiDeployJob).
        assert set(jobs) == {"lint", "test", "compose", "publish", "deploy"}
        assert jobs["compose"]["needs"] == ["lint", "test"]
        assert jobs["publish"]["needs"] == ["compose"]
        assert jobs["publish"]["permissions"]["packages"] == "write"

    def test_tests_use_real_postgres(self):
        assert self.workflow["jobs"]["test"]["services"]["postgres"]["image"] == "postgres:16"

    def test_image_is_never_only_latest(self):
        steps = self.workflow["jobs"]["publish"]["steps"]
        tags = next(s for s in steps if s.get("id") == "meta")["with"]["tags"]

        assert "type=sha" in tags and "type=semver" in tags
