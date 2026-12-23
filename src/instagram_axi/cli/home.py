"""The home view: the tool path, the commands and the newest cached posts."""

import sys
from pathlib import Path

from instagram_axi.adapters.toon import field, lines, table, values
from instagram_axi.application.post import cached_posts
from instagram_axi.cli.commands import DESCRIPTION, HOME_HINTS, names, shown
from instagram_axi.cli.common import display
from instagram_axi.ports import Cache

NEWEST = 10


def show(cache: Cache) -> int:
    """Show the tool path, the commands that operate and the cached posts.

    The view shows the 10 newest posts; ``cached`` is the total. A cache that
    cannot be read shows as empty, because the home view has no error state.

    Args:
        cache: The cache port.

    Returns:
        0.
    """
    field("bin", display(Path(sys.argv[0]).absolute()))
    field("description", DESCRIPTION)
    values("commands", names())
    try:
        posts = cached_posts(cache)
    except OSError:
        posts = []
    field("cached", len(posts))
    table(
        "posts",
        ("shortcode", "type", "creator"),
        [(post.shortcode, post.kind, post.handle) for _, post in posts[:NEWEST]],
    )
    lines("help", shown(HOME_HINTS))
    return 0
