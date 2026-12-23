"""The rules of ``transcribe``: the item, the segments, the cut and the hints.

docs/reference/commands.md (``transcribe``) gives the output. The program
output and the cache file have the same shape:
``{"segments": [{"start": <s>, "end": <s>, "text": <t>}]}``. The cache file
also keeps ``language``, the value of ``--language`` or null, so that a
transcript with ``--language`` is not used for a call without it, and the
reverse, and ``version``. ``find`` searches the same file. ``spans`` leaves
out a false segment of sound without speech (``domain.speech``). A cache
file without ``"version": 2`` does not meet the rules for a
transcript; ``transcribe`` makes it again. ``MODEL`` is the model of the
transcription program; ``doctor`` looks for its repository in the local model
cache and gives its download size.
"""

import dataclasses

from instagram_axi.domain.hints import (
    Hint,
    find_hint,
    frames_hint,
    slide_hint,
    slides_hint,
)
from instagram_axi.domain.post import Item, Post
from instagram_axi.domain.signals import clock
from instagram_axi.domain.slides import check_item, plural
from instagram_axi.domain.speech import false_segment

TEXT_LIMIT = 6000
LANGUAGE_MESSAGE = "--language needs a language code of 2 or 3 letters, for example en"
NO_SPEECH = "no speech found in the audio"
VERSION = 2  # 2: the false segments of sound without speech are left out
CODE_LENGTHS = (2, 3)  # ISO 639-1 and ISO 639-2 codes
MODEL = "large-v3-turbo"
# faster-whisper 1.2.1 (utils._MODELS) downloads this repository for MODEL.
MODEL_REPOSITORY = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
# The files that faster-whisper downloads at revision 0a363e9 of the
# repository: 1,621,665,983 bytes, of which model.bin is 1,617,884,929.
MODEL_DOWNLOAD = "1.6 GB"


@dataclasses.dataclass(frozen=True)
class Span:
    """One segment of a transcript: what is said from ``start`` to ``end``.

    Attributes:
        start (float): The start time in seconds.
        end (float): The end time in seconds.
        text (str): The text, without spaces at the ends.
    """

    start: float
    end: float
    text: str


def language(value: str) -> str:
    """Read the value of ``--language``.

    Args:
        value: The value.

    Returns:
        The language code in lower case.

    Raises:
        ValueError: The value is not 2 or 3 letters.
    """
    if not (value.isascii() and value.isalpha() and len(value) in CODE_LENGTHS):
        raise ValueError(LANGUAGE_MESSAGE)
    return value.lower()


def _number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def spans(data: dict) -> list[Span] | None:
    """Read the segments of the program output or of a cache file.

    A segment without a number ``start`` and ``end``, or without text, is
    left out. A false segment of sound without speech is left out also
    (``domain.speech.false_segment``).

    Args:
        data: The JSON object.

    Returns:
        The segments in time order, or None when ``segments`` is not a list.
    """
    raw = data.get("segments")
    if not isinstance(raw, list):
        return None
    found = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        start, end, text = entry.get("start"), entry.get("end"), entry.get("text")
        if not (isinstance(text, str) and text.strip()):
            continue
        if (
            _number(start)
            and _number(end)
            and not false_segment(text, entry.get("avg_logprob"))
        ):
            found.append(Span(float(start), float(end), text.strip()))
    return sorted(found, key=lambda span: span.start)


def current(data: dict) -> bool:
    """Tell whether a cache file was made with the rules of this version.

    Args:
        data: The JSON object of ``transcript-<n>.json``.

    Returns:
        True when ``version`` is ``VERSION``.
    """
    return data.get("version") == VERSION


def cached(data: dict, code: str | None) -> list[Span] | None:
    """Use a cache file only when it was made with the same ``--language``.

    Args:
        data: The JSON object of ``transcript-<n>.json``.
        code: The value of ``--language``, or None.

    Returns:
        The segments, or None when the file does not serve this call or
        has a different or missing version.
    """
    if not current(data) or data.get("language") != code:
        return None
    return spans(data)


def document(found: list[Span], code: str | None) -> dict:
    """Give the content of the cache file.

    Args:
        found: The segments.
        code: The value of ``--language``, or None.

    Returns:
        The JSON object of ``transcript-<n>.json``, with ``VERSION``.
    """
    segments = [{"start": s.start, "end": s.end, "text": s.text} for s in found]
    return {"version": VERSION, "language": code, "segments": segments}


def silent(post: Post, item: Item) -> str:
    """Give the cause of the empty state of a video item without an audio stream.

    Args:
        post: The post.
        item: The video item.

    Returns:
        ``item <n> has no audio stream`` in a carousel, or else
        ``the video has no audio stream``.
    """
    if post.kind == "carousel":
        return f"item {item.n} has no audio stream"
    return "the video has no audio stream"


