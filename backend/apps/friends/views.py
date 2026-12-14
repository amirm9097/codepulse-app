from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.problems.models import Problem

from .models import FriendRequest
from .services import FriendError, are_friends, friend_list, remove_friend, request_friend, respond

User = get_user_model()


def _display(user):
    profile = getattr(user, "profile", None)
    return profile.display_name if profile and profile.display_name else user.username


def _avatar(profile, request):
    if not profile or not profile.avatar:
        return ""
    try:
        return request.build_absolute_uri(profile.avatar.url) if request else profile.avatar.url
    except ValueError:
        return ""


def _row(user, request=None):
    profile = getattr(user, "profile", None)
    competitive = getattr(user, "competitive", None)
    return {
        "user_id": user.pk,
        "username": user.username,
        "display_name": _display(user),
        "avatar_url": _avatar(profile, request),
        "competitive_rating": competitive.rating if competitive else 1200,
        "solved": Problem.objects.filter(user=user, status=Problem.Status.SOLVED).count(),
    }


def _pending_row(request):
    return {
        "id": request.pk,
        "user_id": request.from_user_id,
        "display_name": _display(request.from_user),
        "created_at": request.created_at,
    }


class FriendListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        friends = list(friend_list(request.user))
        friend_ids = {row.pk for row in friends}
        incoming = FriendRequest.objects.filter(
            to_user=request.user, status=FriendRequest.Status.PENDING
        ).select_related("from_user", "from_user__profile")
        outgoing = FriendRequest.objects.filter(
            from_user=request.user, status=FriendRequest.Status.PENDING
        ).select_related("to_user", "to_user__profile")
        return Response({
            "friends": [
                {**_row(user, request), "is_friend": True, "request_pending": False}
                for user in friends
            ],
            "incoming": [_pending_row(row) for row in incoming],
            "outgoing": [
                {
                    "id": row.pk,
                    "user_id": row.to_user_id,
                    "display_name": _display(row.to_user),
                }
                for row in outgoing
            ],
            "friend_ids": sorted(friend_ids),
        })


class FriendSearchView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        query = (request.query_params.get("q") or "").strip()
        if len(query) < 2:
            return Response({"results": []})
        users = (
            User.objects.filter(is_active=True)
            .exclude(pk=request.user.pk)
            .filter(Q(username__icontains=query) | Q(profile__display_name__icontains=query))
            .select_related("profile", "competitive")[:10]
        )
        friend_ids = {user.pk for user in friend_list(request.user)}
        pending_ids = set(
            FriendRequest.objects.filter(
                from_user=request.user, status=FriendRequest.Status.PENDING
            ).values_list("to_user_id", flat=True)
        )
        return Response({"results": [
            {
                **_row(user, request),
                "is_friend": user.pk in friend_ids,
                "request_pending": user.pk in pending_ids,
            }
            for user in users
        ]})


class FriendRequestView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            row = request_friend(request.user, request.data.get("user_id"))
        except FriendError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"id": row.pk, "status": row.status}, status=status.HTTP_201_CREATED)


class FriendRequestActionView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, action):
        if action not in ("accept", "decline"):
            return Response({"detail": "Unknown action."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            row = respond(request.user, pk, action == "accept")
        except FriendError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"id": row.pk, "status": row.status})


class FriendRemoveView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, user_id):
        try:
            remove_friend(request.user, user_id)
        except FriendError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)
