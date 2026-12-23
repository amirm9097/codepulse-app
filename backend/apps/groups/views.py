from uuid import uuid4

from django.db import transaction
from django.db.models import Count
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.accounts.models import Profile
from apps.accounts.views import validate_avatar_file
from apps.core.services.analytics import team_headline_stats

from .models import MAX_GROUP_SIZE, Group, GroupMember
from .serializers import GroupSerializer


class GroupViewSet(viewsets.ModelViewSet):
    serializer_class = GroupSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return (
            Group.objects.filter(members__user=self.request.user)
            .annotate(member_total=Count("members"))
            .distinct()
        )

    def perform_create(self, serializer):
        if Group.objects.filter(owner=self.request.user).count() >= 20:
            raise ValidationError({"name": "You already own 20 groups."})
        with transaction.atomic():
            group = serializer.save(owner=self.request.user)
            GroupMember.objects.create(group=group, user=self.request.user)

    def perform_update(self, serializer):
        if serializer.instance.owner_id != self.request.user.pk:
            raise PermissionDenied("Only the owner can edit this group.")
        serializer.save()

    def perform_destroy(self, instance):
        if instance.owner_id != self.request.user.pk:
            raise PermissionDenied("Only the owner can delete this group.")
        instance.delete()

    @action(detail=True, methods=["post", "delete"])
    def avatar(self, request, pk=None):
        group = self.get_object()
        if group.owner_id != request.user.pk:
            raise PermissionDenied("Only the owner can change the group picture.")
        if request.method == "DELETE":
            if group.avatar:
                group.avatar.delete(save=False)
            group.avatar = None
            group.save(update_fields=["avatar"])
            return Response(self.get_serializer(group).data)
        uploaded = request.FILES.get("avatar")
        if not uploaded:
            return Response({"avatar": ["Choose an image file."]}, status=status.HTTP_400_BAD_REQUEST)
        try:
            extension = validate_avatar_file(uploaded)
        except ValueError as exc:
            return Response({"avatar": [str(exc)]}, status=status.HTTP_400_BAD_REQUEST)
        uploaded.name = f"group-{group.pk}-{uuid4().hex[:12]}{extension}"
        if group.avatar:
            group.avatar.delete(save=False)
        group.avatar = uploaded
        group.save(update_fields=["avatar"])
        return Response(self.get_serializer(group).data)

    @action(detail=False, methods=["post"])
    def join(self, request):
        code = str(request.data.get("code") or "").strip().upper()
        if not code:
            raise ValidationError({"code": "Enter a group code."})
        group = Group.objects.filter(code=code).first()
        if not group:
            return Response({"detail": "No group has this code."}, status=status.HTTP_404_NOT_FOUND)
        if group.members.filter(user=request.user).exists():
            return Response({"detail": "You are already in this group."}, status=status.HTTP_400_BAD_REQUEST)
        if group.members.count() >= MAX_GROUP_SIZE:
            return Response({"detail": "This group is full."}, status=status.HTTP_400_BAD_REQUEST)
        GroupMember.objects.create(group=group, user=request.user)
        return Response(self.get_serializer(group).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def leave(self, request, pk=None):
        group = self.get_object()
        if group.owner_id == request.user.pk:
            return Response(
                {"detail": "The owner cannot leave. Delete the group instead."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        GroupMember.objects.filter(group=group, user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get"])
    def leaderboard(self, request, pk=None):
        group = self.get_object()
        members = list(group.members.select_related("user"))
        profiles = {
            profile.user_id: profile
            for profile in Profile.objects.filter(user_id__in=[member.user_id for member in members])
        }
        active = [member for member in members if member.user.is_active]
        stats_by_user = team_headline_stats([member.user_id for member in active])
        rows = []
        for member in active:
            user = member.user
            stats = stats_by_user[user.pk]
            profile = profiles.get(user.pk)
            solved = stats["profile_solved"] if stats["profile_solved"] is not None else stats["solved"]
            rows.append({
                "user_id": user.pk,
                "display_name": (profile.display_name if profile and profile.display_name else user.username),
                "avatar_url": (
                    request.build_absolute_uri(profile.avatar.url) if profile and profile.avatar else None
                ),
                "solved": solved,
                "streak": stats["streak"],
                "solved_this_week": stats["solved_this_week"],
                "current_rating": stats["current_rating"],
                "max_rating": stats["max_rating"],
                "is_me": user.pk == request.user.pk,
            })
        rows.sort(key=lambda row: (-row["solved"], -row["streak"], row["display_name"].lower()))
        return Response({"group": self.get_serializer(group).data, "rows": rows})
