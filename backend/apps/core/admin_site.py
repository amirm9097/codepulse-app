from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin import AdminSite
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path

from apps.competition import tournaments as tournament_service
from apps.competition.battles import eligible_verified_users
from apps.competition.judging import JudgingError

from .admin_forms import CreateAdminForm, CustomEmailForm, RandomCompetitionForm

# Password guessing protection for the admin sign-in page.
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 15 * 60


def client_ip(request):
    return (request.META.get("REMOTE_ADDR") or "unknown").strip()


def _verified_user_ids():
    from apps.integrations.models import PlatformAccount

    return {
        account.user_id
        for account in PlatformAccount.objects.filter(platform=PlatformAccount.Platform.CODEFORCES)
        if account.is_verified
    }


class SecureAdminSite(AdminSite):
    """Control center for the owner and admins, with lockout on failed sign-ins."""

    site_header = "CODEPULSE Control Center"
    site_title = "CODEPULSE"
    index_title = "Overview"

    def has_permission(self, request):
        user = request.user
        # Staff alone is not enough. Only the owner and admins may open the control center.
        return bool(
            user.is_active
            and user.is_staff
            and user.is_superuser
            and getattr(user, "role", "") in {"owner", "admin"}
        )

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

    def get_urls(self):
        custom_urls = [
            path(
                "codepulse/email/",
                self.admin_view(self.custom_email_view),
                name="codepulse_email",
            ),
            path(
                "codepulse/random-competition/",
                self.admin_view(self.random_competition_view),
                name="codepulse_random_competition",
            ),
            path(
                "codepulse/create-admin/",
                self.admin_view(self.create_admin_view),
                name="codepulse_create_admin",
            ),
        ]
        return custom_urls + super().get_urls()

    def index(self, request, extra_context=None):
        from apps.accounts.models import User
        from apps.competition.models import Battle, Team, TeamCompetition, Tournament
        from apps.contests.models import ProblemBankEntry
        from apps.groups.models import Group
        from apps.integrations.models import VerificationChallenge
        from apps.notifications.models import Notification

        verified_ids = _verified_user_ids()
        stats = {
            "users": User.objects.count(),
            "active_users": User.objects.filter(is_active=True).count(),
            "verified_users": User.objects.filter(pk__in=verified_ids, is_active=True).count(),
            "banned_users": User.objects.filter(is_active=False).count(),
            "staff_users": User.objects.filter(is_staff=True, is_active=True).count(),
            "groups": Group.objects.count(),
            "teams": Team.objects.count(),
            "running_battles": Battle.objects.filter(status=Battle.Status.RUNNING).count(),
            "active_tournaments": Tournament.objects.exclude(
                status__in=[Tournament.Status.FINISHED, Tournament.Status.CANCELLED]
            ).count(),
            "active_team_competitions": TeamCompetition.objects.filter(
                status__in=[TeamCompetition.Status.REGISTRATION, TeamCompetition.Status.RUNNING]
            ).count(),
            "pending_challenges": VerificationChallenge.objects.filter(
                state=VerificationChallenge.State.PENDING
            ).count(),
            "problem_bank": ProblemBankEntry.objects.filter(is_active=True).count(),
            "unread_notifications": Notification.objects.filter(is_read=False).count(),
        }
        context = {**(extra_context or {}), "cp_stats": stats}
        return super().index(request, extra_context=context)

    def _context(self, request, title, form, **extra):
        context = {
            **self.each_context(request),
            "title": title,
            "form": form,
        }
        context.update(extra)
        return context

    def custom_email_view(self, request):
        from apps.notifications.models import Notification

        form = CustomEmailForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            users = form.get_users()
            if not users:
                messages.error(request, "No active users match these recipients.")
                return redirect("admin:codepulse_email")
            channels = set(form.cleaned_data["channels"])
            subject = form.cleaned_data["subject"]
            message = form.cleaned_data["message"]
            sent = failed = 0
            if "email" in channels:
                for user in users:
                    try:
                        send_mail(
                            subject,
                            message,
                            settings.DEFAULT_FROM_EMAIL,
                            [user.email],
                            fail_silently=False,
                        )
                        sent += 1
                    except Exception:  # noqa: BLE001 - report a count, never log credentials
                        failed += 1
            notified = 0
            if "notification" in channels:
                Notification.objects.bulk_create([
                    Notification(
                        user=user,
                        kind=Notification.Kind.SYSTEM,
                        title=subject[:180],
                        message=message,
                    )
                    for user in users
                ])
                notified = len(users)
            summary = f"Email sent: {sent}. Email failed: {failed}. In-app notifications created: {notified}."
            if failed:
                messages.warning(request, summary)
            else:
                messages.success(request, summary)
            return redirect("admin:codepulse_email")
        return render(
            request,
            "admin/codepulse/custom_email.html",
            self._context(request, "Send email and notification", form),
        )

    def create_admin_view(self, request):
        from apps.accounts.models import User

        if getattr(request.user, "role", "") != User.Role.OWNER:
            raise PermissionDenied("Only the owner can create admin accounts.")
        form = CreateAdminForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            account = form.save()
            messages.success(request, f"Admin account created: {account.email}.")
            return redirect("admin:codepulse_create_admin")
        admins = sorted(
            User.objects.filter(role__in=[User.Role.OWNER, User.Role.ADMIN], is_active=True),
            key=lambda member: (0 if member.is_owner else 1, member.email),
        )
        return render(
            request,
            "admin/codepulse/create_admin.html",
            self._context(request, "Create admin", form, cp_admins=admins),
        )

    def random_competition_view(self, request):
        from apps.competition.models import Tournament

        if request.method == "POST" and request.POST.get("action") == "close_round":
            tournament = get_object_or_404(
                Tournament,
                pk=request.POST.get("tournament_id"),
                format=Tournament.Format.RANKED,
            )
            try:
                tournament_service.close_round(tournament)
            except tournament_service.TournamentError as exc:
                messages.error(request, str(exc))
            except JudgingError as exc:
                messages.error(request, str(exc))
            else:
                tournament.refresh_from_db()
                if tournament.status == Tournament.Status.FINISHED:
                    messages.success(
                        request,
                        "Ranked competition finished. Every player got a rating change by final rank.",
                    )
                else:
                    messages.success(
                        request,
                        f"Round closed. Round {tournament.current_round} is ready.",
                    )
            return redirect("admin:codepulse_random_competition")

        form = RandomCompetitionForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            try:
                tournament = tournament_service.create_random_competition(
                    created_by=request.user,
                    format=form.cleaned_data["format"],
                    player_count=form.cleaned_data.get("player_count"),
                    rounds=form.cleaned_data.get("rounds") or 3,
                    round_minutes=form.cleaned_data.get("round_minutes") or 45,
                    players=form.cleaned_data.get("players") or None,
                )
            except tournament_service.TournamentError as exc:
                messages.error(request, str(exc))
            except JudgingError as exc:
                messages.error(request, str(exc))
            else:
                messages.success(request, f"Random competition started: {tournament.name}.")
                return redirect("admin:competition_tournament_change", tournament.pk)

        recent = list(
            Tournament.objects.filter(
                format__in=[Tournament.Format.ELIMINATION, Tournament.Format.RANKED]
            ).order_by("-created_at")[:8]
        )
        return render(
            request,
            "admin/codepulse/random_competition.html",
            self._context(
                request,
                "Start random competition",
                form,
                eligible_players=len(eligible_verified_users()),
                recent_competitions=recent,
            ),
        )
