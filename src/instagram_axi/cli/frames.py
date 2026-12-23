"""The ``frames`` view: the files, the moments, the bytes and the hints.

The parser validates ``--item``, ``--max``, ``--at`` and ``--window`` before
any request; ``--window`` without ``--at`` is a usage error here, also before
any request. An item out of range and an ``--at`` time at or after the end
of the video need the post or the video, so they are found later. The hints
show only for the commands that operate.

The ``frames`` line writes ``1 change`` and ``N changes``. When the duration
limits the number of frames below ``--max``, the line gives the duration as
the cause. The ``--max`` hint shows only when a larger ``--max`` writes more
scene changes.
"""

import shlex

from instagram_axi.adapters.toon import field, lines, table
from instagram_axi.application.frames import Frames, FramesPorts, Request, make_frames
from instagram_axi.cli.arguments import Invocation, Usage
from instagram_axi.cli.commands import shown
from instagram_axi.cli.common import cache_error
from instagram_axi.domain.frames import (
    DEFAULT_MAX,
    DEFAULT_WINDOW,
    MAX_FRAMES,
    THRESHOLD,
    AfterEnd,
    at_time,
    clock,
    estimate,
    frame_count,
    max_frames,
    window,
    window_moments,
)
from instagram_axi.domain.hints import Hint, slide_hint
from instagram_axi.domain.signals import clock as duration_clock
from instagram_axi.domain.slides import OutOfRange, item_number, plural

NAME = "frames"
CACHE_HINT = Hint(
    "cache", "Run `instagram-axi cache` to see the size of the files in the cache"
)


def request(invocation: Invocation) -> Request:
    """Read the flags, which the parser validated.

    Args:
        invocation: The validated command line.

    Returns:
        The request.

    Raises:
        Usage: ``--window`` without ``--at``.
    """
    options = invocation.options
    at = tuple(at_time(value) for value in invocation.repeated.get("--at", ()))
    if "--window" in options and not at:
        raise Usage("--window needs --at", NAME)
    item = options.get("--item")
    return Request(
        item_number(item) if item is not None else None,
        max_frames(options["--max"]) if "--max" in options else DEFAULT_MAX,
        at,
        window(options["--window"]) if "--window" in options else DEFAULT_WINDOW,
        "--no-sheet" not in invocation.flags,
    )


def _target(result: Frames) -> list[str]:
    item = result.item
    return ["--item", str(item.n)] if result.post.kind == "carousel" and item else []


def _command(result: Frames, *flags: str) -> str:
    return shlex.join(["instagram-axi", NAME, result.post.shortcode, *flags])


def _scene_line(result: Frames, asked: Request) -> str:
    reasons = [moment.reason for moment, _ in result.moments]
    scenes, gaps = reasons.count("scene"), reasons.count("gap")
    changes = plural(result.found, "change")
    kept = changes if scenes == result.found else f"{scenes} of {changes}"
    parts = [f"{kept} above {THRESHOLD}"]
    if gaps:
        parts.append(f"{gaps} to fill gaps")
    cause = " and ".join(parts)
    if len(result.moments) < asked.limit:
        cause += f"; the video is {duration_clock(result.length)}"
    where = ""
    if result.post.kind == "carousel" and asked.item is None and result.item:
        where = f" in item {result.item.n}"
    return f"{len(result.moments)} from scenes{where} ({cause})"


def _at_line(result: Frames, asked: Request) -> str:
    pairs = zip(result.sizes, asked.at, strict=True)
    parts = [f"{count} at {clock(at)}" for count, at in pairs]
    return f"{' and '.join(parts)} ({asked.window} s before and after each time)"


