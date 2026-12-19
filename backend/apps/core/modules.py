"""Registry of website sections that an admin can turn off."""

from django.db.utils import OperationalError, ProgrammingError

DEFAULT_DISABLED_MESSAGE = "This section is disabled."

MODULE_DEFINITIONS = (
    {
        "key": "dashboard",
        "name": "Dashboard",
        "description": "Overview page with progress, activity and recommendations.",
        "api_prefixes": ("/api/overview/",),
    },
    {
        "key": "daily",
        "name": "Daily practice",
        "description": "Three-stage daily practice and the daily plan card.",
        "api_prefixes": ("/api/daily/", "/api/plan/"),
    },
    {
        "key": "problems",
        "name": "Problems",
        "description": "Problem explorer, attempts and problem search results.",
        "api_prefixes": ("/api/problems/",),
    },
    {
        "key": "contests",
        "name": "Contests",
        "description": "Contests, upcoming contests and rating history.",
        "api_prefixes": ("/api/contests/", "/api/rating-history/"),
    },
    {
        "key": "battles",
        "name": "Battles and matchmaking",
        "description": "1v1 battles, opponents and the matchmaking queue.",
        "api_prefixes": ("/api/battles/", "/api/matchmaking/"),
    },
    {
        "key": "tournaments",
        "name": "Tournaments and trophies",
        "description": "Tournaments, matches and trophies.",
        "api_prefixes": ("/api/tournaments/", "/api/trophies/"),
    },
    {
        "key": "leaderboard",
        "name": "Leaderboard",
        "description": "Global leaderboard.",
        "api_prefixes": ("/api/leaderboard/",),
    },
    {
        "key": "teams",
        "name": "Teams and team competitions",
        "description": "Teams, invitations, members and team competitions.",
        "api_prefixes": ("/api/teams/", "/api/team-invitations/", "/api/team-competitions/"),
    },
    {
        "key": "friends",
        "name": "Friends",
        "description": "Friends, friend requests and friend search.",
        "api_prefixes": ("/api/friends/",),
    },
    {
        "key": "analytics",
        "name": "Analytics",
        "description": "Analytics charts and statistics.",
        "api_prefixes": ("/api/analytics/",),
    },
    {
        "key": "learning",
        "name": "Learning paths",
        "description": "Learning paths, topics and progress.",
        "api_prefixes": ("/api/learning/",),
    },
    {
        "key": "recaps",
        "name": "Recaps",
        "description": "Weekly and monthly recap cards and history.",
        "api_prefixes": ("/api/recaps/",),
    },
    {
        "key": "goals",
        "name": "Goals",
        "description": "Goals and goal progress.",
        "api_prefixes": ("/api/goals/",),
    },
    {
        "key": "reviews",
        "name": "Reviews",
        "description": "Review queue and review history.",
        "api_prefixes": ("/api/reviews/",),
    },
    {
        "key": "groups",
        "name": "Groups",
        "description": "Groups and group memberships.",
        "api_prefixes": ("/api/groups/",),
    },
    {
        "key": "integrations",
        "name": "Platform accounts and verification",
        "description": "Linked platform handles, automatic sync and verification challenges.",
        "api_prefixes": ("/api/integrations/",),
    },
    {
        "key": "notifications",
        "name": "Notifications",
        "description": "In-app notification center and notification preferences.",
        "api_prefixes": ("/api/notifications/",),
    },
)

MODULE_KEYS = tuple(item["key"] for item in MODULE_DEFINITIONS)
MODULE_BY_KEY = {item["key"]: item for item in MODULE_DEFINITIONS}
_API_PREFIXES = sorted(
    (
        (prefix, item["key"])
        for item in MODULE_DEFINITIONS
        for prefix in item["api_prefixes"]
    ),
    key=lambda pair: len(pair[0]),
    reverse=True,
)


def module_for_api_path(path):
    """Return the module key that owns an API path, or None."""
    for prefix, key in _API_PREFIXES:
        if path.startswith(prefix):
            return key
    return None


def _rows():
    from .models import SiteModule

    try:
        return {row.key: row for row in SiteModule.objects.all()}
    except (OperationalError, ProgrammingError):
        return {}


def get_module_states():
    """Return every section with its current on/off state."""
    rows = _rows()
    states = []
    for definition in MODULE_DEFINITIONS:
        row = rows.get(definition["key"])
        states.append(
            {
                "key": definition["key"],
                "name": row.name if row else definition["name"],
                "description": row.description if row else definition["description"],
                "enabled": row.is_enabled if row else True,
                "disabled_message": row.disabled_message if row else "",
            }
        )
    return states


def get_module_state(key):
    if key not in MODULE_BY_KEY:
        return None
    rows = _rows()
    row = rows.get(key)
    definition = MODULE_BY_KEY[key]
    return {
        "key": key,
        "name": row.name if row else definition["name"],
        "description": row.description if row else definition["description"],
        "enabled": row.is_enabled if row else True,
        "disabled_message": row.disabled_message if row else "",
    }


def is_module_enabled(key):
    if not key:
        return True
    state = get_module_state(key)
    return True if state is None else bool(state["enabled"])
