"""The post model, built from the downloader data and the embed fields.

``build`` reads ``info.json`` (the downloader output) and the ``embed.json``
fields of ``domain.embed``. docs/reference/signals.md gives the source of
each field. ``text``, ``slides``, ``frames`` and ``transcribe`` use the same
model for the cached post. The loaded comments come from ``domain.comments``.
"""

import dataclasses
import datetime
from typing import Any

from instagram_axi.domain.comments import comments, same_text

DATE_LENGTH = 8  # upload_date is YYYYMMDD
KINDS = {"GraphSidecar": "carousel", "GraphVideo": "video", "GraphImage": "image"}


@dataclasses.dataclass(frozen=True)
class Item:
    """One item of a post: an image or a video.

    Attributes:
        n (int): The number of the item; the first item is 1.
        video (bool): Whether the item is a video.
        width (int | None): The width in pixels, or None when no source gives it.
        height (int | None): The height in pixels, or None.
        audio (bool): Whether the video has an audio stream.
    """

    n: int
    video: bool
    width: int | None
    height: int | None
    audio: bool

    @property
    def size(self) -> str:
        """The width and the height, for example ``1080x1350``.

        Returns:
            ``<width>x<height>``, or ``unknown``.
        """
        if self.width and self.height:
            return f"{self.width}x{self.height}"
        return "unknown"


@dataclasses.dataclass(frozen=True)
class Post:
    """The data of one post.

    Attributes:
        shortcode (str): The shortcode.
        kind (str): ``image``, ``carousel``, ``reel`` or ``video``.
        posted (str): The date of the post in UTC, or ``unknown``.
        caption (str): The complete caption, ``""`` when the post has none.
        name (str): The creator name, ``""`` when unknown.
        handle (str): The creator handle, ``""`` when unknown.
        verified (bool | None): The verified state, None when unknown.
        likes (int | None): The like count, None when hidden.
        comments (int | None): The total comment count, None when absent.
        loaded (int): The number of comments with text in the data.
        same_text (str | None): The text of the loaded comments when 2 or
            more load and all have equal text, or else None.
        views (int | None): The view count, None when absent.
        duration (float | None): The duration of a single video in seconds.
        credit (dict | None): The audio credit: ``artist``, ``song``, ``original``.
        items (tuple[Item, ...]): The items, a minimum of 1.
        embed (bool): Whether the embed page gave data.
        login (bool): Whether the post data was got with a login (the
            cookie mode).
    """

    shortcode: str
    kind: str
    posted: str
    caption: str
    name: str
    handle: str
    verified: bool | None
    likes: int | None
    comments: int | None
    loaded: int
    same_text: str | None
    views: int | None
    duration: float | None
    credit: dict | None
    items: tuple[Item, ...]
    embed: bool
    login: bool = False


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def kind(info: dict, embed: dict) -> str:
    """Find the type of a post: from the embed page, or else from the data.

    Args:
        info: The downloader data.
        embed: The embed fields, ``{}`` when the page gave no data.

    Returns:
        ``image``, ``carousel``, ``reel`` or ``video``.
    """
    if embed.get("product_type") == "clips":
        return "reel"
    if embed.get("typename") in KINDS:
        return KINDS[embed["typename"]]
    if info.get("_type") == "playlist":
        return "carousel"
    if not info.get("formats"):
        return "image"
    return "reel" if "/reel/" in str(info.get("webpage_url") or "") else "video"


def _posted(info: dict) -> str:
    stamp = _int(info.get("timestamp"))
    if stamp is not None:
        moment = datetime.datetime.fromtimestamp(stamp, datetime.UTC)
        return moment.date().isoformat()
    day = str(info.get("upload_date") or "")
    return f"{day[:4]}-{day[4:6]}-{day[6:]}" if len(day) == DATE_LENGTH else "unknown"


def _item(n: int, entry: dict, embedded: dict) -> Item:
    """Build one item from its downloader entry and its embed fields.

    The downloader gives the size of a video item; the embed page gives the
    size of each item.

    Args:
        n: The number of the item.
        entry: The downloader entry of the item, ``{}`` when absent.
        embedded: The embed fields of the item, ``{}`` when absent.

    Returns:
        The item.
    """
    formats = [f for f in entry.get("formats") or [] if isinstance(f, dict)]
    video = bool(formats) or embedded.get("video") is True
    width, height = _int(entry.get("width")), _int(entry.get("height"))
    if not (video and width and height):
        width, height = _int(embedded.get("width")), _int(embedded.get("height"))
    audio = any(f.get("acodec") not in (None, "none") for f in formats)
    return Item(n, video, width, height, audio)


def _items(info: dict, embed: dict, post_kind: str) -> tuple[Item, ...]:
    embedded = [e for e in embed.get("items") or [] if isinstance(e, dict)]
    if post_kind != "carousel":
        return (_item(1, info, embedded[0] if embedded else {}),)
    entries = info.get("entries") or []
    count = max(len(entries), len(embedded))
    return tuple(
        _item(
            n + 1,
            entries[n] if n < len(entries) and isinstance(entries[n], dict) else {},
            embedded[n] if n < len(embedded) else {},
        )
        for n in range(count)
    )


def build(shortcode: str, info: dict, embed: dict | None, login: bool = False) -> Post:
    """Build the post from the downloader data and the embed fields.

    The duration comes from the embed page. Without it, the duration of a
    single video comes from the post data: the post data with a login gives
    it, and the post data without a login gives null.

    Args:
        shortcode: The shortcode.
        info: The downloader data.
        embed: The embed fields, or None when the embed page gave no data.
        login: Whether the post data was got with a login.

    Returns:
        The post, with the number of loaded comments and their one text
        when all have equal text.
    """
    fields = embed or {}
    post_kind = kind(info, fields)
    likes = _int(info.get("like_count"))
    total = _int(info.get("comment_count"))
    duration = fields.get("duration")
    if not isinstance(duration, int | float) and post_kind != "carousel":
        duration = info.get("duration")
    loaded = comments(info)
    return Post(
        shortcode=shortcode,
        kind=post_kind,
        posted=_posted(info),
        caption=str(info.get("description") or fields.get("caption") or ""),
        name=str(info.get("uploader") or ""),
        handle=str(info.get("channel") or ""),
        verified=fields.get("verified") if embed else None,
        likes=likes if likes is not None else _int(fields.get("likes")),
        comments=total if total is not None else _int(fields.get("comments")),
        loaded=len(loaded),
        same_text=same_text(loaded),
        views=_int(fields.get("views")),
        duration=duration if isinstance(duration, int | float) else None,
        credit=fields.get("audio") if isinstance(fields.get("audio"), dict) else None,
        items=_items(info, fields, post_kind),
        embed=embed is not None,
        login=login,
    )