def _scene_hints(result: Frames) -> list[Hint]:
    hints: list[Hint] = []
    target, found = _target(result), result.found
    scenes = sum(1 for moment, _ in result.moments if moment.reason == "scene")
    show = min(found, frame_count(result.length, MAX_FRAMES))
    if show > scenes:
        what = f"all {found}" if show == found else f"{show} of the {found}"
        command = _command(result, *target, "--max", str(show))
        hints.append(Hint(NAME, f"Run `{command}` to see {what} scene changes"))
    scan = result.scan
    width, height, duration = (
        (scan.width, scan.height, scan.duration) if scan else (0, 0, 0.0)
    )
    first = int(result.moments[0][0].time)
    count = len(window_moments(first, DEFAULT_WINDOW, duration, DEFAULT_MAX))
    size = estimate(count, width, height)
    command = _command(result, *target, "--at", clock(first))
    hints.append(
        Hint(
            NAME,
            f"If you can read images, run `{command}` to see {count} frames near "
            f"{clock(first)} on 1 contact sheet, about {size} bytes",
        )
    )
    return hints


def _at_hints(result: Frames, asked: Request) -> list[Hint]:
    if not asked.sheet:
        return []
    flags = _target(result)
    if asked.limit != DEFAULT_MAX:
        flags += ["--max", str(asked.limit)]
    for at in asked.at:
        flags += ["--at", clock(at)]
    if asked.window != DEFAULT_WINDOW:
        flags += ["--window", str(asked.window)]
    command = _command(result, *flags, "--no-sheet")
    count = plural(len(result.moments), "frame")
    return [Hint(NAME, f"Run `{command}` to see the {count} at full size")]


def _hints(result: Frames, asked: Request) -> list[Hint]:
    hints = _at_hints(result, asked) if asked.at else _scene_hints(result)
    item = result.item
    if item and item.audio and not result.transcript:
        hints.append(
            Hint(
                "transcribe",
                f"Run `instagram-axi transcribe {result.post.shortcode}` to make a "
                "transcript, so that each moment shows what is said",
            )
        )
    hints.append(CACHE_HINT)
    return hints


def _empty(result: Frames) -> int:
    code, item = result.post.shortcode, result.item
    if item is None:
        what = "the image" if len(result.post.items) == 1 else "the slides"
        line = "0 (the post has no video)"
        hint = Hint(
            "slides",
            f"If you can read images, run `instagram-axi slides {code}` to see {what}",
        )
    elif not item.video:
        line, hint = f"0 (item {item.n} is an image)", slide_hint(code, item.n)
    else:
        line = "0 (the video has no frames to cut)"
        hint = Hint(
            "post", f"Run `instagram-axi post {code}` to see the signals of the post"
        )
    field(NAME, line)
    lines("help", shown((hint,)))
    return 0


def show(invocation: Invocation, ports: FramesPorts) -> int:
    """Write the frames of one video item, and print the files and the moments.

    The ``moments`` table has no ``text`` column when the transcript of the
    item has no segment. A video from the cache gives ``downloaded: 0 (the
    video is in the cache)``.

    Args:
        invocation: The validated command line; the argument is a shortcode.
        ports: The ports that get the post and the video and cut the frames.

    Returns:
        0.

    Raises:
        Usage: ``--window`` without ``--at``, ``--item`` out of range, or an
            ``--at`` time at or after the end of the video.
        Failure: The post or the video cannot be got, or a file cannot be
            made.
    """
    asked = request(invocation)
    try:
        result = make_frames(invocation.arguments[0], asked, ports)
    except (OutOfRange, AfterEnd) as exc:
        raise Usage(str(exc), NAME) from exc
    except OSError as exc:
        raise cache_error(exc) from exc
    if not result.files or result.scan is None:
        return _empty(result)
    scan = result.scan
    line = _at_line(result, asked) if asked.at else _scene_line(result, asked)
    field(NAME, line)
    field(
        "source", f"video {scan.width}x{scan.height}, {duration_clock(scan.duration)}"
    )
    rows = [(file.path, file.covers, file.bytes) for file in result.files]
    table("files", ("path", "covers", "bytes"), rows)
    if result.transcript and not result.spoken:
        timed = [(clock(m.time), m.reason) for m, _ in result.moments]
        table("moments", ("time", "reason"), timed)
    else:
        moments = [(clock(m.time), m.reason, text) for m, text in result.moments]
        table("moments", ("time", "reason", "text"), moments)
    downloaded = result.downloaded or "0 (the video is in the cache)"
    field("downloaded", downloaded)
    lines("help", shown(tuple(_hints(result, asked))))
    return 0
