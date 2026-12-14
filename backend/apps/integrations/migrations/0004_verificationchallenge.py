from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
from django.db.models import Q
from django.db.models.functions import Lower


class Migration(migrations.Migration):

    dependencies = [
        ("integrations", "0003_auto_sync_default"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="VerificationChallenge",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("handle", models.CharField(max_length=120)),
                ("code_hash", models.CharField(max_length=256)),
                ("state", models.CharField(
                    choices=[
                        ("pending", "Pending verification"),
                        ("verified", "Verified"),
                        ("expired", "Expired"),
                        ("failed", "Failed"),
                        ("cancelled", "Cancelled"),
                    ],
                    default="pending",
                    max_length=10,
                )),
                ("attempts", models.PositiveSmallIntegerField(default=0)),
                ("last_error", models.CharField(blank=True, max_length=400)),
                ("expires_at", models.DateTimeField()),
                ("verified_at", models.DateTimeField(blank=True, null=True)),
                ("first_name_restored", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("user", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="verification_challenges",
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={
                "ordering": ["-created_at"],
                "indexes": [
                    models.Index(fields=["user", "state"], name="integration_user_id_2f3c1a_idx"),
                    models.Index(fields=["handle"], name="integration_handle_9b0d4e_idx"),
                ],
                "constraints": [
                    models.UniqueConstraint(
                        fields=["user"],
                        condition=Q(state="pending"),
                        name="one_pending_verification_per_user",
                    ),
                ],
            },
        ),
        migrations.AddConstraint(
            model_name="platformaccount",
            constraint=models.UniqueConstraint(
                Lower("handle"),
                condition=Q(platform="codeforces") & Q(metadata__has_key="verified_at"),
                name="unique_verified_codeforces_handle_ci",
            ),
        ),
    ]
