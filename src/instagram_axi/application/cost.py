"""The recorded cost of the image hint of ``post``: the sheets in the cache.

``slides`` and ``frames`` write their contact sheets into the cache. The
sheet files are the record of the real size: ``recorded`` adds the sizes of
the sheets that the command of the image hint writes. ``slides`` uses its
sheets in the cache again. ``frames`` makes the sheet again from the frames
in the cache, with the same bytes. Thus a hint after the command gives the
real size, and a hint before the command gives the estimate.

``sheet_images`` counts the images that ``slides`` gets for its sheets: the
first line of ``slides`` and the ``slides`` hint of ``post`` give the planned
time of that number, and no time when it is 0.
"""

from instagram_axi.domain import frames, slides
from instagram_axi.domain.media import still_name
from instagram_axi.domain.post import Item, Post
from instagram_axi.ports import Cache


def _names(post: Post) -> list[str]:
    """Give the cache names of the sheets of the image hint of ``post``.

    Args:
        post: The post.

    Returns:
        The sheets of ``slides`` for a carousel, of ``frames`` for a Reel or
        a video with a duration; none for a different post. The name of a
        ``frames`` sheet has the frame count of the current rule, so a sheet
        of an older rule is not a record.
    """
    if post.kind == "carousel":
        count = slides.sheet_count(len(post.items))
        return [slides.sheet_name(number) for number in range(1, count + 1)]
    if post.kind not in ("reel", "video") or not post.duration:
        return []
    count = frames.frame_count(post.duration, frames.DEFAULT_MAX)
    item = post.items[0].n
    return [
        frames.scene_sheet_name(item, count, number)
        for number in range(1, frames.sheet_count(count) + 1)
    ]


def recorded(post: Post, cache: Cache) -> int | None:
    """Give the bytes of the sheets of the image hint, from the cache.

    Args:
        post: The post.
        cache: The cache.

    Returns:
        The sum of the sheet sizes, or None when a sheet is not in the cache
        or the hint has no byte size.

    Raises:
        OSError: The cache cannot be examined.
    """
    names = _names(post)
    sizes = [cache.size(post.shortcode, name) for name in names]
    if not names or None in sizes:
        return None
    return sum(size for size in sizes if size is not None)


def absent_images(post: Post, cache: Cache, items: tuple[Item, ...]) -> int:
    """Count the items whose image is not in the cache.

    Args:
        post: The post.
        cache: The cache.
        items: The items.

    Returns:
        The number of image requests that the items need, at most.

    Raises:
        OSError: The cache cannot be examined.
    """
    code = post.shortcode
    return sum(1 for item in items if not cache.size(code, still_name(item)))


def sheet_images(post: Post, cache: Cache) -> int:
    """Count the images that ``slides`` gets for the sheets of ``post``.

    A sheet in the cache needs no image.

    Args:
        post: The post.
        cache: The cache.

    Returns:
        The number of images that are not in the cache.

    Raises:
        OSError: The cache cannot be examined.
    """
    total = 0
    for number, group in enumerate(slides.groups(post.items), start=1):
        if cache.size(post.shortcode, slides.sheet_name(number)) is None:
            total += absent_images(post, cache, group)
    return total
