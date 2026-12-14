from rest_framework import serializers

from .models import Goal, GoalProgress
from .services import solved_total_for


class GoalProgressSerializer(serializers.ModelSerializer):
    class Meta:
        model = GoalProgress
        fields = ("id", "amount", "note", "created_at")
        read_only_fields = ("id", "created_at")


class GoalSerializer(serializers.ModelSerializer):
    progress_percent = serializers.SerializerMethodField()
    days_left = serializers.SerializerMethodField()
    logs = GoalProgressSerializer(many=True, read_only=True)

    class Meta:
        model = Goal
        fields = (
            "id", "title", "description", "category", "target_value", "current_value",
            "track_solved_total", "deadline", "reminder", "status", "completed_at",
            "progress_percent", "days_left", "logs", "created_at", "updated_at",
        )
        read_only_fields = ("id", "completed_at", "created_at", "updated_at", "progress_percent", "days_left")

    def get_progress_percent(self, obj):
        return round(obj.current_value / obj.target_value * 100) if obj.target_value else 0

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.track_solved_total:
            total = self.context.get("solved_total")
            if total is None:
                total = solved_total_for(instance.user)
            # Show the real solved total, even when it passes the target.
            data["current_value"] = total
            data["progress_percent"] = (
                min(100, round(total / instance.target_value * 100)) if instance.target_value else 0
            )
            if instance.status != Goal.Status.ARCHIVED:
                data["status"] = (
                    Goal.Status.COMPLETED if total >= instance.target_value else Goal.Status.ACTIVE
                )
        return data

    def get_days_left(self, obj):
        if not obj.deadline:
            return None
        from django.utils import timezone
        return (obj.deadline - timezone.localdate()).days

    def validate(self, attrs):
        target = attrs.get("target_value", getattr(self.instance, "target_value", 1))
        current = attrs.get("current_value", getattr(self.instance, "current_value", 0))
        if target < 1:
            raise serializers.ValidationError({"target_value": "Target must be at least 1."})
        if current > target:
            raise serializers.ValidationError({"current_value": "Progress cannot exceed the target."})
        requested_status = attrs.get("status")
        if requested_status == Goal.Status.COMPLETED and current < target:
            raise serializers.ValidationError({"status": "A goal can only be completed after reaching its target."})
        return attrs
