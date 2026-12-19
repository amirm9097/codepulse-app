from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import status as http
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from apps.integrations.models import PlatformAccount

from . import battles as battle_service
from . import teams as team_service
from . import tournaments as tournament_service
from .judging import JudgingError, verified_handle
from .leaderboard import leaderboard, team_leaderboard
from .models import (
    Battle, CompetitionSetting, MatchmakingTicket, Team, TeamCompetition, TeamInvitation, TeamMembership,
    TeamRegistration, Tournament, TournamentMatch, Trophy,
)
from .serializers import (
    BattleSerializer, OpponentSerializer, TeamCompetitionSerializer, TeamInvitationSerializer,
    TeamSerializer, TournamentMatchSerializer, TournamentSerializer, TrophySerializer,
)
from .ratings import profile_for


def _aware(value):
    if not value:
        raise ValueError("A date and time are required.")
    moment = parse_datetime(value) if isinstance(value, str) else value
    if moment is None:
        raise ValueError("Use an ISO date and time.")
    if timezone.is_naive(moment):
        moment = timezone.make_aware(moment)
    return moment


def _is_staff(request):
    return bool(request.user and request.user.is_staff)


class JudgingThrottle(SimpleRateThrottle):
    """Limit calls that make the server fetch Codeforces submission history."""

    rate = "120/hour"

    def get_cache_key(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return None
        return f"judging-throttle:{request.user.pk}"


def _throttles_for_verify(view):
    if view.request.method == "POST" and view.kwargs.get("action") == "verify":
        return [JudgingThrottle()]
    return [throttle() for throttle in view.throttle_classes]


class BattleListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = (
            Battle.objects.filter(Q(player1=request.user) | Q(player2=request.user))
            .select_related("player1", "player2", "player1__profile", "player2__profile")
            .order_by("-created_at")[:40]
        )
        data = BattleSerializer(rows, many=True).data
        return Response({
            "battles": data,
            "competitive": {
                "rating": profile_for(request.user).rating,
                "wins": profile_for(request.user).wins,
                "losses": profile_for(request.user).losses,
                "draws": profile_for(request.user).draws,
            },
            "verified": bool(verified_handle(request.user)),
        })

    def post(self, request):
        opponent_id = request.data.get("opponent_id")
        if not opponent_id:
            return Response({"detail": "Choose an opponent."}, status=http.HTTP_400_BAD_REQUEST)
        from django.contrib.auth import get_user_model

        User = get_user_model()
        opponent = get_object_or_404(User, pk=opponent_id, is_active=True)
        try:
            battle = battle_service.create_invite(request.user, opponent)
        except battle_service.BattleError as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        battle = Battle.objects.select_related("player1", "player2", "player1__profile", "player2__profile").get(pk=battle.pk)
        return Response(BattleSerializer(battle).data, status=http.HTTP_201_CREATED)


class BattleOpponentsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from django.contrib.auth import get_user_model

        User = get_user_model()
        accounts = PlatformAccount.objects.filter(
            platform=PlatformAccount.Platform.CODEFORCES
        ).exclude(user=request.user).select_related("user", "user__profile")
        active_ids = set(
            Battle.objects.filter(status__in=battle_service.ACTIVE_STATUSES)
            .values_list("player1_id", flat=True)
        ) | set(
            Battle.objects.filter(status__in=battle_service.ACTIVE_STATUSES)
            .values_list("player2_id", flat=True)
        )
        rows = []
        for account in accounts:
            if not account.is_verified:
                continue
            user = account.user
            if not user.is_active:
                continue
            profile = getattr(user, "profile", None)
            if profile and not profile.privacy_show_profile:
                continue
            rows.append({
                "id": user.pk,
                "display_name": (profile.display_name if profile and profile.display_name else user.username),
                "competitive_rating": profile_for(user).rating,
                "verified": True,
                "in_battle": user.pk in active_ids,
            })
        rows.sort(key=lambda row: (row["in_battle"], -row["competitive_rating"]))
        return Response(OpponentSerializer(rows, many=True).data)


class BattleDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        battle = get_object_or_404(
            Battle.objects.select_related("player1", "player2", "player1__profile", "player2__profile"), pk=pk
        )
        if request.user.pk not in (battle.player1_id, battle.player2_id):
            return Response({"detail": "You are not part of this battle."}, status=http.HTTP_403_FORBIDDEN)
        return Response(BattleSerializer(battle).data)


class BattleActionView(APIView):
    permission_classes = [IsAuthenticated]

    def get_throttles(self):
        return _throttles_for_verify(self)

    def post(self, request, pk, action):
        battle = get_object_or_404(Battle, pk=pk)
        if request.user.pk not in (battle.player1_id, battle.player2_id):
            return Response({"detail": "You are not part of this battle."}, status=http.HTTP_403_FORBIDDEN)
        try:
            if action == "accept":
                battle = battle_service.accept(request.user, battle)
            elif action == "decline":
                battle = battle_service.decline(request.user, battle)
            elif action == "cancel":
                battle = battle_service.cancel(request.user, battle)
            elif action == "ready":
                battle = battle_service.ready(request.user, battle)
            elif action == "verify":
                battle = battle_service.resolve(battle)
            elif action == "forfeit":
                battle = battle_service.forfeit(request.user, battle)
            else:
                return Response({"detail": "Unknown action."}, status=http.HTTP_400_BAD_REQUEST)
        except battle_service.BattleError as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        except JudgingError as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_502_BAD_GATEWAY)
        battle = Battle.objects.select_related("player1", "player2", "player1__profile", "player2__profile").get(pk=battle.pk)
        return Response(BattleSerializer(battle).data)


