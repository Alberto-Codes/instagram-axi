"""The rules of ``find``: the terms, the hits, the cut tables and the hints.

docs/reference/commands.md (``find``) gives the output. The search ignores
case, and a term agrees with a part of a word. The search occurs in each line
of each caption sentence, of each loaded comment and of each transcript
segment, with each sequence of white space as one space. Comments with equal
text are one text. Each of these texts with a match is one hit, also with more
matches; the hit counts them. A hit shows a maximum of ``CONTEXT`` characters
before and after the first match, cut between two words.
"""

import dataclasses
import re
import shlex

from instagram_axi.domain.comments import Comment, Group, flatten, groups
from instagram_axi.domain.hints import Hint
from instagram_axi.domain.signals import clock

CONTEXT = 50
DEFAULT_LIMIT = 10
MAX_LIMIT = 1000
LIMIT_MESSAGE = f"--limit needs a whole number from 1 to {MAX_LIMIT}"
NO_TIME = "-"
# A sentence ends at a line break, and at ".", "!" or "?" before white space
# that a hashtag does not follow: the hashtags after a sentence are its tags.
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?!#)")


@dataclasses.dataclass(frozen=True)
class Segment:
    """One transcript segment of a video item.

    Attributes:
        item (int): The number of the video item.
        start (float): The start time in seconds.
        text (str): The text that is said.
    """

    item: int
    start: float
    text: str


@dataclasses.dataclass(frozen=True)
class Hit:
    """One text with one or more matches of a term.

    Attributes:
        place (str): ``caption``, ``comment @<author>``, ``<n> comments``
            (a group of equal text), ``transcript`` or ``transcript <n>``.
        time (str): The start of the transcript segment, or ``-``.
        text (str): The first match with its context.
        count (int): The number of matches in the text, in each comment of
            a group.
    """

    place: str
    time: str
    text: str
    count: int = 1


def term(value: str) -> str:
    """Read one ``<term>`` argument.

    Args:
        value: The argument.

    Returns:
        The term, with each sequence of white space as one space.

    Raises:
        ValueError: The term is empty or has only spaces.
    """
    text = flatten(value)
    if not text:
        raise ValueError("a term cannot be empty")
    return text


def limit(value: str) -> int:
    """Read the value of ``--limit``.

    Args:
        value: The value.

    Returns:
        The limit, from 1 to ``MAX_LIMIT``.

    Raises:
        ValueError: The value is not a whole number from 1 to ``MAX_LIMIT``.
    """
    if not value.isascii() or not value.isdigit() or not 1 <= int(value) <= MAX_LIMIT:
        raise ValueError(LIMIT_MESSAGE)
    return int(value)


def segments(data: dict, item: int) -> list[Segment]:
    """Read the segments of a transcript file of the cache.

    The file is ``{"segments": [{"start": <s>, "end": <s>, "text": <t>}]}``.
    A segment without a number ``start`` or a string ``text`` is left out.

    Args:
        data: The JSON object of ``transcript-<n>.json``.
        item: The number of the video item.

    Returns:
        The segments in time order.
    """
    found = []
    for raw in data.get("segments") or []:
        if not isinstance(raw, dict):
            continue
        start, text = raw.get("start"), raw.get("text")
        timed = isinstance(start, int | float) and not isinstance(start, bool)
        if timed and isinstance(text, str):
            found.append(Segment(item, float(start), text))
    return sorted(found, key=lambda s: s.start)


def _context(line: str, start: int, end: int) -> str:
    """Give the match with ``CONTEXT`` characters on each side, cut at words.

    Args:
        line: One line, with single spaces.
        start: The start of the match.
        end: The end of the match.

    Returns:
        The text of the hit.
    """
    first = max(0, start - CONTEXT)
    before = line[first:start]
    if first > 0 and line[first - 1] != " ":
        before = before.partition(" ")[2] if " " in before else ""
    last = min(len(line), end + CONTEXT)
    after = line[end:last]
    if last < len(line) and line[last] != " ":
        after = after.rpartition(" ")[0] if " " in after else after
    return (before + line[start:end] + after).strip()


def sentences(caption: str) -> list[str]:
    """Split the caption into sentences, with single spaces.

    Args:
        caption: The caption.

    Returns:
        The sentences that are not empty, in order.
    """
    found = []
    for line in caption.splitlines():
        found += [part for part in SENTENCE_END.split(flatten(line)) if part]
    return found


def _place(group: Group) -> str:
    if group.count > 1:
        return f"{group.count} comments"
    return f"comment @{group.first.author}"


