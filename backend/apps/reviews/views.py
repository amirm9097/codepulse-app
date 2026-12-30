from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .models import Review, ReviewEvent
from .serializers import ReviewSerializer
from .services import complete_review


class ReviewViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["last_rating", "priority"]
    ordering_fields = ["due_at", "created_at", "interval_days", "priority"]

    def get_queryset(self):
        return Review.objects.filter(user=self.request.user).select_related("problem").prefetch_related("events")

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save(user=self.request.user)
        except IntegrityError as exc:
            raise ValidationError({"problem": "This problem is already in your review queue."}) from exc

    def perform_update(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError as exc:
            raise ValidationError({"problem": "This problem is already in your review queue."}) from exc

    @action(detail=False, methods=["get"])
    def due(self, request):
        queryset = self.get_queryset().filter(due_at__lte=timezone.now())
        return Response(self.get_serializer(queryset, many=True).data)

    @action(detail=False, methods=["get"])
    def stats(self, request):
        now = timezone.now()
        queryset = self.get_queryset()
        events = ReviewEvent.objects.filter(review__user=request.user)
        last_30 = events.filter(reviewed_at__gte=now - timedelta(days=30))
        ratings = {row["rating"]: row["count"] for row in last_30.values("rating").annotate(count=Count("id"))}
        reviewed = last_30.count()
        retained = ratings.get("good", 0) + ratings.get("easy", 0)
        return Response({
            "total": queryset.count(),
            "due": queryset.filter(due_at__lte=now).count(),
            "overdue": queryset.filter(due_at__lt=now - timedelta(days=1)).count(),
            "scheduled": queryset.filter(due_at__gt=now).count(),
            "reviewed_30d": reviewed,
            "retention_rate": round(retained / reviewed * 100) if reviewed else None,
            "ratings": ratings,
        })

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        rating = request.data.get("rating")
        if rating not in Review.Rating.values:
            return Response(
                {"detail": "rating must be again, hard, good, or easy"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            review = self.get_object()
            review = self.get_queryset().select_for_update().get(pk=review.pk)
            complete_review(review, rating)

        return Response(self.get_serializer(review).data)
