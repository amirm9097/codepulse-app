"""Teams, team invitations, and team competitions.

Team scores are calculated on the server from verified Codeforces submissions.
One accepted solution per team and problem is counted, even if several members
submitted the same problem.
"""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.notifications.models import Notification
from apps.notifications.services import notify

from .display import display_name
from .judging import JudgingError, accepted_at, choose_problem, verified_handle
from .models import (
    Team,
    TeamCompetition,
    TeamInvitation,
    TeamMembership,
    TeamRegistration,
    TeamSubmission,
)
from .ratings import apply_team_result

MAX_TEAM_MEMBERS = 10
TEAM_PROBLEMS = 4


class TeamError(Exception):
    pass


def membership(user):
    return TeamMembership.objects.filter(user=user).select_related("team").first()


def team_for(user):
    row = membership(user)
    return row.team if row else None


def manager_team(user, team_id=None, *, roles=(TeamMembership.Role.OWNER, TeamMembership.Role.ADMIN)):
    query = TeamMembership.objects.filter(user=user, role__in=roles).select_related("team")
    if team_id:
        query = query.filter(team_id=team_id)
    return query.first()


VISIBILITIES = (Team.Visibility.PUBLIC, Team.Visibility.INVITE, Team.Visibility.CODE)


def unique_join_code():
    from .models import new_join_code

    for _ in range(20):
        code = new_join_code()
        if not Team.objects.filter(join_code__iexact=code).exists():
            return code
    raise TeamError("Could not create a join code. Try again.")


def _normalize_visibility(value):
    if value == Team.Visibility.PRIVATE:
        return Team.Visibility.INVITE
    return value if value in VISIBILITIES else Team.Visibility.PUBLIC


def create_team(user, name, description="", visibility=Team.Visibility.PUBLIC, avatar_url=""):
    name = (name or "").strip()
    if len(name) < 3 or len(name) > 80:
        raise TeamError("Team names need 3 to 80 characters.")
    if membership(user):
        raise TeamError("Leave your current team before creating another.")
    visibility = _normalize_visibility(visibility)
    with transaction.atomic():
        team = Team.objects.create(
            name=name,
            slug=Team.make_slug(name),
            description=description[:2000],
            visibility=visibility,
            join_code=unique_join_code() if visibility == Team.Visibility.CODE else "",
            avatar_url=avatar_url,
            owner=user,
        )
        TeamMembership.objects.create(team=team, user=user, role=TeamMembership.Role.OWNER)
    return team


def update_team(actor, team, **fields):
    row = membership(actor)
    if not row or row.team_id != team.pk or row.role not in (
        TeamMembership.Role.OWNER, TeamMembership.Role.ADMIN
    ):
        raise TeamError("You cannot edit this team.")
    allowed = {"description", "visibility", "avatar_url", "name"}
    for key, value in fields.items():
        if key not in allowed or value is None:
            continue
        if key == "name":
            value = value.strip()
            if len(value) < 3 or len(value) > 80:
                raise TeamError("Team names need 3 to 80 characters.")
            team.slug = Team.make_slug(value)
        if key == "visibility":
            value = _normalize_visibility(value)
            if value == Team.Visibility.CODE and not team.join_code:
                team.join_code = unique_join_code()
        setattr(team, key, value)
    team.save()
    return team


def regenerate_join_code(actor, team):
    row = membership(actor)
    if not row or row.team_id != team.pk or row.role not in (
        TeamMembership.Role.OWNER, TeamMembership.Role.ADMIN
    ):
        raise TeamError("Only team owners and admins can change the code.")
    team.visibility = Team.Visibility.CODE
    team.join_code = unique_join_code()
    team.save(update_fields=["visibility", "join_code"])
    return team


def join_team(actor, team):
    if team.visibility != Team.Visibility.PUBLIC:
        raise TeamError("This team is not open. Ask for an invitation or use its code.")
    return _add_member(actor, team)


def join_by_code(actor, code):
    code = (code or "").strip().upper()
    if not code:
        raise TeamError("Enter a join code.")
    team = Team.objects.filter(join_code__iexact=code).first()
    if not team or team.visibility not in (Team.Visibility.CODE, Team.Visibility.PRIVATE):
        raise TeamError("This code is not valid.")
    return _add_member(actor, team)


