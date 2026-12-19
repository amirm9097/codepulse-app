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
        "DJANGO_STORAGE_BACKEND",
        "DJANGO_S3_BUCKET",
        "DJANGO_S3_REGION",
        "DJANGO_S3_ENDPOINT_URL",
        "DJANGO_S3_ACCESS_KEY_ID",
        "DJANGO_S3_SECRET_ACCESS_KEY",
        "DJANGO_S3_CUSTOM_DOMAIN",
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
        "DJANGO_STORAGE_BACKEND": "s3",
        "DJANGO_S3_BUCKET": "codepulse-test-media",
        "DJANGO_S3_REGION": "auto",
        "DJANGO_S3_ENDPOINT_URL": "https://account-id.r2.cloudflarestorage.com",
        "DJANGO_S3_ACCESS_KEY_ID": "test-s3-access-key",
        "DJANGO_S3_SECRET_ACCESS_KEY": "test-s3-secret-key",
        "DJANGO_S3_CUSTOM_DOMAIN": "pub-test.r2.dev",
    })
    env.update(overrides)
    for key, value in list(env.items()):
        if value is None:
            env.pop(key)
    return env


class ProductionSettingsTests(SimpleTestCase):
    def run_settings(self, code="import config.settings", **overrides):
        return subprocess.run(
            [sys.executable, "-c", code],
            cwd=BACKEND_DIR,
            env=production_env(**overrides),
            capture_output=True,
            text=True,
            check=False,
        )

    def load_settings(self, **overrides):
        return self.run_settings(**overrides)

    def assertStartupFails(self, message, **overrides):
        result = self.load_settings(**overrides)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(message, result.stderr)

    def test_complete_production_configuration_loads(self):
        result = self.load_settings()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_complete_production_configuration_uses_s3_storage(self):
        result = self.run_settings(
            "import config.settings as s; "
            "d = s.STORAGES['default']; "
            "print(d['BACKEND']); "
            "print(d['OPTIONS']['bucket_name']); "
            "print(d['OPTIONS']['custom_domain']); "
            "print(d['OPTIONS']['querystring_auth'])"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.strip().splitlines(),
            ["storages.backends.s3.S3Storage", "codepulse-test-media", "pub-test.r2.dev", "False"],
        )

    def test_filesystem_storage_is_allowed_in_production(self):
        result = self.run_settings(
            "import config.settings as s; print(s.STORAGES['default']['BACKEND'])",
            DJANGO_STORAGE_BACKEND="filesystem",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "django.core.files.storage.FileSystemStorage")

    def test_unknown_storage_backend_fails(self):
        self.assertStartupFails(
            "DJANGO_STORAGE_BACKEND must be 'filesystem' or 's3'",
            DJANGO_STORAGE_BACKEND="gcs",
        )

    def test_missing_s3_bucket_falls_back_to_filesystem(self):
        result = self.run_settings(
            "import config.settings as s; print(s.STORAGES['default']['BACKEND'])",
            DJANGO_S3_BUCKET="",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "django.core.files.storage.FileSystemStorage")

    def test_missing_s3_credentials_fall_back_to_filesystem(self):
        for overrides in (
            {"DJANGO_S3_ACCESS_KEY_ID": ""},
            {"DJANGO_S3_SECRET_ACCESS_KEY": "replace-with-secret"},
        ):
            with self.subTest(overrides=overrides):
                result = self.run_settings(
                    "import config.settings as s; print(s.STORAGES['default']['BACKEND'])",
                    **overrides,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), "django.core.files.storage.FileSystemStorage")

    def test_no_s3_settings_falls_back_to_filesystem(self):
        result = self.run_settings(
            "import config.settings as s; print(s.STORAGES['default']['BACKEND'])",
            DJANGO_STORAGE_BACKEND=None,
            DJANGO_S3_BUCKET=None,
            DJANGO_S3_REGION=None,
            DJANGO_S3_ENDPOINT_URL=None,
            DJANGO_S3_ACCESS_KEY_ID=None,
            DJANGO_S3_SECRET_ACCESS_KEY=None,
            DJANGO_S3_CUSTOM_DOMAIN=None,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "django.core.files.storage.FileSystemStorage")

    def test_invalid_s3_endpoint_fails(self):
        self.assertStartupFails(
            "DJANGO_S3_ENDPOINT_URL",
            DJANGO_S3_ENDPOINT_URL="account-id.r2.cloudflarestorage.com",
        )

    def test_invalid_s3_custom_domain_fails(self):
        self.assertStartupFails(
            "DJANGO_S3_CUSTOM_DOMAIN",
            DJANGO_S3_CUSTOM_DOMAIN="https://pub-test.r2.dev",
        )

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

    def test_console_email_backend_is_allowed_in_production(self):
        result = self.run_settings(
            "import config.settings as s; print(s.EMAIL_BACKEND)",
            DJANGO_EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "django.core.mail.backends.console.EmailBackend")

    def test_missing_smtp_credentials_fall_back_to_console(self):
        result = self.run_settings(
            "import config.settings as s; print(s.EMAIL_BACKEND); print(s.DEFAULT_FROM_EMAIL)",
            DJANGO_EMAIL_PASSWORD="",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.strip().splitlines(),
            ["django.core.mail.backends.console.EmailBackend", "CODEPULSE <noreply@example.test>"],
        )

    def test_no_smtp_settings_fall_back_to_console(self):
        result = self.run_settings(
            "import config.settings as s; print(s.EMAIL_BACKEND)",
            DJANGO_EMAIL_BACKEND=None,
            DJANGO_EMAIL_HOST=None,
            DJANGO_EMAIL_PORT=None,
            DJANGO_EMAIL_USER=None,
            DJANGO_EMAIL_PASSWORD=None,
            DJANGO_EMAIL_USE_TLS=None,
            DJANGO_DEFAULT_FROM_EMAIL=None,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "django.core.mail.backends.console.EmailBackend")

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