class MatchmakingView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        ticket = MatchmakingTicket.objects.filter(
            user=request.user, status=MatchmakingTicket.Status.WAITING
        ).first()
        return Response({
            "waiting": bool(ticket),
            "enabled": CompetitionSetting.load().random_battles_enabled,
            "ticket_created_at": ticket.created_at if ticket else None,
            "queued_players": MatchmakingTicket.objects.filter(
                status=MatchmakingTicket.Status.WAITING
            ).count(),
        })

    def post(self, request):
        try:
            result = battle_service.join_queue(request.user)
        except battle_service.BattleError as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        except JudgingError as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_502_BAD_GATEWAY)
        battle = result.get("battle")
        return Response({
            "status": result["status"],
            "battle": BattleSerializer(battle).data if battle else None,
        })

    def delete(self, request):
        removed = battle_service.leave_queue(request.user)
        return Response({"cancelled": removed})


class TournamentListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = Tournament.objects.exclude(status=Tournament.Status.DRAFT).order_by("-starts_at")
        return Response({"tournaments": TournamentSerializer(
            rows, many=True, context={"request": request}
        ).data})

    def post(self, request):
        if not _is_staff(request):
            return Response({"detail": "Only staff can create tournaments."}, status=http.HTTP_403_FORBIDDEN)
        name = (request.data.get("name") or "").strip()
        if len(name) < 3:
            return Response({"detail": "Enter a tournament name."}, status=http.HTTP_400_BAD_REQUEST)
        try:
            registration_deadline = _aware(request.data.get("registration_deadline"))
            starts_at = _aware(request.data.get("starts_at"))
            qualifiers = int(request.data.get("qualifiers") or 4)
            rounds = int(request.data.get("qualification_rounds") or 3)
        except (TypeError, ValueError) as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        if qualifiers not in (2, 4, 8):
            return Response({"detail": "qualifiers must be 2, 4, or 8."}, status=http.HTTP_400_BAD_REQUEST)
        if starts_at < registration_deadline:
            return Response(
                {"detail": "The start time must be after the registration deadline."},
                status=http.HTTP_400_BAD_REQUEST,
            )
        tournament = Tournament.objects.create(
            name=name[:140],
            slug=Tournament.make_slug(name),
            description=(request.data.get("description") or "")[:2000],
            status=Tournament.Status.REGISTRATION,
            max_players=max(4, min(int(request.data.get("max_players") or 32), 64)),
            qualification_rounds=max(1, min(rounds, 5)),
            qualifiers=qualifiers,
            round_minutes=max(15, min(int(request.data.get("round_minutes") or 45), 120)),
            registration_deadline=registration_deadline,
            starts_at=starts_at,
            created_by=request.user,
        )
        return Response(
            TournamentSerializer(tournament, context={"request": request}).data,
            status=http.HTTP_201_CREATED,
        )


class TournamentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        queryset = Tournament.objects.all()
        if not _is_staff(request):
            queryset = queryset.exclude(status=Tournament.Status.DRAFT)
        tournament = get_object_or_404(queryset, slug=slug)
        registration = tournament.registrations.filter(user=request.user).first()
        matches = tournament.matches.select_related("player1", "player2", "player1__profile", "player2__profile")
        return Response({
            "tournament": TournamentSerializer(tournament, context={"request": request}).data,
            "standings": tournament_service.standings(tournament),
            "matches": TournamentMatchSerializer(matches, many=True).data,
            "my_registration": {
                "status": registration.status,
                "points": registration.points,
                "wins": registration.wins,
                "losses": registration.losses,
                "draws": registration.draws,
                "seed": registration.seed,
                "final_rank": registration.final_rank,
                "rating_delta": registration.rating_delta,
            } if registration else None,
            "trophies": TrophySerializer(tournament.trophies.all(), many=True).data,
        })


class TournamentActionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, slug, action):
        tournament = get_object_or_404(Tournament, slug=slug)
        try:
            if action == "register":
                registration = tournament_service.register(tournament, request.user)
                return Response({"status": registration.status})
            if action == "withdraw":
                tournament_service.withdraw(tournament, request.user)
                return Response({"status": "withdrawn"})
            if action == "start":
                if not _is_staff(request):
                    return Response({"detail": "Only staff can start a tournament."}, status=http.HTTP_403_FORBIDDEN)
                tournament_service.start_qualification(tournament)
                return Response({"status": tournament.status})
            if action == "close-round":
                if not _is_staff(request):
                    return Response({"detail": "Only staff can close a round."}, status=http.HTTP_403_FORBIDDEN)
                tournament_service.close_round(tournament)
                return Response({
                    "status": tournament.status,
                    "current_round": tournament.current_round,
                    "standings": tournament_service.standings(tournament),
                })
        except tournament_service.TournamentError as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        return Response({"detail": "Unknown action."}, status=http.HTTP_400_BAD_REQUEST)


class TournamentMatchVerifyView(APIView):
    permission_classes = [IsAuthenticated]

    def get_throttles(self):
        return [JudgingThrottle()]

    def post(self, request, slug, match_id):
        match = get_object_or_404(
            TournamentMatch.objects.select_related("tournament", "player1", "player2"),
            pk=match_id, tournament__slug=slug,
        )
        if not _is_staff(request) and request.user.pk not in (match.player1_id, match.player2_id):
            return Response({"detail": "You cannot verify this match."}, status=http.HTTP_403_FORBIDDEN)
        try:
            match = tournament_service.resolve_match(match)
        except (tournament_service.TournamentError, JudgingError) as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_502_BAD_GATEWAY)
        return Response(TournamentMatchSerializer(match).data)


class TrophyListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = Trophy.objects.filter(user=request.user).select_related("tournament")
        return Response({
            "trophies": TrophySerializer(rows, many=True).data,
            "points": sum(row.points for row in rows),
        })


class LeaderboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        kind = request.query_params.get("kind") or "global"
        if kind == "teams":
            return Response(team_leaderboard())
        try:
            return Response(leaderboard(request.user, kind, request=request))
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)


class TeamListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        my_membership = team_service.membership(request.user)
        rows = Team.objects.filter(Q(visibility=Team.Visibility.PUBLIC) | Q(memberships__user=request.user)).distinct()
        pending = TeamInvitation.objects.filter(
            invited_user=request.user, status=TeamInvitation.Status.PENDING
        ).select_related("team", "invited_by", "invited_by__profile")
        return Response({
            "teams": TeamSerializer(rows, many=True, context={"request": request}).data,
            "my_team": my_membership.team.slug if my_membership else None,
            "invitations": TeamInvitationSerializer(pending, many=True).data,
        })

    def post(self, request):
        try:
            team = team_service.create_team(
                request.user,
                request.data.get("name"),
                request.data.get("description") or "",
                request.data.get("visibility") or Team.Visibility.PUBLIC,
                request.data.get("avatar_url") or "",
            )
        except team_service.TeamError as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        team = Team.objects.prefetch_related("memberships__user").get(pk=team.pk)
        return Response(TeamSerializer(team, context={"request": request}).data, status=http.HTTP_201_CREATED)


class TeamCandidatesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        User = get_user_model()
        free = User.objects.filter(is_active=True).exclude(
            pk__in=TeamMembership.objects.values_list("user_id", flat=True)
        ).select_related("profile")[:30]
        return Response([
            {
                "id": user.pk,
                "display_name": (
                    user.profile.display_name if hasattr(user, "profile") and user.profile.display_name
                    else user.username
                ),
            }
            for user in free
        ])


class TeamDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        team = get_object_or_404(Team.objects.prefetch_related("memberships__user"), slug=slug)
        is_member = team.memberships.filter(user=request.user).exists()
        if team.visibility != Team.Visibility.PUBLIC and not is_member:
            return Response(
                {"detail": "This team is invite-only. Join with its code or ask for an invitation."},
                status=http.HTTP_403_FORBIDDEN,
            )
        competitions = TeamCompetition.objects.filter(
            registrations__team=team
        ).distinct().order_by("-starts_at")[:10]
        return Response({
            "team": TeamSerializer(team, context={"request": request}).data,
            "competitions": TeamCompetitionSerializer(competitions, many=True, context={"request": request}).data,
        })

    def patch(self, request, slug):
        team = get_object_or_404(Team, slug=slug)
        try:
            team_service.update_team(
                request.user, team,
                name=request.data.get("name"),
                description=request.data.get("description"),
                visibility=request.data.get("visibility"),
                avatar_url=request.data.get("avatar_url"),
            )
        except team_service.TeamError as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        return Response(TeamSerializer(team, context={"request": request}).data)

    def delete(self, request, slug):
        team = get_object_or_404(Team, slug=slug)
        try:
            team_service.delete_team(request.user, team)
        except team_service.TeamError as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        return Response(status=http.HTTP_204_NO_CONTENT)


class TeamActionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, slug, action):
        team = get_object_or_404(Team, slug=slug)
        try:
            if action == "invite":
                invited = get_object_or_404(get_user_model(), pk=request.data.get("user_id"))
                team_service.invite(team, request.user, invited)
                return Response({"status": "pending"})
            if action == "leave":
                team_service.leave(request.user)
                return Response({"status": "left"})
            if action == "transfer":
                new_owner = get_object_or_404(get_user_model(), pk=request.data.get("user_id"))
                team_service.transfer_ownership(request.user, team, new_owner)
                return Response({"status": "transferred"})
            if action == "join":
                team_service.join_team(request.user, team)
                return Response({"status": "joined"})
            if action == "regenerate_code":
                team = team_service.regenerate_join_code(request.user, team)
                return Response(TeamSerializer(team, context={"request": request}).data)
            if action == "challenge":
                own_team = team_service.manager_team(request.user)
                if not own_team:
                    return Response({"detail": "You do not manage a team."}, status=http.HTTP_403_FORBIDDEN)
                opponent = get_object_or_404(Team, slug=request.data.get("opponent_slug"))
                competition = team_service.challenge(
                    request.user,
                    own_team.team,
                    opponent,
                    (request.data.get("name") or f"{own_team.team.name} vs {opponent.name}")[:140],
                    request.data.get("description") or "",
                )
                return Response(TeamCompetitionSerializer(competition, context={"request": request}).data, status=201)
        except team_service.TeamError as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        return Response({"detail": "Unknown action."}, status=http.HTTP_400_BAD_REQUEST)


class TeamJoinByCodeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            team = team_service.join_by_code(request.user, request.data.get("code"))
        except team_service.TeamError as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        team = Team.objects.prefetch_related("memberships__user").get(pk=team.pk)
        return Response(TeamSerializer(team, context={"request": request}).data, status=http.HTTP_201_CREATED)


