"""The rules of the cookie mode: the browser selection, the limits and the stops.

docs/reference/commands.md ("Cookie mode") gives the contract, and
docs/explanation/access-path.md ("Cookie mode") gives the reasons of the
limits. The tool sends cookies only for a post that gave the login state or
a removed answer without cookies, and only to the post data request of the
downloader.

``LoginState`` is the record of the cookie requests: the time of each request
in the last ``DAY``, and the end of a running refusal time. ``refusal`` tells
whether a new cookie request is refused. ``counted`` records a request before
it is made, so that a failed request also counts. ``stop`` translates a
failed cookie request: a challenge or a checkpoint, a login refusal with
cookies (an expired session) or a rate limit stops the command and starts the
refusal time of ``REFUSAL`` seconds. ``stopped`` records that refusal time.
"""

import dataclasses
import datetime

from instagram_axi.domain.failures import (
    ACCESS_REFUSED,
    ACCESS_SENT,
    LOGIN_MESSAGE,
    Failure,
)

# The browsers of the downloader option --cookies-from-browser
# (yt-dlp 2026.10.26, cookies.SUPPORTED_BROWSERS).
BROWSERS = (
    "brave",
    "chrome",
    "chromium",
    "edge",
    "firefox",
    "opera",
    "safari",
    "vivaldi",
    "whale",
)
DAILY_MAXIMUM = 20
DAY = 24 * 3600
REFUSAL = 24 * 3600
CHALLENGE = "a challenge or a checkpoint"
EXPIRED = "a login refusal with cookies"
RATE_LIMIT = "a rate limit"
# (lower-case marker in the message, cause); the first row that agrees wins.
# "login expired" is the text of the downloader adapter for the warning
# "cookies are no longer valid". The other login markers are the rows of
# domain.failures: with cookies, a login refusal means that the login of the
# browser gives no access.
STOPS = (
    ("http error 429", RATE_LIMIT),
    ("too many requests", RATE_LIMIT),
    ("wait a few minutes", RATE_LIMIT),
    ("exceeded the rate-limit", RATE_LIMIT),
    ("challenge", CHALLENGE),
    ("checkpoint", CHALLENGE),
    ("login expired", EXPIRED),
    ("available to everyone", EXPIRED),
    ("restricted video", EXPIRED),
    ("login required", EXPIRED),
    ("log in to", EXPIRED),
    ("registered users", EXPIRED),
)
STOP_MESSAGES = {
    CHALLENGE: "Instagram asked the login of the browser for a check",
    EXPIRED: "the login of the selected browser gave no access to this post",
    RATE_LIMIT: "Instagram limits the requests of the login",
}
STOP_HINTS = {
    CHALLENGE: "Open Instagram in the selected browser and complete the check",
    EXPIRED: "Log in to Instagram again in the selected browser",
    RATE_LIMIT: "Do not use the login until the refusal time ends",
}
EXPIRED_NOTE = (
    "the session can be logged out or expired, or the account cannot see the post"
)


class InvalidRecord(ValueError):
    """The record file of the cookie requests is not a valid record."""


@dataclasses.dataclass(frozen=True)
class LoginState:
    """The record of the cookie requests of this user.

    Attributes:
        requests (tuple[float, ...]): The time of each cookie request, in
            seconds since the epoch, oldest first.
        refused_until (float): The end of the refusal time, or 0 for none.
        cause (str): The cause of the refusal time, or ``""``.
    """

    requests: tuple[float, ...] = ()
    refused_until: float = 0.0
    cause: str = ""


def browser_selection(text: str) -> str:
    """Validate a browser selection: ``<browser>[:<profile>]``.

    The profile is a profile name or the path of the profile directory.

    Args:
        text: The selection, for example ``firefox:~/.mozilla/firefox/x.default``.

    Returns:
        The selection.

    Raises:
        ValueError: The browser is not known, or the profile is empty or
            names a container (``::``).
    """
    browser, colon, profile = text.partition(":")
    if browser not in BROWSERS:
        names = ", ".join(BROWSERS)
        raise ValueError(f"unknown browser {browser[:40]!r}; use one of {names}")
    if colon and not profile.strip():
        raise ValueError("give a profile name or a profile path after ':'")
    if "::" in text:
        raise ValueError("a browser container (::) is not supported")
    return text


def moment(seconds: float) -> str:
    """Write a time for the output, in UTC to the minute.

    Args:
        seconds: Seconds since the epoch.

    Returns:
        For example ``2026-11-14 19:25 UTC``.
    """
    stamp = datetime.datetime.fromtimestamp(seconds, datetime.UTC)
    return stamp.strftime("%Y-%m-%d %H:%M UTC")


