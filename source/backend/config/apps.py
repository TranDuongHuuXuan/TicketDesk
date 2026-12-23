import logging
import os
import sys
from urllib.parse import quote

from django.apps import AppConfig
from django.conf import settings


class ConfigConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "config"

    def ready(self):
        from . import checks  # noqa: F401  # đăng ký system check cho "check --deploy" (tuần 11)

        if not self._should_check_database():
            return

        self._log_database_connection()

    @staticmethod
    def _should_check_database():
        if sys.argv[1:2] != ["runserver"]:
            return False

        # With autoreload, only the serving child process should log. The
        # --noreload form has no child process, so it logs in the main process.
        return os.environ.get("RUN_MAIN", "").lower() == "true" or "--noreload" in sys.argv

    @staticmethod
    def _logger():
        logger = logging.getLogger("ticketdesk.startup")
        if not logger.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(logging.Formatter("%(message)s"))
            logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
        return logger

    def _log_database_connection(self):
        from django.db import connection

        logger = self._logger()
        logger.info("=" * 50)
        logger.info("             TICKETDESK - DJANGO SERVER")
        logger.info("=" * 50)
        logger.info("[INFO] Initializing Django application...")
        logger.info("[INFO] Checking database connection...")

        try:
            connection.ensure_connection()
        except Exception as exc:
            reason = self._safe_error_message(exc)
            logger.error("[ERROR] PostgreSQL database connection failed!")
            logger.error("[ERROR] Reason: %s", reason)
            logger.warning("[WARNING] Please check your database configuration.")
            return

        database = connection.settings_dict
        engine = "PostgreSQL" if connection.vendor == "postgresql" else connection.vendor
        logger.info("")
        logger.info("[SUCCESS] %s database connected successfully!", engine)
        logger.info("[INFO] Database status: CONNECTED")
        logger.info("[INFO] Engine: %s", database["ENGINE"])
        logger.info("[INFO] Database: %s", database["NAME"])
        logger.info("[INFO] Host: %s", database["HOST"])
        logger.info("[INFO] Port: %s", database["PORT"])
        logger.info("")
        logger.info("[INFO] Starting Django development server...")
        logger.info("=" * 50)

    @staticmethod
    def _safe_error_message(exc):
        message = str(exc)
        password = settings.DATABASES["default"].get("PASSWORD")
        if password:
            message = message.replace(str(password), "[REDACTED]")
            message = message.replace(quote(str(password), safe=""), "[REDACTED]")
        return message
