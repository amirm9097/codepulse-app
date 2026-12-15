import os
import subprocess
import sys
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

BACKEND_DIR = Path(__file__).resolve().parents[2]


def production_env(**overrides):
    env = os.environ.copy()
    for key in (
        "DJANGO_DEBUG",
        "DJANGO_SECRET_KEY",
        "DJANGO_ALLOWED_HOSTS",
        "CORS_ALLOWED_ORIGINS",
        "CSRF_TRUSTED_ORIGINS",
        "FRONTEND_URL",
        "DJANGO_EMAIL_BACKEND",
        "DJANGO_EMAIL_HOST",
        "DJANGO_EMAIL_PORT",
        "DJANGO_EMAIL_USER",
        "DJANGO_EMAIL_PASSWORD",
        "DJANGO_EMAIL_USE_TLS",
        "DJANGO_DEFAULT_FROM_EMAIL",
    ):
        env.pop(key, None)
    env.update({
        "DJANGO_DEBUG": "False",
        "DJANGO_SECRET_KEY": "prod-valid-secret-key-0123456789-abcdefghijklmnopqrstuvwxyz-ABCDEF",
        "DJANGO_ALLOWED_HOSTS": "api.example.test",
        "CORS_ALLOWED_ORIGINS": "https://app.example.test",
        "CSRF_TRUSTED_ORIGINS": "https://app.example.test",
        "FRONTEND_URL": "https://app.example.test",
        "DJANGO_EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "DJANGO_EMAIL_HOST": "smtp.example.test",
        "DJANGO_EMAIL_PORT": "587",
        "DJANGO_EMAIL_USER": "mailer@example.test",
        "DJANGO_EMAIL_PASSWORD": "valid-smtp-password",
        "DJANGO_EMAIL_USE_TLS": "True",
        "DJANGO_DEFAULT_FROM_EMAIL": "CODEPULSE <noreply@example.test>",
    })
    env.update(overrides)
    for key, value in list(env.items()):
        if value is None:
            env.pop(key)
    return env


class ProductionSettingsTests(SimpleTestCase):
    def load_settings(self, **overrides):
        return subprocess.run(
            [sys.executable, "-c", "import config.settings"],
            cwd=BACKEND_DIR,
            env=production_env(**overrides),
            capture_output=True,
            text=True,
            check=False,
        )

    def assertStartupFails(self, message, **overrides):
        result = self.load_settings(**overrides)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(message, result.stderr)

    def test_complete_production_configuration_loads(self):
        result = self.load_settings()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_allowed_hosts_fails(self):
        self.assertStartupFails("Set DJANGO_ALLOWED_HOSTS", DJANGO_ALLOWED_HOSTS="")

    def test_wildcard_allowed_hosts_fails(self):
        self.assertStartupFails("cannot contain '*'", DJANGO_ALLOWED_HOSTS="api.example.test,*")

    def test_missing_cors_origins_fails(self):
        self.assertStartupFails("Set CORS_ALLOWED_ORIGINS", CORS_ALLOWED_ORIGINS="")

    def test_missing_csrf_origins_fails(self):
        self.assertStartupFails("Set CSRF_TRUSTED_ORIGINS", CSRF_TRUSTED_ORIGINS="")

    def test_missing_frontend_url_fails(self):
        self.assertStartupFails("Set FRONTEND_URL", FRONTEND_URL="")

    def test_frontend_origin_must_be_in_cors_origins(self):
        self.assertStartupFails(
            "CORS_ALLOWED_ORIGINS must include the FRONTEND_URL origin",
            FRONTEND_URL="https://other.example.test",
        )

    def test_console_email_backend_fails(self):
        self.assertStartupFails(
            "django.core.mail.backends.smtp.EmailBackend",
            DJANGO_EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
        )

    def test_missing_smtp_credentials_fail(self):
        self.assertStartupFails(
            "production SMTP email",
            DJANGO_EMAIL_PASSWORD="",
        )

    def test_placeholder_secret_key_fails(self):
        self.assertStartupFails("DJANGO_SECRET_KEY", DJANGO_SECRET_KEY="replace-with-a-long-random-secret-0123456789-abcdefghijklmnopqrstuvwxyz")

    def test_short_secret_key_fails(self):
        self.assertStartupFails("DJANGO_SECRET_KEY", DJANGO_SECRET_KEY="too-short")


class DemoSeedProductionGuardTests(SimpleTestCase):
    @override_settings(DEBUG=False)
    def test_seed_demo_refuses_production(self):
        with self.assertRaisesMessage(CommandError, "development-only"):
            call_command("seed_demo")

    @override_settings(DEBUG=False)
    def test_seed_competition_demo_refuses_production(self):
        with self.assertRaisesMessage(CommandError, "development-only"):
            call_command("seed_competition_demo")
