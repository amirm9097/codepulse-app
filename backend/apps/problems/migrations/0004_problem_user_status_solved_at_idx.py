from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("problems", "0003_problem_rating_and_more"),
    ]

    operations = [
        migrations.AddIndex(
            model_name="problem",
            index=models.Index(
                fields=["user", "status", "solved_at"],
                name="prob_user_status_solved_idx",
            ),
        ),
    ]
