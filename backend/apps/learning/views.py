from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import LearningPath, LearningTopic, PathEnrollment
from .services import (
    enroll,
    open_topic,
    pass_checkpoint,
    path_summary,
    prerequisites_state,
    recommended_paths,
    refresh_progress,
)


def topic_payload(user, topic):
    progress, solved = refresh_progress(user, topic)
    prerequisites, ready = prerequisites_state(user, topic)
    return {
        "slug": topic.slug,
        "title": topic.title,
        "summary": topic.summary,
        "content": topic.content,
        "objectives": topic.objectives,
        "code_example": topic.code_example,
        "complexity": topic.complexity,
        "practice_tag": topic.practice_tag,
        "practice_links": topic.practice_links,
        "order": topic.order,
        "state": progress.state if progress else LearningTopic.State.NOT_STARTED,
        "opened": bool(progress and progress.opened),
        "checkpoint_passed": bool(progress and progress.checkpoint_passed),
        "practice_solved": solved,
        "prerequisites": prerequisites,
        "ready": ready,
    }


class LearningPathListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        recommended = {row["path"].id: row for row in recommended_paths(request.user)}
        rows = []
        for path in LearningPath.objects.prefetch_related("topics"):
            summary = path_summary(request.user, path)
            recommendation = recommended.get(path.id)
            rows.append({
                "slug": path.slug,
                "title": path.title,
                "description": path.description,
                "level": path.level,
                "estimated_hours": path.estimated_hours,
                "topic_count": summary["total"],
                "completed": summary["completed"],
                "percent": summary["percent"],
                "enrollment_status": summary["enrollment"].status if summary["enrollment"] else None,
                "recommended_reason": recommendation["reason"] if recommendation else "",
                "recommendation_score": recommendation["score"] if recommendation else 0,
            })
        rows.sort(key=lambda row: (-row["recommendation_score"], row["title"]))
        active = PathEnrollment.objects.filter(
            user=request.user, status=PathEnrollment.Status.ACTIVE
        ).select_related("path").first()
        return Response({
            "paths": rows,
            "active_path": active.path.slug if active else None,
        })


class LearningPathDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, slug):
        path = get_object_or_404(LearningPath, slug=slug)
        summary = path_summary(request.user, path)
        topics = []
        for topic in path.topics.prefetch_related("prerequisites").order_by("order"):
            payload = topic_payload(request.user, topic)
            payload.update({
                "solved": summary["states"][topic.id]["solved"],
                "checkpoint_passed": summary["states"][topic.id]["checkpoint_passed"],
            })
            topics.append(payload)
        return Response({
            "slug": path.slug,
            "title": path.title,
            "description": path.description,
            "level": path.level,
            "estimated_hours": path.estimated_hours,
            "topics": topics,
            "completed": summary["completed"],
            "total": summary["total"],
            "percent": summary["percent"],
            "enrollment_status": summary["enrollment"].status if summary["enrollment"] else None,
        })


class EnrollView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, slug):
        path = get_object_or_404(LearningPath, slug=slug)
        value = request.data.get("status") or PathEnrollment.Status.ACTIVE
        try:
            row = enroll(request.user, path, value)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"path": path.slug, "status": row.status})


class TopicActionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, slug, action):
        topic = get_object_or_404(LearningTopic, slug=slug)
        if action == "open":
            progress = open_topic(request.user, topic)
            return Response({
                "state": progress.state if progress else LearningTopic.State.LEARNING,
                "practice_solved": progress.practice_solved if progress else 0,
            })
        if action == "checkpoint":
            progress, solved = pass_checkpoint(request.user, topic)
            if progress is None:
                return Response(
                    {
                        "detail": (
                            "Solve at least one problem with this topic tag first. "
                            "The checkpoint checks your solved problems, not a button."
                        ),
                        "practice_solved": 0,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            return Response({
                "state": progress.state,
                "checkpoint_passed": progress.checkpoint_passed,
                "practice_solved": solved,
            })
        return Response({"detail": "Unknown action."}, status=status.HTTP_400_BAD_REQUEST)


class LearningProgressView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        enrollment = (
            PathEnrollment.objects.filter(user=request.user, status=PathEnrollment.Status.ACTIVE)
            .select_related("path")
            .first()
        )
        if not enrollment:
            return Response({"active_path": None, "topics": []})
        path = enrollment.path
        summary = path_summary(request.user, path)
        rows = []
        for topic in path.topics.order_by("order"):
            progress, solved = refresh_progress(request.user, topic)
            rows.append({
                "slug": topic.slug,
                "title": topic.title,
                "state": progress.state if progress else LearningTopic.State.NOT_STARTED,
                "checkpoint_passed": bool(progress and progress.checkpoint_passed),
                "practice_solved": solved,
            })
        return Response({
            "active_path": path.slug,
            "title": path.title,
            "percent": summary["percent"],
            "completed": summary["completed"],
            "total": summary["total"],
            "topics": rows,
        })
