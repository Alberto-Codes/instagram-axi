"""The ``slides`` view: the files with their paths and byte sizes, and the hints.

The parser validates ``--item`` before any request. An item number out of range is
a usage error with exit code 2. It needs the item count of the post, so it
is found after the post is loaded. The hints show only for the commands that
operate. Before the first image request, one progress line with the
planned time and its reason goes to stderr; the result goes to stdout.
"""

import sys

from instagram_axi.adapters.toon import field, lines, table
from instagram_axi.application.media import MediaPorts
from instagram_axi.application.slides import Slides, make_slides
from instagram_axi.cli.arguments import Invocation, Usage
from instagram_axi.cli.commands import shown
from instagram_axi.cli.common import cache_error
from instagram_axi.domain.hints import Hint, frames_hint, slide_hint
from instagram_axi.domain.slides import (
    OutOfRange,
    item_line,
    item_number,
    plural,
    progress_line,
    sheet_count,
    sheet_line,
)

NAME = "slides"
CACHE_HINT = Hint(
    "cache", "Run `instagram-axi cache` to see the size of the files in the cache"
)


def _item(invocation: Invocation) -> int | None:
    """Give the value of ``--item``, which the parser validated.

    Args:
        invocation: The validated command line.

    Returns:
        The item number, or None without ``--item``.
    """
    value = invocation.options.get("--item")
    return item_number(value) if value is not None else None


def _range_error(exc: OutOfRange, code: str) -> Usage:
    count = exc.count
    sheets = sheet_count(count)
    word = "contact sheet" if sheets == 1 else "contact sheets"
    hint = f"Run `instagram-axi slides {code}` to see all {plural(count, 'slide')}"
    if count > 1:
        hint += f" on {sheets} {word}"
    return Usage(str(exc), NAME, (Hint(NAME, hint),))


def _hints(result: Slides) -> tuple[Hint, ...]:
    post, item = result.post, result.item
    code = post.shortcode
    if item is None:
        videos = [entry for entry in result.shown if entry.video]
        first = (frames_hint(post, videos[0]),) if videos else ()
        return (slide_hint(code, result.shown[0].n), *first, CACHE_HINT)
    hints: list[Hint] = []
    if item.video:
        hints.append(frames_hint(post, item))
    if item.n < len(post.items):
        hints.append(slide_hint(code, item.n + 1))
    return tuple(hints)


def _empty(result: Slides) -> int:
    single = result.item is None or len(result.post.items) == 1
    where = "this post" if single else f"item {result.item.n}"
    field("slides", f"0 (Instagram gave no image for {where})")
    code = result.post.shortcode
    hint = Hint(
        "post", f"Run `instagram-axi post {code}` to see the signals of the post"
    )
    lines("help", shown((hint,)))
    return 0


def _announce(count: int, first_waits: bool) -> None:
    print(progress_line(count, first_waits), file=sys.stderr)


def show(invocation: Invocation, ports: MediaPorts) -> int:
    """Write the sheets or one slide, and print the files.

    Before the first image request, the progress line with the planned time
    goes to stderr.

    Args:
        invocation: The validated command line; the argument is a shortcode.
        ports: The ports that get the post and its media files.

    Returns:
        0.

    Raises:
        Usage: ``--item`` is out of range.
        Failure: The post or an image cannot be got, or a file cannot be
            made.
    """
    code, n = invocation.arguments[0], _item(invocation)
    try:
        result = make_slides(code, n, ports, _announce)
    except OutOfRange as exc:
        raise _range_error(exc, code) from exc
    except OSError as exc:
        raise cache_error(exc) from exc
    if not result.files:
        return _empty(result)
    post = result.post
    if result.item is not None:
        field("slides", item_line(result.item, len(post.items), result.size))
    else:
        field("slides", sheet_line(result.shown, len(result.files), result.missing))
    rows = [(file.path, file.covers, file.bytes) for file in result.files]
    table("files", ("path", "covers", "bytes"), rows)
    if result.item is None and post.kind == "carousel":
        kinds = [
            (item.n, "video" if item.video else "image", item.size)
            for item in post.items
        ]
        table("items", ("n", "type", "size"), kinds)
    field("downloaded", result.downloaded)
    hints = shown(_hints(result))
    if hints:
        lines("help", hints)
    return 0
