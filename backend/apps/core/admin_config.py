from django.contrib.admin.apps import AdminConfig


class CodepulseAdminConfig(AdminConfig):
    """Loads the private, superuser-only admin site."""

    default_site = "apps.core.admin_site.SecureAdminSite"
