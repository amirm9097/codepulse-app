from django.test import SimpleTestCase
from storages.backends.s3 import S3Storage


class S3StorageTests(SimpleTestCase):
    def make_storage(self, **overrides):
        options = {
            "bucket_name": "codepulse-test-media",
            "region_name": "auto",
            "endpoint_url": "https://account-id.r2.cloudflarestorage.com",
            "access_key": "test-access-key",
            "secret_key": "test-secret-key",
            "querystring_auth": False,
            "file_overwrite": False,
        }
        options.update(overrides)
        return S3Storage(**options)

    def test_custom_domain_returns_stable_public_avatar_url(self):
        storage = self.make_storage(custom_domain="pub-test.r2.dev")
        self.assertEqual(storage.url("avatars/user-abc.png"), "https://pub-test.r2.dev/avatars/user-abc.png")

    def test_custom_domain_can_include_a_bucket_path(self):
        storage = self.make_storage(
            custom_domain="s3.us-west-004.backblazeb2.com/codepulse-media",
        )
        self.assertEqual(
            storage.url("avatars/user-abc.png"),
            "https://s3.us-west-004.backblazeb2.com/codepulse-media/avatars/user-abc.png",
        )
