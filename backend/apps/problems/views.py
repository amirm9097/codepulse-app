from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .models import Problem, ProblemAttempt
from .serializers import ProblemAttemptSerializer, ProblemSerializer


class ProblemViewSet(viewsets.ModelViewSet):
    serializer_class = ProblemSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["status", "difficulty", "platform", "rating", "is_bookmarked", "source"]
    search_fields = ["title", "external_id", "personal_notes", "topics"]
    ordering_fields = ["title", "difficulty", "rating", "status", "created_at", "updated_at", "solved_at"]

    def get_queryset(self):
        return Problem.objects.filter(user=self.request.user).prefetch_related("attempts")

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save(user=self.request.user)
        except IntegrityError as exc:
            raise ValidationError({"external_id": "This external problem is already tracked."}) from exc

    def perform_update(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError as exc:
            raise ValidationError({"external_id": "This external problem is already tracked."}) from exc

    @action(detail=False, methods=["get"])
    def summary(self, request):
        data = self.get_queryset().aggregate(
            total=Count("id"),
            solved=Count("id", filter=Q(status=Problem.Status.SOLVED)),
            attempted=Count("id", filter=Q(status=Problem.Status.ATTEMPTED)),
            bookmarked=Count("id", filter=Q(is_bookmarked=True)),
        )
        return Response(data)

    @action(detail=False, methods=["post"])
    def bulk(self, request):
        ids = request.data.get("ids") or []
        operation = request.data.get("operation")
        if not isinstance(ids, list) or not ids:
            raise ValidationError({"ids": "Select at least one problem."})
        if len(ids) > 500:
            raise ValidationError({"ids": "Select at most 500 problems at a time."})
        queryset = self.get_queryset().filter(pk__in=ids)
        if operation == "delete":
            deleted, _ = queryset.delete()
            return Response({"deleted": deleted})
        if operation == "status":
            new_status = request.data.get("status")
            if new_status not in Problem.Status.values:
                raise ValidationError({"status": "Unknown problem status."})
            now = timezone.now()
            if new_status == Problem.Status.SOLVED:
                queryset.filter(solved_at__isnull=True).update(solved_at=now)
            else:
                queryset.update(solved_at=None)
            updated = queryset.update(status=new_status)
            return Response({"updated": updated})
        if operation == "bookmark":
            value = bool(request.data.get("value", True))
            updated = queryset.update(is_bookmarked=value)
            return Response({"updated": updated})
        raise ValidationError({"operation": "Use delete, status, or bookmark."})

    @action(detail=True, methods=["get", "post"])
    def attempts(self, request, pk=None):
        problem = self.get_object()
        if request.method == "POST":
            serializer = ProblemAttemptSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            attempt = serializer.save(problem=problem)
            if attempt.outcome == ProblemAttempt.Outcome.SOLVED:
                problem.status = Problem.Status.SOLVED
                if problem.solved_at is None:
                    from django.utils import timezone
                    problem.solved_at = timezone.now()
                problem.save(update_fields=["status", "solved_at", "updated_at"])
            elif problem.status == Problem.Status.UNSOLVED:
                problem.status = Problem.Status.ATTEMPTED
                problem.save(update_fields=["status", "updated_at"])
            return Response(ProblemAttemptSerializer(attempt).data, status=status.HTTP_201_CREATED)
        return Response(ProblemAttemptSerializer(problem.attempts.all(), many=True).data)

