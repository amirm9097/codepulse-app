import secrets

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class CompetitionSetting(models.Model):
    """Admin-controlled switches and battle rating settings for the competition pages."""

    class BattleRatingMode(models.TextChoices):
        AUTO = "auto", "Players' average rating"
        FIXED = "fixed", "Fixed rating"

    random_battles_enabled = models.BooleanField(default=True)
    battle_rating_mode = models.CharField(
        max_length=8,
        choices=BattleRatingMode.choices,
        default=BattleRatingMode.AUTO,
        help_text=(
            "Auto uses the average competitive rating of the two players. "
            "Fixed always uses the Battle rating below."
        ),
    )
    battle_rating = models.PositiveIntegerField(
        default=1200,
        validators=[MinValueValidator(800), MaxValueValidator(3500)],
        help_text="Target rating for battle problems when Fixed rating is selected.",
    )
    battle_rating_min = models.PositiveIntegerField(
        default=800,
        validators=[MinValueValidator(800), MaxValueValidator(3500)],
        help_text="Lowest Codeforces problem rating that battles can use.",
    )
    battle_rating_max = models.PositiveIntegerField(
        default=3500,
        validators=[MinValueValidator(800), MaxValueValidator(3500)],
        help_text="Highest Codeforces problem rating that battles can use.",
    )
    battle_rating_spread = models.PositiveIntegerField(
        default=300,
        validators=[MinValueValidator(0), MaxValueValidator(1000)],
        help_text=(
            "Largest allowed gap from the target rating. "
            "The problem closest to the target is picked, so selection is predictable."
        ),
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Competition settings"
        verbose_name_plural = "Competition settings"
        constraints = [
            models.CheckConstraint(
                check=models.Q(battle_rating_min__lte=models.F("battle_rating_max")),
                name="competition_battle_rating_range_valid",
            ),
        ]

    def clean(self):
        errors = {}
        if self.battle_rating_min > self.battle_rating_max:
            errors["battle_rating_min"] = "Minimum rating must be less than or equal to maximum rating."
        if self.battle_rating_mode == self.BattleRatingMode.FIXED and not (
            self.battle_rating_min <= self.battle_rating <= self.battle_rating_max
        ):
            errors["battle_rating"] = "Battle rating must be inside the minimum and maximum range."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return "Competition settings"


class CompetitiveProfile(models.Model):
    """The CODEPULSE competitive rating. It is separate from Codeforces rating."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="competitive")
    rating = models.PositiveIntegerField(default=1200, validators=[MinValueValidator(100)])
    peak_rating = models.PositiveIntegerField(default=1200)
    wins = models.PositiveIntegerField(default=0)
    losses = models.PositiveIntegerField(default=0)
    draws = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user} — {self.rating}"


class Battle(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending invitation"
        ACCEPTED = "accepted", "Accepted"
        READY = "ready", "Waiting for readiness"
        RUNNING = "running", "Running"
        FINISHED = "finished", "Finished"
        DECLINED = "declined", "Declined"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"

    class Kind(models.TextChoices):
        DIRECT = "direct", "Direct invitation"
        MATCHMAKING = "matchmaking", "Matchmaking"

    class Result(models.TextChoices):
        ACCEPTED_SOLUTION = "accepted_solution", "Accepted solution"
        DRAW = "draw", "Draw"
        TIMEOUT = "timeout", "Timeout"
        FORFEIT = "forfeit", "Forfeit"

    player1 = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="battles_as_player1")
    player2 = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="battles_as_player2")
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.DIRECT)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    problem_external_id = models.CharField(max_length=120, blank=True)
    problem_title = models.CharField(max_length=200, blank=True)
    problem_url = models.URLField(blank=True)
    problem_rating = models.PositiveIntegerField(null=True, blank=True)
    problem_topics = models.JSONField(default=list, blank=True)
    winner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="battles_won"
    )
    result = models.CharField(max_length=20, choices=Result.choices, blank=True)
    p1_submission_at = models.DateTimeField(null=True, blank=True)
    p2_submission_at = models.DateTimeField(null=True, blank=True)
    p1_delta = models.SmallIntegerField(default=0)
    p2_delta = models.SmallIntegerField(default=0)
    expires_at = models.DateTimeField(null=True, blank=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    ready1_at = models.DateTimeField(null=True, blank=True)
    ready2_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["player1", "-created_at"]),
            models.Index(fields=["player2", "-created_at"]),
            models.Index(fields=["status"]),
        ]
        constraints = [
            models.CheckConstraint(check=~models.Q(player1=models.F("player2")), name="battle_players_differ"),
        ]

    def __str__(self):
        return f"{self.player1} vs {self.player2} ({self.status})"


class MatchmakingTicket(models.Model):
    class Status(models.TextChoices):
        WAITING = "waiting", "Waiting"
        MATCHED = "matched", "Matched"
        CANCELLED = "cancelled", "Cancelled"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="matchmaking_tickets")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.WAITING)
    rating = models.PositiveIntegerField(default=1200)
    battle = models.ForeignKey(Battle, on_delete=models.SET_NULL, null=True, blank=True, related_name="tickets")
    created_at = models.DateTimeField(auto_now_add=True)
    matched_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"], condition=models.Q(status="waiting"), name="one_waiting_ticket_per_user"
            )
        ]


class Tournament(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        REGISTRATION = "registration", "Registration"
        QUALIFICATION = "qualification", "Qualification"
        KNOCKOUT = "knockout", "Knockout"
        FINISHED = "finished", "Finished"
        CANCELLED = "cancelled", "Cancelled"

    class Format(models.TextChoices):
        STANDARD = "standard", "Standard tournament"
        ELIMINATION = "elimination", "Random elimination"
        RANKED = "ranked", "Random ranked competition"

    name = models.CharField(max_length=140)
    slug = models.SlugField(max_length=160, unique=True)
    description = models.TextField(blank=True)
    format = models.CharField(max_length=12, choices=Format.choices, default=Format.STANDARD)
    status = models.CharField(max_length=14, choices=Status.choices, default=Status.DRAFT)
    max_players = models.PositiveIntegerField(default=32)
    qualification_rounds = models.PositiveSmallIntegerField(default=3)
    qualifiers = models.PositiveSmallIntegerField(default=4)
    round_minutes = models.PositiveSmallIntegerField(default=45)
    registration_deadline = models.DateTimeField()
    starts_at = models.DateTimeField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="tournaments_created"
    )
    current_round = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-starts_at"]

    def __str__(self):
        return self.name

    @staticmethod
    def make_slug(name):
        base = slugify(name)[:140] or "tournament"
        candidate = base
        index = 2
        while Tournament.objects.filter(slug=candidate).exists():
            candidate = f"{base}-{index}"
            index += 1
        return candidate


class TournamentRegistration(models.Model):
    class Status(models.TextChoices):
        REGISTERED = "registered", "Registered"
        WITHDRAWN = "withdrawn", "Withdrawn"
        DISQUALIFIED = "disqualified", "Disqualified"

    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name="registrations")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tournament_registrations")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REGISTERED)
    seed = models.PositiveIntegerField(default=0)
    points = models.FloatField(default=0)
    wins = models.PositiveIntegerField(default=0)
    losses = models.PositiveIntegerField(default=0)
    draws = models.PositiveIntegerField(default=0)
    final_rank = models.PositiveIntegerField(null=True, blank=True)
    rating_delta = models.SmallIntegerField(default=0)
    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-points", "-wins", "id"]
        constraints = [
            models.UniqueConstraint(fields=["tournament", "user"], name="unique_tournament_registration")
        ]

    def __str__(self):
        return f"{self.user} in {self.tournament}"


class TournamentMatch(models.Model):
    class Stage(models.TextChoices):
        QUALIFICATION = "qualification", "Qualification"
        KNOCKOUT = "knockout", "Knockout"
        THIRD_PLACE = "third_place", "Third place"

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        RUNNING = "running", "Running"
        FINISHED = "finished", "Finished"
        BYE = "bye", "Bye"

    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name="matches")
    stage = models.CharField(max_length=14, choices=Stage.choices)
    round = models.PositiveSmallIntegerField(default=1)
    position = models.PositiveSmallIntegerField(default=1)
    player1 = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="tournament_matches_as_p1"
    )
    player2 = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="tournament_matches_as_p2"
    )
    winner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="tournament_matches_won",
    )
    problem_external_id = models.CharField(max_length=120, blank=True)
    problem_title = models.CharField(max_length=200, blank=True)
    problem_url = models.URLField(blank=True)
    problem_rating = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SCHEDULED)
    p1_submission_at = models.DateTimeField(null=True, blank=True)
    p2_submission_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    next_match = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="feeder_matches"
    )
    next_slot = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["stage", "round", "position"]
        constraints = [
            models.UniqueConstraint(
                fields=["tournament", "stage", "round", "position"], name="unique_bracket_slot"
            )
        ]


class Trophy(models.Model):
    class Kind(models.TextChoices):
        DIAMOND = "diamond", "Diamond Cup"
        SILVER = "silver", "Silver Cup"
        BRONZE = "bronze", "Bronze Cup"

    POINTS = {Kind.DIAMOND: 300, Kind.SILVER: 200, Kind.BRONZE: 100}

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="trophies")
    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name="trophies")
    kind = models.CharField(max_length=8, choices=Kind.choices)
    placement = models.PositiveSmallIntegerField()
    awarded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-awarded_at"]
        constraints = [
            models.UniqueConstraint(fields=["tournament", "kind"], name="one_trophy_kind_per_tournament"),
            models.UniqueConstraint(fields=["user", "tournament", "kind"], name="unique_user_trophy"),
        ]

    @property
    def points(self):
        return self.POINTS[self.kind]

    def __str__(self):
        return f"{self.get_kind_display()} — {self.user}"


def new_join_code():
    return secrets.token_hex(4).upper()


class Team(models.Model):
    class Visibility(models.TextChoices):
        PUBLIC = "public", "Public"
        INVITE = "invite", "Invite only"
        CODE = "code", "Join by code"
        PRIVATE = "private", "Invite only (legacy)"

    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=90, unique=True)
    description = models.TextField(blank=True)
    avatar_url = models.URLField(blank=True)
    visibility = models.CharField(max_length=8, choices=Visibility.choices, default=Visibility.PUBLIC)
    join_code = models.CharField(max_length=12, blank=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="owned_teams")
    rating = models.PositiveIntegerField(default=1200)
    wins = models.PositiveIntegerField(default=0)
    losses = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-rating", "name"]

    def __str__(self):
        return self.name

    @staticmethod
    def make_slug(name):
        base = slugify(name)[:70] or "team"
        candidate = base
        index = 2
        while Team.objects.filter(slug=candidate).exists():
            candidate = f"{base}-{index}"
            index += 1
        return candidate


class TeamMembership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        ADMIN = "admin", "Admin"
        MEMBER = "member", "Member"

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="team_memberships")
    role = models.CharField(max_length=8, choices=Role.choices, default=Role.MEMBER)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["joined_at"]
        constraints = [
            models.UniqueConstraint(fields=["team", "user"], name="unique_team_membership"),
            # A member joins one team at a time, which keeps team scores unambiguous.
            models.UniqueConstraint(fields=["user"], name="one_team_per_user"),
        ]


class TeamInvitation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        DECLINED = "declined", "Declined"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="invitations")
    invited_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="team_invitations")
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="team_invitations_sent"
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["team", "invited_user"],
                condition=models.Q(status="pending"),
                name="one_pending_team_invite",
            )
        ]


class TeamCompetition(models.Model):
    class Mode(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled contest"
        PRIVATE = "private", "Private challenge"

    class Status(models.TextChoices):
        REGISTRATION = "registration", "Registration"
        RUNNING = "running", "Running"
        FINISHED = "finished", "Finished"
        CANCELLED = "cancelled", "Cancelled"

    name = models.CharField(max_length=140)
    slug = models.SlugField(max_length=160, unique=True)
    description = models.TextField(blank=True)
    mode = models.CharField(max_length=10, choices=Mode.choices, default=Mode.SCHEDULED)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REGISTRATION)
    max_teams = models.PositiveSmallIntegerField(default=16)
    problem_set = models.JSONField(default=list, blank=True)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    registration_deadline = models.DateTimeField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="team_competitions_created"
    )
    challenger = models.ForeignKey(
        Team, on_delete=models.SET_NULL, null=True, blank=True, related_name="private_challenges_sent"
    )
    opponent = models.ForeignKey(
        Team, on_delete=models.SET_NULL, null=True, blank=True, related_name="private_challenges_received"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-starts_at"]

    def __str__(self):
        return self.name

    @staticmethod
    def make_slug(name):
        base = slugify(name)[:140] or "team-competition"
        candidate = base
        index = 2
        while TeamCompetition.objects.filter(slug=candidate).exists():
            candidate = f"{base}-{index}"
            index += 1
        return candidate


class TeamRegistration(models.Model):
    class Status(models.TextChoices):
        REGISTERED = "registered", "Registered"
        WITHDRAWN = "withdrawn", "Withdrawn"

    competition = models.ForeignKey(TeamCompetition, on_delete=models.CASCADE, related_name="registrations")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="competition_registrations")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.REGISTERED)
    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["registered_at"]
        constraints = [
            models.UniqueConstraint(fields=["competition", "team"], name="unique_team_registration")
        ]


class TeamSubmission(models.Model):
    """One verified accepted solution per team and problem. Never counted twice."""

    competition = models.ForeignKey(TeamCompetition, on_delete=models.CASCADE, related_name="submissions")
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="competition_submissions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="team_submissions")
    problem_external_id = models.CharField(max_length=120)
    accepted_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["accepted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["competition", "team", "problem_external_id"], name="one_team_solution_per_problem"
            )
        ]