def _add_member(user, team):
    if membership(user):
        raise TeamError("Leave your current team first.")
    if TeamMembership.objects.filter(team=team).count() >= MAX_TEAM_MEMBERS:
        raise TeamError("This team is full.")
    with transaction.atomic():
        TeamMembership.objects.create(team=team, user=user, role=TeamMembership.Role.MEMBER)
    for member in team.memberships.filter(role__in=[TeamMembership.Role.OWNER, TeamMembership.Role.ADMIN]):
        notify(
            member.user,
            "New team member",
            f"{display_name(user)} joined {team.name}.",
            kind=Notification.Kind.CONTEST,
            url=f"/teams",
        )
    return team


def invite(team, actor, invited_user):
    row = membership(actor)
    if not row or row.team_id != team.pk or row.role not in (
        TeamMembership.Role.OWNER, TeamMembership.Role.ADMIN
    ):
        raise TeamError("Only team owners and admins can invite players.")
    if invited_user.pk == actor.pk:
        raise TeamError("You are already in this team.")
    if TeamMembership.objects.filter(team=team).count() >= MAX_TEAM_MEMBERS:
        raise TeamError("This team is full.")
    if membership(invited_user):
        raise TeamError("This player is already in a team.")
    invitation, created = TeamInvitation.objects.get_or_create(
        team=team,
        invited_user=invited_user,
        status=TeamInvitation.Status.PENDING,
        defaults={
            "invited_by": actor,
            "expires_at": timezone.now() + timedelta(days=7),
        },
    )
    if not created:
        raise TeamError("An invitation is already pending for this player.")
    notify(
        invited_user,
        "Team invitation",
        f"You were invited to join {team.name}.",
        kind=Notification.Kind.CONTEST,
        url="/teams",
    )
    return invitation


def respond(user, invitation_id, accept):
    with transaction.atomic():
        invitation = (
            TeamInvitation.objects.select_for_update()
            .filter(pk=invitation_id, invited_user=user)
            .first()
        )
        if not invitation:
            raise TeamError("Invitation not found.")
        if invitation.status != TeamInvitation.Status.PENDING:
            raise TeamError("This invitation is no longer pending.")
        if invitation.expires_at <= timezone.now():
            invitation.status = TeamInvitation.Status.EXPIRED
            invitation.save(update_fields=["status"])
            raise TeamError("This invitation expired.")
        if not accept:
            invitation.status = TeamInvitation.Status.DECLINED
            invitation.save(update_fields=["status"])
            return invitation
        if membership(user):
            raise TeamError("Leave your current team first.")
        if TeamMembership.objects.filter(team=invitation.team).count() >= MAX_TEAM_MEMBERS:
            raise TeamError("This team is full.")
        TeamMembership.objects.create(
            team=invitation.team, user=user, role=TeamMembership.Role.MEMBER
        )
        invitation.status = TeamInvitation.Status.ACCEPTED
        invitation.save(update_fields=["status"])
    notify(
        invitation.invited_by,
        "Team invitation accepted",
        f"{display_name(user)} joined {invitation.team.name}.",
        kind=Notification.Kind.CONTEST,
        url="/teams",
    )
    return invitation


def set_role(actor, team, member_user, role):
    row = membership(actor)
    if not row or row.team_id != team.pk or row.role != TeamMembership.Role.OWNER:
        raise TeamError("Only the team owner can change roles.")
    if role not in TeamMembership.Role.values:
        raise TeamError("Unknown role.")
    if member_user.pk == team.owner_id:
        raise TeamError("The owner role cannot be changed here.")
    target = TeamMembership.objects.filter(team=team, user=member_user).first()
    if not target:
        raise TeamError("This player is not in the team.")
    target.role = role
    target.save(update_fields=["role"])
    return target


def remove_member(actor, team, member_user):
    row = membership(actor)
    if not row or row.team_id != team.pk or row.role not in (
        TeamMembership.Role.OWNER, TeamMembership.Role.ADMIN
    ):
        raise TeamError("You cannot remove this member.")
    if member_user.pk == team.owner_id:
        raise TeamError("The owner cannot be removed. Transfer ownership first.")
    if row.role == TeamMembership.Role.ADMIN and member_user.pk == actor.pk:
        raise TeamError("Ask the owner to remove you.")
    updated, _ = TeamMembership.objects.filter(team=team, user=member_user).delete()
    if not updated:
        raise TeamError("This player is not in the team.")
    return True


