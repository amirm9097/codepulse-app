from django.contrib import admin

from .models import PlatformAccount, RemoteCatalog, SyncRecord, VerificationChallenge


@admin.register(PlatformAccount)
class PlatformAccountAdmin(admin.ModelAdmin):
    list_display = ("user", "platform", "handle", "is_verified", "status", "auto_sync", "last_synced_at")
    list_filter = ("platform", "status", "auto_sync")
    search_fields = ("handle", "user__email", "user__username")
    readonly_fields = ("created_at", "updated_at")

    @admin.display(boolean=True, description="Verified")
    def is_verified(self, obj):
        return obj.is_verified


@admin.register(SyncRecord)
class SyncRecordAdmin(admin.ModelAdmin):
    list_display = (
        "account", "status", "problems_created", "problems_updated",
        "ratings_created", "contests_synced", "duration_ms", "created_at",
    )
    list_filter = ("status",)
    search_fields = ("account__user__email", "account__handle")


@admin.register(VerificationChallenge)
class VerificationChallengeAdmin(admin.ModelAdmin):
    list_display = ("user", "handle", "state", "attempts", "expires_at", "verified_at", "created_at")
    list_filter = ("state",)
    search_fields = ("handle", "user__email")
    readonly_fields = ("code_hash",)


@admin.register(RemoteCatalog)
class RemoteCatalogAdmin(admin.ModelAdmin):
    list_display = ("name", "fetched_at")
    search_fields = ("name",)
    readonly_fields = ("name", "fetched_at")

    def has_add_permission(self, request):
        return False
