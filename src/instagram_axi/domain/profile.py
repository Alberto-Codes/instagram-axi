"""The profile model: the fields of the profile embed page and their text.

The profile embed page ``/<handle>/embed/`` gives, at ``context``, the name,
the verified state, the counts and the recent posts at ``graphql_media``
(docs/explanation/access-path.md, "Profile"). ``summary`` keeps those fields
for ``profile.json``, without a URL, and keeps at most ``RECENT_LIMIT`` posts.
The page gives no biography and no links without a login.

No recorded run shows a private account. A context with ``is_private`` true,
or with a post count and no recent posts, is a private account.
"""

import dataclasses
import datetime
from typing import Any

from instagram_axi.domain.failures import (
    NETWORK_MESSAGE,
    RATE_LIMIT_MESSAGE,
    Failure,
    downloader_failure,
)
from instagram_axi.domain.hints import DOCTOR_HINT

PROFILE_VERSION = 1
RECENT_LIMIT = 6
LOGIN_ABSENT = "none (a login is necessary)"
OTHER_MESSAGE = "cannot get the data of this profile"
KINDS = {"GraphSidecar": "carousel", "GraphVideo": "video", "GraphImage": "image"}


@dataclasses.dataclass(frozen=True)
class Recent:
    """One recent post of a profile.

    Attributes:
        shortcode (str): The shortcode, for ``post``.
        kind (str): ``image``, ``carousel`` or ``video``.
        taken (int | None): The time of the post in seconds, or None.
        likes (int | None): The like count, or None when it is unknown.
        hidden (bool): Whether the creator hides the like count.
    """

    shortcode: str
    kind: str
    taken: int | None
    likes: int | None
    hidden: bool = False

    @property
    def likes_text(self) -> str | int:
        """The like count, ``hidden`` or ``unknown``."""
        if self.hidden:
            return "hidden"
        return "unknown" if self.likes is None else self.likes

    @property
    def posted(self) -> str:
        """The date of the post in UTC, or ``unknown``."""
        if self.taken is None:
            return "unknown"
        moment = datetime.datetime.fromtimestamp(self.taken, datetime.UTC)
        return moment.date().isoformat()


@dataclasses.dataclass(frozen=True)
class Profile:
    """The data of one account that the profile embed page gives.

    Attributes:
        handle (str): The handle.
        name (str): The account name, ``""`` when unknown.
        verified (bool): Whether the account has the verified badge.
        followers (int | None): The follower count, or None.
        posts (int | None): The post count, or None.
        private (bool): Whether the account is private.
        recent (tuple[Recent, ...]): The recent posts, at most ``RECENT_LIMIT``.
    """

    handle: str
    name: str
    verified: bool
    followers: int | None
    posts: int | None
    private: bool
    recent: tuple[Recent, ...]

    @property
    def recent_text(self) -> str:
        """The ``recent`` line: the posts shown, the post count and the limit."""
        if self.private:
            return "0 (the account is private)"
        if not self.recent and self.posts == 0:
            return "0 of 0 posts (the account has no posts)"
        total = "unknown" if self.posts is None else self.posts
        return f"{len(self.recent)} of {total} posts ({RECENT_LIMIT} is the limit)"

    @property
    def newest(self) -> str:
        """The shortcode of the newest recent post, or ``""``."""
        dated = [post for post in self.recent if post.taken is not None]
        if not dated:
            return self.recent[0].shortcode if self.recent else ""
        return max(dated, key=lambda post: post.taken or 0).shortcode


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _recent(node: Any) -> dict | None:
    """Keep the fields of one post of ``graphql_media``.

    Args:
        node: One entry of ``graphql_media``.

    Returns:
        ``shortcode``, ``kind``, ``taken``, ``likes`` and ``hidden``, or None
        when the entry has no shortcode.
    """
    media = node.get("shortcode_media") if isinstance(node, dict) else None
    if not isinstance(media, dict) or not isinstance(media.get("shortcode"), str):
        return None
    kind = KINDS.get(str(media.get("__typename")))
    if kind is None:
        kind = "video" if media.get("is_video") is True else "image"
    liked = media.get("edge_liked_by")
    likes = _int(liked.get("count")) if isinstance(liked, dict) else None
    hidden = media.get("like_and_view_counts_disabled") is True
    return {
        "shortcode": media["shortcode"],
        "kind": kind,
        "taken": _int(media.get("taken_at_timestamp")),
        "likes": None if hidden else likes,
        "hidden": hidden,
    }


def summary(handle: str, context: dict) -> dict:
    """Keep the fields of the profile embed page for ``profile.json``.

    Args:
        handle: The handle that was requested.
        context: The object at ``context`` of the page.

    Returns:
        The fields, with at most ``RECENT_LIMIT`` recent posts and no URL.
    """
    media = context.get("graphql_media")
    found = [_recent(node) for node in media] if isinstance(media, list) else []
    recent = [post for post in found if post is not None][:RECENT_LIMIT]
    posts = _int(context.get("posts_count"))
    private = context.get("is_private") is True or (not recent and bool(posts))
    return {
        "version": PROFILE_VERSION,
        "handle": str(context.get("username") or handle),
        "name": str(context.get("full_name") or ""),
        "verified": context.get("is_verified") is True
        or context.get("verified") is True,
        "followers": _int(context.get("followers_count")),
        "posts": posts,
        "private": private,
        "recent": recent,
    }


def build(fields: dict) -> Profile:
    """Make the profile from the fields of ``summary``.

    Args:
        fields: The fields of ``summary``, from the page or from the cache.

    Returns:
        The profile.
    """
    rows = fields.get("recent")
    recent = tuple(
        Recent(
            str(row.get("shortcode")),
            str(row.get("kind") or "image"),
            _int(row.get("taken")),
            _int(row.get("likes")),
            row.get("hidden") is True,
        )
        for row in (rows if isinstance(rows, list) else [])
        if isinstance(row, dict) and isinstance(row.get("shortcode"), str)
    )[:RECENT_LIMIT]
    return Profile(
        handle=str(fields.get("handle") or ""),
        name=str(fields.get("name") or ""),
        verified=fields.get("verified") is True,
        followers=_int(fields.get("followers")),
        posts=_int(fields.get("posts")),
        private=fields.get("private") is True,
        recent=recent,
    )


def unknown_account(handle: str) -> Failure:
    """Give the error for a handle that no account has.

    Args:
        handle: The handle.

    Returns:
        The failure, with the ``doctor`` hint.
    """
    return Failure(f"no account has the handle '{handle}'", (DOCTOR_HINT,))


def profile_failure(text: str) -> Failure:
    """Translate a failed profile request into an error about the profile.

    The rate limit and the network failure keep the messages of the common
    table. Each other case is ``OTHER_MESSAGE``.

    Args:
        text: The error message of the request.

    Returns:
        The failure, with the ``doctor`` hint.
    """
    failure = downloader_failure(text)
    if str(failure) in (RATE_LIMIT_MESSAGE, NETWORK_MESSAGE):
        return failure
    return Failure(OTHER_MESSAGE, (DOCTOR_HINT,))
