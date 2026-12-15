from django.contrib import admin

from .models import Contest, ContestProblem, RatingHistory, UpcomingContest


class ContestProblemInline(admin.TabularInline):
    model = ContestProblem
    extra = 0


@admin.register(Contest)
class ContestAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "platform", "start_at", "status", "rank")
    list_filter = ("platform", "status")
    search_fields = ("name", "user__email")
    inlines = [ContestProblemInline]


@admin.register(RatingHistory)
class RatingHistoryAdmin(admin.ModelAdmin):
    list_display = ("user", "platform", "rating", "recorded_at")
    list_filter = ("platform",)


@admin.register(ContestProblem)
class ContestProblemAdmin(admin.ModelAdmin):
    list_display = ("name", "contest", "external_id", "solved")
    list_filter = ("solved",)
    search_fields = ("name", "contest__name")


@admin.register(UpcomingContest)
class UpcomingContestAdmin(admin.ModelAdmin):
    list_display = ("name", "external_id", "start_at", "duration_minutes", "kind", "synced_at")
    search_fields = ("name", "external_id")

    def has_add_permission(self, request):
        return False
