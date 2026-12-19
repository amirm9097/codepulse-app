from django.contrib import admin

from .models import Review, ReviewEvent


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("problem", "user", "due_at", "interval_days", "repetitions", "priority", "last_rating")
    list_filter = ("priority", "last_rating")
    search_fields = ("problem__title", "user__email", "user__username")


@admin.register(ReviewEvent)
class ReviewEventAdmin(admin.ModelAdmin):
    list_display = ("review", "rating", "reviewed_at", "interval_days")
    list_filter = ("rating",)
    search_fields = ("review__problem__title", "review__user__email")
