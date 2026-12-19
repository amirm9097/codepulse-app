from django.contrib import admin, messages

from .models import Contest, ContestProblem, ProblemBankEntry, RatingHistory, UpcomingContest


class ContestProblemInline(admin.TabularInline):
    model = ContestProblem
    extra = 0


@admin.register(Contest)
class ContestAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "platform", "start_at", "status", "rank", "rating_change")
    list_filter = ("platform", "status")
    search_fields = ("name", "user__email", "user__username")
    inlines = [ContestProblemInline]


@admin.register(RatingHistory)
class RatingHistoryAdmin(admin.ModelAdmin):
    list_display = ("user", "platform", "contest", "rating", "rank", "recorded_at")
    list_filter = ("platform",)
    search_fields = ("user__email", "user__username", "contest__name")


@admin.register(ContestProblem)
class ContestProblemAdmin(admin.ModelAdmin):
    list_display = ("name", "contest", "external_id", "solved")
    list_filter = ("solved",)
    search_fields = ("name", "contest__name", "external_id")


@admin.register(ProblemBankEntry)
class ProblemBankEntryAdmin(admin.ModelAdmin):
    list_display = ("title", "external_id", "rating", "is_active", "updated_at")
    list_filter = ("is_active", "rating")
    search_fields = ("title", "external_id", "topics")
    actions = ["activate_entries", "deactivate_entries"]

    @admin.action(description="Activate selected contest problem bank entries")
    def activate_entries(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} problem(s) activated.", messages.SUCCESS)

    @admin.action(description="Deactivate selected contest problem bank entries")
    def deactivate_entries(self, request, queryset):
        updated = queryset.update(is_active=False)
        self.message_user(request, f"{updated} problem(s) deactivated.", messages.SUCCESS)


@admin.register(UpcomingContest)
class UpcomingContestAdmin(admin.ModelAdmin):
    list_display = ("name", "external_id", "start_at", "duration_minutes", "kind", "synced_at")
    search_fields = ("name", "external_id")

    def has_add_permission(self, request):
        return False
