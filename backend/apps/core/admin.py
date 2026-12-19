from django.contrib import admin, messages

from .models import SiteModule


@admin.register(SiteModule)
class SiteModuleAdmin(admin.ModelAdmin):
    list_display = ("name", "key", "is_enabled", "disabled_message", "updated_at")
    list_editable = ("is_enabled", "disabled_message")
    list_display_links = ("name",)
    list_filter = ("is_enabled",)
    search_fields = ("name", "key", "description")
    ordering = ("order", "name")
    readonly_fields = ("key", "name", "description", "updated_at")
    fields = ("key", "name", "description", "is_enabled", "disabled_message", "updated_at")
    actions = ("enable_modules", "disable_modules")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Enable selected sections")
    def enable_modules(self, request, queryset):
        updated = 0
        for module in queryset:
            module.is_enabled = True
            module.save(update_fields=["is_enabled", "updated_at"])
            updated += 1
        self.message_user(request, f"{updated} section(s) enabled.", messages.SUCCESS)

    @admin.action(description="Disable selected sections")
    def disable_modules(self, request, queryset):
        updated = 0
        for module in queryset:
            module.is_enabled = False
            module.save(update_fields=["is_enabled", "updated_at"])
            updated += 1
        self.message_user(request, f"{updated} section(s) disabled.", messages.SUCCESS)
