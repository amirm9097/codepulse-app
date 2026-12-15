from django.contrib import admin

from .models import PlatformAccount, SyncRecord, VerificationChallenge


@admin.register(PlatformAccount)
class PlatformAccountAdmin(admin.ModelAdmin):
    list_display = ("user", "platform", "handle", "status", "last_synced_at")
    list_filter = ("platform", "status")
    search_fields = ("handle", "user__email")


@admin.register(SyncRecord)
class SyncRecordAdmin(admin.ModelAdmin):
    list_display = ("account", "status", "problems_created", "created_at")


@admin.register(VerificationChallenge)
class VerificationChallengeAdmin(admin.ModelAdmin):
    list_display = ("user", "handle", "state", "attempts", "expires_at", "created_at")
    list_filter = ("state",)
    search_fields = ("handle", "user__email")
    readonly_fields = ("code_hash",)
