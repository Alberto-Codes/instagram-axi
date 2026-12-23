"""The error with exit code 1, and the translation of downloader messages.

All commands use the one table ``DOWNLOADER_FAILURES``
(docs/reference/commands.md, "Downloader failures"). The markers come from the
messages of the downloader source, version 2026.10.26, and from the fixtures
under ``tests/fixtures/refusals/``. A network failure also gets the sandbox
hint. The login state gets a note that no cookie was sent, the hint of the
cookie mode with the account risk, and the hint that no command reads the post
without a login, not the ``doctor`` hint: it is a definite answer.

The three removed answers (an empty media response, HTTP 404, ``not
available``) without a login are not a definite answer: the downloader itself
says that an empty media response can need a login. Thus the table gives
``UNKNOWN_MESSAGE``, and only ``confirmed`` gives ``REMOVED_MESSAGE``, after
the request with cookies also gave no post. ``ACCESS_*`` are the values
of the ``access`` line of these errors.
"""

from instagram_axi.domain.hints import (
    COOKIES_HINT,
    DOCTOR_HINT,
    GONE_HINT,
    LOGIN_HINT,
    SANDBOX_HINT,
    SETUP_LOGIN_HINT,
    UNKNOWN_DOCTOR_HINT,
    Hint,
)

LOGIN_MESSAGE = "this post needs a login"
LOGIN_NOTE = "without the cookie mode, instagram-axi sends no cookies"
AUDIENCE_MARKER = "available to everyone"
AUDIENCE_NOTE = (
    "Instagram limits the audience of this post, for example by age or by "
    f"region; {LOGIN_NOTE}"
)
NETWORK_MESSAGE = "cannot reach Instagram"
RATE_LIMIT_MESSAGE = "Instagram limits the requests from this host; wait one hour"
REMOVED_MESSAGE = "this post does not exist or was removed"
UNKNOWN_MESSAGE = "Instagram gave no data for this post without a login"
# The cause of each removed answer, by its marker in the table.
REMOVED_CAUSES = {
    "empty media response": "an empty media response",
    "http error 404": "HTTP 404",
    "not available": "the answer 'not available'",
}
UNKNOWN_NOTE = "the post was removed, or it needs a login"
ACCESS_OFF = "no cookie sent; the cookie mode is off"
ACCESS_REFUSED = "no cookie sent; the cookie mode is on, but refused the cookie request"
ACCESS_SENT = "a cookie was sent; the cookie mode is on"
ACCESS_GONE = (
    "a cookie was sent; the cookie mode is on, and the login also gave no post"
)
OTHER_MESSAGE = "cannot get the data of this post"
COOKIES_MESSAGE = "cannot read the cookies of the selected browser"


class Failure(Exception):
    """A command cannot complete; the CLI reports it with exit code 1.

    Attributes:
        help (tuple[Hint | str, ...]): Hints that can resolve the failure. The
            CLI shows only the hints whose command operates.
        note (str): An extra fact about the cause, or ``""``.
        access (str): Whether a cookie was sent and the state of the cookie
            mode, one of the ``ACCESS_*`` values, or ``""``.
    """

    def __init__(
        self,
        message: str,
        help: tuple[Hint | str, ...] = (),
        note: str = "",
        access: str = "",
    ) -> None:
        """Record the cause, the hints, the note and the access facts.

        Args:
            message: The cause, in terms of the post or the command.
            help: Hints; a plain string names no command.
            note: An extra fact about the cause, or ``""``.
            access: One of the ``ACCESS_*`` values, or ``""``.
        """
        super().__init__(message)
        self.help = help
        self.note = note
        self.access = access


