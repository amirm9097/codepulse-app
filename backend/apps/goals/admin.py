from django.contrib import admin

from .models import Goal, GoalProgress


class GoalProgressInline(admin.TabularInline):
    model = GoalProgress
    extra = 0


@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "category", "current_value", "target_value", "status", "deadline")
    list_filter = ("status", "category")
    search_fields = ("title", "user__email")
    inlines = [GoalProgressInline]
