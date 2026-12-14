from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.notifications.services import notify
from apps.notifications.models import Notification

from .models import Goal, GoalProgress
from .serializers import GoalSerializer
from .services import refresh_auto_goals, solved_total_for


class GoalViewSet(viewsets.ModelViewSet):
    serializer_class = GoalSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["status", "category"]
    search_fields = ["title", "description"]
    ordering_fields = ["deadline", "created_at", "updated_at"]

    def get_queryset(self):
        return Goal.objects.filter(user=self.request.user).prefetch_related("logs")

    def get_serializer_context(self):
        context = super().get_serializer_context()
        user = getattr(self.request, "user", None)
        if user is not None and user.is_authenticated:
            context["solved_total"] = solved_total_for(user)
        return context

    def list(self, request, *args, **kwargs):
        # Automatic goals read the solved total, so keep their stored value current.
        refresh_auto_goals(request.user)
        return super().list(request, *args, **kwargs)

    def retrieve(self, request, *args, **kwargs):
        refresh_auto_goals(request.user)
        return super().retrieve(request, *args, **kwargs)

    def perform_create(self, serializer):
        goal = serializer.save(user=self.request.user)
        if goal.track_solved_total:
            refresh_auto_goals(self.request.user)

    @action(detail=True, methods=["post"])
    def progress(self, request, pk=None):
        goal = self.get_object()
        if goal.track_solved_total:
            raise ValidationError(
                {"detail": "This goal follows your solved total. Progress updates by itself."}
            )
        try:
            increment = int(request.data.get("increment", 1))
            value = int(request.data["value"]) if "value" in request.data else None
        except (TypeError, ValueError):
            raise ValidationError({"increment": "Progress must be a whole number."})
        if value is None and increment < 1:
            raise ValidationError({"increment": "Progress must be a positive number."})
        with transaction.atomic():
            goal = Goal.objects.select_for_update().get(pk=goal.pk)
            target = goal.current_value + increment if value is None else value
            if target < 0 or target > goal.target_value:
                raise ValidationError({"current_value": "Progress cannot exceed the target."})
            previous_status = goal.status
            previous_value = goal.current_value
            goal.current_value = target
            goal.save()
            GoalProgress.objects.create(
                goal=goal,
                amount=target - previous_value,
                note=str(request.data.get("note", ""))[:300],
            )
            if goal.status == Goal.Status.COMPLETED and previous_status != Goal.Status.COMPLETED:
                notify(
                    goal.user,
                    "Goal completed",
                    f'You completed "{goal.title}".',
                    kind=Notification.Kind.GOAL,
                    url="/goals",
                )
        return Response(self.get_serializer(goal).data)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        goal = self.get_object()
        if goal.track_solved_total:
            raise ValidationError(
                {"detail": "This goal follows your solved total. Progress updates by itself."}
            )
        goal.current_value = goal.target_value
        goal.save()
        return Response(self.get_serializer(goal).data)

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        goal = self.get_object()
        goal.status = Goal.Status.ARCHIVED
        goal.save(update_fields=["status", "updated_at"])
        return Response(self.get_serializer(goal).data)

    @action(detail=False, methods=["get"])
    def stats(self, request):
        today = timezone.localdate()
        queryset = self.get_queryset()
        data = queryset.aggregate(
            total=Count("id"),
            active=Count("id", filter=Q(status=Goal.Status.ACTIVE)),
            completed=Count("id", filter=Q(status=Goal.Status.COMPLETED)),
            archived=Count("id", filter=Q(status=Goal.Status.ARCHIVED)),
            overdue=Count("id", filter=Q(status=Goal.Status.ACTIVE, deadline__lt=today)),
        )
        return Response(data)