def recent(state: LoginState, now: float) -> tuple[float, ...]:
    """Give the cookie requests of the last ``DAY``.

    Args:
        state: The record.
        now: The time now.

    Returns:
        The times of the requests after ``now - DAY``.
    """
    return tuple(t for t in state.requests if now - DAY < t <= now)


def refusal(state: LoginState, now: float) -> Failure | None:
    """Tell whether a new cookie request is refused, and why.

    Args:
        state: The record.
        now: The time now.

    Returns:
        The login error with the end of the refusal time and
        ``ACCESS_REFUSED``, or None when the request is permitted.
    """
    if state.refused_until > now:
        until = moment(state.refused_until)
        note = f"the cookie mode refuses cookie requests until {until}, after {state.cause}"
        hint = f"Run the command again after {until}"
        return Failure(LOGIN_MESSAGE, (hint,), note, ACCESS_REFUSED)
    made = recent(state, now)
    if len(made) >= DAILY_MAXIMUM:
        until = moment(made[0] + DAY)
        note = (
            f"the cookie mode made {DAILY_MAXIMUM} cookie requests in 24 hours, "
            f"the maximum; the next is possible at {until}"
        )
        hint = f"Run the command again after {until}"
        return Failure(LOGIN_MESSAGE, (hint,), note, ACCESS_REFUSED)
    return None


def usage(state: LoginState, now: float) -> str:
    """Give the cookie requests of the last ``DAY`` against the maximum.

    Args:
        state: The record.
        now: The time now.

    Returns:
        For example ``3 of 20 in the last 24 hours``.
    """
    return f"{len(recent(state, now))} of {DAILY_MAXIMUM} in the last 24 hours"


def refusal_state(state: LoginState, now: float) -> str:
    """Give the state of the refusal time.

    Args:
        state: The record.
        now: The time now.

    Returns:
        ``none``, or for example ``until 2026-11-14 19:25 UTC, after a rate
        limit``.
    """
    if state.refused_until > now:
        return f"until {moment(state.refused_until)}, after {state.cause}"
    return "none"


def counted(state: LoginState, now: float) -> LoginState:
    """Record one cookie request; forget the requests before the last ``DAY``.

    Args:
        state: The record.
        now: The time of the request.

    Returns:
        The new record.
    """
    return dataclasses.replace(state, requests=(*recent(state, now), now))


def stop(text: str, until: float) -> tuple[Failure, str] | None:
    """Translate a failed cookie request that stops the cookie mode.

    Args:
        text: The message of the downloader.
        until: The end of the refusal time that the stop starts.

    Returns:
        The error with ``ACCESS_SENT`` and its cause, or None when the
        failure is not a stop, for example a removed post or a network
        failure.
    """
    lowered = text.lower()
    for marker, cause in STOPS:
        if marker in lowered:
            refused = f"the cookie mode refuses cookie requests until {moment(until)}"
            hint = f"{STOP_HINTS[cause]}; {refused}"
            note = EXPIRED_NOTE if cause == EXPIRED else ""
            failure = Failure(STOP_MESSAGES[cause], (hint,), note, ACCESS_SENT)
            return failure, cause
    return None


def stopped(state: LoginState, until: float, cause: str) -> LoginState:
    """Record a refusal time after a stop.

    Args:
        state: The record.
        until: The end of the refusal time.
        cause: The cause, one of ``CHALLENGE``, ``EXPIRED`` and ``RATE_LIMIT``.

    Returns:
        The new record.
    """
    return dataclasses.replace(state, refused_until=until, cause=cause)


def state_from(data: object) -> LoginState:
    """Read the record from its JSON object.

    Args:
        data: The decoded file content.

    Returns:
        The record.

    Raises:
        InvalidRecord: The object is not a valid record.
    """
    if not isinstance(data, dict):
        raise InvalidRecord("the record is not a JSON object")
    requests = data.get("requests", [])
    until = data.get("refused_until", 0)
    cause = data.get("cause", "")
    numbers = isinstance(requests, list) and all(
        isinstance(t, int | float) and not isinstance(t, bool) for t in requests
    )
    if not numbers or not isinstance(until, int | float) or not isinstance(cause, str):
        raise InvalidRecord("the record has a field of the wrong type")
    return LoginState(tuple(float(t) for t in requests), float(until), cause)


def state_data(state: LoginState) -> dict:
    """Give the JSON object of the record.

    Args:
        state: The record.

    Returns:
        The object that ``state_from`` reads.
    """
    return {
        "requests": list(state.requests),
        "refused_until": state.refused_until,
        "cause": state.cause,
    }
