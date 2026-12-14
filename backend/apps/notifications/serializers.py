from rest_framework import serializers

from .models import Notification, NotificationPreference


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ("id", "kind", "title", "message", "url", "is_read", "created_at")
        read_only_fields = ("id", "kind", "title", "message", "url", "created_at")


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = (
            "daily", "learning", "competition", "team", "account", "achievements",
            "in_app", "email", "push", "weekly_digest", "monthly_digest",
            "quiet_start", "quiet_end", "timezone", "updated_at",
        )
        read_only_fields = ("updated_at",)

    def validate(self, attrs):
        start = attrs.get("quiet_start", getattr(self.instance, "quiet_start", None))
        end = attrs.get("quiet_end", getattr(self.instance, "quiet_end", None))
        for value in (start, end):
            if value is not None and not 0 <= value <= 23:
                raise serializers.ValidationError("Quiet hours must be between 0 and 23.")
        if (start is None) != (end is None):
            raise serializers.ValidationError("Set both quiet hour fields, or clear both.")
        return attrs
