"""The ``<handle>`` argument: an account name or a profile URL, read into a handle.

docs/reference/commands.md ("Conventions") gives the valid forms: a handle of
1 to 30 letters, digits, ``_`` or ``.``, with or without ``@``, or the URL
``https://www.instagram.com/<handle>/``. Instagram handles do not use case,
so the handle is kept in lower case; the cache then has one entry for each
account. A story or highlight URL and a post URL are usage errors.
"""

import re

from instagram_axi.domain.shortcode import HOSTS, STORIES_MESSAGE, URL, InvalidPost

HANDLE = re.compile(r"[a-z0-9_.]{1,30}")


def handle(value: str) -> str:
    """Read an account name or a profile URL into the handle.

    Args:
        value: The ``<handle>`` argument.

    Returns:
        The handle in lower case, without ``@``.

    Raises:
        InvalidPost: The value is not a handle or a profile URL.
    """
    name = value.strip().lower()
    if "/" in name:
        match = URL.match(name)
        if match is None or match.group(1) not in HOSTS:
            raise InvalidPost("not an Instagram profile URL")
        segments = [part for part in (match.group(2) or "").split("/") if part]
        if segments and segments[0] == "stories":
            raise InvalidPost(STORIES_MESSAGE)
        if len(segments) != 1:
            raise InvalidPost("not an Instagram profile URL")
        name = segments[0]
    name = name.removeprefix("@")
    if HANDLE.fullmatch(name) is None:
        raise InvalidPost(f"not a handle or a profile URL: {value[:40]!r}")
    return name
