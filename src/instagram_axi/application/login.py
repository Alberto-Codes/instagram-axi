"""The cookie mode use case: one request with the cookies of the selected browser.

``with_login`` applies the rules of ``domain.login`` around one request of the
downloader: it refuses the request during a refusal time and after the
maximum for each day, records the request before it is made, waits the
planned pause, and records a refusal time after a stop. A stop gets no second
try. A failure that is not a stop goes to the caller as ``DownloadError``.

The callers are ``application.post`` (the post data, only after the login
state or a removed answer without cookies) and ``application.media`` (the video download and the
new post data of a post that was read with a login). ``describe`` reads the
setting and the record for ``doctor``; it makes no request.
"""

import dataclasses
from collections.abc import Callable

from instagram_axi.domain.failures import Failure
from instagram_axi.domain.login import (
    REFUSAL,
    LoginState,
    counted,
    refusal,
    refusal_state,
    stop,
    stopped,
    usage,
)
from instagram_axi.domain.media import PAUSE
from instagram_axi.ports import Clock, DownloadError, LoginLedger, LoginSetting


@dataclasses.dataclass(frozen=True)
class LoginPorts:
    """The browser selection of the cookie mode and the record of its requests.

    Attributes:
        browser (str): The selection ``<browser>[:<profile>]``.
        ledger (LoginLedger): The record of the cookie requests.
    """

    browser: str
    ledger: LoginLedger


@dataclasses.dataclass(frozen=True)
class LoginReport:
    """The ports that ``doctor`` reads for the cookie mode, without a request.

    Attributes:
        setting (LoginSetting): The browser selection.
        ledger (LoginLedger): The record of the cookie requests.
        clock (Clock): Gives the time.
    """

    setting: LoginSetting
    ledger: LoginLedger
    clock: Clock


def describe(report: LoginReport) -> tuple[str, tuple[tuple[str, str], ...], str]:
    """Read the cookie mode for ``doctor``. No cookie is read, no request made.

    Args:
        report: The setting, the record and the clock.

    Returns:
        The state (``off``, ``on`` or ``unknown``), the fields of the mode,
        and an action, or ``""`` when the mode has no problem.
    """
    try:
        browser = report.setting.read()
    except (OSError, ValueError) as exc:
        cause = f"the setting file is not valid: {str(exc).lower()}"
        action = (
            f"Correct the setting file {report.setting.location}, or run "
            "`instagram-axi setup login --off`."
        )
        return "unknown", (("cause", cause),), action
    if browser is None:
        return "off", (), ""
    fields = [("state", "on"), ("browser", browser)]
    try:
        state = report.ledger.load()
    except (OSError, ValueError):
        fields.append(("refusal", "unknown (the record file is not valid)"))
        return (
            "on",
            tuple(fields),
            f"Correct or remove the record file {report.ledger.location}.",
        )
    now = report.clock.now()
    fields += [("requests", usage(state, now)), ("refusal", refusal_state(state, now))]
    return "on", tuple(fields), ""


def record_error(ledger: LoginLedger, exc: Exception) -> Failure:
    """Translate an error of the record file into a failure.

    Args:
        ledger: The record.
        exc: The ``OSError`` or the ``ValueError`` of the file.

    Returns:
        The failure. The command sends no cookie without a valid record.
    """
    cause = exc.strerror if isinstance(exc, OSError) and exc.strerror else str(exc)
    return Failure(
        f"cannot use the record of the cookie mode {ledger.location}: {cause.lower()}",
        ("Correct or remove the record file, then run the command again",),
    )


def _load(ledger: LoginLedger) -> LoginState:
    try:
        return ledger.load()
    except (OSError, ValueError) as exc:
        raise record_error(ledger, exc) from exc


def _save(ledger: LoginLedger, state: LoginState) -> None:
    try:
        ledger.save(state)
    except OSError as exc:
        raise record_error(ledger, exc) from exc


def with_login[T](
    login: LoginPorts, clock: Clock, request: Callable[[str], T], pause: bool
) -> T:
    """Make one request with the cookies of the selected browser.

    Args:
        login: The browser selection and the record.
        clock: Gives the time and waits.
        request: The request; it gets the browser selection.
        pause: Whether to wait ``PAUSE`` seconds before the request.

    Returns:
        The result of the request.

    Raises:
        Failure: A refusal time runs, the maximum for each day is reached,
            the record cannot be used, or the request stopped the mode.
        DownloadError: The request failed without a stop, for example for a
            removed post or a network failure.
    """
    state = _load(login.ledger)
    refused = refusal(state, clock.now())
    if refused is not None:
        raise refused
    state = counted(state, clock.now())
    _save(login.ledger, state)
    if pause:
        clock.sleep(PAUSE)
    try:
        return request(login.browser)
    except DownloadError as exc:
        until = clock.now() + REFUSAL
        found = stop(exc.text, until)
        if found is None:
            raise
        failure, cause = found
        _save(login.ledger, stopped(state, until, cause))
        raise failure from exc
