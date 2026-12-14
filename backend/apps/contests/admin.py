from django.contrib import admin

from .models import Contest, ContestProblem, RatingHistory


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
