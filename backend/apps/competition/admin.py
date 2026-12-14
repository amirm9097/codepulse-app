from django.contrib import admin

from .models import (
    Battle,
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
    list_display = ("name", "status", "starts_at", "max_players", "created_by")
    list_filter = ("status",)
    search_fields = ("name", "slug")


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
