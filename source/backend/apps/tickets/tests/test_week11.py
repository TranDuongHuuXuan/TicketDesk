"""Test tuần 11: giới hạn đăng nhập sai, settings production, check --deploy, Sentry,
healthcheck production và các file deploy (compose prod, Nginx, script, CI).

Các file hạ tầng không chạy được trong pytest; test giữ lại những quy tắc an toàn của chúng
(db không mở cổng, Nginx không phục vụ /media/, script dừng khi lỗi…) để không ai vô tình phá.
"""

import importlib
import importlib.util
import io
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest
import yaml
from django.core.management import call_command
from django.test import RequestFactory, override_settings
from django.urls import reverse

from apps.accounts import login_limit
from apps.tickets.tests.factories import UserFactory

BACKEND = Path(__file__).resolve().parents[3]  # source/backend
REPO = BACKEND.parents[1]
DEPLOY = REPO / "deploy"

pytestmark = pytest.mark.django_db


def code_only(text: str) -> str:
    """Bỏ các dòng chú thích (#) — chú thích được phép nhắc tới điều code không làm."""
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))


PASSWORD = "Week11-Strong!pass"


@pytest.fixture
def user():
    return UserFactory(username="agent11", password=PASSWORD)


def web_login(client, username, password, ip="10.0.0.1"):
    return client.post(
        reverse("login"), {"username": username, "password": password}, REMOTE_ADDR=ip
    )


def api_login(api, username, password, ip="10.0.0.1"):
    return api.post(
        reverse("token_obtain_pair"),
        {"username": username, "password": password},
        format="json",
        REMOTE_ADDR=ip,
    )


# --------------------------------------------------------------------------- web login
@pytest.fixture
def small_limits(settings):
    """Giới hạn nhỏ cho test nhanh: 3 lần sai mỗi cặp, 10 lần mỗi IP, khoá 10 phút."""
    settings.LOGIN_FAILURE_LIMIT = 3
    settings.LOGIN_FAILURE_IP_LIMIT = 10
    settings.LOGIN_FAILURE_WINDOW = 600


@pytest.mark.usefixtures("small_limits")
class TestWebLoginLimit:
    def test_blocked_after_limit_even_with_correct_password(self, client, user):
        for _ in range(3):
            assert web_login(client, "agent11", "wrong").status_code == 200

        resp = web_login(client, "agent11", PASSWORD)

        assert resp.status_code == 429
        assert resp["Retry-After"] == "600"
        assert "quá nhiều lần" in resp.content.decode()
        assert "_auth_user_id" not in client.session  # không đăng nhập dù mật khẩu đúng

    def test_under_limit_can_still_log_in(self, client, user):
        for _ in range(2):
            web_login(client, "agent11", "wrong")

        resp = web_login(client, "agent11", PASSWORD)

        assert resp.status_code == 302

    def test_success_resets_counter(self, client, user):
        for _ in range(2):
            web_login(client, "agent11", "wrong")
        web_login(client, "agent11", PASSWORD)
        client.logout()

        for _ in range(2):
            web_login(client, "agent11", "wrong")

        assert web_login(client, "agent11", PASSWORD).status_code == 302

    def test_other_ip_is_not_blocked(self, client, user):
        """Kẻ dò mật khẩu ở IP khác không khoá được tài khoản của người dùng thật."""
        for _ in range(5):
            web_login(client, "agent11", "wrong", ip="203.0.113.9")

        assert web_login(client, "agent11", PASSWORD, ip="10.0.0.1").status_code == 302

    def test_username_case_does_not_bypass(self, client, user):
        for name in ("agent11", "AGENT11", "Agent11"):
            web_login(client, name, "wrong")

        assert web_login(client, "agent11", PASSWORD).status_code == 429

    def test_ip_limit_stops_password_spraying(self, client, user):
        """Thử 1 mật khẩu cho nhiều tên khác nhau từ một IP → IP bị chặn."""
        for i in range(10):
            web_login(client, f"user{i}", "Password1")

        assert web_login(client, "agent11", PASSWORD).status_code == 429


