from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.permissions import IsAdminUser
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from apps.accounts.views import (
    ChangePasswordView,
    CodepulseTokenObtainPairView,
    DataExportView,
    DeleteAvatarView,
    LogoutView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    ProfileView,
    PublicProfileView,
    RegisterView,
)
from apps.competition.views import (
    BattleActionView,
    BattleDetailView,
    BattleListView,
    BattleOpponentsView,
    LeaderboardView,
    MatchmakingView,
    TeamActionView,
    TeamCompetitionActionView,
    TeamCompetitionDetailView,
    TeamCandidatesView,
    TeamCompetitionListView,
    TeamDetailView,
    TeamInvitationActionView,
    TeamJoinByCodeView,
    TeamListView,
    TeamMemberView,
    TournamentActionView,
    TournamentDetailView,
    TournamentListView,
    TournamentMatchVerifyView,
    TrophyListView,
)
from apps.contests.views import ContestViewSet, RatingHistoryViewSet
from apps.core.views import (
    AnalyticsView,
    DailyPlanView,
    HealthView,
    OverviewView,
    PingView,
    RecapCardView,
    RecapHistoryView,
    RecapView,
    SearchView,
    SiteModulesView,
    StreakFreezeView,
    StreakView,
    WeakTopicsView,
    WeeklySummaryView,
)
from apps.daily.views import DailyStageActionView, DailyView
from apps.friends.views import (
    FriendListView,
    FriendRemoveView,
    FriendRequestActionView,
    FriendRequestView,
    FriendSearchView,
)
from apps.goals.views import GoalViewSet
from apps.groups.views import GroupViewSet
from apps.integrations.views import PlatformAccountViewSet
from apps.learning.views import (
    EnrollView,
    LearningPathDetailView,
    LearningPathListView,
    LearningProgressView,
    TopicActionView,
)
from apps.notifications.views import NotificationPreferenceView, NotificationViewSet
from apps.problems.offline import OfflineSyncView
from apps.problems.views import ProblemViewSet
from apps.reviews.views import ReviewViewSet

router = DefaultRouter()
router.register("problems", ProblemViewSet, basename="problem")
router.register("goals", GoalViewSet, basename="goal")
router.register("reviews", ReviewViewSet, basename="review")
router.register("contests", ContestViewSet, basename="contest")
router.register("rating-history", RatingHistoryViewSet, basename="rating-history")
router.register("integrations", PlatformAccountViewSet, basename="integration")
router.register("notifications", NotificationViewSet, basename="notification")
router.register("groups", GroupViewSet, basename="group")

