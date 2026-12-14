from rest_framework import serializers

from .models import DailyStage, RecommendationFeedback
from .verification import POINTS_PER_STAGE


class DailyStageSerializer(serializers.ModelSerializer):
    stage_label = serializers.CharField(source="get_stage_display", read_only=True)
    problem_id = serializers.IntegerField(read_only=True, allow_null=True)
    points = serializers.SerializerMethodField()

    def get_points(self, obj):
        return POINTS_PER_STAGE if obj.status == DailyStage.Status.COMPLETED else 0

    class Meta:
        model = DailyStage
        fields = (
            "id", "date", "stage", "stage_label", "problem_id", "title", "url", "platform",
            "rating", "difficulty", "topics", "topic", "reason", "reason_text", "status",
            "completed_at", "points",
        )
        read_only_fields = fields


class RecommendationFeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = RecommendationFeedback
        fields = ("id", "stage", "verdict", "note", "created_at")
        read_only_fields = ("id", "stage", "created_at")
