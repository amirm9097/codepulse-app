from django.contrib import admin

from .models import PlatformAccount, SyncRecord


@admin.register(PlatformAccount)
class PlatformAccountAdmin(admin.ModelAdmin):
    list_display = ("user", "platform", "handle", "status", "last_synced_at")
    list_filter = ("platform", "status")
    search_fields = ("handle", "user__email")


@admin.register(SyncRecord)
class SyncRecordAdmin(admin.ModelAdmin):
    list_display = ("account", "status", "problems_created", "created_at")
