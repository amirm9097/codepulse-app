from django.db import migrations, models


def enable_auto_sync(apps, schema_editor):
    PlatformAccount = apps.get_model("integrations", "PlatformAccount")
    PlatformAccount.objects.all().update(auto_sync=True)


class Migration(migrations.Migration):

    dependencies = [
        ("integrations", "0002_syncrecord_contests_synced"),
    ]

    operations = [
        migrations.AlterField(
            model_name="platformaccount",
            name="auto_sync",
            field=models.BooleanField(default=True),
        ),
        migrations.RunPython(enable_auto_sync, migrations.RunPython.noop),
    ]
