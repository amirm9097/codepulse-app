"""Week helpers. CODEPULSE weeks run from Saturday to Friday."""
from datetime import timedelta


def week_start(day):
    """Return the Saturday that starts the week containing day."""
    return day - timedelta(days=(day.weekday() - 5) % 7)