# (lower-case marker in the message, message about the post); the first row
# whose marker is in the message wins. The rate-limit text of the login
# redirect also says "login page", so the rate-limit rows come first.
DOWNLOADER_FAILURES = (
    ("http error 429", RATE_LIMIT_MESSAGE),
    ("too many requests", RATE_LIMIT_MESSAGE),
    ("wait a few minutes", RATE_LIMIT_MESSAGE),
    ("exceeded the rate-limit", RATE_LIMIT_MESSAGE),
    ("who follow this account", "this post is from a private account"),
    (AUDIENCE_MARKER, LOGIN_MESSAGE),
    ("restricted video", LOGIN_MESSAGE),
    ("login required", LOGIN_MESSAGE),
    ("log in to", LOGIN_MESSAGE),
    ("registered users", LOGIN_MESSAGE),
    ("empty media response", UNKNOWN_MESSAGE),
    ("http error 404", UNKNOWN_MESSAGE),
    ("not available", UNKNOWN_MESSAGE),
    ("network failure", NETWORK_MESSAGE),
    ("unable to download", NETWORK_MESSAGE),
    ("transporterror", NETWORK_MESSAGE),
    ("could not resolve host", NETWORK_MESSAGE),
    ("name resolution", NETWORK_MESSAGE),
    ("timed out", NETWORK_MESSAGE),
    ("failed to load cookies", COOKIES_MESSAGE),
    ("downloader not found", "cannot start the post downloader"),
    ("downloader too old", "the post downloader is older than version 2026.10.26"),
)


def downloader_failure(text: str) -> Failure:
    """Translate a downloader or embed message into an error about the post.

    The first marker in the message wins. A network failure gets the sandbox
    hint before the ``doctor`` hint. A login refusal gets the note that no
    cookie was sent, and ``SETUP_LOGIN_HINT`` and ``LOGIN_HINT`` in place of
    the ``doctor`` hint. A removed answer gets the note with its cause and
    the hint of ``doctor`` for a refusal of all posts. Cookies that the
    downloader cannot read get the hint to correct the browser selection. The
    note of a post with a limited audience also names the audience limit.

    Args:
        text: The error message of the downloader or of the request.

    Returns:
        The failure, with its hints.
    """
    lowered = text.lower()
    for marker, message in DOWNLOADER_FAILURES:
        if marker in lowered:
            if message == NETWORK_MESSAGE:
                return Failure(message, (SANDBOX_HINT, DOCTOR_HINT))
            if message == LOGIN_MESSAGE:
                note = AUDIENCE_NOTE if marker == AUDIENCE_MARKER else LOGIN_NOTE
                return Failure(message, (SETUP_LOGIN_HINT, LOGIN_HINT), note)
            if message == UNKNOWN_MESSAGE:
                note = f"Instagram gave {REMOVED_CAUSES[marker]} without a login"
                return Failure(
                    message, (UNKNOWN_DOCTOR_HINT,), f"{note}; {UNKNOWN_NOTE}"
                )
            if message == COOKIES_MESSAGE:
                return Failure(message, (COOKIES_HINT,))
            return Failure(message, (DOCTOR_HINT,))
    return Failure(OTHER_MESSAGE, (DOCTOR_HINT,))


def removed_cause(text: str) -> str | None:
    """Give the cause of a removed answer of the downloader.

    Args:
        text: The error message of the downloader.

    Returns:
        For example ``HTTP 404``, or None when the message is no removed
        answer.
    """
    lowered = text.lower()
    for marker, message in DOWNLOADER_FAILURES:
        if marker in lowered:
            return REMOVED_CAUSES.get(marker) if message == UNKNOWN_MESSAGE else None
    return None


def confirmed(first: str, second: str) -> Failure:
    """Give the definite error: the request with cookies also gave no post.

    Args:
        first: The cause without a login, for example ``HTTP 404``, or
            ``a login refusal``.
        second: The cause of the removed answer with cookies.

    Returns:
        ``REMOVED_MESSAGE`` with the two answers, ``GONE_HINT`` and
        ``ACCESS_GONE``; no ``doctor`` hint: it is a definite answer.
    """
    note = f"without a login: {first}; with the login of the selected browser: {second}"
    if first in REMOVED_CAUSES.values():
        note += "; the two answers agree"
    return Failure(REMOVED_MESSAGE, (GONE_HINT,), note, ACCESS_GONE)