# --------------------------------------------------------------------------- API login
@pytest.mark.usefixtures("small_limits")
class TestApiLoginLimit:
    def test_429_after_limit(self, api, user):
        for _ in range(3):
            assert api_login(api, "agent11", "wrong").status_code == 401

        resp = api_login(api, "agent11", PASSWORD)

        assert resp.status_code == 429
        assert resp.json()["code"] == "too_many_login_attempts"
        assert resp["Retry-After"] == "600"
        assert "access" not in resp.json()

    def test_web_and_api_share_counter(self, client, api, user):
        for _ in range(3):
            web_login(client, "agent11", "wrong")

        assert api_login(api, "agent11", PASSWORD).status_code == 429

    def test_success_under_limit(self, api, user):
        api_login(api, "agent11", "wrong")

        resp = api_login(api, "agent11", PASSWORD)

        assert resp.status_code == 200 and "access" in resp.json()


# --------------------------------------------------------------------------- cache chết
class TestLoginLimitWhenCacheDown:
    def test_login_still_works_when_cache_fails(self, client, user):
        """Redis chết: cho đăng nhập bình thường (ghi log), không trả 500."""
        broken_cache = mock.MagicMock()
        for method in ("get_many", "add", "incr", "set", "delete"):
            getattr(broken_cache, method).side_effect = ConnectionError("redis down")
        with mock.patch.object(login_limit, "cache", broken_cache):
            assert web_login(client, "agent11", "wrong").status_code == 200
            assert web_login(client, "agent11", PASSWORD).status_code == 302


# --------------------------------------------------------------------------- IP thật sau proxy
class TestClientIp:
    rf = RequestFactory()

    def test_no_proxy_ignores_forwarded_header(self, settings):
        """Không có proxy mà tin X-Forwarded-For là ai cũng tự đổi IP được để né giới hạn."""
        settings.TRUSTED_PROXY_COUNT = 0
        req = self.rf.get("/", REMOTE_ADDR="1.1.1.1", HTTP_X_FORWARDED_FOR="9.9.9.9")

        assert login_limit.client_ip(req) == "1.1.1.1"

    def test_one_proxy_takes_last_address(self, settings):
        """Client gửi kèm IP giả ở đầu; Nginx nối IP thật vào cuối → lấy phần tử cuối."""
        settings.TRUSTED_PROXY_COUNT = 1
        req = self.rf.get(
            "/", REMOTE_ADDR="172.18.0.1", HTTP_X_FORWARDED_FOR="6.6.6.6, 203.0.113.7"
        )

        assert login_limit.client_ip(req) == "203.0.113.7"

    def test_proxy_without_header_uses_remote_addr(self, settings):
        settings.TRUSTED_PROXY_COUNT = 1
        req = self.rf.get("/", REMOTE_ADDR="172.18.0.1")

        assert login_limit.client_ip(req) == "172.18.0.1"


# --------------------------------------------------------------------------- settings prod
def load_prod(monkeypatch, **env):
    monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "ticketdesk.example.com")
    for key in ("SENTRY_DSN", "DJANGO_SECURE_HSTS_SECONDS", "TRUSTED_PROXY_COUNT"):
        monkeypatch.delenv(key, raising=False)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    import config.settings.prod as prod

    return importlib.reload(prod)


