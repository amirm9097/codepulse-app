from django.contrib import admin, messages

from . import tournaments as tournament_service
from .models import (
    Battle,
    CompetitionSetting,
    CompetitiveProfile,
    MatchmakingTicket,
    Team,
    TeamCompetition,
    TeamInvitation,
    TeamMembership,
    TeamRegistration,
    TeamSubmission,
    Tournament,
    TournamentMatch,
    TournamentRegistration,
    Trophy,
)


class TeamMemberInline(admin.TabularInline):
    model = TeamMembership
    extra = 0


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "visibility", "join_code", "rating", "created_at")
    list_filter = ("visibility",)
    search_fields = ("name", "slug", "join_code", "owner__email")
    inlines = [TeamMemberInline]


@admin.register(TeamMembership)
class TeamMembershipAdmin(admin.ModelAdmin):
    list_display = ("team", "user", "role", "joined_at")
    list_filter = ("role",)
    search_fields = ("team__name", "user__email")


@admin.register(TeamInvitation)
class TeamInvitationAdmin(admin.ModelAdmin):
    list_display = ("team", "invited_user", "invited_by", "status", "created_at", "expires_at")
    list_filter = ("status",)
    search_fields = ("team__name", "invited_user__email")


@admin.register(CompetitiveProfile)
class CompetitiveProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "rating", "peak_rating", "wins", "losses", "draws")
    search_fields = ("user__email", "user__username")


@admin.register(Battle)
class BattleAdmin(admin.ModelAdmin):
    list_display = ("id", "player1", "player2", "kind", "status", "result", "created_at")
    list_filter = ("status", "kind", "result")
    search_fields = ("player1__email", "player2__email")


@admin.register(MatchmakingTicket)
class MatchmakingTicketAdmin(admin.ModelAdmin):
    list_display = ("user", "status", "rating", "created_at")
    list_filter = ("status",)


@admin.register(Tournament)
class TournamentAdmin(admin.ModelAdmin):
    list_display = ("name", "status", "current_round", "starts_at", "max_players", "created_by")
    list_filter = ("status",)
    search_fields = ("name", "slug")
    actions = ["open_registration", "start_tournament", "close_round_action"]

    @admin.action(description="Start qualification for selected tournaments")
    def start_tournament(self, request, queryset):
        for tournament in queryset:
            try:
                tournament_service.start_qualification(tournament)
                self.message_user(request, f"{tournament.name}: qualification started.", messages.SUCCESS)
            except tournament_service.TournamentError as exc:
                self.message_user(request, f"{tournament.name}: {exc}", messages.ERROR)

    @admin.action(description="Close current round and advance")
    def close_round_action(self, request, queryset):
        for tournament in queryset:
            try:
                tournament_service.close_round(tournament)
                self.message_user(request, f"{tournament.name}: round closed.", messages.SUCCESS)
            except tournament_service.TournamentError as exc:
                self.message_user(request, f"{tournament.name}: {exc}", messages.ERROR)

    @admin.action(description="Open registration for selected tournaments")
    def open_registration(self, request, queryset):
        updated = queryset.update(status=Tournament.Status.REGISTRATION)
        self.message_user(request, f"Registration opened for {updated} tournament(s).", messages.SUCCESS)


@admin.register(CompetitionSetting)
class CompetitionSettingAdmin(admin.ModelAdmin):
    list_display = (
        "random_battles_enabled", "battle_rating_mode", "battle_rating",
        "battle_rating_min", "battle_rating_max", "battle_rating_spread", "updated_at",
    )
    list_editable = (
        "battle_rating_mode", "battle_rating",
        "battle_rating_min", "battle_rating_max", "battle_rating_spread",
    )
    readonly_fields = ("updated_at",)
    fieldsets = (
        ("Battles", {
            "fields": ("random_battles_enabled",),
        }),
        ("Battle problem ratings", {
            "description": (
                "Choose how the rating of battle problems is picked. "
                "Fixed rating uses the rating below. Auto uses the average of the two players. "
                "Every battle problem stays inside the minimum and maximum range, and the "
                "closest rating to the target is always used."
            ),
            "fields": (
                "battle_rating_mode", "battle_rating", "battle_rating_min",
                "battle_rating_max", "battle_rating_spread",
            ),
        }),
        ("Info", {
            "fields": ("updated_at",),
        }),
    )
    actions = ["enable_random_battles", "disable_random_battles"]

    def has_add_permission(self, request):
        return not CompetitionSetting.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Enable random battles (matchmaking)")
    def enable_random_battles(self, request, queryset):
        CompetitionSetting.load()
        CompetitionSetting.objects.update(random_battles_enabled=True)
        self.message_user(request, "Random battles are enabled.", messages.SUCCESS)

    @admin.action(description="Disable random battles (matchmaking)")
    def disable_random_battles(self, request, queryset):
        CompetitionSetting.load()
        CompetitionSetting.objects.update(random_battles_enabled=False)
        self.message_user(request, "Random battles are disabled.", messages.SUCCESS)


@admin.register(TournamentRegistration)
class TournamentRegistrationAdmin(admin.ModelAdmin):
    list_display = ("tournament", "user", "status", "points", "registered_at")
    list_filter = ("status",)
    search_fields = ("tournament__name", "user__email")


@admin.register(TournamentMatch)
class TournamentMatchAdmin(admin.ModelAdmin):
    list_display = ("tournament", "stage", "round", "position", "player1", "player2", "status")
    list_filter = ("stage", "status")


@admin.register(Trophy)
class TrophyAdmin(admin.ModelAdmin):
    list_display = ("user", "tournament", "kind", "placement", "awarded_at")
    list_filter = ("kind",)


@admin.register(TeamCompetition)
class TeamCompetitionAdmin(admin.ModelAdmin):
    list_display = ("name", "mode", "status", "starts_at", "ends_at")
    list_filter = ("mode", "status")
    search_fields = ("name", "slug")


@admin.register(TeamRegistration)
class TeamRegistrationAdmin(admin.ModelAdmin):
    list_display = ("competition", "team", "status", "registered_at")
    list_filter = ("status",)
    search_fields = ("competition__name", "team__name")


@admin.register(TeamSubmission)
class TeamSubmissionAdmin(admin.ModelAdmin):
    list_display = ("competition", "team", "user", "problem_external_id", "accepted_at")
