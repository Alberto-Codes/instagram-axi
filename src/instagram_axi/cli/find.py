"""The ``find`` view: the hits of each term in the caption, comments and transcript.

One term gives the table ``hits``. More terms give ``hits_1``, ``hits_2`` and
so on, in the order of the terms. Zero matches is a definite empty state that
names the places that the command examined.
"""

from instagram_axi.adapters.toon import field, lines, table
from instagram_axi.application.post import PostPorts
from instagram_axi.application.text import PostText, load_text
from instagram_axi.cli.arguments import Invocation
from instagram_axi.cli.commands import shown
from instagram_axi.cli.common import cache_error
from instagram_axi.domain.search import (
    DEFAULT_LIMIT,
    Hit,
    find_hints,
    hits,
    limit,
    matches_line,
    searched,
    sources,
)


def _transcribable(texts: PostText) -> bool:
    return any(
        item.audio and item.n not in texts.transcribed for item in texts.post.items
    )


def show(invocation: Invocation, ports: PostPorts) -> int:
    """Show the hits of each term in one post.

    A hit is one text with a match. ``matches`` and ``--limit`` count hits;
    ``matches`` also gives the occurrences when they are more.

    Args:
        invocation: The validated command line; the arguments are the
            shortcode and the terms.
        ports: The ports that get the post and keep it.

    Returns:
        0, also when no term agrees.

    Raises:
        Failure: The post cannot be got, or the cache cannot be used.
    """
    code, *words = invocation.arguments
    cap = limit(invocation.options.get("--limit", str(DEFAULT_LIMIT)))
    try:
        texts = load_text(code, ports)
    except OSError as exc:
        raise cache_error(exc) from exc
    post = texts.post
    found = sources(post.caption, texts.comments, texts.spoken, post.kind == "carousel")
    results = [hits(found, word) for word in words]
    terms = list(zip(words, results, strict=True))
    places = searched(post.caption, len(texts.comments), texts.transcribed)
    most = max(len(result) for result in results)
    if most == 0:
        field("matches", f"{matches_line(terms, cap)} in {places}")
    else:
        field("matches", matches_line(terms, cap))
        field("searched", places)
    for n, result in enumerate(results, start=1):
        key = "hits" if len(results) == 1 else f"hits_{n}"
        rows = [(hit.place, hit.time, hit.text) for hit in result[:cap]]
        table(key, ("in", "time", "text"), rows)
    spoken = _first_spoken(results)
    hints = find_hints(code, words, most, cap, spoken, _transcribable(texts))
    visible = shown(tuple(hints))
    if visible:
        lines("help", visible)
    return 0


def _first_spoken(results: list[list[Hit]]) -> Hit | None:
    for result in results:
        for hit in result:
            if hit.place.startswith("transcript"):
                return hit
    return None