class TestProdSettingsWeek11:
    def test_hsts_on_by_default(self, monkeypatch):
        prod = load_prod(monkeypatch)

        assert prod.SECURE_HSTS_SECONDS == 3600
        assert prod.SECURE_HSTS_INCLUDE_SUBDOMAINS is True
        assert prod.SECURE_PROXY_SSL_HEADER == ("HTTP_X_FORWARDED_PROTO", "https")

    def test_trusted_proxy_count_feeds_drf(self, monkeypatch):
        prod = load_prod(monkeypatch, TRUSTED_PROXY_COUNT="1")

        assert prod.TRUSTED_PROXY_COUNT == 1
        assert prod.REST_FRAMEWORK["NUM_PROXIES"] == 1

    def test_sentry_off_without_dsn(self, monkeypatch):
        with mock.patch("sentry_sdk.init") as init:
            load_prod(monkeypatch)

        init.assert_not_called()

    def test_sentry_on_with_dsn_and_no_personal_data(self, monkeypatch):
        with mock.patch("sentry_sdk.init") as init:
            load_prod(
                monkeypatch, SENTRY_DSN="https://key@o0.ingest.sentry.io/1", APP_VERSION="abc123"
            )

        kwargs = init.call_args.kwargs
        assert kwargs["dsn"] == "https://key@o0.ingest.sentry.io/1"
        assert kwargs["release"] == "abc123"
        assert kwargs["data_collection"] == {"user_info": False, "http_bodies": []}


# --------------------------------------------------------------------------- check --deploy
class TestDeployChecks:
    def run_checks(self, **overrides):
        from config import checks

        with override_settings(**overrides):
            return checks.check_secret_key_not_placeholder(None) + checks.check_demo_accounts_off(
                None
            )

    @pytest.mark.parametrize(
        "secret",
        [
            "local-docker-only-change-me-not-for-production",
            "thay-bang-chuoi-ngau-nhien-dai-it-nhat-50-ky-tu",
            "ci-only-not-a-real-secret-key-0123456789",
        ],
    )
    def test_repo_placeholder_secret_is_an_error(self, secret, monkeypatch):
        monkeypatch.delenv("SEED_DEMO", raising=False)

        errors = self.run_checks(SECRET_KEY=secret)

        assert [e.id for e in errors] == ["ticketdesk.E001"]

    def test_random_secret_passes(self, monkeypatch):
        monkeypatch.delenv("SEED_DEMO", raising=False)

        assert self.run_checks(SECRET_KEY="Zr8Qx" * 12) == []

    def test_seed_demo_warns(self, monkeypatch):
        monkeypatch.setenv("SEED_DEMO", "1")

        assert [e.id for e in self.run_checks(SECRET_KEY="Zr8Qx" * 12)] == ["ticketdesk.W001"]


# --------------------------------------------------------------------------- sentry_check
class TestSentryCheckCommand:
    def test_refuses_without_dsn(self, settings):
        from django.core.management.base import CommandError

        settings.SENTRY_DSN = ""
        with pytest.raises(CommandError):
            call_command("sentry_check")

    def test_sends_exception(self, settings):
        settings.SENTRY_DSN = "https://key@o0.ingest.sentry.io/1"
        out = io.StringIO()
        with (
            mock.patch("sentry_sdk.capture_exception", return_value="evt-1") as capture,
            mock.patch("sentry_sdk.flush"),
        ):
            call_command("sentry_check", stdout=out)

        capture.assert_called_once()
        assert "evt-1" in out.getvalue()


# --------------------------------------------------------------------------- healthcheck.py
def load_healthcheck():
    spec = importlib.util.spec_from_file_location("healthcheck", BACKEND / "healthcheck.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestProductionHealthcheck:
    def test_sends_real_host_and_https_header(self, monkeypatch):
        monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "ticketdesk.example.com, www.example.com")

        req = load_healthcheck().build_request()

        assert req.get_header("Host") == "ticketdesk.example.com"
        assert req.get_header("X-forwarded-proto") == "https"

    def test_leading_dot_host(self, monkeypatch):
        monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", ".example.com")

        assert load_healthcheck().build_request().get_header("Host") == "example.com"

    def test_does_not_import_django(self):
        """Chạy mỗi 15 giây: không được nạp Django (chậm, tốn RAM)."""
        source = (BACKEND / "healthcheck.py").read_text(encoding="utf-8")

        assert "import django" not in source and "from django" not in source

    def test_exit_code_1_when_server_down(self, monkeypatch):
        monkeypatch.setenv("DJANGO_ALLOWED_HOSTS", "ticketdesk.example.com")
        hc = load_healthcheck()
        monkeypatch.setattr(hc, "URL", "http://127.0.0.1:9/healthz/")  # cổng 9: không ai nghe

        assert hc.main() == 1

    def test_real_request_passes_prod_security(self, client, settings):
        """Đúng request healthcheck gửi: qua được ALLOWED_HOSTS và không bị chuyển sang HTTPS."""
        settings.ALLOWED_HOSTS = ["ticketdesk.example.com"]
        settings.SECURE_SSL_REDIRECT = True
        settings.SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

        resp = client.get(
            "/healthz/", HTTP_HOST="ticketdesk.example.com", HTTP_X_FORWARDED_PROTO="https"
        )

        assert resp.status_code == 200


