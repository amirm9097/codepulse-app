from django.db import migrations


def seed(apps, schema_editor):
    from apps.learning.services import sync_content

    sync_content()


def unseed(apps, schema_editor):
    LearningPath = apps.get_model("learning", "LearningPath")
    LearningPath.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ("learning", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