def select(post: Post, n: int | None) -> tuple[Item | None, str]:
    """Select the video item to transcribe, or give the cause of an empty state.

    Args:
        post: The post.
        n: The value of ``--item``, or None for the first video item with
            an audio stream.

    Returns:
        (item, ``""``) for an item to transcribe, or (item or None, cause)
        for an empty state; the item then names the next hint.

    Raises:
        OutOfRange: The post has no item ``n``.
    """
    if n is not None:
        item = check_item(post, n)
        if not item.video:
            return item, f"item {n} is an image"
        return item, "" if item.audio else silent(post, item)
    videos = [item for item in post.items if item.video]
    if not videos:
        return None, "the post has no video"
    sounding = [item for item in videos if item.audio]
    if sounding:
        return sounding[0], ""
    if len(videos) == 1:
        return videos[0], silent(post, videos[0])
    return videos[0], f"the {len(videos)} video items have no audio stream"


def size(found: list[Span]) -> int:
    """Give the size of the transcript: the characters of all segments.

    Args:
        found: The segments.

    Returns:
        The character count.
    """
    return sum(len(span.text) for span in found)


def shown(found: list[Span], full: bool) -> list[Span]:
    """Keep whole segments to a maximum of ``TEXT_LIMIT`` characters.

    Args:
        found: The segments.
        full: Whether ``--full`` was given.

    Returns:
        The segments that show.
    """
    if full:
        return found
    kept, total = [], 0
    for span in found:
        total += len(span.text)
        if total > TEXT_LIMIT:
            break
        kept.append(span)
    return kept


def rows(found: list[Span]) -> list[tuple[str, str, str]]:
    """Give the rows of the ``segments`` table.

    Args:
        found: The segments that show.

    Returns:
        (start, end, text) with the times as ``m:ss``.
    """
    return [(clock(span.start), clock(span.end), span.text) for span in found]


def transcript_line(found: list[Span], item: Item, seconds: float | None) -> str:
    """Give the ``transcript`` field of a transcript.

    Args:
        found: The segments.
        item: The video item.
        seconds: The time of the run, or None when it came from the cache.

    Returns:
        For example ``9 segments in item 1, made on this machine in 14 s``.
    """
    count = f"{plural(len(found), 'segment')} in item {item.n}"
    if not found:
        return f"{count} ({NO_SPEECH})"
    if seconds is None:
        return f"{count}, from the cache"
    return f"{count}, made on this machine in {round(seconds)} s"


def size_line(found: list[Span], kept: list[Span]) -> str:
    """Give the ``size`` field.

    Args:
        found: All segments.
        kept: The segments that show.

    Returns:
        ``<total> chars``, or ``<total> chars and <shown> shown`` when cut.
    """
    total = f"{size(found)} chars"
    if len(kept) < len(found):
        return f"{total} and {size(kept)} shown"
    return total


def _command(post: Post, item: Item, code: str | None) -> str:
    words = ["instagram-axi transcribe", post.shortcode]
    if post.kind == "carousel":
        words.append(f"--item {item.n}")
    if code is not None:
        words.append(f"--language {code}")
    return " ".join(words)


def made_hints(
    post: Post, item: Item, found: list[Span], cut: bool, code: str | None
) -> list[Hint]:
    """Give the hints after a transcript, in output order.

    Args:
        post: The post.
        item: The video item.
        found: The segments.
        cut: Whether the command cut the transcript.
        code: The value of ``--language``, or None.

    Returns:
        The ``--full`` hint when cut, the ``find`` hint, and last the
        ``frames`` hint near the first segment. No speech gives only the
        ``frames`` hint, with the number of frames for a single video.
    """
    carousel = post.kind == "carousel"
    if not found:
        return [frames_hint(post, item)]
    hints = []
    if cut:
        command = _command(post, item, code)
        hints.append(
            Hint("transcribe", f"Run `{command} --full` to see the complete transcript")
        )
    hints.append(find_hint(post.shortcode, transcript=True))
    at = clock(found[0].start)
    target = f" --item {item.n}" if carousel else ""
    hints.append(
        Hint(
            "frames",
            f"If you can read images, run `instagram-axi frames {post.shortcode}"
            f"{target} --at {at}` to see the frames near {at}",
        )
    )
    return hints


def empty_hints(post: Post, item: Item | None) -> list[Hint]:
    """Give the hint of an empty state without a transcript.

    Args:
        post: The post.
        item: The item of the empty state, or None for a post without video.

    Returns:
        ``slides`` for an image, ``frames`` for a video. The ``frames`` hint
        of a single video gives the number of frames.
    """
    if item is None:
        hint = slides_hint(post)
        return [hint] if hint is not None else []
    if not item.video:
        return [slide_hint(post.shortcode, item.n)]
    return [frames_hint(post, item)]