def sources(
    caption: str, loaded: tuple[Comment, ...], spoken: list[Segment], carousel: bool
) -> list[tuple[str, str, str, int]]:
    """List the texts that ``find`` searches, in hit order.

    Comments with equal text (``domain.comments.same_key``) are one text,
    with the place ``<n> comments``.

    Args:
        caption: The caption.
        loaded: The loaded comments.
        spoken: The transcript segments, in item and time order.
        carousel: Whether the post is a carousel.

    Returns:
        ``(place, time, text, copies)`` for each caption sentence, each group
        of comments and each segment, each text with single spaces.
        ``copies`` is the number of comments of a group, or else 1.
    """
    found = [("caption", NO_TIME, sentence, 1) for sentence in sentences(caption)]
    found += [
        (_place(group), NO_TIME, flatten(group.first.text), group.count)
        for group in groups(loaded)
    ]
    for segment in spoken:
        place = f"transcript {segment.item}" if carousel else "transcript"
        found.append((place, clock(segment.start), flatten(segment.text), 1))
    return found


def hits(found: list[tuple[str, str, str, int]], word: str) -> list[Hit]:
    """Find one term. Each text with a match is one hit.

    Args:
        found: The ``(place, time, text, copies)`` sources of ``sources``.
        word: The term.

    Returns:
        The hits, in the order of the sources. The count of a hit is its
        matches multiplied by its copies.
    """
    pattern = re.compile(re.escape(word), re.IGNORECASE)
    result = []
    for place, time, text, copies in found:
        matches = list(pattern.finditer(text))
        if matches:
            first = _context(text, matches[0].start(), matches[0].end())
            result.append(Hit(place, time, first, len(matches) * copies))
    return result


def _join(parts: list[str]) -> str:
    if len(parts) <= 1:
        return "".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def searched(caption: str, loaded: int, items: list[int]) -> str:
    """Name the places that ``find`` examined.

    Args:
        caption: The caption.
        loaded: The number of loaded comments.
        items: The numbers of the video items with a transcript.

    Returns:
        For example ``the caption and 12 comments (no transcript)``.
    """
    places = ["the caption"] if caption else []
    places.append(f"{loaded} comment" + ("" if loaded == 1 else "s"))
    if len(items) == 1:
        places.append(f"the transcript of item {items[0]}")
    elif items:
        places.append("the transcripts of items " + _join([str(n) for n in items]))
    notes = [] if caption else ["no caption"]
    notes += [] if items else ["no transcript"]
    return _join(places) + (f" ({', '.join(notes)})" if notes else "")


def matches_line(results: list[tuple[str, list[Hit]]], cap: int) -> str:
    """Give the ``matches`` field: the true number of hits of each term.

    Args:
        results: ``(term, hits)`` for each term, in order.
        cap: The maximum number of hits that show for each term.

    Returns:
        For example ``3 for 'lantern'``, ``6 for 'skill' (7 occurrences)`` or
        ``25 for 'the' (31 occurrences, 10 of 25 shown)``.
    """
    parts = []
    for word, found in results:
        total = len(found)
        occurrences = sum(hit.count for hit in found)
        notes = [f"{occurrences} occurrences"] if occurrences > total else []
        if total > cap:
            notes.append(f"{cap} of {total} shown")
        part = f"{total} for {word!r}"
        parts.append(f"{part} ({', '.join(notes)})" if notes else part)
    return ", ".join(parts)


def find_hints(
    shortcode: str,
    words: list[str],
    most: int,
    cap: int,
    first_spoken: Hit | None,
    transcribable: bool,
) -> list[Hint]:
    """Give the hints of ``find``, in output order.

    Args:
        shortcode: The shortcode.
        words: The terms.
        most: The largest total of one term.
        cap: The maximum number of hits that show for each term.
        first_spoken: The first transcript hit, or None.
        transcribable: Whether a video item with an audio stream has no
            transcript in the cache.

    Returns:
        The ``--limit`` hint for a cut table, the ``text`` hint when nothing
        agrees, the ``transcribe`` hint, and last the ``frames`` hint.
    """
    hints = []
    if most > cap:
        command = shlex.join(["instagram-axi", "find", shortcode, *words])
        show = min(most, MAX_LIMIT)
        what = f"all {most} hits" if most == show else f"{show} of the {most} hits"
        hints.append(Hint("find", f"Run `{command} --limit {show}` to see {what}"))
    if most == 0:
        hints.append(
            Hint(
                "text",
                f"Run `instagram-axi text {shortcode}` to read the caption and "
                "the comments",
            )
        )
    if transcribable:
        hints.append(
            Hint(
                "transcribe",
                f"Run `instagram-axi transcribe {shortcode}` to make a transcript, "
                "so that find also searches what is said",
            )
        )
    if first_spoken is not None:
        hints.append(_frames_hint(shortcode, first_spoken))
    return hints


def _frames_hint(shortcode: str, spoken: Hit) -> Hint:
    item = spoken.place.removeprefix("transcript").strip()
    target = f" --item {item}" if item else ""
    return Hint(
        "frames",
        f"If you can read images, run `instagram-axi frames {shortcode}{target} "
        f"--at {spoken.time}` to see the frames near {spoken.time}",
    )
