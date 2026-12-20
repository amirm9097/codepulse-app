from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from django.utils.html import format_html

from .models import Profile, User
from .views import revoke_user_refresh_tokens


def is_owner(user):
    return getattr(user, "role", None) == User.Role.OWNER


def is_control_center_account(user):
    """Owner and admin accounts are managed only by the owner."""
    return getattr(user, "role", None) in {User.Role.OWNER, User.Role.ADMIN}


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
        "role_badge", "access_badge", "is_active", "joined",
    )
    list_filter = ("role", "is_active", VerifiedUserFilter)
    search_fields = ("email", "username", "first_name", "last_name", "profile__display_name")
    inlines = [ProfileInline]
    readonly_fields = ("role",)
    actions = ("ban_users", "unban_users")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("username", "first_name", "last_name")}),
        ("Rank & permissions", {"fields": ("role", "is_active", "groups", "user_permissions")}),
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

    @admin.display(description="Rank", ordering="role")
    def role_badge(self, obj):
        if is_owner(obj):
            return format_html('<span class="cp-badge cp-badge-owner">Owner</span>')
        if obj.role == User.Role.ADMIN:
            return format_html('<span class="cp-badge cp-badge-admin">Admin</span>')
        if obj.is_staff:
            return format_html('<span class="cp-badge cp-badge-staff">Staff</span>')
        return format_html('<span class="cp-badge cp-badge-member">Member</span>')

    @admin.display(description="Access", ordering="role")
    def access_badge(self, obj):
        if is_owner(obj):
            return format_html('<span class="cp-badge cp-badge-owner">All sections</span>')
        if obj.role == User.Role.ADMIN:
            count = len(obj.allowed_admin_sections())
            return format_html(
                '<span class="cp-badge cp-badge-admin">{} section(s)</span>',
                count,
            )
        return "—"

    @admin.display(description="Joined", ordering="date_joined")
    def joined(self, obj):
        return timezone.localtime(obj.date_joined).strftime("%b %d, %Y")

    def _is_protected_from(self, request, obj):
        """The owner and admin accounts are managed only by the owner."""
        if obj is None:
            return False
        return is_control_center_account(obj) and not is_owner(request.user)

    def get_readonly_fields(self, request, obj=None):
        readonly = tuple(super().get_readonly_fields(request, obj))
        if self._is_protected_from(request, obj):
            return readonly + (
                "email", "username", "first_name", "last_name", "role", "is_active",
                "groups", "user_permissions", "last_login", "date_joined", "password",
            )
        return readonly

    def has_view_permission(self, request, obj=None):
        if self._is_protected_from(request, obj):
            return False
        return super().has_view_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        if self._is_protected_from(request, obj):
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and (is_owner(obj) or self._is_protected_from(request, obj)):
            return False
        return super().has_delete_permission(request, obj)

    def save_model(self, request, obj, form, change):
        if change and obj.pk:
            previous = User.objects.filter(pk=obj.pk).values_list("role", flat=True).first()
            if previous == User.Role.OWNER:
                if not is_owner(request.user):
                    raise PermissionDenied("Only the owner can change the owner account.")
                obj.role = User.Role.OWNER
            elif previous == User.Role.ADMIN and not is_owner(request.user):
                raise PermissionDenied("Only the owner can change admin accounts.")
        super().save_model(request, obj, form, change)

    def delete_model(self, request, obj):
        if is_owner(obj):
            raise PermissionDenied("The owner account cannot be deleted.")
        if self._is_protected_from(request, obj):
            raise PermissionDenied("Only the owner can delete admin accounts.")
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        protected_roles = [User.Role.OWNER]
        if not is_owner(request.user):
            protected_roles.append(User.Role.ADMIN)
        protected = list(queryset.filter(role__in=protected_roles).values_list("pk", flat=True))
        if protected:
            queryset = queryset.exclude(pk__in=protected)
            self.message_user(
                request,
                "Protected accounts were skipped (only the owner can delete admins).",
                messages.WARNING,
            )
        super().delete_queryset(request, queryset)

    @admin.action(description="Ban selected users (disable sign-in and revoke tokens)")
    def ban_users(self, request, queryset):
        banned = skipped = 0
        for user in queryset:
            if user.pk == request.user.pk or is_owner(user):
                skipped += 1
                continue
            if user.role == User.Role.ADMIN and not is_owner(request.user):
                skipped += 1
                continue
            if user.is_active:
                user.is_active = False
                user.save(update_fields=["is_active"])
                revoke_user_refresh_tokens(user)
            banned += 1
        text = f"{banned} user(s) banned."
        if skipped:
            text += f" {skipped} skipped (you cannot ban yourself, the owner, or admins)."
        self.message_user(request, text, messages.SUCCESS if banned else messages.WARNING)

    @admin.action(description="Unban selected users (enable sign-in)")
    def unban_users(self, request, queryset):
        excluded = [User.Role.OWNER]
        if not is_owner(request.user):
            excluded.append(User.Role.ADMIN)
        updated = queryset.exclude(role__in=excluded).update(is_active=True)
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

    def _is_protected_from(self, request, obj):
        if obj is None:
            return False
        return is_control_center_account(obj.user) and not is_owner(request.user)

    def get_readonly_fields(self, request, obj=None):
        readonly = tuple(super().get_readonly_fields(request, obj))
        if self._is_protected_from(request, obj):
            return readonly + tuple(self.fieldsets[0][1].get("fields", ()))
        return readonly

    def has_view_permission(self, request, obj=None):
        if self._is_protected_from(request, obj):
            return False
        return super().has_view_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        if self._is_protected_from(request, obj):
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and (is_owner(obj.user) or self._is_protected_from(request, obj)):
            return False
        return super().has_delete_permission(request, obj)

    def delete_queryset(self, request, queryset):
        protected_roles = [User.Role.OWNER]
        if not is_owner(request.user):
            protected_roles.append(User.Role.ADMIN)
        protected = list(
            queryset.filter(user__role__in=protected_roles).values_list("pk", flat=True)
        )
        if protected:
            queryset = queryset.exclude(pk__in=protected)
            self.message_user(
                request,
                "Protected profiles were skipped (only the owner can change control center profiles).",
                messages.WARNING,
            )
        super().delete_queryset(request, queryset)

    fieldsets = (
        ("Account", {"fields": ("user",)}),
        ("Public profile", {"fields": ("display_name", "bio", "country", "timezone", "avatar")}),
        ("Preferences", {"fields": ("preferred_language", "theme", "onboarding_completed")}),
        ("Notifications", {"fields": ("notify_reviews", "notify_goals", "notify_contests", "notify_email")}),
        ("Privacy", {"fields": ("privacy_show_profile", "privacy_show_stats", "is_public", "public_token")}),
        ("Dates", {"fields": ("created_at", "updated_at")}),
    )