class TeamMemberView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, slug, user_id):
        team = get_object_or_404(Team, slug=slug)
        member = get_object_or_404(get_user_model(), pk=user_id)
        try:
            row = team_service.set_role(request.user, team, member, request.data.get("role"))
        except team_service.TeamError as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        return Response({"user_id": row.user_id, "role": row.role})

    def delete(self, request, slug, user_id):
        team = get_object_or_404(Team, slug=slug)
        member = get_object_or_404(get_user_model(), pk=user_id)
        try:
            team_service.remove_member(request.user, team, member)
        except team_service.TeamError as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        return Response({"status": "removed"})


class TeamInvitationActionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, action):
        if action not in ("accept", "decline"):
            return Response({"detail": "Unknown action."}, status=http.HTTP_400_BAD_REQUEST)
        try:
            invitation = team_service.respond(request.user, pk, action == "accept")
        except team_service.TeamError as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        return Response(TeamInvitationSerializer(invitation).data)


class TeamCompetitionListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = TeamCompetition.objects.exclude(status=TeamCompetition.Status.CANCELLED).order_by("-starts_at")[:30]
        return Response({"competitions": TeamCompetitionSerializer(
            rows, many=True, context={"request": request}
        ).data})

    def post(self, request):
        if not _is_staff(request):
            return Response({"detail": "Only staff can create team competitions."}, status=http.HTTP_403_FORBIDDEN)
        try:
            starts_at = _aware(request.data.get("starts_at"))
            ends_at = _aware(request.data.get("ends_at"))
            competition = team_service.create_competition(
                request.user,
                name=request.data.get("name") or "Team competition",
                description=request.data.get("description") or "",
                starts_at=starts_at,
                ends_at=ends_at,
                max_teams=int(request.data.get("max_teams") or 16),
            )
        except (team_service.TeamError, ValueError, TypeError) as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        return Response(
            TeamCompetitionSerializer(competition, context={"request": request}).data,
            status=http.HTTP_201_CREATED,
        )


class TeamCompetitionDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        competition = get_object_or_404(TeamCompetition, slug=slug)
        return Response({
            "competition": TeamCompetitionSerializer(competition, context={"request": request}).data,
            "scoreboard": team_service.scoreboard(competition),
            "registered": list(
                competition.registrations.filter(status=TeamRegistration.Status.REGISTERED)
                .values("team_id", "team__name", "team__slug")
            ),
        })


class TeamCompetitionActionView(APIView):
    permission_classes = [IsAuthenticated]

    def get_throttles(self):
        return _throttles_for_verify(self)

    def post(self, request, slug, action):
        competition = get_object_or_404(TeamCompetition, slug=slug)
        try:
            if action == "register":
                team = team_service.team_for(request.user)
                if not team:
                    return Response({"detail": "Join a team first."}, status=http.HTTP_400_BAD_REQUEST)
                team_service.register(request.user, competition, team)
                return Response({"status": "registered"})
            if action == "accept":
                team_service.accept_challenge(request.user, competition)
                return Response({"status": "accepted"})
            if action == "start":
                if not _is_staff(request):
                    return Response({"detail": "Only staff can start a competition."}, status=http.HTTP_403_FORBIDDEN)
                team_service.start_competition(competition)
                return Response({"status": competition.status})
            if action == "verify":
                if not _is_staff(request):
                    is_participant = TeamRegistration.objects.filter(
                        competition=competition,
                        status=TeamRegistration.Status.REGISTERED,
                        team__memberships__user=request.user,
                    ).exists()
                    if not is_participant:
                        return Response(
                            {"detail": "Only staff or registered teams can verify this competition."},
                            status=http.HTTP_403_FORBIDDEN,
                        )
                created = team_service.verify_submissions(competition)
                return Response({"verified": created, "scoreboard": team_service.scoreboard(competition)})
            if action == "finish":
                if not _is_staff(request):
                    return Response({"detail": "Only staff can finish a competition."}, status=http.HTTP_403_FORBIDDEN)
                rows = team_service.finish_competition(competition)
                return Response({"status": "finished", "scoreboard": rows})
        except (team_service.TeamError, JudgingError) as exc:
            return Response({"detail": str(exc)}, status=http.HTTP_400_BAD_REQUEST)
        return Response({"detail": "Unknown action."}, status=http.HTTP_400_BAD_REQUEST)
