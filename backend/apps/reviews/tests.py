from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.problems.models import Problem

from .models import Review, ReviewEvent

User = get_user_model()


class ReviewSecurityAndSchedulingTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="owner", email="owner@example.com", password="StrongPass123!")
        self.other = User.objects.create_user(username="other", email="other@example.com", password="StrongPass123!")
        self.problem = Problem.objects.create(user=self.owner, title="Two Sum")
        self.other_problem = Problem.objects.create(user=self.other, title="Private problem")
        self.client = APIClient()
        self.client.force_authenticate(self.owner)

    def test_cannot_add_another_users_problem_to_review_queue(self):
        response = self.client.post("/api/reviews/", {"problem": self.other_problem.id}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Review.objects.filter(user=self.owner).exists())

    def test_cannot_reassign_existing_review_to_another_users_problem(self):
        review = Review.objects.create(user=self.owner, problem=self.problem)
        response = self.client.patch(
            f"/api/reviews/{review.id}/", {"problem": self.other_problem.id}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        review.refresh_from_db()
        self.assertEqual(review.problem_id, self.problem.id)

    def test_duplicate_review_is_rejected(self):
        Review.objects.create(user=self.owner, problem=self.problem)
        response = self.client.post("/api/reviews/", {"problem": self.problem.id}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_complete_review_records_event_and_updates_due_date(self):
        review = Review.objects.create(user=self.owner, problem=self.problem)
        response = self.client.post(f"/api/reviews/{review.id}/complete/", {"rating": "good"}, format="json")
        self.assertEqual(response.status_code, 200)
        review.refresh_from_db()
        self.assertEqual(review.repetitions, 1)
        self.assertEqual(review.interval_days, 4)
        self.assertEqual(ReviewEvent.objects.filter(review=review).count(), 1)

    def test_again_resets_repetitions_and_schedules_tomorrow(self):
        review = Review.objects.create(
            user=self.owner, problem=self.problem, repetitions=4, interval_days=20, ease_factor=2.5
        )
        response = self.client.post(f"/api/reviews/{review.id}/complete/", {"rating": "again"}, format="json")
        self.assertEqual(response.status_code, 200)
        review.refresh_from_db()
        self.assertEqual(review.repetitions, 0)
        self.assertEqual(review.interval_days, 1)
        self.assertLess(review.ease_factor, 2.5)

    def test_easy_grows_interval(self):
        review = Review.objects.create(
            user=self.owner, problem=self.problem, repetitions=2, interval_days=10, ease_factor=2.5
        )
        self.client.post(f"/api/reviews/{review.id}/complete/", {"rating": "easy"}, format="json")
        review.refresh_from_db()
        self.assertEqual(review.interval_days, 30)
        self.assertEqual(review.repetitions, 3)

    def test_invalid_rating_is_rejected(self):
        review = Review.objects.create(user=self.owner, problem=self.problem)
        response = self.client.post(f"/api/reviews/{review.id}/complete/", {"rating": "excellent"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(ReviewEvent.objects.filter(review=review).count(), 0)

    def test_review_endpoint_does_not_disclose_other_users_reviews(self):
        Review.objects.create(user=self.other, problem=self.other_problem)
        response = self.client.get("/api/reviews/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 0)

    def test_due_and_stats(self):
        due = Review.objects.create(user=self.owner, problem=self.problem, due_at=timezone.now() - timedelta(days=1))
        Review.objects.create(
            user=self.owner,
            problem=Problem.objects.create(user=self.owner, title="Future"),
            due_at=timezone.now() + timedelta(days=3),
        )
        response = self.client.get("/api/reviews/due/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], due.id)
        self.client.post(f"/api/reviews/{due.id}/complete/", {"rating": "good"}, format="json")
        stats = self.client.get("/api/reviews/stats/").data
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["reviewed_30d"], 1)
        self.assertEqual(stats["retention_rate"], 100)
