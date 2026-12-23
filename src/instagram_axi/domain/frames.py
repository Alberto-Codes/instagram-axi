"""The rules of ``frames``: the flag values, the moments, the sheets and the cost.

docs/reference/commands.md (``frames``) gives the contract. Without ``--at``,
``frame_count`` gives the number of moments from the duration and ``--max``:
one frame for each ``SPACING`` seconds, a maximum of ``--max``. The moments
are the scene changes with the largest scores, then gap frames that divide
the gaps into equal parts until the command has that number. ``post`` and ``transcribe``
give the same number in their hint, before the command runs. With ``--at``,
the moments are one frame each second in the window around each time.
A contact sheet has a maximum of 20 frames, in rows of a maximum of 4, in
time order. Each frame has its time in a strip below the image. ``estimate``
gives the bytes of the sheets from the cell size, before the command runs.
"""

import dataclasses
import itertools
import re

DEFAULT_MAX = 12
MAX_FRAMES = 100
DEFAULT_WINDOW = 3
MAX_WINDOW = 10
# The scene score of a change; commands.md ("frames") has the measurement.
THRESHOLD = 0.3
FRAMES_PER_SHEET = 20
COLUMNS = 4
CELL_WIDTH = 320
# Two moments nearer than this are one frame (the time step of the output).
STEP = 0.1
# A change nearer than this to a change with a larger score is the same cut,
# for example the frames of a flash; commands.md ("frames") has the measurement.
SCENE_DISTANCE = 1.0
# One frame for each SPACING seconds of video, a maximum of --max, so that two
# frames of one shot are not neighbours; commands.md ("Number of frames") has
# the measurement.
SPACING = 1.5
# One byte of the sheet for each PIXELS_PER_BYTE pixels of a frame cell; the
# measured upper end, commands.md ("Image cost") has the measurement.
PIXELS_PER_BYTE = 4
ESTIMATE_STEP = 10000
MAX_MESSAGE = f"--max needs a whole number from 1 to {MAX_FRAMES}"
WINDOW_MESSAGE = f"--window needs a whole number from 1 to {MAX_WINDOW}"
CLOCK = re.compile(r"(\d{1,3}):([0-5]\d)")
SECONDS_PER_MINUTE = 60


@dataclasses.dataclass(frozen=True)
class Moment:
    """One frame that the command cuts.

    Attributes:
        time (float): The time in the video, in seconds, a multiple of 0.1.
        reason (str): ``scene``, ``gap`` or ``at``.
    """

    time: float
    reason: str


def _whole(value: str, top: int, message: str) -> int:
    if not value.isascii() or not value.isdigit() or not 1 <= int(value) <= top:
        raise ValueError(message)
    return int(value)


def max_frames(value: str) -> int:
    """Read the value of ``--max``.

    Args:
        value: The text after ``--max``.

    Returns:
        The maximum number of frames, from 1 to 100.

    Raises:
        ValueError: The value is not a whole number from 1 to 100.
    """
    return _whole(value, MAX_FRAMES, MAX_MESSAGE)


def window(value: str) -> int:
    """Read the value of ``--window``.

    Args:
        value: The text after ``--window``.

    Returns:
        The seconds before and after each time, from 1 to 10.

    Raises:
        ValueError: The value is not a whole number from 1 to 10.
    """
    return _whole(value, MAX_WINDOW, WINDOW_MESSAGE)


def at_time(value: str) -> int:
    """Read the value of ``--at``: seconds (``12``) or a clock value (``0:12``).

    Args:
        value: The text after ``--at``.

    Returns:
        The time in whole seconds.

    Raises:
        ValueError: The value is not seconds or ``m:ss``.
    """
    if value.isascii() and value.isdigit():
        return int(value)
    found = CLOCK.fullmatch(value) if value.isascii() else None
    if found is None:
        raise ValueError(f"invalid --at {value[:40]!r}: use seconds or m:ss")
    return int(found[1]) * SECONDS_PER_MINUTE + int(found[2])


def clock(seconds: float) -> str:
    """Write a time as minutes and seconds, with tenths when it has them.

    Args:
        seconds: The time.

    Returns:
        For example ``0:12`` or ``0:04.2``.
    """
    tenths = round(seconds * 10)
    whole, part = divmod(tenths, 10)
    text = f"{whole // SECONDS_PER_MINUTE}:{whole % SECONDS_PER_MINUTE:02d}"
    return f"{text}.{part}" if part else text


def _tenth(seconds: float) -> float:
    return round(seconds * 10) / 10


def distinct_changes(changes: tuple[tuple[float, float], ...]) -> list[float]:
    """Keep the changes with the largest scores, ``SCENE_DISTANCE`` apart.

    Args:
        changes: (time, score) of each change.

    Returns:
        The times of the kept changes, the largest score first; the earlier
        change first at the same score.
    """
    kept: list[float] = []
    for time, _ in sorted(changes, key=lambda change: (-change[1], change[0])):
        if all(abs(time - other) >= SCENE_DISTANCE for other in kept):
            kept.append(time)
    return kept


def frame_count(duration: float, limit: int) -> int:
    """Give the number of scene frames: one for each ``SPACING`` seconds.

    The number uses only the duration, so ``post`` can give it before the
    command reads the video. ``scene_moments`` always reaches it: each new
    part is a minimum of the duration divided by the number plus 1, so two
    frames never fall on one tenth of a second.

    Args:
        duration: The duration of the video in seconds.
        limit: ``--max``.

    Returns:
        The number, from 1 to ``limit``; 0 for a video of 2 steps or less.
    """
    if duration <= 2 * STEP:
        return 0
    return min(limit, max(1, int(duration / SPACING)))


