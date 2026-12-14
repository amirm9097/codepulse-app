from rest_framework import serializers

from .models import Problem, ProblemAttempt


class ProblemAttemptSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProblemAttempt
        fields = ("id", "outcome", "duration_minutes", "note", "created_at")
        read_only_fields = ("id", "created_at")


class ProblemSerializer(serializers.ModelSerializer):
    attempts = ProblemAttemptSerializer(many=True, read_only=True)
    attempts_count = serializers.IntegerField(source="attempts.count", read_only=True)
    last_attempt_at = serializers.SerializerMethodField()

    class Meta:
        model = Problem
        fields = (
            "id", "title", "platform", "external_id", "url", "difficulty", "rating", "status", "topics",
            "is_bookmarked", "personal_notes", "solving_time_minutes", "source", "solved_at",
            "created_at", "updated_at", "attempts", "attempts_count", "last_attempt_at",
        )
        read_only_fields = ("id", "created_at", "updated_at", "solved_at", "attempts", "attempts_count")

    def get_last_attempt_at(self, obj):
        attempts = list(obj.attempts.all())
        return attempts[0].created_at if attempts else None

    def validate_rating(self, rating):
        if rating is not None and not 1 <= rating <= 4000:
            raise serializers.ValidationError("Rating must be between 1 and 4000.")
        return rating

    def validate_topics(self, topics):
        if not isinstance(topics, list) or any(
            not isinstance(topic, str) or not topic.strip() or len(topic.strip()) > 60 for topic in topics
        ):
            raise serializers.ValidationError(
                "Topics must be a list of non-empty strings, each at most 60 characters."
            )
        cleaned = []
        for topic in topics:
            value = topic.strip()
            if value.lower() not in [item.lower() for item in cleaned]:
                cleaned.append(value)
        if len(cleaned) > 30:
            raise serializers.ValidationError("A problem can have at most 30 topics.")
        return cleaned

    def validate(self, attrs):
        request = self.context.get("request")
        if request is not None:
            platform = attrs.get("platform", getattr(self.instance, "platform", Problem.Platform.CUSTOM))
            external_id = attrs.get("external_id", getattr(self.instance, "external_id", ""))
            if external_id:
                duplicates = Problem.objects.filter(
                    user=request.user, platform=platform, external_id=external_id
                )
                if self.instance:
                    duplicates = duplicates.exclude(pk=self.instance.pk)
                if duplicates.exists():
                    raise serializers.ValidationError({
                        "external_id": "This external problem is already tracked for this platform."
                    })
        status = attrs.get("status", getattr(self.instance, "status", Problem.Status.UNSOLVED))
        if status == Problem.Status.SOLVED:
            solved_at = attrs.get("solved_at", getattr(self.instance, "solved_at", None))
            if solved_at is None and "solved_at" in attrs:
                attrs["solved_at"] = None
        return attrs
