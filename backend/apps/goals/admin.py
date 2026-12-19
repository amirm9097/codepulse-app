from django.contrib import admin

from .models import Goal, GoalProgress


class GoalProgressInline(admin.TabularInline):
    model = GoalProgress
    extra = 0


@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):
    list_display = (
        "title", "user", "category", "current_value", "target_value",
        "status", "deadline", "updated_at",
    )
    list_filter = ("status", "category")
    search_fields = ("title", "user__email", "user__username")
    inlines = [GoalProgressInline]


@admin.register(GoalProgress)
class GoalProgressAdmin(admin.ModelAdmin):
    list_display = ("goal", "amount", "note", "created_at")
    search_fields = ("goal__title", "goal__user__email", "note")