def transfer_ownership(actor, team, new_owner):
    if actor.pk != team.owner_id:
        raise TeamError("Only the owner can transfer ownership.")
    target = TeamMembership.objects.filter(team=team, user=new_owner).first()
    if not target:
        raise TeamError("The new owner must be a team member.")
    with transaction.atomic():
        TeamMembership.objects.filter(team=team, user=actor).update(role=TeamMembership.Role.ADMIN)
        target.role = TeamMembership.Role.OWNER
        target.save(update_fields=["role"])
        team.owner = new_owner
        team.save(update_fields=["owner"])
    return team


def leave(user):
    row = membership(user)
    if not row:
        raise TeamError("You are not in a team.")
    if row.role == TeamMembership.Role.OWNER:
        raise TeamError("Transfer ownership or delete the team before leaving.")
    row.delete()
    return True


def delete_team(actor, team):
    if actor.pk != team.owner_id:
        raise TeamError("Only the owner can delete the team.")
    team.delete()
    return True


def create_competition(actor, *, name, description, starts_at, ends_at, max_teams=16,
                       mode=TeamCompetition.Mode.SCHEDULED, challenger=None):
    if starts_at >= ends_at:
        raise TeamError("The end time must be after the start time.")
    with transaction.atomic():
        competition = TeamCompetition.objects.create(
            name=name[:140],
            slug=TeamCompetition.make_slug(name),
            description=description[:2000],
            mode=mode,
            max_teams=max(2, min(max_teams, 64)),
            registration_deadline=starts_at,
            starts_at=starts_at,
            ends_at=ends_at,
            created_by=actor,
            challenger=challenger,
        )
        if challenger is not None:
            TeamRegistration.objects.create(competition=competition, team=challenger)
    return competition


def challenge(actor, own_team, opponent_team, name, description, starts_in_minutes=15, duration_minutes=120):
    row = membership(actor)
    if not row or row.team_id != own_team.pk or row.role not in (
        TeamMembership.Role.OWNER, TeamMembership.Role.ADMIN
    ):
        raise TeamError("Only team owners and admins can send a challenge.")
    if own_team.pk == opponent_team.pk:
        raise TeamError("Choose another team.")
    now = timezone.now()
    competition = create_competition(
        actor,
        name=name or f"{own_team.name} vs {opponent_team.name}",
        description=description,
        starts_at=now + timedelta(minutes=starts_in_minutes),
        ends_at=now + timedelta(minutes=starts_in_minutes + duration_minutes),
        max_teams=2,
        mode=TeamCompetition.Mode.PRIVATE,
        challenger=own_team,
    )
    competition.opponent = opponent_team
    competition.save(update_fields=["opponent"])
    if opponent_team.owner_id:
        notify(
            opponent_team.owner,
            "Team challenge",
            f"{own_team.name} challenged {opponent_team.name}.",
            kind=Notification.Kind.CONTEST,
            url="/teams",
        )
    return competition


def accept_challenge(actor, competition):
    if competition.mode != TeamCompetition.Mode.PRIVATE:
        raise TeamError("This is not a private challenge.")
    team = team_for(actor)
    if not team or (competition.opponent_id and team.pk != competition.opponent_id):
        raise TeamError("This challenge is not for your team.")
    if team.owner_id != actor.pk and not manager_team(actor, team.pk):
        raise TeamError("Only team owners and admins can accept a challenge.")
    TeamRegistration.objects.get_or_create(competition=competition, team=team)
    return competition


def register(actor, competition, team):
    if competition.status != TeamCompetition.Status.REGISTRATION:
        raise TeamError("Registration is closed.")
    if competition.registration_deadline <= timezone.now():
        raise TeamError("The registration deadline has passed.")
    if competition.mode == TeamCompetition.Mode.PRIVATE:
        raise TeamError("Private challenges are entered by accepting the challenge.")
    row = membership(actor)
    if not row or row.team_id != team.pk or row.role not in (
        TeamMembership.Role.OWNER, TeamMembership.Role.ADMIN
    ):
        raise TeamError("Only team owners and admins can register the team.")
    registered = competition.registrations.filter(status=TeamRegistration.Status.REGISTERED).count()
    if registered >= competition.max_teams:
        raise TeamError("This competition is full.")
    registration, created = TeamRegistration.objects.get_or_create(competition=competition, team=team)
    if not created and registration.status == TeamRegistration.Status.REGISTERED:
        raise TeamError("Your team is already registered.")
    registration.status = TeamRegistration.Status.REGISTERED
    registration.save(update_fields=["status"])
    return registration


