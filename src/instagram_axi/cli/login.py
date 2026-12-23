"""The ``setup login`` view and the browser selection of each command.

``setup login <browser>[:<profile>]`` writes the selection to the setting
file, and ``setup login --off`` removes it. Only this command writes the
setting; no environment variable starts the cookie mode. ``selection`` gives
the cookie mode of one command: the ``--cookies-from-browser`` flag, else the
setting. If the setting is invalid, the hint tells the account owner how
to correct it or turn off cookie mode.
"""

from pathlib import Path

from instagram_axi.adapters.toon import field, lines
from instagram_axi.application.login import LoginPorts
from instagram_axi.cli.arguments import Invocation, Usage
from instagram_axi.cli.common import display
from instagram_axi.domain.failures import Failure
from instagram_axi.domain.login import DAILY_MAXIMUM, REFUSAL
from instagram_axi.ports import LoginLedger, LoginSetting

FLAG = "--cookies-from-browser"
CORRECT_HINT = (
    "Only the account owner can correct the setting: run `instagram-axi setup login "
    "<browser>[:<profile>]` or `instagram-axi setup login --off`"
)
LIMITS = (
    f"cookies only for a post that needs a login; a maximum of {DAILY_MAXIMUM} "
    f"cookie requests in 24 hours; no cookie requests for {REFUSAL // 3600} "
    "hours after a challenge, a login refusal with cookies or a rate limit"
)
RISK = (
    "the cookie mode uses the login of this browser for automated requests; "
    "Instagram can block the account"
)


def selection(
    invocation: Invocation, setting: LoginSetting, ledger: LoginLedger
) -> LoginPorts | None:
    """Give the cookie mode of one command: the flag, else the setting.

    Args:
        invocation: The validated command line.
        setting: The setting of ``setup login``.
        ledger: The record of the cookie requests.

    Returns:
        The cookie mode, or None when it is off.

    Raises:
        Failure: The setting file cannot be read, or it is not valid.
    """
    browser = invocation.options.get(FLAG)
    if browser is None:
        try:
            browser = setting.read()
        except (OSError, ValueError) as exc:
            where = display(Path(setting.location))
            cause = str(exc).lower()
            message = f"cannot read the setting of the cookie mode {where}: {cause}"
            raise Failure(message, (CORRECT_HINT,)) from exc
    return LoginPorts(browser, ledger) if browser else None


def _profile_absent(browser: str) -> bool:
    # A profile with a "/" or a "~" is a path; the downloader expands "~".
    profile = browser.partition(":")[2]
    if not profile or not ("/" in profile or profile.startswith("~")):
        return False
    return not Path(profile).expanduser().is_dir()


def show(invocation: Invocation, setting: LoginSetting) -> int:
    """Turn the cookie mode on with a browser selection, or off with ``--off``.

    Args:
        invocation: The validated ``setup login`` command line.
        setting: The setting file.

    Returns:
        0.

    Raises:
        Usage: Neither a browser nor ``--off``, both, or a profile path that
            is not a directory.
        Failure: The setting file cannot be written.
    """
    off = "--off" in invocation.flags
    browser = invocation.arguments[0] if invocation.arguments else None
    if off and browser is not None:
        raise Usage("give a browser or --off, not both", "setup login")
    if not off and browser is None:
        raise Usage("give a browser[:profile], or --off", "setup login")
    if browser and _profile_absent(browser):
        raise Usage("the profile path is not a directory", "setup login")
    try:
        setting.write(browser)
    except OSError as exc:
        cause = (exc.strerror or "unknown error").lower()
        where = display(Path(setting.location))
        raise Failure(f"cannot write the setting {where}: {cause}") from exc
    where = display(Path(setting.location))
    if browser is None:
        field("cookie_mode", "off")
        field("setting", where)
        lines("help", ["Run `instagram-axi doctor` to see the cookie mode"])
        return 0
    field("cookie_mode", "on")
    field("browser", browser)
    field("setting", where)
    field("limits", LIMITS)
    field("note", RISK)
    lines(
        "help",
        [
            "Run `instagram-axi doctor` to see the cookie mode",
            "Run `instagram-axi setup login --off` to turn off the cookie mode",
        ],
    )
    return 0
