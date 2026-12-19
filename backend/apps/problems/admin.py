from django.contrib import admin

from .models import Problem, ProblemAttempt


@admin.register(Problem)
class ProblemAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "platform", "difficulty", "rating", "status", "updated_at")
    list_filter = ("platform", "status", "difficulty")
    search_fields = ("title", "external_id", "user__email", "user__username")


@admin.register(ProblemAttempt)
class ProblemAttemptAdmin(admin.ModelAdmin):
    list_display = ("problem", "outcome", "duration_minutes", "created_at")
    list_filter = ("outcome",)
    search_fields = ("problem__title", "problem__user__email")
