from django.db import transaction
from django.utils import timezone

from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.problems.models import Problem

from .models import DailyStage, RecommendationFeedback
from .verification import POINTS_PER_STAGE, DailyVerificationError, verify_stage

DIFFICULTY_FOR_RATING = (
    (1400, Problem.Difficulty.EASY),
    (1900, Problem.Difficulty.MEDIUM),
)


def _difficulty(rating):
    if not rating:
        return Problem.Difficulty.UNKNOWN
    for limit, value in DIFFICULTY_FOR_RATING:
        if rating < limit:
            return value
    return Problem.Difficulty.HARD


@transaction.atomic
def complete_stage(user, stage_id):
    stage = DailyStage.objects.select_for_update().filter(pk=stage_id, user=user).first()
    if not stage:
        raise DailyStage.DoesNotExist
    if stage.status == DailyStage.Status.COMPLETED:
        return stage, False, 0
    if not stage.url:
        raise ValueError("This stage has no problem. Reload the page to get a new recommendation.")

    # A solution counts only when Codeforces shows an accepted submission.
    solved_at = verify_stage(user, stage)

    if stage.problem_id:
        problem = stage.problem
        if problem.status != Problem.Status.SOLVED:
            problem.status = Problem.Status.SOLVED
            problem.solved_at = solved_at
            problem.save(update_fields=["status", "solved_at", "updated_at"])
    else:
        problem, _ = Problem.objects.update_or_create(
            user=user,
            platform=stage.platform,
            external_id=stage.external_id or stage.url,
            defaults={
                "title": stage.title,
                "url": stage.url,
                "rating": stage.rating,
                "difficulty": stage.difficulty
                if stage.difficulty in Problem.Difficulty.values
                else _difficulty(stage.rating),
                "topics": list(stage.topics or []),
                "status": Problem.Status.SOLVED,
                "solved_at": solved_at,
                "source": Problem.Source.SYNC,
            },
        )
        stage.problem = problem

    stage.status = DailyStage.Status.COMPLETED
    stage.completed_at = timezone.now()
    stage.save(update_fields=["status", "completed_at", "problem"])

    if stage.stage != DailyStage.Stage.BONUS:
        notify(
            user,
            "Daily stage complete",
            f"{stage.get_stage_display()}: {stage.title}",
            kind=Notification.Kind.GOAL,
            url="/daily",
        )
    return stage, True, POINTS_PER_STAGE


@transaction.atomic
def skip_stage(user, stage_id, note=""):
    stage = DailyStage.objects.select_for_update().filter(pk=stage_id, user=user).first()
    if not stage:
        raise DailyStage.DoesNotExist
    if stage.status == DailyStage.Status.COMPLETED:
        raise ValueError("This stage is already complete.")
    stage.status = DailyStage.Status.SKIPPED
    stage.save(update_fields=["status"])
    RecommendationFeedback.objects.update_or_create(
        user=user,
        stage=stage,
        defaults={"verdict": RecommendationFeedback.Verdict.UNSUITABLE, "note": note[:300]},
    )
    return stage


def set_feedback(user, stage_id, verdict, note=""):
    if verdict not in RecommendationFeedback.Verdict.values:
        raise ValueError("Unknown feedback verdict.")
    stage = DailyStage.objects.filter(pk=stage_id, user=user).first()
    if not stage:
        raise DailyStage.DoesNotExist
    feedback, _ = RecommendationFeedback.objects.update_or_create(
        user=user, stage=stage, defaults={"verdict": verdict, "note": note[:300]}
    )
    return feedback