# --------------------------------------------------------------------------- compose prod
@pytest.fixture(scope="module")
def prod_compose():
    return yaml.safe_load((DEPLOY / "docker-compose.prod.yml").read_text(encoding="utf-8"))


class TestProdCompose:
    def test_only_web_publishes_and_only_on_localhost(self, prod_compose):
        published = {name: s.get("ports", []) for name, s in prod_compose["services"].items()}

        assert published.pop("web") == ["127.0.0.1:8000:8000"]
        assert all(not ports for ports in published.values()), published

    def test_no_mailpit_no_demo_accounts_no_auto_migrate(self, prod_compose):
        web_env = prod_compose["services"]["web"]["environment"]

        assert "mailpit" not in prod_compose["services"]
        assert web_env["SEED_DEMO"] == "0"
        assert web_env["RUN_MIGRATIONS"] == "0"

    def test_uses_registry_image_not_local_build(self, prod_compose):
        for name in ("web", "worker", "beat"):
            service = prod_compose["services"][name]
            assert "build" not in service
            assert service["image"].startswith("${IMAGE:-ghcr.io/")

    def test_behind_one_proxy_and_prod_healthcheck(self, prod_compose):
        web = prod_compose["services"]["web"]

        assert web["environment"]["TRUSTED_PROXY_COUNT"] == "1"
        assert web["healthcheck"]["test"] == ["CMD", "python", "/app/healthcheck.py"]

    def test_logs_are_capped(self, prod_compose):
        for name, service in prod_compose["services"].items():
            assert service["logging"]["options"]["max-size"], name

    def test_secrets_come_from_env_file(self, prod_compose):
        text = (DEPLOY / "docker-compose.prod.yml").read_text(encoding="utf-8")

        assert "DJANGO_SECRET_KEY" not in text
        assert prod_compose["services"]["web"]["env_file"] == ".env"


# --------------------------------------------------------------------------- Nginx
class TestNginxConfig:
    conf = code_only((DEPLOY / "nginx" / "ticketdesk.conf").read_text(encoding="utf-8"))
    proxy = code_only((DEPLOY / "nginx" / "ticketdesk-proxy.conf").read_text(encoding="utf-8"))

    def test_private_files_not_served_by_nginx(self):
        """File đính kèm phải đi qua view có kiểm tra quyền."""
        assert "location /media/" not in self.conf

    def test_proxy_to_localhost_with_forwarded_headers(self):
        assert "proxy_pass http://127.0.0.1:8000;" in self.proxy
        assert "proxy_set_header X-Forwarded-Proto $scheme;" in self.proxy
        assert "proxy_set_header Host $host;" in self.proxy
        # Ghi đè chứ không nối: client không chèn được IP giả.
        assert "proxy_set_header X-Forwarded-For $remote_addr;" in self.proxy

    def test_upload_limit_and_login_rate_limit(self):
        assert "client_max_body_size 10M;" in self.conf
        assert self.conf.count("limit_req zone=ticketdesk_login") == 2
        assert "server_tokens off;" in self.conf


