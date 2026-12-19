from django.contrib import admin

from .models import Notification, NotificationPreference


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "kind", "is_read", "created_at")
    list_filter = ("kind", "is_read")
    search_fields = ("title", "message", "user__email")


@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = (
        "user", "in_app", "email", "push", "daily", "learning",
        "competition", "team", "account", "achievements", "updated_at",
    )
    list_filter = ("in_app", "email", "push", "weekly_digest", "monthly_digest")
    search_fields = ("user__email", "user__username")
    readonly_fields = ("updated_at",)
