"""The fields of the embed page that the cache keeps in ``embed.json``.

The embed adapter gives the post object of ``contextJSON``
(``gql_data.shortcode_media``) and the visible verified badge. ``summary``
keeps only the fields that the signals use. It keeps no URL: the post object
has media URLs, and the cache keeps no media URL outside ``info.json``.
"""

from typing import Any

EMBED_VERSION = 1


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _count(media: dict, key: str) -> int | None:
    edge = media.get(key)
    return _int(edge.get("count")) if isinstance(edge, dict) else None


def _items(media: dict) -> list[dict]:
    """Give the video state and the size of each item of a carousel.

    Args:
        media: The post object.

    Returns:
        One dict for each child: ``video``, ``width`` and ``height``.
    """
    children = media.get("edge_sidecar_to_children")
    edges = children.get("edges") if isinstance(children, dict) else None
    out = []
    for edge in edges if isinstance(edges, list) else []:
        node = edge.get("node") if isinstance(edge, dict) else None
        node = node if isinstance(node, dict) else {}
        size = node.get("dimensions")
        size = size if isinstance(size, dict) else {}
        out.append(
            {
                "video": node.get("is_video") is True,
                "width": _int(size.get("width")),
                "height": _int(size.get("height")),
            }
        )
    return out


def _audio(media: dict) -> dict | None:
    music = media.get("clips_music_attribution_info")
    if not isinstance(music, dict):
        return None
    return {
        "artist": str(music.get("artist_name") or ""),
        "song": str(music.get("song_name") or ""),
        "original": music.get("uses_original_audio") is True,
    }


def _caption(media: dict) -> str:
    edges = (media.get("edge_media_to_caption") or {}).get("edges") or []
    node = edges[0].get("node") if edges and isinstance(edges[0], dict) else None
    return str(node.get("text") or "") if isinstance(node, dict) else ""


def summary(media: dict | None, badge: bool | None) -> dict | None:
    """Keep the fields of the embed page that the signals use.

    Args:
        media: The post object of ``contextJSON``, or None when the page gave
            it as ``null`` (an image post).
        badge: Whether the visible HTML has the verified badge, or None when
            the page has no post HTML.

    Returns:
        The fields for ``embed.json``, or None when the page gave no data.
    """
    if media is None:
        if badge is None:
            return None
        return {"version": EMBED_VERSION, "verified": badge}
    owner = media.get("owner")
    owner = owner if isinstance(owner, dict) else {}
    duration = media.get("video_duration")
    return {
        "version": EMBED_VERSION,
        "typename": str(media.get("__typename") or ""),
        "product_type": str(media.get("product_type") or ""),
        "views": _int(media.get("video_view_count")),
        "duration": duration if isinstance(duration, int | float) else None,
        "verified": owner.get("is_verified") if "is_verified" in owner else badge,
        "audio": _audio(media),
        "items": _items(media),
        "likes": _count(media, "edge_liked_by"),
        "comments": _count(media, "edge_media_to_comment"),
        "caption": _caption(media),
    }
