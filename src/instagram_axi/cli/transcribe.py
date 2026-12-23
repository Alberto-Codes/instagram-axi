"""The ``transcribe`` view: the transcript line, the size, the segments, the hints.

The parser validates ``--item`` and ``--language`` before any request. An item
number out of range is a usage error with exit code 2; it needs the item
count of the post, so it is found after the post is loaded. Each empty state
has exit code 0. The hints show only for the commands that operate.
"""

from instagram_axi.adapters.toon import field, lines, table
from instagram_axi.application.transcribe import (
    TranscribePorts,
    Transcript,
    make_transcript,
)
from instagram_axi.cli.arguments import Invocation, Usage
from instagram_axi.cli.commands import shown
from instagram_axi.cli.common import cache_error
from instagram_axi.domain.slides import OutOfRange, item_number
from instagram_axi.domain.transcript import (
    empty_hints,
    language,
    made_hints,
    rows,
    size_line,
    transcript_line,
)
from instagram_axi.domain.transcript import (
    shown as shown_spans,
)

NAME = "transcribe"


def _help(hints: list) -> None:
    visible = shown(tuple(hints))
    if visible:
        lines("help", visible)


def _print(result: Transcript, full: bool, code: str | None) -> None:
    post, item, found = result.post, result.item, result.spans
    if result.empty or item is None:
        field("transcript", f"0 segments ({result.empty})")
        _help(empty_hints(post, item))
        return
    field("transcript", transcript_line(found, item, result.seconds))
    kept = shown_spans(found, full)
    if found:
        field("size", size_line(found, kept))
        table("segments", ("start", "end", "text"), rows(kept))
    _help(made_hints(post, item, found, len(kept) < len(found), code))


def show(invocation: Invocation, ports: TranscribePorts) -> int:
    """Make or read the transcript of one video item, and print it.

    Args:
        invocation: The validated command line; the argument is a shortcode.
        ports: The ports that get the video and make its transcript.

    Returns:
        0, also for each empty state.

    Raises:
        Usage: ``--item`` is out of range.
        Failure: The post or the video cannot be got, a program is absent,
            or the transcription failed.
    """
    shortcode, options = invocation.arguments[0], invocation.options
    n = item_number(options["--item"]) if "--item" in options else None
    code = language(options["--language"]) if "--language" in options else None
    try:
        result = make_transcript(shortcode, n, code, ports)
    except OutOfRange as exc:
        raise Usage(str(exc), NAME) from exc
    except OSError as exc:
        raise cache_error(exc) from exc
    _print(result, "--full" in invocation.flags, code)
    return 0
