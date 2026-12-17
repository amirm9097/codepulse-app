from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("contests", "0002_upcomingcontest"),
    ]

    operations = [
        migrations.AddIndex(
            model_name="ratinghistory",
            index=models.Index(
                fields=["user", "recorded_at"],
                name="contest_user_recorded_idx",
            ),
        ),
    ]
