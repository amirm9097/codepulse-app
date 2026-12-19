from django.db import migrations

MODULES = [
    ("dashboard", "Dashboard", "Overview page with progress, activity and recommendations."),
    ("daily", "Daily practice", "Three-stage daily practice and the daily plan card."),
    ("problems", "Problems", "Problem explorer, attempts and problem search results."),
    ("contests", "Contests", "Contests, upcoming contests and rating history."),
    ("battles", "Battles and matchmaking", "1v1 battles, opponents and the matchmaking queue."),
    ("tournaments", "Tournaments and trophies", "Tournaments, matches and trophies."),
    ("leaderboard", "Leaderboard", "Global leaderboard."),
    ("teams", "Teams and team competitions", "Teams, invitations, members and team competitions."),
    ("friends", "Friends", "Friends, friend requests and friend search."),
    ("analytics", "Analytics", "Analytics charts and statistics."),
    ("learning", "Learning paths", "Learning paths, topics and progress."),
    ("recaps", "Recaps", "Weekly and monthly recap cards and history."),
    ("goals", "Goals", "Goals and goal progress."),
    ("reviews", "Reviews", "Review queue and review history."),
    ("groups", "Groups", "Groups and group memberships."),
    ("integrations", "Platform accounts and verification", "Linked platform handles, automatic sync and verification challenges."),
    ("notifications", "Notifications", "In-app notification center and notification preferences."),
]


def seed_modules(apps, schema_editor):
    SiteModule = apps.get_model("core", "SiteModule")
    for index, (key, name, description) in enumerate(MODULES, start=1):
        SiteModule.objects.get_or_create(
            key=key,
            defaults={
                "name": name,
                "description": description,
                "is_enabled": True,
                "order": index * 10,
            },
        )


def remove_seeded_modules(apps, schema_editor):
    SiteModule = apps.get_model("core", "SiteModule")
    SiteModule.objects.filter(key__in=[key for key, _, _ in MODULES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_modules, remove_seeded_modules),
    ]