def start_competition(competition):
    if competition.status != TeamCompetition.Status.REGISTRATION:
        raise TeamError("The competition is not in registration.")
    teams = list(
        competition.registrations.filter(status=TeamRegistration.Status.REGISTERED)
        .select_related("team")
    )
    if len(teams) < 2:
        raise TeamError("At least two teams must be registered.")
    average = round(sum(row.team.rating for row in teams) / len(teams))
    try:
        problems = choose_problem(average, count=TEAM_PROBLEMS)
    except JudgingError as exc:
        raise TeamError(str(exc)) from exc
    now = timezone.now()
    competition.problem_set = problems
    competition.status = TeamCompetition.Status.RUNNING
    competition.starts_at = now
    if competition.ends_at <= now:
        competition.ends_at = now + timedelta(hours=2)
    competition.save(update_fields=["problem_set", "status", "starts_at", "ends_at"])
    for row in teams:
        for member in row.team.memberships.select_related("user"):
            notify(
                member.user,
                "Team competition started",
                f"{competition.name}: {len(problems)} problems are open.",
                kind=Notification.Kind.CONTEST,
                url=f"/team-competitions/{competition.slug}",
            )
    return competition


def verify_submissions(competition):
    if competition.status != TeamCompetition.Status.RUNNING or not competition.starts_at:
        raise TeamError("This competition is not running.")
    problem_ids = [row["external_id"] for row in competition.problem_set or []]
    if not problem_ids:
        raise TeamError("This competition has no problem set.")
    registered = competition.registrations.filter(
        status=TeamRegistration.Status.REGISTERED
    ).select_related("team")
    created = 0
    for registration in registered:
        members = list(
            registration.team.memberships.select_related("user")
        )
        for problem_id in problem_ids:
            if TeamSubmission.objects.filter(
                competition=competition, team=registration.team, problem_external_id=problem_id
            ).exists():
                continue
            best = None
            best_user = None
            for member in members:
                handle = verified_handle(member.user)
                if not handle:
                    continue
                moment = accepted_at(handle, problem_id, competition.starts_at)
                if moment and (best is None or moment < best):
                    best = moment
                    best_user = member.user
            if best and best_user:
                TeamSubmission.objects.create(
                    competition=competition,
                    team=registration.team,
                    user=best_user,
                    problem_external_id=problem_id,
                    accepted_at=best,
                )
                created += 1
    return created


def scoreboard(competition):
    prices = {row["external_id"]: row.get("rating") or 0 for row in competition.problem_set or []}
    rows = []
    for registration in competition.registrations.filter(
        status=TeamRegistration.Status.REGISTERED
    ).select_related("team"):
        submissions = list(
            competition.submissions.filter(team=registration.team)
        )
        score = sum(prices.get(item.problem_external_id, 0) for item in submissions)
        seconds = 0
        if competition.starts_at:
            seconds = sum(
                max(0, int((item.accepted_at - competition.starts_at).total_seconds()))
                for item in submissions
            )
        rows.append({
            "team_id": registration.team_id,
            "team_name": registration.team.name,
            "team_slug": registration.team.slug,
            "solved": len(submissions),
            "score": score,
            "penalty_seconds": seconds,
            "problem_ids": [item.problem_external_id for item in submissions],
        })
    rows.sort(key=lambda row: (-row["score"], row["penalty_seconds"], row["team_name"]))
    for index, row in enumerate(rows, start=1):
        row["rank"] = index
    return rows


def finish_competition(competition):
    if competition.status != TeamCompetition.Status.RUNNING:
        raise TeamError("Only a running competition can be finished.")
    verify_submissions(competition)
    rows = scoreboard(competition)
    with transaction.atomic():
        competition.status = TeamCompetition.Status.FINISHED
        competition.save(update_fields=["status"])
    if len(rows) >= 2 and rows[0]["score"] != rows[-1]["score"]:
        winning = Team.objects.filter(pk=rows[0]["team_id"]).first()
        losing = Team.objects.filter(pk=rows[-1]["team_id"]).first()
        apply_team_result(winning, losing)
    for row in rows:
        team = Team.objects.filter(pk=row["team_id"]).first()
        if not team:
            continue
        for member in team.memberships.select_related("user"):
            notify(
                member.user,
                "Team competition finished",
                f"{competition.name}: your team finished rank {row['rank']}.",
                kind=Notification.Kind.CONTEST,
                url=f"/team-competitions/{competition.slug}",
            )
    return rows
