from rest_framework import serializers

from .models import Review, ReviewEvent


class ReviewEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReviewEvent
        fields = ("id", "rating", "reviewed_at", "interval_days")


class ReviewSerializer(serializers.ModelSerializer):
    problem_title = serializers.CharField(source="problem.title", read_only=True)
    problem_difficulty = serializers.CharField(source="problem.difficulty", read_only=True)
    problem_topics = serializers.ListField(source="problem.topics", read_only=True)
    is_due = serializers.SerializerMethodField()
    events = ReviewEventSerializer(many=True, read_only=True)

    class Meta:
        model = Review
        fields = (
            "id", "problem", "problem_title", "problem_difficulty", "problem_topics", "due_at",
            "interval_days", "ease_factor", "repetitions", "priority", "last_rating",
            "is_due", "events", "created_at",
        )
        read_only_fields = (
            "id", "due_at", "interval_days", "ease_factor", "repetitions",
            "last_rating", "created_at", "events", "is_due",
        )

    def get_is_due(self, obj):
        from django.utils import timezone
        return obj.due_at <= timezone.now()

    def validate_problem(self, problem):
        request = self.context.get("request")
        if request and problem.user_id != request.user.id:
            raise serializers.ValidationError("You can only review your own problems.")
        return problem

    def validate(self, attrs):
        request = self.context.get("request")
        problem = attrs.get("problem", getattr(self.instance, "problem", None))
        if request and problem:
            duplicates = Review.objects.filter(user=request.user, problem=problem)
            if self.instance:
                duplicates = duplicates.exclude(pk=self.instance.pk)
            if duplicates.exists():
                raise serializers.ValidationError({"problem": "This problem is already in your review queue."})
        return attrs
