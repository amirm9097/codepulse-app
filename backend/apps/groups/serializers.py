from rest_framework import serializers

from .models import Group


class GroupSerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()
    is_owner = serializers.SerializerMethodField()

    class Meta:
        model = Group
        fields = ("id", "name", "code", "member_count", "is_owner", "created_at")
        read_only_fields = ("id", "code", "created_at")

    def get_member_count(self, obj):
        count = getattr(obj, "member_total", None)
        if count is not None:
            return count
        return obj.members.count()

    def get_is_owner(self, obj):
        request = self.context.get("request")
        return bool(request and obj.owner_id == request.user.pk)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Enter a group name.")
        return value
