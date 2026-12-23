"""The ``post`` view: the type, the caption, the signal list and the items.

The ``items`` table shows only for a carousel. The hints come from
``domain.hints.post_hints`` and show only for the commands that operate.
The ``transcript`` signal and the hints use the transcripts in the cache.
The image hint gives the bytes of the sheets in the cache, when the command
of the hint already wrote them, and the planned time only of the images that
``slides`` gets.
"""

from instagram_axi.adapters.toon import lines, section, table
from instagram_axi.application.cost import recorded, sheet_images
from instagram_axi.application.post import PostPorts, load_post
from instagram_axi.application.text import transcripts
from instagram_axi.cli.arguments import Invocation
from instagram_axi.cli.commands import shown
from instagram_axi.cli.common import cache_error
from instagram_axi.domain.caption import CAPTION_LIMIT, caption_size, cut
from instagram_axi.domain.hints import post_hints
from instagram_axi.domain.signals import signals


def show(invocation: Invocation, ports: PostPorts) -> int:
    """Show the type, the caption, the signal list and the items of one post.

    The hints name ``text`` and ``find`` with the loaded comments and the cut
    state of the caption, ``profile`` with the creator of the post, and
    ``slides`` with the slide count of a carousel or an image post. The
    image hint gives the bytes of the sheets in the cache, else the
    estimate, and the planned time of the images that ``slides`` gets. The
    ``transcript`` signal, the ``find`` hint and the ``transcribe`` hint use
    the transcripts in the cache.

    Args:
        invocation: The validated command line; the argument is a shortcode.
        ports: The ports that get the post and keep it.

    Returns:
        0.

    Raises:
        Failure: The post cannot be got, or the cache cannot be written.
    """
    code = invocation.arguments[0]
    try:
        post = load_post(code, ports)
        spoken, transcribed = transcripts(post, ports.cache)
        sheets = recorded(post, ports.cache)
        absent = sheet_images(post, ports.cache)
    except OSError as exc:
        raise cache_error(exc) from exc
    made = (len(spoken), sum(len(s.text) for s in spoken)) if transcribed else None
    caption, was_cut = cut(post.caption, CAPTION_LIMIT)
    section(
        "post",
        [
            ("shortcode", post.shortcode),
            ("type", post.kind),
            ("posted", post.posted),
            ("caption", caption),
            ("caption_size", caption_size(post.caption, was_cut)),
        ],
    )
    section("signals", signals(post, made))
    if post.kind == "carousel":
        rows = [
            (item.n, "video" if item.video else "image", item.size)
            for item in post.items
        ]
        table("items", ("n", "type", "size"), rows)
    hints = shown(tuple(post_hints(post, was_cut, tuple(transcribed), sheets, absent)))
    if hints:
        lines("help", hints)
    return 0
