"""Learning progress from demonstrated performance, not from clicks.

A lesson is only "complete" after the user solves a problem that carries the
topic tag. Mastery rises with the number of real solved problems.
"""
from django.db import transaction
from django.utils import timezone

from apps.problems.models import Problem

from .content import PATHS
from .models import LearningPath, LearningProgress, LearningTopic, PathEnrollment

PRACTICING_AT = 1
PROFICIENT_AT = 3
MASTERED_AT = 6


@transaction.atomic
def sync_content():
    """Upsert paths and topics. Safe to run many times."""
    topic_index = {}
    for path_order, path_data in enumerate(PATHS):
        path, _ = LearningPath.objects.update_or_create(
            slug=path_data["slug"],
            defaults={
                "title": path_data["title"],
                "description": path_data["description"],
                "level": path_data["level"],
                "order": path_order,
                "estimated_hours": path_data["hours"],
            },
        )
        for topic_order, topic_data in enumerate(path_data["topics"]):
            topic, _ = LearningTopic.objects.update_or_create(
                slug=topic_data["slug"],
                defaults={
                    "path": path,
                    "title": topic_data["title"],
                    "summary": topic_data["summary"],
                    "content": topic_data["content"],
                    "objectives": topic_data["objectives"],
                    "code_example": topic_data["code_example"],
                    "complexity": topic_data["complexity"],
                    "practice_tag": topic_data["practice_tag"],
                    "practice_links": topic_data["practice_links"],
                    "order": topic_order,
                },
            )
            topic_index[topic.slug] = (topic, topic_data["prereq"])

    for topic, prereq_slugs in topic_index.values():
        prerequisites = [topic_index[slug][0] for slug in prereq_slugs if slug in topic_index]
        topic.prerequisites.set(prerequisites)
    return len(topic_index)


def topic_evidence(user, topic):
    """Solved problems whose tags match this topic, newest first."""
    wanted = {topic.practice_tag.lower(), topic.title.lower()}
    matches = []
    for problem in Problem.objects.filter(user=user, status=Problem.Status.SOLVED).only(
        "topics", "solved_at", "rating", "title"
    ):
        tags = {str(tag).strip().lower() for tag in (problem.topics or [])}
        if tags & wanted:
            matches.append(problem)
    return matches


def state_for_count(opened, checkpoint_passed, solved):
    if solved >= MASTERED_AT and checkpoint_passed:
        return LearningTopic.State.MASTERED
    if solved >= PROFICIENT_AT and checkpoint_passed:
        return LearningTopic.State.PROFICIENT
    if solved >= PRACTICING_AT and checkpoint_passed:
        return LearningTopic.State.PRACTICING
    if opened:
        return LearningTopic.State.LEARNING
    return LearningTopic.State.NOT_STARTED


def refresh_progress(user, topic, progress=None):
    progress = progress or LearningProgress.objects.filter(user=user, topic=topic).first()
    solved = len(topic_evidence(user, topic))
    opened = bool(progress and progress.opened)
    passed = bool(progress and progress.checkpoint_passed)
    state = state_for_count(opened, passed, solved)
    if progress is None and state == LearningTopic.State.NOT_STARTED:
        return None, solved
    progress, _ = LearningProgress.objects.get_or_create(user=user, topic=topic)
    changed = []
    if progress.practice_solved != solved:
        progress.practice_solved = solved
        changed.append("practice_solved")
    if progress.state != state:
        progress.state = state
        changed.append("state")
    if changed:
        progress.save(update_fields=changed + ["updated_at"])
    return progress, solved


def open_topic(user, topic):
    progress, _ = LearningProgress.objects.get_or_create(user=user, topic=topic)
    if not progress.opened:
        progress.opened = True
        if progress.state == LearningTopic.State.NOT_STARTED:
            progress.state = LearningTopic.State.LEARNING
        progress.save(update_fields=["opened", "state", "updated_at"])
    return refresh_progress(user, topic, progress)[0]


def pass_checkpoint(user, topic):
    solved = topic_evidence(user, topic)
    if not solved:
        return None, 0
    progress, _ = LearningProgress.objects.get_or_create(user=user, topic=topic)
    progress.opened = True
    progress.checkpoint_passed = True
    progress.checkpoint_passed_at = timezone.now()
    progress.save(update_fields=[
        "opened", "checkpoint_passed", "checkpoint_passed_at", "updated_at"
    ])
    return refresh_progress(user, topic, progress)


def prerequisites_state(user, topic):
    rows = []
    ready = True
    for prerequisite in topic.prerequisites.all():
        progress = refresh_progress(user, prerequisite)[0]
        passed = bool(progress and progress.checkpoint_passed)
        if not passed:
            ready = False
        rows.append({
            "slug": prerequisite.slug,
            "title": prerequisite.title,
            "path_slug": prerequisite.path.slug,
            "completed": passed,
        })
    return rows, ready


def path_summary(user, path):
    topics = list(path.topics.all())
    states = {}
    completed = 0
    for topic in topics:
        progress, solved = refresh_progress(user, topic)
        state = progress.state if progress else LearningTopic.State.NOT_STARTED
        states[topic.id] = {
            "state": state,
            "solved": solved,
            "checkpoint_passed": bool(progress and progress.checkpoint_passed),
        }
        if progress and progress.checkpoint_passed:
            completed += 1
    enrollment = PathEnrollment.objects.filter(user=user, path=path).first()
    return {
        "enrollment": enrollment,
        "states": states,
        "completed": completed,
        "total": len(topics),
        "percent": round(completed / len(topics) * 100) if topics else 0,
    }


def enroll(user, path, status_value):
    if status_value not in PathEnrollment.Status.values:
        raise ValueError("Unknown enrollment status.")
    with transaction.atomic():
        if status_value == PathEnrollment.Status.ACTIVE:
            PathEnrollment.objects.filter(user=user, status=PathEnrollment.Status.ACTIVE).exclude(
                path=path
            ).update(status=PathEnrollment.Status.PAUSED)
        enrollment, _ = PathEnrollment.objects.update_or_create(
            user=user, path=path, defaults={"status": status_value}
        )
    return enrollment


def recommended_paths(user):
    """Rank paths by rating and by the weakest practiced topics."""
    from apps.core.services.analytics import topic_stats

    from apps.daily.engine import current_rating

    real_rating, _source = current_rating(user)
    rating = real_rating or 1200
    weak = {row["topic"].lower() for row in topic_stats(user) if row["total"] >= 3 and row["rate"] < 70}
    rows = []
    for path in LearningPath.objects.prefetch_related("topics"):
        tags = {topic.practice_tag.lower() for topic in path.topics.all() if topic.practice_tag}
        overlap = len(tags & weak)
        level_fit = 0
        if rating < 1300 and path.level == LearningPath.Level.BEGINNER:
            level_fit = 2
        elif 1300 <= rating < 1900 and path.level == LearningPath.Level.INTERMEDIATE:
            level_fit = 2
        elif rating >= 1900 and path.level == LearningPath.Level.ADVANCED:
            level_fit = 2
        rows.append({
            "path": path,
            "score": overlap * 3 + level_fit,
            "reason": (
                f"Matches {overlap} weak topic(s)" if overlap
                else f"Fits your rating level ({rating})" if level_fit and real_rating
                else "Good starting point" if level_fit
                else "Builds a general foundation"
            ),
            "weak_overlap": overlap,
        })
    rows.sort(key=lambda row: (-row["score"], row["path"].order))
    return rows
