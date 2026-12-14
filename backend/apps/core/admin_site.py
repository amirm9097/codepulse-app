from django.contrib.admin import AdminSite
from django.core.cache import cache
from django.http import HttpResponse

# Password guessing protection for the admin sign-in page.
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 15 * 60


def client_ip(request):
    return (request.META.get("REMOTE_ADDR") or "unknown").strip()


class SecureAdminSite(AdminSite):
    """Admin site for one owner: superusers only, with lockout on failed sign-ins."""

    site_header = "CODEPULSE Control Center"
    site_title = "CODEPULSE"
    index_title = "Accounts and data"

    def has_permission(self, request):
        user = request.user
        # Staff alone is not enough. Only a superuser may open the control center.
        return bool(user.is_active and user.is_staff and user.is_superuser)

    def login(self, request, extra_context=None):
        key = f"admin-login-fail:{client_ip(request)}"
        if request.method == "POST" and cache.get(key, 0) >= MAX_FAILED_ATTEMPTS:
            return HttpResponse(
                "Too many failed sign-in attempts. Wait 15 minutes and try again.",
                status=429,
                content_type="text/plain",
            )
        response = super().login(request, extra_context)
        if request.method == "POST":
            if response.status_code == 302:
                cache.delete(key)
            else:
                cache.set(key, cache.get(key, 0) + 1, LOCKOUT_SECONDS)
        return response
