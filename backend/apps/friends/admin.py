from django.contrib import admin

from .models import FriendRequest, Friendship


@admin.register(FriendRequest)
class FriendRequestAdmin(admin.ModelAdmin):
    list_display = ("from_user", "to_user", "status", "created_at", "responded_at")
    list_filter = ("status", "created_at")
    search_fields = ("from_user__email", "from_user__username", "to_user__email", "to_user__username")
    readonly_fields = ("created_at", "responded_at")
    actions = ("accept_requests", "decline_requests")

    @admin.action(description="Accept the selected friend requests")
    def accept_requests(self, request, queryset):
        from .services import respond

        done = 0
        for row in queryset.filter(status=FriendRequest.Status.PENDING):
            try:
                respond(row.to_user, row.pk, True)
                done += 1
            except Exception:  # noqa: BLE001 - one bad row must not stop the rest
                continue
        self.message_user(request, f"{done} friend request(s) accepted.")

    @admin.action(description="Decline the selected friend requests")
    def decline_requests(self, request, queryset):
        from .services import respond

        done = 0
        for row in queryset.filter(status=FriendRequest.Status.PENDING):
            try:
                respond(row.to_user, row.pk, False)
                done += 1
            except Exception:  # noqa: BLE001
                continue
        self.message_user(request, f"{done} friend request(s) declined.")


@admin.register(Friendship)
class FriendshipAdmin(admin.ModelAdmin):
    list_display = ("user1", "user2", "created_at")
    search_fields = ("user1__email", "user1__username", "user2__email", "user2__username")
