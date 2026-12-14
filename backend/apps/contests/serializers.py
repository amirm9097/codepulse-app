from rest_framework import serializers

from .models import Contest, ContestProblem, RatingHistory


class ContestProblemSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContestProblem
        fields = ("id", "name", "external_id", "solved")
        read_only_fields = ("id",)


class ContestSerializer(serializers.ModelSerializer):
    problems = ContestProblemSerializer(many=True, read_only=True)
    solved_from_breakdown = serializers.SerializerMethodField()

    class Meta:
        model = Contest
        fields = (
            "id", "name", "platform", "external_id", "url", "start_at", "end_at", "status",
            "rank", "rating_before", "rating_after", "rating_change", "solved_count",
            "total_problems", "notes", "reminder", "problems", "solved_from_breakdown",
            "created_at", "updated_at",
        )
        read_only_fields = ("id", "rating_change", "created_at", "updated_at", "solved_from_breakdown")

    def get_solved_from_breakdown(self, obj):
        return sum(1 for item in obj.problems.all() if item.solved)

    def validate(self, attrs):
        start = attrs.get("start_at", getattr(self.instance, "start_at", None))
        end = attrs.get("end_at", getattr(self.instance, "end_at", None))
        if start and end and end < start:
            raise serializers.ValidationError({"end_at": "The end time cannot be before the start time."})
        request = self.context.get("request")
        external_id = attrs.get("external_id", getattr(self.instance, "external_id", ""))
        if request and external_id:
            platform = attrs.get("platform", getattr(self.instance, "platform", "codeforces"))
            duplicates = Contest.objects.filter(user=request.user, platform=platform, external_id=external_id)
            if self.instance:
                duplicates = duplicates.exclude(pk=self.instance.pk)
            if duplicates.exists():
                raise serializers.ValidationError({"external_id": "This contest is already tracked."})
        return attrs


class RatingHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = RatingHistory
        fields = ("id", "platform", "contest", "rating", "rank", "recorded_at")
        read_only_fields = ("id",)
