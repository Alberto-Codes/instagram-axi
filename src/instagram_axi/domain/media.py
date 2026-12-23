"""The media files of a post: their source in the post data and their names.

docs/explanation/access-path.md ("Request rules") gives the
source: an image item has no formats, and the downloader gives its full-size
image in ``thumbnail``. For a video item, ``thumbnail`` is the cover image.
The files go below ``media/`` in the cache directory of the post. The names
never contain a URL. ``PAUSE`` is the planned pause between two requests of
one command, a risk rule (access-path.md, "Risk rules" and "Pauses").
"""

import struct

from instagram_axi.domain.post import Item

MEDIA = "media"
PAUSE = 4.0
JPEG = b"\xff\xd8\xff"
PREFIX = 0xFF  # The first byte of each marker.
# The start-of-frame markers of a JPEG file that give the size.
FRAME_MARKERS = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
STANDALONE = frozenset(range(0xD0, 0xDA)) | {0x01}


def still_name(item: Item) -> str:
    """Give the cache name of the image of an item, or the cover of a video.

    Args:
        item: The item.

    Returns:
        ``media/slide-<n>.jpg`` for an image, ``media/cover-<n>.jpg`` for a
        video.
    """
    stem = "cover" if item.video else "slide"
    return f"{MEDIA}/{stem}-{item.n}.jpg"


def video_name(item: Item) -> str:
    """Give the cache name of the video of an item.

    Args:
        item: A video item.

    Returns:
        ``media/video-<n>.mp4``.
    """
    return f"{MEDIA}/video-{item.n}.mp4"


def still_url(info: dict, item: Item, carousel: bool) -> str | None:
    """Find the URL of the full-size image or the cover of one item.

    Args:
        info: The downloader data of the post.
        item: The item.
        carousel: Whether the post is a carousel; then the item is an entry.

    Returns:
        The ``https`` URL, or None when the data gives no image.
    """
    source = info
    if carousel:
        entries = info.get("entries") or []
        index = item.n - 1
        source = entries[index] if index < len(entries) else None
    if not isinstance(source, dict):
        return None
    url = source.get("thumbnail")
    if isinstance(url, str) and url.startswith("https://"):
        return url
    return None


def is_jpeg(data: bytes) -> bool:
    """Tell whether the data is a JPEG image.

    Args:
        data: The content of a file.

    Returns:
        True when the data starts with the JPEG markers.
    """
    return data.startswith(JPEG)


def jpeg_size(data: bytes) -> tuple[int, int] | None:
    """Read the width and the height of a JPEG image from its frame header.

    Args:
        data: The JPEG image.

    Returns:
        (width, height), or None when the data has no frame header.
    """
    index = 2
    while index + 9 <= len(data) and data[index] == PREFIX:
        marker = data[index + 1]
        if marker == PREFIX:
            index += 1
        elif marker in STANDALONE:
            index += 2
        elif marker in FRAME_MARKERS:
            height, width = struct.unpack(">HH", data[index + 5 : index + 9])
            return width, height
        else:
            (length,) = struct.unpack(">H", data[index + 2 : index + 4])
            index += 2 + length
    return None
