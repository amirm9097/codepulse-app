from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("goals", "0002_goalprogress_alter_goal_options_goal_completed_at_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="goal",
            name="track_solved_total",
            field=models.BooleanField(default=False),
        ),
    ]
