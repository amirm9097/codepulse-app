"""Friend requests and the friend list."""
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.notifications.models import Notification
from apps.notifications.services import notify

from .models import FriendRequest, Friendship

User = get_user_model()
MAX_FRIENDS = 200


class FriendError(Exception):
    pass


def _pair(a, b):
    return (a, b) if a.pk < b.pk else (b, a)


def are_friends(user, other):
    first, second = _pair(user, other)
    return Friendship.objects.filter(user1=first, user2=second).exists()


def request_friend(actor, target_id):
    target = User.objects.filter(pk=target_id, is_active=True).first()
    if not target:
        raise FriendError("Player not found.")
    if target.pk == actor.pk:
        raise FriendError("You cannot add yourself.")
    if are_friends(actor, target):
        raise FriendError("You are already friends.")

    # If the other user already asked, accept that request instead.
    reverse = FriendRequest.objects.filter(
        from_user=target, to_user=actor, status=FriendRequest.Status.PENDING
    ).first()
    if reverse:
        return respond(actor, reverse.pk, True)

    existing = FriendRequest.objects.filter(
        from_user=actor, to_user=target, status=FriendRequest.Status.PENDING
    ).first()
    if existing:
        raise FriendError("A request is already waiting for this player.")
    if Friendship.objects.filter(Q(user1=actor) | Q(user2=actor)).count() >= MAX_FRIENDS:
        raise FriendError("Your friend list is full.")

    request = FriendRequest.objects.create(from_user=actor, to_user=target)
    notify(
        target,
        "New friend request",
        f"{actor.username} wants to be friends.",
        kind=Notification.Kind.CONTEST,
        url="/friends",
    )
    return request


@transaction.atomic
def respond(user, request_id, accept):
    request = (
        FriendRequest.objects.select_for_update()
        .filter(pk=request_id, to_user=user, status=FriendRequest.Status.PENDING)
        .first()
    )
    if not request:
        raise FriendError("This request is not available.")
    request.status = FriendRequest.Status.ACCEPTED if accept else FriendRequest.Status.DECLINED
    request.responded_at = timezone.now()
    request.save(update_fields=["status", "responded_at"])
    if accept:
        first, second = _pair(request.from_user, request.to_user)
        Friendship.objects.get_or_create(user1=first, user2=second)
        notify(
            request.from_user,
            "Friend request accepted",
            f"{user.username} accepted your friend request.",
            kind=Notification.Kind.CONTEST,
            url="/friends",
        )
    return request


def remove_friend(user, other_id):
    other = User.objects.filter(pk=other_id).first()
    if not other:
        raise FriendError("Player not found.")
    first, second = _pair(user, other)
    deleted, _ = Friendship.objects.filter(user1=first, user2=second).delete()
    if not deleted:
        raise FriendError("This player is not in your friend list.")
    return True


def friend_ids(user):
    rows = Friendship.objects.filter(Q(user1=user) | Q(user2=user))
    ids = set()
    for row in rows:
        ids.add(row.user2_id if row.user1_id == user.pk else row.user1_id)
    ids.add(user.pk)
    return ids


def friend_list(user):
    ids = friend_ids(user) - {user.pk}
    return User.objects.filter(pk__in=ids).select_related("profile", "competitive")
