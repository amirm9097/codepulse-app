from django.contrib import admin

from .models import Review, ReviewEvent


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("problem", "user", "due_at", "interval_days", "repetitions", "priority")
    list_filter = ("priority", "last_rating")
    search_fields = ("problem__title", "user__email")


@admin.register(ReviewEvent)
class ReviewEventAdmin(admin.ModelAdmin):
    list_display = ("review", "rating", "reviewed_at", "interval_days")