def scene_moments(scenes: list[float], duration: float, limit: int) -> list[Moment]:
    """Take the first ``limit`` scene changes, then divide the gaps.

    A gap is between two changes, or between a change and the start or the
    end of the video. Each gap frame goes to the gap with the longest parts
    after the division, the earlier gap at the same length. The gap frames
    divide each gap into equal parts, so that two gap frames are as far
    apart as possible.

    Args:
        scenes: The times of the distinct changes, the largest score first.
        duration: The duration of the video in seconds.
        limit: The number of moments, from ``frame_count``.

    Returns:
        The moments in time order; none for a video of 2 steps or less.
    """
    if duration <= 2 * STEP:
        return []
    times = {_tenth(time): "scene" for time in scenes[:limit]}
    edges = [0.0, *sorted(times), duration]
    gaps = list(itertools.pairwise(edges))
    parts = [1] * len(gaps)
    for _ in range(limit - len(times)):
        longest = max(range(len(gaps)), key=lambda n: _length(gaps[n]) / (parts[n] + 1))
        parts[longest] += 1
    for (start, end), count in zip(gaps, parts, strict=True):
        for part in range(1, count):
            times.setdefault(_tenth(start + (end - start) * part / count), "gap")
    return [Moment(time, times[time]) for time in sorted(times)]


def _length(gap: tuple[float, float]) -> float:
    return gap[1] - gap[0]


def window_moments(at: int, seconds: int, duration: float, limit: int) -> list[Moment]:
    """Select one frame each second from ``at`` minus to ``at`` plus the window.

    A time before ``0:00`` or at or after the end of the video is left out.
    ``limit`` keeps the frames nearest to ``at``; the earlier frame first at
    the same distance.

    Args:
        at: The time of ``--at`` in seconds.
        seconds: The window, ``--window``.
        duration: The duration of the video in seconds.
        limit: The maximum number of frames, ``--max``.

    Returns:
        The moments in time order.
    """
    found = [t for t in range(at - seconds, at + seconds + 1) if 0 <= t < duration]
    nearest = sorted(found, key=lambda t: (abs(t - at), t))[:limit]
    return [Moment(float(t), "at") for t in sorted(nearest)]


class AfterEnd(ValueError):
    """An ``--at`` time at or after the end of the video; a usage error."""


def check_at(at: int, duration: float) -> None:
    """Check that an ``--at`` time is before the end of the video.

    Args:
        at: The time in seconds.
        duration: The duration of the video in seconds.

    Raises:
        AfterEnd: The time is at or after the end of the video.
    """
    if at >= duration:
        raise AfterEnd(
            f"--at {clock(at)} is not before the end of the video "
            f"({clock(round(duration))})"
        )


def groups(moments: list[Moment]) -> list[list[Moment]]:
    """Divide the moments into sheets of a maximum of 20 frames.

    Args:
        moments: The moments in time order.

    Returns:
        The moments of each sheet.
    """
    return [
        moments[start : start + FRAMES_PER_SHEET]
        for start in range(0, len(moments), FRAMES_PER_SHEET)
    ]


def cell_height(width: int, height: int) -> int:
    """Give the height of a frame on a sheet, 320 pixels wide, with its ratio.

    Args:
        width: The width of the video, 0 when unknown.
        height: The height of the video, 0 when unknown.

    Returns:
        The height in pixels, an even number; 9:16 when the size is unknown.
    """
    if not (width and height):
        width, height = 9, 16
    return max(round(CELL_WIDTH * height / width / 2) * 2, 2)


def covers(moments: list[Moment]) -> str:
    """Give the ``covers`` cell: the first and the last time of a file.

    Args:
        moments: The moments of one file.

    Returns:
        For example ``0:01-0:33``, or ``0:12`` for one frame.
    """
    first, last = clock(moments[0].time), clock(moments[-1].time)
    return first if first == last else f"{first}-{last}"


def frame_name(item: int, moment: Moment) -> str:
    """Give the cache name of one full-size frame.

    Args:
        item: The number of the video item.
        moment: The moment.

    Returns:
        ``media/frame-<item>-<milliseconds>.jpg``.
    """
    return f"media/frame-{item}-{round(moment.time * 1000)}.jpg"


def scene_sheet_name(item: int, count: int, number: int) -> str:
    """Give the cache name of one contact sheet of the scene frames.

    The name has the frame count of ``frame_count``, not ``--max``: the
    moments depend only on the count. The image hint of ``post`` reads the
    size only for a sheet with this count.

    Args:
        item: The number of the video item.
        count: The number of scene frames, from ``frame_count``.
        number: The sheet number; the first is 1.

    Returns:
        ``media/sheet-frames-<item>-count<count>-<number>.jpg``.
    """
    return f"media/sheet-frames-{item}-count{count}-{number}.jpg"


def sheet_count(count: int) -> int:
    """Give the number of contact sheets of ``count`` frames.

    Args:
        count: The number of frames.

    Returns:
        The number of sheets of a maximum of 20 frames.
    """
    return -(-count // FRAMES_PER_SHEET)


def estimate(count: int, width: int, height: int) -> int:
    """Estimate the bytes of the sheets of ``count`` frames, rounded up.

    Each frame costs 1 byte for each ``PIXELS_PER_BYTE`` pixels of its
    cell: 320 pixels wide, with the aspect ratio of the video.

    Args:
        count: The number of frames.
        width: The width of the video, 0 when unknown.
        height: The height of the video, 0 when unknown.

    Returns:
        The estimate, a multiple of 10000.
    """
    pixels = count * CELL_WIDTH * cell_height(width, height)
    total = -(-pixels // PIXELS_PER_BYTE)
    return -(-total // ESTIMATE_STEP) * ESTIMATE_STEP
