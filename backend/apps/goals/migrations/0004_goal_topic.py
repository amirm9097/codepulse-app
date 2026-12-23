from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("goals", "0003_goal_track_solved_total"),
    ]

    operations = [
        migrations.AddField(
            model_name="goal",
            name="topic",
            field=models.CharField(blank=True, max_length=80),
        ),
    ]
