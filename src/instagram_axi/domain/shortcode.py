"""The ``<post>`` argument: a post URL or a shortcode, read into a shortcode.

docs/reference/commands.md ("Conventions") gives the valid forms. A story or
highlight URL, a profile URL, a URL of a different site, and a value that is
not a shortcode are usage errors.
"""

import re

SHORTCODE = re.compile(r"[A-Za-z0-9_-]{1,64}")
# A value that starts with "-" is a shortcode, not a flag, from this length.
DASH_SHORTCODE_LENGTH = 10
HOSTS = ("instagram.com", "www.instagram.com", "m.instagram.com")
POST_PATHS = ("p", "reel", "reels", "tv")
URL = re.compile(r"^(?:https?://)?([^/?#]+)(/[^?#]*)?(?:[?#].*)?$", re.IGNORECASE)
HANDLE = re.compile(r"@?[A-Za-z0-9_.]{1,30}")
STORIES_MESSAGE = "stories and highlights are not in the first version"


class InvalidPost(ValueError):
    """The ``<post>`` argument is not a post URL or a shortcode.

    Attributes:
        profile (str): The handle when the value is a profile URL, or ``""``.
    """

    def __init__(self, message: str, profile: str = "") -> None:
        """Record the problem.

        Args:
            message: What is incorrect.
            profile: The handle when the value is a profile URL, or ``""``.
        """
        super().__init__(message)
        self.profile = profile


def is_shortcode(value: str) -> bool:
    """Tell whether a value has only the characters of a shortcode.

    Args:
        value: The value.

    Returns:
        True for 1 to 64 letters, digits, ``_`` or ``-``.
    """
    return SHORTCODE.fullmatch(value) is not None


def dash_shortcode(value: str) -> bool:
    """Tell whether an argument that starts with ``-`` is a shortcode.

    A flag starts with ``-`` too. A value of ``DASH_SHORTCODE_LENGTH`` or more
    shortcode characters, with one ``-`` at the start, is a shortcode.

    Args:
        value: The argument.

    Returns:
        True when the argument is a shortcode.
    """
    return (
        value.startswith("-")
        and not value.startswith("--")
        and len(value) >= DASH_SHORTCODE_LENGTH
        and is_shortcode(value)
    )


def _from_path(segments: list[str]) -> str:
    """Find the shortcode in the path of an Instagram URL.

    Args:
        segments: The non-empty parts of the path.

    Returns:
        The shortcode.

    Raises:
        InvalidPost: A story, highlight or profile URL, or no post path. For
            a profile URL, ``profile`` is the handle without ``@``.
    """
    if segments and segments[0].lower() == "stories":
        raise InvalidPost(STORIES_MESSAGE)
    for index in (0, 1):
        if len(segments) >= index + 2 and segments[index].lower() in POST_PATHS:
            code = segments[index + 1]
            if index == 0 or HANDLE.fullmatch(segments[0]):
                if is_shortcode(code):
                    return code
                raise InvalidPost(f"not a shortcode: {code[:40]!r}")
    if len(segments) == 1 and HANDLE.fullmatch(segments[0]):
        raise InvalidPost(
            "this is a profile URL, not a post URL", profile=segments[0].lstrip("@")
        )
    raise InvalidPost("not an Instagram post URL")


def shortcode(value: str) -> str:
    """Read a post URL or a bare shortcode into the shortcode.

    Args:
        value: The ``<post>`` argument.

    Returns:
        The shortcode.

    Raises:
        InvalidPost: The value is not a post URL or a shortcode.
    """
    if is_shortcode(value):
        return value
    match = URL.match(value.strip())
    if "/" not in value or match is None:
        raise InvalidPost(f"not a post URL or a shortcode: {value[:40]!r}")
    if match.group(1).lower() not in HOSTS:
        raise InvalidPost("not an Instagram post URL")
    return _from_path([part for part in (match.group(2) or "").split("/") if part])
