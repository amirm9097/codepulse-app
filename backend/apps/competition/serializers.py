from rest_framework import serializers

from .models import (
    Battle, CompetitiveProfile, Team, TeamCompetition, TeamInvitation, TeamMembership,
    Tournament, TournamentMatch, Trophy,
)


from .display import display_name  # noqa: E402  (kept next to the serializers that use it)


class MiniUserSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    display_name = serializers.SerializerMethodField()
    competitive_rating = serializers.SerializerMethodField()

    def get_display_name(self, obj):
        return display_name(obj)

    def get_competitive_rating(self, obj):
        return getattr(getattr(obj, "competitive", None), "rating", 1200)


class BattleSerializer(serializers.ModelSerializer):
    player1 = MiniUserSerializer(read_only=True)
    player2 = MiniUserSerializer(read_only=True)
    winner_id = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = Battle
        fields = (
            "id", "kind", "status", "player1", "player2", "winner_id", "result",
            "problem_external_id", "problem_title", "problem_url", "problem_rating",
            "problem_topics", "p1_delta", "p2_delta", "expires_at", "started_at",
            "ends_at", "finished_at", "created_at", "p1_submission_at", "p2_submission_at",
        )
        read_only_fields = fields


class OpponentSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    display_name = serializers.CharField()
    competitive_rating = serializers.IntegerField()
    verified = serializers.BooleanField()
    in_battle = serializers.BooleanField()


class TrophySerializer(serializers.ModelSerializer):
    tournament_name = serializers.CharField(source="tournament.name", read_only=True)
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    points = serializers.IntegerField(read_only=True)

    class Meta:
        model = Trophy
        fields = ("id", "kind", "kind_label", "placement", "tournament", "tournament_name", "points", "awarded_at")
        read_only_fields = fields


class TournamentSerializer(serializers.ModelSerializer):
    registered = serializers.SerializerMethodField()

    class Meta:
        model = Tournament
        fields = (
            "id", "name", "slug", "description", "format", "status", "max_players", "qualification_rounds",
            "qualifiers", "round_minutes", "registration_deadline", "starts_at", "current_round",
            "registered", "created_at",
        )
        read_only_fields = ("id", "slug", "format", "status", "current_round", "created_at", "registered")

    def get_registered(self, obj):
        request = self.context.get("request")
        if not request or request.user.is_anonymous:
            return False
        return obj.registrations.filter(user=request.user).exclude(status="withdrawn").exists()


class TournamentMatchSerializer(serializers.ModelSerializer):
    player1_name = serializers.SerializerMethodField()
    player2_name = serializers.SerializerMethodField()
    winner_id = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = TournamentMatch
        fields = (
            "id", "stage", "round", "position", "player1", "player2", "player1_name",
            "player2_name", "winner_id", "problem_external_id", "problem_title", "problem_url",
            "problem_rating", "status", "started_at", "ends_at", "finished_at",
            "p1_submission_at", "p2_submission_at",
        )
        read_only_fields = fields

    def get_player1_name(self, obj):
        return display_name(obj.player1)

    def get_player2_name(self, obj):
        return display_name(obj.player2)


class TeamMemberSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(read_only=True)
    display_name = serializers.SerializerMethodField()

    class Meta:
        model = TeamMembership
        fields = ("user_id", "display_name", "role", "joined_at")
        read_only_fields = fields

    def get_display_name(self, obj):
        return display_name(obj.user)


class TeamSerializer(serializers.ModelSerializer):
    members = TeamMemberSerializer(source="memberships", many=True, read_only=True)
    owner_id = serializers.IntegerField(read_only=True)
    is_member = serializers.SerializerMethodField()
    my_role = serializers.SerializerMethodField()
    join_code = serializers.SerializerMethodField()

    class Meta:
        model = Team
        fields = (
            "id", "name", "slug", "description", "avatar_url", "visibility", "join_code", "owner_id",
            "rating", "wins", "losses", "members", "is_member", "my_role", "created_at",
        )
        read_only_fields = fields

    def _membership(self, obj):
        request = self.context.get("request")
        if not request or request.user.is_anonymous:
            return None
        return obj.memberships.filter(user=request.user).first()

    def get_is_member(self, obj):
        return self._membership(obj) is not None

    def get_my_role(self, obj):
        row = self._membership(obj)
        return row.role if row else None

    def get_join_code(self, obj):
        # Only members see the code. Outsiders must receive it from a member.
        return obj.join_code if self._membership(obj) else ""


class TeamInvitationSerializer(serializers.ModelSerializer):
    team_name = serializers.CharField(source="team.name", read_only=True)
    team_slug = serializers.CharField(source="team.slug", read_only=True)
    from_name = serializers.SerializerMethodField()

    class Meta:
        model = TeamInvitation
        fields = ("id", "team", "team_name", "team_slug", "from_name", "status", "expires_at", "created_at")
        read_only_fields = fields

    def get_from_name(self, obj):
        return display_name(obj.invited_by)


class TeamCompetitionSerializer(serializers.ModelSerializer):
    registered_teams = serializers.SerializerMethodField()
    my_team_registered = serializers.SerializerMethodField()
    problem_set = serializers.SerializerMethodField()

    class Meta:
        model = TeamCompetition
        fields = (
            "id", "name", "slug", "description", "mode", "status", "max_teams", "problem_set",
            "starts_at", "ends_at", "registration_deadline", "challenger", "opponent",
            "registered_teams", "my_team_registered", "created_at",
        )
        read_only_fields = (
            "id", "name", "slug", "description", "mode", "status", "max_teams",
            "starts_at", "ends_at", "registration_deadline", "challenger", "opponent",
            "registered_teams", "my_team_registered", "created_at",
        )

    def get_problem_set(self, obj):
        # The problem set stays hidden until the competition starts.
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is not None and getattr(user, "is_authenticated", False) and user.is_staff:
            return obj.problem_set or []
        if obj.status in (TeamCompetition.Status.RUNNING, TeamCompetition.Status.FINISHED):
            return obj.problem_set or []
        return []

    def get_registered_teams(self, obj):
        return obj.registrations.filter(status="registered").count()

    def get_my_team_registered(self, obj):
        request = self.context.get("request")
        if not request or request.user.is_anonymous:
            return False
        return obj.registrations.filter(team__memberships__user=request.user, status="registered").exists()


class CompetitiveProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompetitiveProfile
        fields = ("rating", "peak_rating", "wins", "losses", "draws", "updated_at")
        read_only_fields = fields
