"""The rules of ``cache`` and ``cache clear``: entry names, media and sizes.

docs/reference/commands.md ("Cache files", ``cache``) gives the layout. A post
directory has a shortcode as its name. A profile directory has ``@`` and a
handle as its name. A file below ``media/`` is media: images, videos, contact
sheets and frames. A file that is not JSON is media too, so that a media file
outside ``media/`` still counts as media. The other files are text.
"""

import dataclasses
import re

from instagram_axi.domain.hints import Hint
from instagram_axi.domain.shortcode import is_shortcode

PROFILE = re.compile(r"@[A-Za-z0-9_.]{1,30}")
MEDIA_DIRECTORY = "media"
TEXT_SUFFIX = ".json"
CLEAR_HINT = Hint(
    "cache clear",
    "Run `instagram-axi cache clear` to remove the cache, or "
    "`instagram-axi cache clear <post>` to remove one post",
)
EXAMINE_HINT = Hint(
    "doctor", "Run `instagram-axi doctor` to examine the cache directory"
)


def is_profile(name: str) -> bool:
    """Tell whether a directory name is the name of a profile directory.

    Args:
        name: The directory name.

    Returns:
        True for ``@`` and 1 to 30 letters, digits, ``_`` or ``.``.
    """
    return PROFILE.fullmatch(name) is not None


def is_entry(name: str) -> bool:
    """Tell whether a directory name is a post or a profile directory.

    Args:
        name: The directory name.

    Returns:
        True for a shortcode, or for ``@`` and a handle.
    """
    return is_shortcode(name) or is_profile(name)


def is_media(path: str) -> bool:
    """Tell whether a file of an entry is media.

    Args:
        path: The path of the file, relative to the entry directory, with ``/``.

    Returns:
        True below ``media/``, or for a file that is not JSON.
    """
    top = path.partition("/")[0]
    return top == MEDIA_DIRECTORY or not path.endswith(TEXT_SUFFIX)


@dataclasses.dataclass(frozen=True)
class CacheSize:
    """The counts and the sizes of a set of cache entries.

    Attributes:
        posts (int): The number of post directories.
        profiles (int): The number of profile directories.
        bytes (int): The size of all files, media included.
        media_bytes (int): The size of the media files.
    """

    posts: int
    profiles: int
    bytes: int
    media_bytes: int


def measure(entries: list[tuple[str, tuple[tuple[str, int], ...]]]) -> CacheSize:
    """Count the posts and the profiles, and add the sizes of their files.

    Args:
        entries: (directory name, ((path, bytes), ...)) for each entry.

    Returns:
        The counts and the sizes.
    """
    profiles = sum(1 for name, _ in entries if is_profile(name))
    sizes = [(path, size) for _, files in entries for path, size in files]
    return CacheSize(
        len(entries) - profiles,
        profiles,
        sum(size for _, size in sizes),
        sum(size for path, size in sizes if is_media(path)),
    )
