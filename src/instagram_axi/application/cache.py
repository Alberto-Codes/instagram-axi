"""The use cases of ``cache`` and ``cache clear``: measure and remove entries.

Neither use case contacts the network. ``clear`` measures the entries before
it removes them, so that it can report the bytes that it removed.
"""

from instagram_axi.domain.cache import CacheSize, measure
from instagram_axi.ports import Cache


def size(cache: Cache) -> CacheSize:
    """Count the posts and the profiles in the cache, and add their sizes.

    Args:
        cache: The cache port.

    Returns:
        The counts and the sizes. An absent cache has zero for each value.

    Raises:
        OSError: The cache cannot be read.
    """
    return measure([(entry.name, entry.files) for entry in cache.stored()])


def clear(cache: Cache, name: str | None) -> CacheSize:
    """Remove all entries, or the entry of one post, and report what went.

    Args:
        cache: The cache port.
        name: The shortcode of one post, or None for all entries.

    Returns:
        The counts and the sizes of the removed entries.

    Raises:
        OSError: The cache cannot be read, or an entry cannot be removed.
    """
    removed = measure([(entry.name, entry.files) for entry in cache.stored(name)])
    cache.remove(name)
    return removed
