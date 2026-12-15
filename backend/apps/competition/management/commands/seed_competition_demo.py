"""Create one local demo tournament and one demo team competition.

This command is a development-only tool and refuses to run when DEBUG=False.
It is never run automatically and uses existing accounts only, so run
`seed_demo` first. The tournament stays open for registration because a
verified Codeforces account is required to enter. The team competition uses
two demo teams and real Codeforces problems when the catalog is reachable.
"""
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.competition import teams as team_service
from apps.competition.models import Team, TeamCompetition, Tournament

User = get_user_model()


class Command(BaseCommand):
    help = "Create one demo tournament and one demo team competition."

    def add_arguments(self, parser):
        parser.add_argument("--tournament-name", default="CODEPULSE Winter Cup")
        parser.add_argument("--competition-name", default="Team Sprint Demo")
        parser.add_argument(
            "--no-start",
            action="store_true",
            help="Leave the team competition in registration instead of starting it now.",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "seed_competition_demo is a development-only command and refuses to run when DJANGO_DEBUG=False."
            )
        demo = (
            User.objects.filter(email="demo@codepulse.local").first()
            or User.objects.filter(is_staff=True).first()
            or User.objects.first()
        )
        if demo is None:
            raise CommandError("No user exists yet. Run `manage.py seed_demo` first.")
        partner = User.objects.filter(is_staff=True).exclude(pk=demo.pk).first()
        if partner is None:
            partner = User.objects.exclude(pk=demo.pk).first()

        now = timezone.now()
        tournament, created = Tournament.objects.get_or_create(
            name=options["tournament_name"],
            defaults={
                "slug": Tournament.make_slug(options["tournament_name"]),
                "description": (
                    "Demo tournament. Swiss qualification, then a knockout bracket. "
                    "Results are judged from accepted Codeforces submissions."
                ),
                "status": Tournament.Status.REGISTRATION,
                "max_players": 16,
                "qualification_rounds": 3,
                "qualifiers": 4,
                "round_minutes": 45,
                "registration_deadline": now + timedelta(days=3),
                "starts_at": now + timedelta(days=3),
                "created_by": demo,
            },
        )
        self.stdout.write(
            f"Tournament: {'created' if created else 'already exists'} /tournaments/{tournament.slug}"
        )

        competition = TeamCompetition.objects.filter(name=options["competition_name"]).first()
        if competition is not None:
            self.stdout.write(f"Team competition: already exists /teams/competitions/{competition.slug}")
            return

        first_team = self._team_for(demo, "Demo Alpha", "First demo team.")
        second_team = self._team_for(partner, "Demo Beta", "Second demo team.") if partner else None

        competition = team_service.create_competition(
            demo,
            name=options["competition_name"],
            description="Demo team sprint. One score per team and problem.",
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=2),
            max_teams=8,
        )
        team_service.register(demo, competition, first_team)
        if second_team is not None:
            team_service.register(partner, competition, second_team)

        if second_team is not None and not options["no_start"]:
            try:
                team_service.start_competition(competition)
                self.stdout.write("Team competition started with real Codeforces problems.")
            except team_service.TeamError as exc:
                self.stdout.write(f"Left in registration: {exc}")

        self.stdout.write(f"Team competition: /teams/competitions/{competition.slug}")

    def _team_for(self, owner, name, description):
        """Reuse the owner's team, or create the demo team when possible."""
        row = team_service.membership(owner)
        if row:
            self.stdout.write(f"Using existing team {row.team.name} for {owner.username}.")
            return row.team
        team = Team.objects.filter(name=name).first()
        if team:
            return team
        return team_service.create_team(owner, name, description=description)
