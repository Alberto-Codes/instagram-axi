"""The caption rules: the cut at a word, the hashtags and the mentions.

docs/reference/commands.md ("Truncation") and docs/reference/signals.md
("Caption") give the rules. ``text`` uses the same counts.
"""

import re

CAPTION_LIMIT = 500
CUT_MARK = " ..."
HASHTAG = re.compile(r"#(\w+)")
# A handle can contain ".", but it does not end with ".".
MENTION = re.compile(r"@([A-Za-z0-9_](?:[A-Za-z0-9_.]*[A-Za-z0-9_])?)")


def cut(text: str, limit: int) -> tuple[str, bool]:
    """Cut a text between two words when it is longer than the limit.

    Args:
        text: The text.
        limit: The maximum number of characters that show.

    Returns:
        The text that shows, with `` ...`` at the end when it was cut, and
        True when it was cut.
    """
    if len(text) <= limit:
        return text, False
    head = text[: limit + 1]
    words = head.rsplit(None, 1)
    kept = words[0] if len(words) > 1 else text[:limit]
    return kept.rstrip() + CUT_MARK, True


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def hashtags(text: str) -> list[str]:
    """Give the hashtags of a text once each, in the order they occur.

    Args:
        text: The caption.

    Returns:
        The hashtags without ``#``; a second occurrence in another case is a
        duplicate.
    """
    return _unique(HASHTAG.findall(text))


def mentions(text: str) -> list[str]:
    """Give the mentions of a text once each, in the order they occur.

    Args:
        text: The caption.

    Returns:
        The handles without ``@``; a second occurrence in another case is a
        duplicate.
    """
    return _unique(MENTION.findall(text))


def _unique(found: list[str]) -> list[str]:
    seen: set[str] = set()
    out = []
    for item in found:
        if item.casefold() not in seen:
            seen.add(item.casefold())
            out.append(item)
    return out


def caption_signal(text: str) -> str:
    """Give the ``caption`` signal: the size, the hashtags and the mentions.

    Args:
        text: The caption, ``""`` when the post has none.

    Returns:
        For example ``257 chars, 1 hashtag, 2 mentions``, or
        ``0 chars (the post has no caption)``.
    """
    if not text:
        return "0 chars (the post has no caption)"
    return ", ".join(
        (
            f"{len(text)} chars",
            _plural(len(hashtags(text)), "hashtag"),
            _plural(len(mentions(text)), "mention"),
        )
    )


def caption_size(text: str, cut_caption: bool) -> str:
    """Give the ``caption_size`` field.

    Args:
        text: The complete caption.
        cut_caption: Whether the caption that shows was cut.

    Returns:
        ``<total> chars``, or ``<total> chars and 500 shown`` for a cut caption.
    """
    if cut_caption:
        return f"{len(text)} chars and {CAPTION_LIMIT} shown"
    return f"{len(text)} chars"
