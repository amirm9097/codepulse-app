"""Create an optional local demo account with realistic sample records.

The command is a development-only tool. It refuses to run when DEBUG=False,
is never run automatically, and is not exposed by the frontend. Existing demo
records are left untouched.
"""
import random
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import Profile
from apps.contests.models import Contest, RatingHistory
from apps.goals.models import Goal
from apps.integrations.models import PlatformAccount
from apps.problems.models import Problem, ProblemAttempt
from apps.reviews.models import Review

User = get_user_model()

PROBLEMS = [
    ("Watermelon", "codeforces", "4A", "easy", ["implementation", "math"], "solved"),
    ("Two Sum", "leetcode", "1", "easy", ["arrays", "hashing"], "solved"),
    ("Longest Substring Without Repeating Characters", "leetcode", "3", "medium", ["sliding window", "strings"], "solved"),
    ("Binary Search", "leetcode", "704", "easy", ["binary search"], "solved"),
    ("Edit Distance", "codeforces", "102B", "hard", ["dynamic programming", "strings"], "attempted"),
    ("Coin Change", "leetcode", "322", "medium", ["dynamic programming"], "solved"),
    ("Dijkstra Shortest Path", "codeforces", "20C", "medium", ["graphs", "shortest paths"], "solved"),
    ("Course Schedule", "leetcode", "207", "medium", ["graphs", "topological sort"], "attempted"),
    ("Merge Sort Practice", "atcoder", "abc001_a", "easy", ["sorting"], "solved"),
    ("Segment Tree Range Sum", "codeforces", "339D", "hard", ["data structures", "segment tree"], "unsolved"),
    ("N-Queens", "leetcode", "51", "hard", ["backtracking"], "attempted"),
    ("Maximum Subarray", "leetcode", "53", "medium", ["dynamic programming", "arrays"], "solved"),
    ("Valid Parentheses", "leetcode", "20", "easy", ["stack", "strings"], "solved"),
    ("Longest Increasing Subsequence", "codeforces", "1304D", "hard", ["dynamic programming", "greedy"], "unsolved"),
    ("Quera Factorial", "quera", "123", "easy", ["math"], "solved"),
    ("Tree Diameter", "codeforces", "455C", "hard", ["trees", "graphs"], "unsolved"),
    ("Chef and Strings", "codechef", "CHSTR", "medium", ["strings"], "solved"),
    ("Kth Largest Element", "leetcode", "215", "medium", ["heap", "sorting"], "solved"),
    ("Jump Game II", "leetcode", "45", "medium", ["greedy", "dynamic programming"], "attempted"),
    ("Count Inversions", "atcoder", "abc190_d", "medium", ["sorting", "data structures"], "unsolved"),
    ("Flood Fill", "leetcode", "733", "easy", ["graphs", "dfs"], "solved"),
    ("Bit Counting", "codeforces", "579A", "easy", ["bit manipulation"], "solved"),
]


class Command(BaseCommand):
    help = "Create a demo account with sample progress data."

    def add_arguments(self, parser):
        parser.add_argument("--email", default="demo@codepulse.local")
        parser.add_argument("--password", default="DemoPass12345!")
        parser.add_argument("--username", default="demo")

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "seed_demo is a development-only command and refuses to run when DJANGO_DEBUG=False."
            )
        email = options["email"].lower()
        user, created = User.objects.get_or_create(
            email=email,
            defaults={"username": options["username"]},
        )
        if created:
            user.set_password(options["password"])
            user.save()
        Profile.objects.get_or_create(user=user, defaults={"display_name": "Demo Programmer", "theme": "dark"})
        if PlatformAccount.objects.filter(user=user).exists():
            self.stdout.write(self.style.WARNING(
                "This account has a live platform connection. Sample records were not added."
            ))
            return
        if Problem.objects.filter(user=user).exists():
            self.stdout.write(self.style.WARNING("Demo data already exists; nothing changed."))
            return

        now = timezone.now()
        random.seed(7)
        for index, (title, platform, external_id, difficulty, topics, status) in enumerate(PROBLEMS):
            solved = status == "solved"
            problem = Problem.objects.create(
                user=user,
                title=title,
                platform=platform,
                external_id=external_id,
                url="",
                difficulty=difficulty,
                status=status,
                topics=topics,
                is_bookmarked=index % 7 == 0,
                personal_notes="Review the key idea before the next contest." if index % 5 == 0 else "",
                solving_time_minutes=random.randint(15, 120),
                solved_at=now - timedelta(days=random.randint(0, 120)) if solved else None,
            )
            if index % 4 == 0:
                ProblemAttempt.objects.create(
                    problem=problem,
                    outcome=ProblemAttempt.Outcome.SOLVED if solved else ProblemAttempt.Outcome.FAILED,
                    duration_minutes=random.randint(20, 90),
                    note="Practiced with a timed session.",
                )
            if solved and index % 5 == 0:
                Review.objects.create(
                    user=user,
                    problem=problem,
                    due_at=now - timedelta(days=1) if index % 10 == 0 else now + timedelta(days=index % 5 + 1),
                    interval_days=4,
                    repetitions=1,
                    last_rating="good",
                    priority=Review.Priority.HIGH if index % 10 == 0 else Review.Priority.MEDIUM,
                )

        Goal.objects.create(
            user=user,
            title="Solve 30 problems this month",
            category=Goal.Category.PRACTICE,
            target_value=30,
            current_value=14,
            deadline=timezone.localdate() + timedelta(days=12),
            reminder=True,
        )
        Goal.objects.create(
            user=user,
            title="Reach Codeforces 1400",
            category=Goal.Category.RATING,
            target_value=1400,
            current_value=1280,
            deadline=timezone.localdate() + timedelta(days=60),
        )
        Goal.objects.create(
            user=user,
            title="Master Dynamic Programming",
            category=Goal.Category.TOPIC,
            target_value=10,
            current_value=4,
            deadline=timezone.localdate() + timedelta(days=30),
        )

        base = now - timedelta(days=200)
        rating = 1100
        for step in range(6):
            rating += random.choice([12, 24, -8, 35, 18])
            start = base + timedelta(days=step * 30)
            Contest.objects.create(
                user=user,
                name=f"Codeforces Round {900 + step}",
                platform="codeforces",
                external_id=f"round-{step}",
                start_at=start,
                end_at=start + timedelta(hours=2),
                status=Contest.Status.COMPLETED,
                rank=random.randint(900, 5000),
                rating_before=rating - 12,
                rating_after=rating,
                solved_count=random.randint(1, 4),
                total_problems=6,
            )
            RatingHistory.objects.create(
                user=user,
                platform="codeforces",
                rating=rating,
                recorded_at=start,
                rank=random.randint(900, 5000),
            )
        upcoming = now + timedelta(days=4)
        Contest.objects.create(
            user=user,
            name="Codeforces Round 1000 (Div. 2)",
            platform="codeforces",
            external_id="upcoming-1000",
            start_at=upcoming,
            end_at=upcoming + timedelta(hours=2),
            status=Contest.Status.UPCOMING,
            url="https://codeforces.com/contests",
            reminder=True,
        )

        self.stdout.write(self.style.SUCCESS(
            f"Demo account ready: {email} / {options['password']}"
        ))