# --------------------------------------------------------------------------- scripts
SCRIPTS = sorted((DEPLOY / "scripts").glob("*.sh"))


class TestDeployScripts:
    def test_all_scripts_present(self):
        assert {p.name for p in SCRIPTS} == {
            "backup.sh",
            "deploy.sh",
            "restore.sh",
            "setup-vps.sh",
        }

    @pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
    def test_stop_on_error_and_lf(self, script):
        raw = script.read_bytes()

        assert b"set -euo pipefail" in raw
        assert b"\r\n" not in raw

    @pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
    def test_bash_syntax(self, script):
        bash = "bash"
        try:
            subprocess.run([bash, "--version"], capture_output=True, check=True)  # noqa: S603
        except (OSError, subprocess.CalledProcessError):
            pytest.skip("không có bash")
        result = subprocess.run(  # noqa: S603  # chỉ chạy bash -n trên file trong repo
            [bash, "-n", script.as_posix()], capture_output=True, text=True
        )

        assert result.returncode == 0, result.stderr

    def test_deploy_migrates_before_switching_and_rolls_back(self):
        text = code_only((DEPLOY / "scripts" / "deploy.sh").read_text(encoding="utf-8"))

        assert text.index("manage.py migrate") < text.index('start_version "$TAG"')
        assert "--rollback" in text and 'start_version "$CURRENT_TAG"' in text
        assert text.index("backup.sh") < text.index("manage.py migrate")

    def test_backup_is_private_and_verified(self):
        text = code_only((DEPLOY / "scripts" / "backup.sh").read_text(encoding="utf-8"))

        assert "umask 077" in text
        assert "pg_restore --list" in text  # file dump đọc lại được
        assert "-mtime +" in text  # có xoá bản cũ

    def test_restore_asks_before_overwriting(self):
        text = code_only((DEPLOY / "scripts" / "restore.sh").read_text(encoding="utf-8"))

        assert "read -r -p" in text and "--single-transaction" in text
        assert text.index("stop web worker beat") < text.index("pg_restore")

    def test_vps_setup_hardens_ssh_before_firewall(self):
        text = (DEPLOY / "scripts" / "setup-vps.sh").read_text(encoding="utf-8")

        for line in ("PermitRootLogin no", "PasswordAuthentication no", "ufw allow 80,443/tcp"):
            assert line in text
        assert "00-ticketdesk-hardening.conf" in text  # đọc trước 50-cloud-init.conf
        assert "sshd -t" in text


# --------------------------------------------------------------------------- CI deploy
class TestCiDeployJob:
    ci = yaml.safe_load((REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))

    def test_deploy_after_publish_only_on_main_and_when_enabled(self):
        job = self.ci["jobs"]["deploy"]

        assert job["needs"] == ["publish"]
        assert "refs/heads/main" in job["if"] and "vars.DEPLOY_ENABLED == 'true'" in job["if"]
        assert job["concurrency"]["cancel-in-progress"] is False

    def test_checks_host_key_instead_of_disabling_it(self):
        text = code_only(yaml.safe_dump(self.ci["jobs"]["deploy"], allow_unicode=True))
        run_lines = "\n".join(
            code_only(step.get("run", "")) for step in self.ci["jobs"]["deploy"]["steps"]
        )

        assert "VPS_KNOWN_HOSTS" in text
        assert "StrictHostKeyChecking=no" not in run_lines

    def test_main_runs_are_not_cancelled(self):
        assert "refs/heads/main" in str(self.ci["concurrency"]["cancel-in-progress"])

    def test_image_records_commit(self):
        steps = self.ci["jobs"]["publish"]["steps"]
        build = next(s for s in steps if s.get("uses", "").startswith("docker/build-push-action"))

        assert "APP_VERSION=${{ github.sha }}" in build["with"]["build-args"]


def test_python_is_311_or_newer():
    """healthcheck.py chạy bằng python của image (3.11)."""
    assert sys.version_info >= (3, 11)
