from rest_framework import serializers

from .models import PlatformAccount, SyncRecord, VerificationChallenge


class SyncRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = SyncRecord
        fields = (
            "id", "status", "message", "problems_created", "problems_updated",
            "ratings_created", "contests_synced", "duration_ms", "created_at",
        )


class PlatformAccountSerializer(serializers.ModelSerializer):
    platform_label = serializers.CharField(source="get_platform_display", read_only=True)
    last_sync = SyncRecordSerializer(source="sync_records.first", read_only=True)
    verified = serializers.BooleanField(source="is_verified", read_only=True)
    verified_at = serializers.SerializerMethodField()

    class Meta:
        model = PlatformAccount
        fields = (
            "id", "platform", "platform_label", "handle", "status", "verified", "verified_at",
            "last_synced_at", "last_error", "auto_sync", "metadata", "last_sync",
            "created_at", "updated_at",
        )
        read_only_fields = (
            "id", "status", "verified", "verified_at", "last_synced_at", "last_error",
            "metadata", "last_sync", "created_at", "updated_at",
        )

    def get_verified_at(self, obj):
        return (obj.metadata or {}).get("verified_at")

    def validate_handle(self, value):
        value = value.strip()
        if not value or len(value) > 120:
            raise serializers.ValidationError("Enter a valid handle.")
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        platform = attrs.get("platform", getattr(self.instance, "platform", None))
        handle = attrs.get("handle", getattr(self.instance, "handle", ""))
        if self.instance is not None:
            if platform != self.instance.platform:
                raise serializers.ValidationError(
                    {"platform": "Remove this connection and add it again to change the platform."}
                )
            if (
                handle != self.instance.handle
                and self.instance.platform == PlatformAccount.Platform.CODEFORCES
                and self.instance.is_verified
            ):
                raise serializers.ValidationError(
                    {
                        "handle": (
                            "A verified Codeforces handle cannot be changed. Remove this "
                            "connection and connect again to verify a new handle."
                        )
                    }
                )
        if request:
            duplicates = PlatformAccount.objects.filter(user=request.user, platform=platform)
            if self.instance:
                duplicates = duplicates.exclude(pk=self.instance.pk)
            if duplicates.exists():
                raise serializers.ValidationError({"platform": "This platform is already connected."})
            if platform == PlatformAccount.Platform.CODEFORCES and handle:
                # Only a verified handle is reserved. Two unverified rows can share a
                # handle, and verification proves which owner is real.
                taken = PlatformAccount.objects.filter(
                    platform=PlatformAccount.Platform.CODEFORCES,
                    handle__iexact=handle,
                    metadata__has_key="verified_at",
                )
                if self.instance:
                    taken = taken.exclude(pk=self.instance.pk)
                if taken.exists():
                    raise serializers.ValidationError(
                        {"handle": "This Codeforces handle is already linked to another account."}
                    )
        return attrs


class VerificationChallengeSerializer(serializers.ModelSerializer):
    state_label = serializers.CharField(source="get_state_display", read_only=True)

    class Meta:
        model = VerificationChallenge
        fields = (
            "id", "handle", "state", "state_label", "attempts", "last_error",
            "expires_at", "verified_at", "first_name_restored", "created_at",
        )
        read_only_fields = fields


class ManualImportItemSerializer(serializers.Serializer):
    external_id = serializers.CharField(max_length=120)
    title = serializers.CharField(max_length=200)
    url = serializers.URLField(required=False, allow_blank=True, default="")
    difficulty = serializers.ChoiceField(
        choices=["unknown", "easy", "medium", "hard"], default="unknown"
    )
    rating = serializers.IntegerField(min_value=1, max_value=4000, required=False, allow_null=True, default=None)
    topics = serializers.ListField(
        child=serializers.CharField(max_length=60), required=False, default=list, max_length=30
    )
    solved_at = serializers.DateTimeField(required=False, allow_null=True, default=None)


class ManualImportSerializer(serializers.Serializer):
    items = ManualImportItemSerializer(many=True)

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError("Provide at least one item to import.")
        if len(value) > 500:
            raise serializers.ValidationError("Import at most 500 items at a time.")
        return value
