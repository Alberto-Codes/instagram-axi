"""The rules of ``text``: the loaded comments, their cut and their total sizes.

docs/reference/commands.md (``text``) gives the output. A comment shows a
maximum of ``COMMENT_LIMIT`` characters, and each sequence of white space is
one space. Comments with equal text are one row of the ``repeated`` table.
``find`` searches the same comments.
"""

import dataclasses

from instagram_axi.domain.caption import cut
from instagram_axi.domain.comments import COMMENT_LIMIT, Comment, groups
from instagram_axi.domain.hints import Hint, find_hint


def comments_line(loaded: int, total: int | None, login: bool = False) -> str:
    """Give the ``comments`` field: the loaded comments of the total.

    Args:
        loaded: The number of loaded comments.
        total: The ``comment_count`` of the post, None when absent.
        login: Whether the post data was got with a login. Its sample is
            then not a sample without a login.

    Returns:
        For example ``12 of 641 total (a sample without a login)``.
    """
    count = max(total or 0, loaded)
    if count == 0:
        return "0 of 0 total (the post has no comments)"
    if loaded == 0:
        return f"0 of {count} total (Instagram gave no comment text)"
    if loaded < count:
        sample = "a sample" if login else "a sample without a login"
        return f"{loaded} of {count} total ({sample})"
    return f"{loaded} of {count} total"


@dataclasses.dataclass(frozen=True)
class CommentRows:
    """The rows of the ``repeated`` and ``loaded`` tables, and the size.

    Attributes:
        repeated (list[tuple[int, str]]): ``(comments, text)`` for each text
            that 2 or more comments have, in the order of their first comment.
        loaded (list[tuple[str, int, str]]): ``(author, likes, text)`` for
            each other comment, in load order.
        size (str | None): ``<n> chars in comments, <m> shown`` when a text
            was cut, or else None.
    """

    repeated: list[tuple[int, str]]
    loaded: list[tuple[str, int, str]]
    size: str | None


def shown_comments(loaded: tuple[Comment, ...], full: bool) -> CommentRows:
    """Give the rows of the ``repeated`` and ``loaded`` tables and the size.

    Comments with equal text (``domain.comments.same_key``) are one row of
    ``repeated``, with the text of the first comment of the group.

    Args:
        loaded: The loaded comments.
        full: Whether to show the complete text of each comment.

    Returns:
        The rows. ``<n>`` counts the text of each loaded comment; ``<m>``
        counts the text of each row.
    """
    repeated, single, was_cut = [], [], False
    for group in groups(loaded):
        comment = group.first
        text, cut_one = (
            (comment.text, False) if full else cut(comment.text, COMMENT_LIMIT)
        )
        was_cut = was_cut or cut_one
        if group.count > 1:
            repeated.append((group.count, text))
        else:
            single.append((f"@{comment.author}", comment.likes, text))
    if not was_cut:
        return CommentRows(repeated, single, None)
    total = sum(len(comment.text) for comment in loaded)
    shown = sum(len(row[-1]) for row in [*repeated, *single])
    return CommentRows(repeated, single, f"{total} chars in comments, {shown} shown")


def text_hints(shortcode: str, cut_comments: bool, transcript: bool) -> list[Hint]:
    """Give the hints of ``text``, in output order.

    Args:
        shortcode: The shortcode.
        cut_comments: Whether a comment was cut.
        transcript: Whether a transcript is in the cache.

    Returns:
        The ``--full`` hint when a comment was cut, then the ``find`` hint.
    """
    hints = []
    if cut_comments:
        hints.append(
            Hint(
                "text",
                f"Run `instagram-axi text {shortcode} --full` to see the complete "
                "text of each comment",
            )
        )
    hints.append(find_hint(shortcode, transcript))
    return hints
