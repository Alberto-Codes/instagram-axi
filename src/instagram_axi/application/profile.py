"""The use case of ``profile``: get the profile once, keep it, read it.

``load_profile`` reads ``<cache>/@<handle>/profile.json`` first. Without it,
it makes one request for the profile embed page and keeps the fields of
``domain.profile.summary``. A second call for the same handle makes no
request. An unknown handle and a failed request write no file.
"""

import dataclasses
import json

from instagram_axi.application.post import decode
from instagram_axi.domain.profile import (
    Profile,
    build,
    profile_failure,
    summary,
    unknown_account,
)
from instagram_axi.ports import Cache, DownloadError, ProfilePage

PROFILE = "profile.json"


@dataclasses.dataclass(frozen=True)
class ProfilePorts:
    """The ports that get a profile and keep it.

    Attributes:
        page (ProfilePage): Gets the profile embed page.
        cache (Cache): Keeps the files of each profile.
    """

    page: ProfilePage
    cache: Cache


def entry(handle: str) -> str:
    """Give the cache directory name of a profile.

    A shortcode has no ``@``, so a profile directory is never a post entry.

    Args:
        handle: The handle.

    Returns:
        ``@<handle>``.
    """
    return f"@{handle}"


def load_profile(handle: str, ports: ProfilePorts) -> Profile:
    """Get one profile, from the cache when it is there.

    Args:
        handle: A validated handle in lower case.
        ports: The ports.

    Returns:
        The profile.

    Raises:
        Failure: No account has the handle, or the request failed.
        OSError: The cache cannot be read or written.
    """
    cached = ports.cache.read(entry(handle), PROFILE)
    kept = decode(cached) if cached is not None else None
    if kept is not None:
        return build(kept)
    try:
        context = ports.page.context(handle)
    except DownloadError as exc:
        raise profile_failure(exc.text) from exc
    if context is None:
        raise unknown_account(handle)
    fields = summary(handle, context)
    ports.cache.write(entry(handle), PROFILE, json.dumps(fields).encode())
    return build(fields)