urlpatterns = [
    path("i18n/", include("django.conf.urls.i18n")),
    path(f"{settings.ADMIN_URL_PATH.strip('/') or 'admin'}/", admin.site.urls),
    path("api/modules/", SiteModulesView.as_view(), name="site-modules"),
    path("api/token/", CodepulseTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/auth/register/", RegisterView.as_view(), name="register"),
    path("api/auth/profile/", ProfileView.as_view(), name="profile"),
    path("api/auth/avatar/", DeleteAvatarView.as_view(), name="delete-avatar"),
    path("api/auth/change-password/", ChangePasswordView.as_view(), name="change-password"),
    path("api/auth/logout/", LogoutView.as_view(), name="logout"),
    path("api/auth/password-reset/", PasswordResetRequestView.as_view(), name="password-reset"),
    path("api/auth/password-reset/confirm/", PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
    path("api/auth/export/", DataExportView.as_view(), name="data-export"),
    path("api/overview/", OverviewView.as_view(), name="overview"),
    path("api/plan/", DailyPlanView.as_view(), name="daily-plan"),
    path("api/analytics/", AnalyticsView.as_view(), name="analytics"),
    path("api/analytics/weak-topics/", WeakTopicsView.as_view(), name="analytics-weak-topics"),
    path("api/analytics/streak/", StreakView.as_view(), name="analytics-streak"),
    path("api/analytics/streak/freeze/", StreakFreezeView.as_view(), name="analytics-streak-freeze"),
    path("api/analytics/weekly-summary/", WeeklySummaryView.as_view(), name="analytics-weekly-summary"),
    path("api/recaps/", RecapView.as_view(), name="recaps"),
    path("api/recaps/history/", RecapHistoryView.as_view(), name="recap-history"),
    path("api/recaps/card.png", RecapCardView.as_view(), name="recap-card"),
    # Three-stage daily practice
    path("api/daily/", DailyView.as_view(), name="daily"),
    path("api/daily/<int:pk>/<str:action>/", DailyStageActionView.as_view(), name="daily-action"),
    # Learning paths
    path("api/learning/paths/", LearningPathListView.as_view(), name="learning-paths"),
    path("api/learning/paths/<slug:slug>/", LearningPathDetailView.as_view(), name="learning-path"),
    path("api/learning/paths/<slug:slug>/enroll/", EnrollView.as_view(), name="learning-enroll"),
    path("api/learning/topics/<slug:slug>/<str:action>/", TopicActionView.as_view(), name="learning-topic-action"),
    path("api/learning/progress/", LearningProgressView.as_view(), name="learning-progress"),
    # Battles and matchmaking
    path("api/battles/", BattleListView.as_view(), name="battles"),
    path("api/battles/opponents/", BattleOpponentsView.as_view(), name="battle-opponents"),
    path("api/battles/<int:pk>/", BattleDetailView.as_view(), name="battle-detail"),
    path("api/battles/<int:pk>/<str:action>/", BattleActionView.as_view(), name="battle-action"),
    path("api/matchmaking/", MatchmakingView.as_view(), name="matchmaking"),
    # Tournaments, trophies, leaderboard
    path("api/tournaments/", TournamentListView.as_view(), name="tournaments"),
    path("api/tournaments/<slug:slug>/", TournamentDetailView.as_view(), name="tournament-detail"),
    path("api/tournaments/<slug:slug>/<str:action>/", TournamentActionView.as_view(), name="tournament-action"),
    path(
        "api/tournaments/<slug:slug>/matches/<int:match_id>/verify/",
        TournamentMatchVerifyView.as_view(),
        name="tournament-match-verify",
    ),
    path("api/trophies/", TrophyListView.as_view(), name="trophies"),
    path("api/leaderboard/", LeaderboardView.as_view(), name="leaderboard"),
    # Teams and team competitions
    path("api/teams/", TeamListView.as_view(), name="teams"),
    path("api/teams/candidates/", TeamCandidatesView.as_view(), name="team-candidates"),
    path("api/teams/join-code/", TeamJoinByCodeView.as_view(), name="team-join-code"),
    path("api/teams/<slug:slug>/", TeamDetailView.as_view(), name="team-detail"),
    path("api/teams/<slug:slug>/<str:action>/", TeamActionView.as_view(), name="team-action"),
    path("api/teams/<slug:slug>/members/<int:user_id>/", TeamMemberView.as_view(), name="team-member"),
    path("api/team-invitations/<int:pk>/<str:action>/", TeamInvitationActionView.as_view(), name="team-invitation"),
    path("api/team-competitions/", TeamCompetitionListView.as_view(), name="team-competitions"),
    path("api/team-competitions/<slug:slug>/", TeamCompetitionDetailView.as_view(), name="team-competition-detail"),
    path(
        "api/team-competitions/<slug:slug>/<str:action>/",
        TeamCompetitionActionView.as_view(),
        name="team-competition-action",
    ),
    # Friends
    path("api/friends/", FriendListView.as_view(), name="friends"),
    path("api/friends/search/", FriendSearchView.as_view(), name="friend-search"),
    path("api/friends/request/", FriendRequestView.as_view(), name="friend-request"),
    path("api/friends/requests/<int:pk>/<str:action>/", FriendRequestActionView.as_view(), name="friend-request-action"),
    path("api/friends/<int:user_id>/", FriendRemoveView.as_view(), name="friend-remove"),
    path("api/notifications/preferences/", NotificationPreferenceView.as_view(), name="notification-preferences"),
    path("api/offline/sync/", OfflineSyncView.as_view(), name="offline-sync"),
    path("api/public/profile/<str:token>/", PublicProfileView.as_view(), name="public-profile"),
    path("api/search/", SearchView.as_view(), name="search"),
    path("api/health/", HealthView.as_view(), name="health"),
    path("api/ping/", PingView.as_view(), name="ping"),
    path("api/auth/", include("rest_framework.urls")),
    path("api/", include(router.urls)),
    path("api/schema/", SpectacularAPIView.as_view(permission_classes=[IsAdminUser]), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema", permission_classes=[IsAdminUser]),
        name="swagger-ui",
    ),
]

# Local media files (avatar uploads). Production stores avatars in object
# storage, so Django serves uploads only with the local filesystem backend.
if settings.STORAGES["default"]["BACKEND"] == "django.core.files.storage.FileSystemStorage":
    urlpatterns += [re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT})]
