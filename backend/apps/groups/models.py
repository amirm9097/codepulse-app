import secrets

from django.conf import settings
from django.db import models

MAX_GROUP_SIZE = 50


def new_group_code():
    return secrets.token_urlsafe(6).upper().replace("-", "").replace("_", "")[:8]


class Group(models.Model):
    """A small private group. Joining needs the code, so groups stay quiet."""

    name = models.CharField(max_length=60)
    avatar = models.ImageField(upload_to="group-avatars/", blank=True, null=True)
    code = models.CharField(max_length=12, unique=True, default=new_group_code)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="owned_groups")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class GroupMember(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="group_memberships")
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["joined_at"]
        constraints = [models.UniqueConstraint(fields=["group", "user"], name="unique_group_member")]

    def __str__(self):
        return f"{self.user} in {self.group}"
