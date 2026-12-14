from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.problems.models import Problem

from .models import FriendRequest, Friendship

User = get_user_model()


class FriendTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username="alice", email="alice@example.com", password="StrongPass123!")
        self.bob = User.objects.create_user(username="bob", email="bob@example.com", password="StrongPass123!")
        self.carol = User.objects.create_user(username="carol", email="carol@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.alice)

    def test_request_accept_and_list(self):
        sent = self.client.post("/api/friends/request/", {"user_id": self.bob.pk}, format="json")
        self.assertEqual(sent.status_code, 201)
        self.assertEqual(FriendRequest.objects.count(), 1)

        self.client.force_authenticate(self.bob)
        incoming = self.client.get("/api/friends/").data["incoming"]
        self.assertEqual(len(incoming), 1)
        accepted = self.client.post(f"/api/friends/requests/{incoming[0]['id']}/accept/")
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(Friendship.objects.count(), 1)

        friends = self.client.get("/api/friends/").data["friends"]
        self.assertEqual([row["username"] for row in friends], ["alice"])

    def test_search_shows_pending_and_friend_state(self):
        self.client.post("/api/friends/request/", {"user_id": self.bob.pk}, format="json")
        response = self.client.get("/api/friends/search/?q=bo")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"][0]["username"], "bob")
        self.assertTrue(response.data["results"][0]["request_pending"])

    def test_cannot_add_self_or_duplicate(self):
        self.assertEqual(
            self.client.post("/api/friends/request/", {"user_id": self.alice.pk}, format="json").status_code,
            400,
        )
        self.client.post("/api/friends/request/", {"user_id": self.bob.pk}, format="json")
        self.assertEqual(
            self.client.post("/api/friends/request/", {"user_id": self.bob.pk}, format="json").status_code,
            400,
        )

    def test_remove_friend(self):
        self.client.post("/api/friends/request/", {"user_id": self.bob.pk}, format="json")
        self.client.force_authenticate(self.bob)
        request = FriendRequest.objects.get()
        self.client.post(f"/api/friends/requests/{request.pk}/accept/")
        removed = self.client.delete(f"/api/friends/{self.alice.pk}/")
        self.assertEqual(removed.status_code, 204)
        self.assertEqual(Friendship.objects.count(), 0)

    def test_leaderboard_friends_only_lists_friends(self):
        self.client.post("/api/friends/request/", {"user_id": self.bob.pk}, format="json")
        self.client.force_authenticate(self.bob)
        request = FriendRequest.objects.get()
        self.client.post(f"/api/friends/requests/{request.pk}/accept/")
        Problem.objects.create(
            user=self.bob, title="Solved", platform="codeforces", external_id="1A",
            url="https://codeforces.com/contest/1/problem/A", status=Problem.Status.SOLVED,
        )
        Problem.objects.create(
            user=self.carol, title="Other", platform="codeforces", external_id="2A",
            url="https://codeforces.com/contest/2/problem/A", status=Problem.Status.SOLVED,
        )
        rows = self.client.get("/api/leaderboard/?kind=friends").data["rows"]
        names = {row["display_name"] for row in rows}
        self.assertIn("bob", names)
        self.assertNotIn("carol", names)
