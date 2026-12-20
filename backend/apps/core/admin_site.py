from functools import wraps

from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin import AdminSite
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse

from apps.competition import tournaments as tournament_service
from apps.competition.battles import eligible_verified_users
from apps.competition.history import (
    HistoryError,
    delete_all_player_history,
    delete_player_battle_history,
    delete_player_contest_history,
    delete_player_team_history,
    delete_player_tournament_history,
    player_history_counts,
)
from apps.competition.judging import JudgingError

from .admin_forms import CompetitionEditForm, CreateAdminForm, CustomEmailForm, RandomCompetitionForm
from .admin_sections import (
    ALWAYS_ALLOWED_PATHS,
    CUSTOM_PATH_SECTIONS,
    MODEL_SECTIONS,
    OWNER_ONLY_PATHS,
    SECTION_DEFS,
    sections_for_user,
)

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

    def _relative_path(self, request):
        root = f"/{settings.ADMIN_URL_PATH.strip('/') or 'admin'}/"
        path = request.path
        if path.startswith(root):
            return path[len(root):].strip("/")
        return ""

    def user_can_access_path(self, request):
        """Check the URL itself, so direct links cannot skip hidden menu items."""
        if not self.has_permission(request):
            return False
        user = request.user
        if getattr(user, "role", "") == "owner":
            return True
        sections = set(sections_for_user(user))
        relative = self._relative_path(request)
        if relative in ALWAYS_ALLOWED_PATHS:
            return True
        if relative.startswith("autocomplete"):
            app_label = request.GET.get("app_label", "")
            model_name = request.GET.get("model_name", "")
            return MODEL_SECTIONS.get(f"{app_label}.{model_name}") in sections
        for prefix, section in CUSTOM_PATH_SECTIONS.items():
            if relative == prefix or relative.startswith(f"{prefix}/"):
                return section in sections
        for prefix in OWNER_ONLY_PATHS:
            if relative == prefix or relative.startswith(f"{prefix}/"):
                return False
        parts = relative.split("/") if relative else []
        if len(parts) >= 2:
            section = MODEL_SECTIONS.get(f"{parts[0]}.{parts[1]}")
            return section in sections
        return False

    def admin_view(self, view, cacheable=False):
        wrapped = super().admin_view(view, cacheable)

        @wraps(view)
        def guarded(request, *args, **kwargs):
            if self.has_permission(request) and not self.user_can_access_path(request):
                raise PermissionDenied("You do not have access to this part of the control center.")
            return wrapped(request, *args, **kwargs)

        return guarded

    def each_context(self, request):
        context = super().each_context(request)
        permitted = self.has_permission(request)
        context["cp_sections"] = sections_for_user(request.user) if permitted else []
        context["cp_section_defs"] = SECTION_DEFS
        return context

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
            path(
                "codepulse/admin-access/",
                self.admin_view(self.admin_access_view),
                name="codepulse_admin_access",
            ),
            path(
                "codepulse/competition-history/",
                self.admin_view(self.competition_history_view),
                name="codepulse_competition_history",
            ),
            path(
                "codepulse/competition-history/<int:pk>/edit/",
                self.admin_view(self.competition_edit_view),
                name="codepulse_competition_edit",
            ),
            path(
                "codepulse/player-history/",
                self.admin_view(self.player_history_view),
                name="codepulse_player_history",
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
            "admins": User.objects.filter(role=User.Role.ADMIN, is_active=True).count(),
            "groups": Group.objects.count(),
            "teams": Team.objects.count(),
            "running_battles": Battle.objects.filter(status=Battle.Status.RUNNING).count(),
            "active_tournaments": Tournament.objects.exclude(
                status__in=[Tournament.Status.FINISHED, Tournament.Status.CANCELLED]
            ).count(),
            "finished_tournaments": Tournament.objects.filter(
                status=Tournament.Status.FINISHED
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
        total_users = stats["users"]
        user_mix_rows = [
            {
                "key": "verified",
                "label": "Verified",
                "count": stats["verified_users"],
                "pct": round(stats["verified_users"] * 100 / total_users) if total_users else 0,
                "tone": "success",
            },
            {
                "key": "unverified",
                "label": "Unverified",
                "count": max(stats["active_users"] - stats["verified_users"], 0),
                "pct": round(
                    max(stats["active_users"] - stats["verified_users"], 0) * 100 / total_users
                ) if total_users else 0,
                "tone": "info",
            },
            {
                "key": "banned",
                "label": "Banned",
                "count": stats["banned_users"],
                "pct": round(stats["banned_users"] * 100 / total_users) if total_users else 0,
                "tone": "danger",
            },
        ]
        status_counts = dict(
            Tournament.objects.values_list("status").annotate(total=Count("id"))
        )
        tone_by_status = {
            Tournament.Status.DRAFT: "neutral",
            Tournament.Status.REGISTRATION: "info",
            Tournament.Status.QUALIFICATION: "warning",
            Tournament.Status.KNOCKOUT: "violet",
            Tournament.Status.FINISHED: "success",
            Tournament.Status.CANCELLED: "danger",
        }
        total_tournaments = sum(status_counts.values())
        tournament_chart_rows = [
            {
                "key": value,
                "label": label,
                "count": status_counts.get(value, 0),
                "pct": round(status_counts.get(value, 0) * 100 / total_tournaments)
                if total_tournaments else 0,
                "tone": tone_by_status.get(value, "neutral"),
            }
            for value, label in Tournament.Status.choices
        ]
        charts = {
            "users": {"rows": user_mix_rows, "total": total_users},
            "tournaments": {
                "rows": tournament_chart_rows,
                "total": total_tournaments,
                "max": max((row["count"] for row in tournament_chart_rows), default=0),
            },
        }
        context = {
            **(extra_context or {}),
            "cp_stats": stats,
            "cp_charts": charts,
        }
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

    def admin_access_view(self, request):
        from apps.accounts.models import User

        if getattr(request.user, "role", "") != User.Role.OWNER:
            raise PermissionDenied("Only the owner can change admin access.")
        if request.method == "POST":
            try:
                user_id = int(request.POST.get("user_id") or "")
            except (TypeError, ValueError):
                raise Http404("Admin account not found.") from None
            target = get_object_or_404(User, pk=user_id, role=User.Role.ADMIN)
            selected = [key for key in request.POST.getlist("sections") if key in {item[0] for item in SECTION_DEFS}]
            target.admin_sections = selected
            target.save(update_fields=["admin_sections"])
            if selected:
                messages.success(
                    request,
                    f"Access saved for {target.email}: {len(selected)} section(s).",
                )
            else:
                messages.success(
                    request,
                    f"Access saved for {target.email}: dashboard only.",
                )
            return redirect("admin:codepulse_admin_access")

        admin_accounts = list(
            User.objects.filter(role=User.Role.ADMIN).order_by("email")
        )
        admin_cards = [
            {
                "user": account,
                "sections": set(account.allowed_admin_sections()),
            }
            for account in admin_accounts
        ]
        owners = list(User.objects.filter(role=User.Role.OWNER).order_by("email"))
        return render(
            request,
            "admin/codepulse/admin_access.html",
            self._context(
                request,
                "Admin access",
                None,
                admin_cards=admin_cards,
                owners=owners,
                section_defs=SECTION_DEFS,
            ),
        )

    def competition_history_view(self, request):
        from apps.competition.models import Tournament

        tournaments = (
            Tournament.objects.select_related("created_by")
            .annotate(
                participant_count=Count("registrations", distinct=True),
                match_count=Count("matches", distinct=True),
            )
            .order_by("-starts_at", "-pk")
        )
        query = (request.GET.get("q") or "").strip()
        chosen_format = request.GET.get("format") or ""
        chosen_status = request.GET.get("status") or ""
        if query:
            tournaments = tournaments.filter(
                Q(name__icontains=query) | Q(slug__icontains=query) | Q(description__icontains=query)
            )
        if chosen_format in Tournament.Format.values:
            tournaments = tournaments.filter(format=chosen_format)
        if chosen_status in Tournament.Status.values:
            tournaments = tournaments.filter(status=chosen_status)
        paginator = Paginator(tournaments, 25)
        page_obj = paginator.get_page(request.GET.get("page"))
        rows = list(page_obj.object_list)
        page_query = request.GET.copy()
        page_query.pop("page", None)
        return render(
            request,
            "admin/codepulse/competition_history.html",
            self._context(
                request,
                "Competition history",
                None,
                tournaments=rows,
                page_obj=page_obj,
                total_count=paginator.count,
                base_query=page_query.urlencode(),
                query=query,
                chosen_format=chosen_format,
                chosen_status=chosen_status,
                format_choices=Tournament.Format.choices,
                status_choices=Tournament.Status.choices,
            ),
        )

    def competition_edit_view(self, request, pk):
        from apps.competition.models import Tournament, Trophy

        tournament = get_object_or_404(Tournament, pk=pk)
        if request.method == "POST" and request.POST.get("action") == "delete":
            name = tournament.name
            tournament.delete()
            messages.success(request, f"Competition deleted: {name}.")
            return redirect("admin:codepulse_competition_history")

        form = CompetitionEditForm(request.POST or None, instance=tournament)
        if request.method == "POST" and request.POST.get("action") == "save" and form.is_valid():
            form.save()
            messages.success(request, f"Competition updated: {tournament.name}.")
            return redirect("admin:codepulse_competition_edit", pk=tournament.pk)

        standings = tournament_service.standings(tournament)
        matches = list(
            tournament.matches.select_related(
                "player1", "player2", "winner", "player1__profile", "player2__profile"
            )
        )
        registrations = list(
            tournament.registrations.select_related("user", "user__profile").order_by("-points", "id")
        )
        trophies = list(Trophy.objects.filter(tournament=tournament).select_related("user"))
        return render(
            request,
            "admin/codepulse/competition_edit.html",
            self._context(
                request,
                f"Edit competition: {tournament.name}",
                form,
                cp_tournament=tournament,
                standings=standings,
                matches=matches,
                registrations=registrations,
                trophies=trophies,
            ),
        )

    def player_history_view(self, request):
        from apps.accounts.models import User
        from apps.competition.models import Battle, TeamSubmission, TournamentRegistration, Trophy
        from apps.contests.models import Contest, RatingHistory

        if request.method == "POST":
            try:
                user_id = int(request.POST.get("user_id") or "")
            except (TypeError, ValueError):
                raise Http404("Player not found.") from None
            target = get_object_or_404(User, pk=user_id)
            if target.is_owner and not request.user.is_owner:
                raise PermissionDenied("Only the owner can delete the owner's history.")
            action = request.POST.get("action")
            try:
                if action == "battles":
                    count = delete_player_battle_history(target)
                    messages.success(request, f"{count} battle(s) deleted for {target.email}.")
                elif action == "tournaments":
                    registrations, trophies, _matches = delete_player_tournament_history(target)
                    messages.success(
                        request,
                        f"{registrations} tournament entry(ies) and {trophies} trophy(ies) deleted for {target.email}.",
                    )
                elif action == "teams":
                    count = delete_player_team_history(target)
                    messages.success(request, f"{count} team submission(s) deleted for {target.email}.")
                elif action == "contests":
                    contests, rating_points = delete_player_contest_history(target)
                    messages.success(
                        request,
                        f"{contests} contest(s) and {rating_points} rating point(s) deleted for {target.email}.",
                    )
                elif action == "all":
                    counts = delete_all_player_history(target)
                    summary = (
                        f"All competition history deleted for {target.email}: "
                        f"{counts['battles']} battle(s), {counts['registrations']} tournament entry(ies), "
                        f"{counts['trophies']} trophy(ies), {counts['team_submissions']} team submission(s), "
                        f"{counts['contests']} contest(s), {counts['rating_points']} rating point(s)."
                    )
                    messages.success(request, summary)
                else:
                    messages.error(request, "Unknown history action.")
            except HistoryError as exc:
                messages.error(request, str(exc))
            return redirect(f"{reverse('admin:codepulse_player_history')}?user={target.pk}")

        query = (request.GET.get("q") or "").strip()
        players = User.objects.select_related("profile").order_by("email")
        if query:
            players = players.filter(
                Q(email__icontains=query)
                | Q(username__icontains=query)
                | Q(profile__display_name__icontains=query)
            )
        players_paginator = Paginator(players, 25)
        players_page = players_paginator.get_page(request.GET.get("page"))
        players = list(players_page.object_list)
        players_page_query = request.GET.copy()
        players_page_query.pop("page", None)
        selected = None
        counts = None
        battles = []
        registrations = []
        trophies = []
        team_submissions = []
        contests = []
        rating_points = []
        selected_id = request.GET.get("user")
        if selected_id:
            try:
                selected_id = int(selected_id)
            except (TypeError, ValueError):
                raise Http404("Player not found.") from None
            selected = get_object_or_404(User, pk=selected_id)
            counts = player_history_counts(selected)
            battles = list(
                Battle.objects.filter(Q(player1=selected) | Q(player2=selected))
                .select_related("player1", "player2")
                .order_by("-created_at")[:20]
            )
            registrations = list(
                TournamentRegistration.objects.filter(user=selected)
                .select_related("tournament")
                .order_by("-registered_at")[:20]
            )
            trophies = list(
                Trophy.objects.filter(user=selected)
                .select_related("tournament")
                .order_by("-awarded_at")[:20]
            )
            team_submissions = list(
                TeamSubmission.objects.filter(user=selected)
                .select_related("competition", "team")
                .order_by("-accepted_at")[:20]
            )
            contests = list(Contest.objects.filter(user=selected).order_by("-start_at")[:20])
            rating_points = list(RatingHistory.objects.filter(user=selected).order_by("-recorded_at")[:10])
        return render(
            request,
            "admin/codepulse/player_history.html",
            self._context(
                request,
                "Player history",
                None,
                players=players,
                players_page=players_page,
                players_total=players_paginator.count,
                players_base_query=players_page_query.urlencode(),
                query=query,
                selected=selected,
                counts=counts,
                battles=battles,
                registrations=registrations,
                trophies=trophies,
                team_submissions=team_submissions,
                contests=contests,
                rating_points=rating_points,
            ),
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
