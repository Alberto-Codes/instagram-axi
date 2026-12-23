"""The loaded comments: their reading and their groups of equal text.

docs/reference/commands.md (``text``, "Equal text") gives the rule. Two
comments have equal text when their texts are equal after ``same_key``. The
tool does not interpret a comment. It only counts equal texts.
"""

import dataclasses
import unicodedata

COMMENT_LIMIT = 200

# A character that ``same_key`` removes at the end of a text: punctuation,
# a symbol (an emoji is a symbol), a space, a format character (the emoji
# joiner), an enclosing mark (the keycap) or a variation selector.
END_CATEGORIES = ("P", "S", "Z", "Cf", "Me")
VARIATION_SELECTORS = range(0xFE00, 0xFE10)


@dataclasses.dataclass(frozen=True)
class Comment:
    """One loaded comment.

    Attributes:
        author (str): The handle of the author, without ``@``.
        likes (int): The like count, 0 when absent.
        text (str): The text, with each sequence of white space as one space.
    """

    author: str
    likes: int
    text: str


@dataclasses.dataclass(frozen=True)
class Group:
    """The loaded comments with one equal text.

    Attributes:
        first (Comment): The first comment of the group; its text shows.
        count (int): The number of comments in the group, a minimum of 1.
    """

    first: Comment
    count: int


def flatten(text: str) -> str:
    """Collapse each sequence of white space into one space.

    Args:
        text: The text.

    Returns:
        The text on one line, without white space at the start or the end.
    """
    return " ".join(text.split())


def _comment(raw: dict) -> Comment:
    likes = raw.get("like_count")
    valid = isinstance(likes, int) and not isinstance(likes, bool)
    return Comment(
        str(raw.get("author") or "unknown"),
        likes if valid else 0,
        flatten(str(raw.get("text") or "")),
    )


def comments(info: dict) -> tuple[Comment, ...]:
    """Read the loaded comments once: each carousel entry repeats them.

    Args:
        info: The downloader data.

    Returns:
        The comments of the post, or of the first entry that has comments.
    """
    entries = [e for e in info.get("entries") or [] if isinstance(e, dict)]
    for source in [info, *entries]:
        found = source.get("comments")
        if found:
            return tuple(_comment(c) for c in found if isinstance(c, dict))
    return ()


def _at_end(char: str) -> bool:
    category = unicodedata.category(char)
    return category.startswith(END_CATEGORIES) or ord(char) in VARIATION_SELECTORS


def same_key(text: str) -> str:
    """Give the form of a text that the comparison of equal text uses.

    The form ignores case, the spaces at the ends, a sequence of spaces, and
    the punctuation, the emoji and the spaces at the end. A text of only
    these characters keeps them, so that ``👏`` and ``🔥`` stay different.

    Args:
        text: The text of a comment.

    Returns:
        For example ``remotely`` for ``REMOTELY 🙏`` and for ``Remotely!``.
    """
    form = flatten(text).casefold()
    end = len(form)
    while end and _at_end(form[end - 1]):
        end -= 1
    return form[:end] or form


def groups(loaded: tuple[Comment, ...]) -> list[Group]:
    """Put the comments with equal text together.

    Args:
        loaded: The loaded comments.

    Returns:
        One group for each different text, in the order of the first comment
        of each group. A comment without an equal comment is a group of 1.
    """
    found: dict[str, list[Comment]] = {}
    for comment in loaded:
        found.setdefault(same_key(comment.text), []).append(comment)
    return [Group(members[0], len(members)) for members in found.values()]


def same_text(loaded: tuple[Comment, ...]) -> str | None:
    """Give the one text of all loaded comments.

    Args:
        loaded: The loaded comments.

    Returns:
        The text of the first comment when 2 or more comments load and all
        have equal text, or else None.
    """
    found = groups(loaded)
    if len(found) == 1 and found[0].count > 1:
        return found[0].first.text
    return None
