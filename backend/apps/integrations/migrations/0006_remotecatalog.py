from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("integrations", "0005_rename_integration_user_id_2f3c1a_idx_integration_user_id_2177e7_idx_and_more"),
    ]

    operations = [
        migrations.CreateModel(
            name="RemoteCatalog",
            fields=[
                ("name", models.CharField(max_length=64, primary_key=True, serialize=False)),
                ("payload", models.JSONField(blank=True, default=list)),
                ("fetched_at", models.DateTimeField(auto_now=True)),
            ],
        ),
    ]
