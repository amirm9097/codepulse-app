def display_name(user):
    """Return the display name without assuming that a Profile row exists."""
    if user is None:
        return ""
    profile = getattr(user, "profile", None)
    name = getattr(profile, "display_name", "") if profile is not None else ""
    return name or user.username
