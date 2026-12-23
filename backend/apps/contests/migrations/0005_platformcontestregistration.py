from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("contests", "0004_problembankentry"),
    ]

    operations = [
        migrations.CreateModel(
            name="PlatformContestRegistration",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("platform", models.CharField(default="codeforces", max_length=20)),
                ("external_id", models.CharField(max_length=120)),
                ("contest_name", models.CharField(blank=True, max_length=200)),
                ("url", models.URLField(blank=True)),
                ("start_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="platform_contest_registrations",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("user", "platform", "external_id"),
                        name="unique_platform_contest_registration",
                    )
                ],
            },
        ),
    ]
