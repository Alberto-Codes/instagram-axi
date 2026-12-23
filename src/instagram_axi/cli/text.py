"""The ``text`` view: the complete caption, the hashtags, the mentions, the comments.

Each comment shows a maximum of 200 characters, unless ``--full`` is given.
The ``--full`` hint shows only when a comment was cut. Comments with equal
text show as one row of the ``repeated`` table, before ``loaded``.
"""

from instagram_axi.adapters.toon import field, lines, table, values
from instagram_axi.application.post import PostPorts
from instagram_axi.application.text import load_text
from instagram_axi.cli.arguments import Invocation
from instagram_axi.cli.commands import shown
from instagram_axi.cli.common import cache_error
from instagram_axi.domain.caption import caption_size, hashtags, mentions
from instagram_axi.domain.text import comments_line, shown_comments, text_hints


def show(invocation: Invocation, ports: PostPorts) -> int:
    """Show the complete caption and the loaded comments of one post.

    Comments with equal text show as one row of ``repeated``; the other
    comments show in ``loaded``. The ``comments`` line names a sample without
    a login only for a post read without a login.

    Args:
        invocation: The validated command line; the argument is a shortcode.
        ports: The ports that get the post and keep it.

    Returns:
        0.

    Raises:
        Failure: The post cannot be got, or the cache cannot be used.
    """
    code = invocation.arguments[0]
    try:
        texts = load_text(code, ports)
    except OSError as exc:
        raise cache_error(exc) from exc
    caption = texts.post.caption
    field("caption", caption or "none (the post has no caption)")
    field("caption_size", caption_size(caption, False))
    values("hashtags", [f"#{tag}" for tag in hashtags(caption)])
    values("mentions", [f"@{handle}" for handle in mentions(caption)])
    field(
        "comments",
        comments_line(len(texts.comments), texts.post.comments, texts.post.login),
    )
    rows = shown_comments(texts.comments, "--full" in invocation.flags)
    if rows.size:
        field("size", rows.size)
    if rows.repeated:
        table("repeated", ("comments", "text"), rows.repeated)
    table("loaded", ("author", "likes", "text"), rows.loaded)
    cut_comments = rows.size is not None
    hints = shown(tuple(text_hints(code, cut_comments, bool(texts.transcribed))))
    if hints:
        lines("help", hints)
    return 0
