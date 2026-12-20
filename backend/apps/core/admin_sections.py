"""Sections of the control center and the model to section mapping.

The owner always has every section. Each admin gets only the sections the
owner grants. Every admin URL is checked against this mapping, so hiding a
sidebar link is never the only protection.
"""

SECTION_DEFS = [
    (
        "random_competition",
        "Random competition",
        "Start elimination and ranked competitions",
        "⚔",
    ),
    (
        "competition_history",
        "Competition history",
        "View, edit, and delete competition history",
        "◷",
    ),
    (
        "player_history",
        "Player history",
        "View and delete the history of a player",
        "▤",
    ),
    (
        "email",
        "Send email / notice",
        "Send email and in-app notifications",
        "✉",
    ),
    (
        "website",
        "Website sections",
        "Turn public website sections on or off",
        "⏻",
    ),
    (
        "people",
        "People & profiles",
        "Users, profiles, platform accounts, verification, and sync records",
        "◉",
    ),
    (
        "community",
        "Community",
        "Friends, groups, and goals",
        "▦",
    ),
    (
        "competition",
        "Competition management",
        "Settings, ratings, battles, tournaments, trophies, and teams",
        "♛",
    ),
    (
        "practice",
        "Contests & practice",
        "Contests, problems, reviews, daily practice, and learning paths",
        "◇",
    ),
    (
        "security",
        "Messaging & security",
        "Notifications, tokens, and remote catalogs",
        "⚿",
    ),
]

ALL_SECTION_KEYS = [item[0] for item in SECTION_DEFS]

# Every model registered in the control center belongs to exactly one section.
MODEL_SECTIONS = {
    "auth.group": "people",
    "accounts.user": "people",
    "accounts.profile": "people",
    "integrations.platformaccount": "people",
    "integrations.verificationchallenge": "people",
    "integrations.syncrecord": "people",
    "core.sitemodule": "website",
    "friends.friendrequest": "community",
    "friends.friendship": "community",
    "groups.group": "community",
    "groups.groupmember": "community",
    "goals.goal": "community",
    "goals.goalprogress": "community",
    "competition.competitionsetting": "competition",
    "competition.competitiveprofile": "competition",
    "competition.battle": "competition",
    "competition.matchmakingticket": "competition",
    "competition.tournament": "competition",
    "competition.tournamentregistration": "competition",
    "competition.tournamentmatch": "competition",
    "competition.trophy": "competition",
    "competition.team": "competition",
    "competition.teammembership": "competition",
    "competition.teaminvitation": "competition",
    "competition.teamcompetition": "competition",
    "competition.teamregistration": "competition",
    "competition.teamsubmission": "competition",
    "contests.contest": "practice",
    "contests.contestproblem": "practice",
    "contests.problembankentry": "practice",
    "contests.ratinghistory": "practice",
    "contests.upcomingcontest": "practice",
    "problems.problem": "practice",
    "problems.problemattempt": "practice",
    "reviews.review": "practice",
    "reviews.reviewevent": "practice",
    "daily.dailystage": "practice",
    "daily.recommendationlog": "practice",
    "daily.recommendationfeedback": "practice",
    "learning.learningpath": "practice",
    "learning.learningtopic": "practice",
    "learning.pathenrollment": "practice",
    "learning.learningprogress": "practice",
    "notifications.notification": "security",
    "notifications.notificationpreference": "security",
    "integrations.remotecatalog": "security",
    "token_blacklist.outstandingtoken": "security",
    "token_blacklist.blacklistedtoken": "security",
}

# Custom control center paths, relative to the admin root.
CUSTOM_PATH_SECTIONS = {
    "codepulse/random-competition": "random_competition",
    "codepulse/competition-history": "competition_history",
    "codepulse/player-history": "player_history",
    "codepulse/email": "email",
}

# Paths only the owner may open. The view also checks this, as a second guard.
OWNER_ONLY_PATHS = {
    "codepulse/create-admin",
    "codepulse/admin-access",
}

# Admin pages any signed-in control center account may use.
ALWAYS_ALLOWED_PATHS = {
    "",
    "login",
    "logout",
    "password_change",
    "password_change/done",
    "jsi18n",
}


def sections_for_user(user):
    """Return the list of section keys this user can open."""
    if not getattr(user, "is_authenticated", False):
        return []
    if getattr(user, "role", "") == "owner":
        return list(ALL_SECTION_KEYS)
    if getattr(user, "role", "") != "admin":
        return []
    granted = getattr(user, "admin_sections", None) or []
    return [key for key in ALL_SECTION_KEYS if key in granted]
