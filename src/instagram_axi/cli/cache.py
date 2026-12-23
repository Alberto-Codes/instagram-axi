"""The ``cache`` and ``cache clear`` views.

docs/reference/commands.md (``cache``, ``cache clear``) gives the output. A
failure of the file system is ``cannot read the cache`` for ``cache`` and
``cannot remove the cache`` for ``cache clear``.
"""

from pathlib import Path

from instagram_axi.adapters.toon import field, lines
from instagram_axi.application.cache import clear, size
from instagram_axi.cli.arguments import Invocation
from instagram_axi.cli.commands import shown
from instagram_axi.cli.common import display
from instagram_axi.domain.cache import CLEAR_HINT, EXAMINE_HINT
from instagram_axi.domain.failures import Failure
from instagram_axi.ports import Cache


def _failure(action: str, exc: OSError) -> Failure:
    """Translate an error of the file system into an error about the cache.

    Args:
        action: ``read`` or ``remove``.
        exc: The error of the file system.

    Returns:
        The failure, with the ``doctor`` hint.
    """
    cause = (exc.strerror or "unknown error").lower()
    return Failure(f"cannot {action} the cache: {cause}", (EXAMINE_HINT,))


def show(cache: Cache) -> int:
    """Show the cache directory, the counts and the sizes.

    Args:
        cache: The cache port.

    Returns:
        0. An empty or absent cache is a success.

    Raises:
        Failure: The cache cannot be read.
    """
    try:
        found = size(cache)
    except OSError as exc:
        raise _failure("read", exc) from exc
    field("cache", display(Path(cache.root)))
    field("posts", found.posts)
    field("profiles", found.profiles)
    field("bytes", found.bytes)
    field("media_bytes", found.media_bytes)
    hints = shown((CLEAR_HINT,)) if found.posts + found.profiles else []
    if hints:
        lines("help", hints)
    return 0


def show_clear(invocation: Invocation, cache: Cache) -> int:
    """Remove all entries, or the entry of one post, and report what went.

    Args:
        invocation: The validated command line; the optional argument is a
            shortcode.
        cache: The cache port.

    Returns:
        0. A second call is a no-op and a success.

    Raises:
        Failure: The cache cannot be read or removed.
    """
    code = invocation.arguments[0] if invocation.arguments else None
    try:
        removed = clear(cache, code)
    except OSError as exc:
        raise _failure("remove", exc) from exc
    if not removed.posts + removed.profiles:
        cause = f"{code} is not in the cache" if code else "the cache is already empty"
        field("cleared", f"0 bytes ({cause})")
        return 0
    target = Path(cache.root) / code if code else Path(cache.root)
    field("cleared", display(target))
    field("posts", removed.posts)
    field("profiles", removed.profiles)
    field("bytes", removed.bytes)
    return 0
