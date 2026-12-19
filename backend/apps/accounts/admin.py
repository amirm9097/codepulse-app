from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.utils import timezone

from .models import Profile, User
from .views import revoke_user_refresh_tokens


class VerifiedUserFilter(admin.SimpleListFilter):
    title = "Codeforces verification"
    parameter_name = "verified"

    def lookups(self, request, model_admin):
        return (("yes", "Verified"), ("no", "Not verified"))

    def queryset(self, request, queryset):
        if self.value() not in ("yes", "no"):
            return queryset
        from apps.integrations.models import PlatformAccount

        verified_ids = {
            account.user_id
            for account in PlatformAccount.objects.filter(platform=PlatformAccount.Platform.CODEFORCES)
            if account.is_verified
        }
        if self.value() == "yes":
            return queryset.filter(pk__in=verified_ids)
        return queryset.exclude(pk__in=verified_ids)


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    extra = 0
    max_num = 1
    fields = (
        "display_name", "bio", "country", "timezone", "preferred_language", "theme", "avatar",
        "notify_reviews", "notify_goals", "notify_contests", "notify_email",
        "privacy_show_profile", "privacy_show_stats", "is_public", "public_token",
        "onboarding_completed",
    )


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    ordering = ("email",)
    list_display = (
        "email", "username", "display_name", "is_verified",
        "role", "is_active", "joined",
    )
    list_filter = ("is_staff", "is_superuser", "is_active", VerifiedUserFilter)
    search_fields = ("email", "username", "first_name", "last_name", "profile__display_name")
    inlines = [ProfileInline]
    actions = ("ban_users", "unban_users")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("username", "first_name", "last_name")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "username", "password1", "password2"),
        }),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("profile").prefetch_related("platform_accounts")

    @admin.display(description="Display name")
    def display_name(self, obj):
        profile = getattr(obj, "profile", None)
        return profile.display_name if profile and profile.display_name else "—"

    @admin.display(boolean=True, description="Verified")
    def is_verified(self, obj):
        return any(account.is_verified for account in obj.platform_accounts.all())

    @admin.display(description="Role")
    def role(self, obj):
        if obj.is_superuser:
            return "Superuser"
        if obj.is_staff:
            return "Staff"
        return "Member"

    @admin.display(description="Joined", ordering="date_joined")
    def joined(self, obj):
        return timezone.localtime(obj.date_joined).strftime("%b %d, %Y")

    @admin.action(description="Ban selected users (disable sign-in and revoke tokens)")
    def ban_users(self, request, queryset):
        banned = skipped = 0
        for user in queryset:
            if user.pk == request.user.pk:
                skipped += 1
                continue
            if user.is_active:
                user.is_active = False
                user.save(update_fields=["is_active"])
                revoke_user_refresh_tokens(user)
            banned += 1
        text = f"{banned} user(s) banned."
        if skipped:
            text += f" {skipped} skipped (you cannot ban yourself)."
        self.message_user(request, text, messages.SUCCESS if banned else messages.WARNING)

    @admin.action(description="Unban selected users (enable sign-in)")
    def unban_users(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} user(s) unbanned.", messages.SUCCESS)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user", "display_name", "preferred_language", "theme", "country",
        "onboarding_completed", "updated_at",
    )
    list_filter = ("preferred_language", "theme", "onboarding_completed", "notify_email", "is_public")
    search_fields = ("user__email", "user__username", "display_name", "country")
    readonly_fields = ("created_at", "updated_at")
    fieldsets = (
        ("Account", {"fields": ("user",)}),
        ("Public profile", {"fields": ("display_name", "bio", "country", "timezone", "avatar")}),
        ("Preferences", {"fields": ("preferred_language", "theme", "onboarding_completed")}),
        ("Notifications", {"fields": ("notify_reviews", "notify_goals", "notify_contests", "notify_email")}),
        ("Privacy", {"fields": ("privacy_show_profile", "privacy_show_stats", "is_public", "public_token")}),
        ("Dates", {"fields": ("created_at", "updated_at")}),
    )

