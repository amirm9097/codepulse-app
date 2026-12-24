"""Offline synchronization for the CODEPULSE apps.

The apps store a local queue of actions made without internet. When the
connection returns, the queue is sent here in order. Each action has a
client-generated UUID. This endpoint:

- returns the stored result for a UUID it has already applied (no duplicates),
- refuses to overwrite a problem that changed on the server after the app
  cached it (conflict detection; the server copy is returned and kept),
- validates every payload before it touches the database.
"""
import uuid

from django.db import transaction
from django.utils.dateparse import parse_datetime
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import OfflineAction, Problem
from .serializers import ProblemSerializer

MAX_ACTIONS = 100
MAX_NOTES_LENGTH = 20000
SUPPORTED_TYPES = {"problem_notes", "problem_bookmark"}


def _error(action_id, status, detail):
    return {"id": action_id, "status": status, "detail": detail}


def _same_moment(base_value, current):
    parsed = parse_datetime(str(base_value)) if base_value else None
    if parsed is None:
        return False
    if parsed.tzinfo is None:
        return False
    return abs((current - parsed).total_seconds()) < 0.001


class OfflineSyncView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        actions = request.data.get("actions")
        if not isinstance(actions, list) or not actions:
            return Response({"detail": "Send a non-empty actions list."}, status=400)
        if len(actions) > MAX_ACTIONS:
            return Response({"detail": f"Send at most {MAX_ACTIONS} actions at a time."}, status=400)
        results = [self._apply(request, raw) for raw in actions]
        return Response({"results": results, "server_time": _now()})

    def _apply(self, request, raw):
        if not isinstance(raw, dict):
            return _error(None, "invalid", "Each action must be an object.")
        raw_id = raw.get("id")
        try:
            action_id = uuid.UUID(str(raw_id))
        except (TypeError, ValueError, AttributeError):
            return _error(str(raw_id), "invalid", "Action id must be a UUID.")
        action_type = raw.get("type")
        payload = raw.get("payload")
        if action_type not in SUPPORTED_TYPES:
            return _error(str(action_id), "invalid", "Unknown action type.")
        if not isinstance(payload, dict):
            return _error(str(action_id), "invalid", "Action payload must be an object.")

        with transaction.atomic():
            existing = OfflineAction.objects.select_for_update().filter(
                user=request.user, action_id=action_id
            ).first()
            if existing is not None:
                stored = dict(existing.result)
                response = {"id": str(action_id), "status": "duplicate", "result": stored}
                if "server" in stored:
                    response["server"] = stored["server"]
                return response

            result = self._apply_problem_action(request, action_id, action_type, payload)
            if result["status"] in ("applied", "conflict", "not_found"):
                OfflineAction.objects.create(
                    user=request.user,
                    action_id=action_id,
                    action_type=action_type,
                    result=result,
                )
            return result

    def _apply_problem_action(self, request, action_id, action_type, payload):
        problem_id = payload.get("problem_id")
        if not isinstance(problem_id, int) or isinstance(problem_id, bool):
            return _error(str(action_id), "invalid", "problem_id must be an integer.")
        base = payload.get("base_updated_at")
        if not isinstance(base, str) or not base:
            return _error(str(action_id), "invalid", "base_updated_at is required.")

        if action_type == "problem_notes":
            value = payload.get("personal_notes")
            if not isinstance(value, str) or len(value) > MAX_NOTES_LENGTH:
                return _error(str(action_id), "invalid", "personal_notes must be a string.")
            field, clean = "personal_notes", value
        else:
            value = payload.get("is_bookmarked")
            if not isinstance(value, bool):
                return _error(str(action_id), "invalid", "is_bookmarked must be true or false.")
            field, clean = "is_bookmarked", value

        problem = Problem.objects.filter(user=request.user, pk=problem_id).first()
        if problem is None:
            return _error(str(action_id), "not_found", "This problem no longer exists.")

        if not _same_moment(base, problem.updated_at):
            return {
                "id": str(action_id),
                "status": "conflict",
                "detail": "The problem changed on the server after this action was saved offline.",
                "server": ProblemSerializer(problem, context={"request": request}).data,
            }

        setattr(problem, field, clean)
        problem.save(update_fields=[field, "updated_at"])
        return {
            "id": str(action_id),
            "status": "applied",
            "result": {field: clean},
            "server": ProblemSerializer(problem, context={"request": request}).data,
        }


def _now():
    from django.utils import timezone

    return timezone.now().isoformat()
