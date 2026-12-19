from django.contrib import admin

from .models import DailyStage, RecommendationFeedback, RecommendationLog


@admin.register(DailyStage)
class DailyStageAdmin(admin.ModelAdmin):
    list_display = ("user", "date", "stage", "title", "rating", "status", "completed_at")
    list_filter = ("stage", "status", "date")
    search_fields = ("user__email", "title", "topic", "external_id")


@admin.register(RecommendationLog)
class RecommendationLogAdmin(admin.ModelAdmin):
    list_display = ("user", "title", "topic", "reason", "created_at")
    list_filter = ("reason",)
    search_fields = ("user__email", "title", "external_id")


@admin.register(RecommendationFeedback)
class RecommendationFeedbackAdmin(admin.ModelAdmin):
    list_display = ("user", "stage", "verdict", "note", "created_at")
    list_filter = ("verdict",)
    search_fields = ("user__email", "stage__title", "note")
