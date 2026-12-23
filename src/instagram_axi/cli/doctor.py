"""The ``doctor`` view: the one view whose output names the external programs.

It also shows the transcription model, the reachability, the cookie mode, the cache directory and
whether the directory is writable. ``problems`` is the last line.
"""

import sys
from pathlib import Path

from instagram_axi.adapters.toon import field, lines, section, table
from instagram_axi.application.doctor import DoctorPorts, diagnose
from instagram_axi.cli.commands import shown
from instagram_axi.cli.common import display
from instagram_axi.domain.hints import POST_HINT

COMMANDS_HINT = "Run `instagram-axi --help` to see the commands"
AGAIN_HINT = "Run `instagram-axi doctor` again after each action"


def show(ports: DoctorPorts) -> int:
    """Report the programs, the model, the reachability, the cookie mode and the cache.

    Without a problem, the hints name ``post`` and ``--help``. The progress
    line goes to stderr. ``cookie_mode`` is one field when the mode is off,
    and a section when it is on.

    Args:
        ports: The programs, the downloader, the cache and the cookie mode.

    Returns:
        0, because each result is a completed examination.
    """
    print("doctor: examining the programs, Instagram and the cache", file=sys.stderr)
    diagnosis = diagnose(ports)
    table(
        "programs",
        ("program", "purpose", "version", "minimum", "state"),
        [
            (c.program, c.purpose, c.version, c.minimum, c.state)
            for c in diagnosis.programs
        ],
    )
    model = diagnosis.model
    pairs = [("name", model.name), ("state", model.state)]
    if model.download is not None:
        pairs.append(("download", model.download))
    section("model", pairs)
    field("reachability", diagnosis.reachability)
    if diagnosis.login:
        section("cookie_mode", diagnosis.login)
    else:
        field("cookie_mode", diagnosis.cookie_mode)
    state = "writable" if diagnosis.cache_writable else "not writable"
    section("cache", (("directory", display(Path(diagnosis.cache))), ("state", state)))
    if diagnosis.actions:
        lines("actions", list(diagnosis.actions))
        lines("help", [AGAIN_HINT])
    else:
        lines("help", shown((POST_HINT, COMMANDS_HINT)))
    field("problems", len(diagnosis.actions))
    return 0
