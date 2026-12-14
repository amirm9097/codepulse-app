"""Check a daily solution on Codeforces before it counts."""
from apps.competition.judging import accepted_at
from apps.integrations.codeforces import CodeforcesError
from apps.integrations.models import PlatformAccount

POINTS_PER_STAGE = 5


class DailyVerificationError(Exception):
    pass


def codeforces_handle(user):
    account = PlatformAccount.objects.filter(
        user=user, platform=PlatformAccount.Platform.CODEFORCES
    ).first()
    if not account or not account.handle:
        raise DailyVerificationError(
            "Connect your Codeforces account before you check a solution."
        )
    return account.handle


def verify_stage(user, stage):
    """Return the accepted moment, or raise a clear error.

    Any accepted submission counts, old or new. The handle does not need the
    verified badge for daily practice, because no tournament result depends on it.
    """
    if stage.platform != PlatformAccount.Platform.CODEFORCES or not stage.external_id:
        raise DailyVerificationError(
            "This stage has no Codeforces problem to check. Skip it and reload the page."
        )
    handle = codeforces_handle(user)
    try:
        moment = accepted_at(handle, stage.external_id, None)
    except CodeforcesError:
        raise DailyVerificationError(
            "Codeforces did not answer. Try again in a minute."
        ) from None
    if moment is None:
        raise DailyVerificationError(
            f"No accepted Codeforces submission for {stage.title} was found on {handle}. "
            "Submit the problem first, then check again."
        )
    return moment
