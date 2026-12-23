"""The ``setup hooks`` view: install, repair or remove the session hooks."""

import sys
from collections.abc import Callable
from pathlib import Path

from instagram_axi.adapters import hooks
from instagram_axi.adapters.toon import field, lines, table
from instagram_axi.application.hooks import HookTarget, install_hooks
from instagram_axi.application.unhooks import remove_hooks
from instagram_axi.cli.arguments import Invocation
from instagram_axi.cli.common import display
from instagram_axi.domain.failures import Failure

SETUP_AGAIN = "Add the manual text or correct the file, then run `instagram-axi setup hooks` again"
UNINSTALL_AGAIN = (
    "Remove the manual text or correct the file, then run"
    " `instagram-axi setup hooks --uninstall` again"
)
INSTALL_AGAIN = "Run `instagram-axi setup hooks` to install the hook again"


def show(invocation: Invocation) -> int:
    """Install the session hooks, or remove them for ``--uninstall``.

    Args:
        invocation: The validated ``setup hooks`` command line.

    Returns:
        0 when each file is correct, 1 when a file was not changed.

    Raises:
        Failure: A harness file cannot be read or written.
    """
    if "--uninstall" in invocation.flags:
        return uninstall()
    return install()


def _targets(
    change: Callable[[hooks.HomeFiles], list[HookTarget]], again: str
) -> list[HookTarget]:
    try:
        return change(hooks.HomeFiles(Path.home()))
    except OSError as exc:
        cause = (exc.strerror or "unknown error").lower()
        message = f"cannot write the harness files: {cause}"
        raise Failure(message, (again,)) from exc


def _report(targets: list[HookTarget], verb: str, command: str = "") -> bool:
    """Print the error count, the command and the status of each file.

    Args:
        targets: One result for each harness file.
        verb: ``written`` or ``changed``, for the error.
        command: The hook command, or empty for the removal.

    Returns:
        Whether a file has a failed status.
    """
    home = Path.home()
    missed = [target for target in targets if target.failed]
    if missed:
        field("error", f"{len(missed)} of {len(targets)} files were not {verb}")
    if command:
        field("command", command)
    table(
        "hooks",
        ("harness", "path", "status"),
        [(t.harness, display(home / t.path), t.status) for t in targets],
    )
    manual = [(display(home / t.path), t.manual) for t in missed if t.manual]
    if manual:
        table("manual", ("path", "remove" if not command else "add"), manual)
    return bool(missed)


def install() -> int:
    """Install or repair the session hook of each installed harness.

    The hook command is the path of this tool.

    Returns:
        0 when each file has the hook or its harness is not installed, 1 when
        a file was not written.

    Raises:
        Failure: A harness file cannot be read or written.
    """
    command = hooks.hook_command(Path(sys.argv[0]))
    targets = _targets(lambda files: install_hooks(files, command), SETUP_AGAIN)
    if _report(targets, "written", command):
        lines("help", [SETUP_AGAIN])
        return 1
    field("note", "a new session of each harness shows the output of the hook")
    lines("help", ["Run `instagram-axi` to see the output of the hook"])
    return 0


def uninstall() -> int:
    """Remove the managed session hook from each harness.

    Returns:
        0 when no file has the managed hook, 1 when a file was not changed.

    Raises:
        Failure: A harness file cannot be read, written or deleted.
    """
    if _report(_targets(remove_hooks, UNINSTALL_AGAIN), "changed"):
        lines("help", [UNINSTALL_AGAIN])
        return 1
    lines("help", [INSTALL_AGAIN])
    return 0
