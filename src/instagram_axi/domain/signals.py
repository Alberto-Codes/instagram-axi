"""The signal list of ``post``: one value for each signal, never absent.

docs/reference/signals.md gives each signal, its source and its explicit zero.
The order of ``signals`` is the order of the output. The ``comments`` signal
gives the one text when all loaded comments have equal text.
"""

from instagram_axi.domain.caption import caption_signal, cut
from instagram_axi.domain.comments import COMMENT_LIMIT
from instagram_axi.domain.post import Item, Post

NO_EMBED = "the embed page gave no data"
NO_CAPTIONS = "not made (Instagram gives no captions for a video)"


def clock(seconds: float) -> str:
    """Write a duration as minutes and seconds, rounded to whole seconds.

    Args:
        seconds: The duration.

    Returns:
        For example ``0:35`` or ``1:30``.
    """
    whole = round(seconds)
    return f"{whole // 60}:{whole % 60:02d}"


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def _videos(post: Post) -> list[Item]:
    return [item for item in post.items if item.video]


def items_signal(post: Post) -> str:
    """Give the ``items`` signal.

    Args:
        post: The post.

    Returns:
        For example ``carousel, 7 items (4 images, 3 videos)``,
        ``1 video, 1080x1920, 0:35`` or ``1 image``.
    """
    if post.kind == "carousel":
        videos = len(_videos(post))
        images = len(post.items) - videos
        return (
            f"carousel, {_plural(len(post.items), 'item')} "
            f"({_plural(images, 'image')}, {_plural(videos, 'video')})"
        )
    item = post.items[0]
    if not item.video:
        return "1 image"
    length = f"duration unknown ({NO_EMBED})"
    if post.duration is not None:
        length = clock(post.duration)
    return f"1 video, {item.size}, {length}"


def counts_signal(post: Post) -> str:
    """Give the ``counts`` signal: the likes, the comments and the views.

    Args:
        post: The post.

    Returns:
        For example ``228090 likes, 641 comments, 2136457 views``.
    """
    likes = (
        "likes hidden by the creator" if post.likes is None else f"{post.likes} likes"
    )
    comments = f"{post.comments or 0} comments"
    if post.views is not None:
        views = f"{post.views} views"
    elif post.kind == "reel" and not post.embed:
        views = f"views unknown ({NO_EMBED})"
    else:
        views = "no views (Instagram gives views only for a Reel)"
    return f"{likes}, {comments}, {views}"


def comments_signal(post: Post) -> str:
    """Give the ``comments`` signal: the loaded comments of the total.

    Args:
        post: The post.

    Returns:
        For example ``12 of 641 loaded``, with a cause when none loaded.
        When all loaded comments have equal text, for example ``12 of 365
        loaded, all with the text 'Ribbons'``.
    """
    total = max(post.comments or 0, post.loaded)
    if total == 0:
        return "0 of 0 loaded (the post has no comments)"
    if post.loaded == 0:
        return f"0 of {total} loaded (Instagram gave no comment text)"
    line = f"{post.loaded} of {total} loaded"
    if post.same_text is not None:
        text = cut(post.same_text, COMMENT_LIMIT)[0]
        line += f", all with the text {text!r}"
    return line


def _silent(videos: list[Item]) -> str:
    if len(videos) == 1:
        return "none (the video has no audio stream)"
    return f"none (the {len(videos)} video items have no audio stream)"


def _credit(post: Post) -> str:
    """Give the audio credit of a single video with an audio stream.

    Args:
        post: A Reel or a video with an audio stream.

    Returns:
        For example ``original audio by fx_map, 0:35``.
    """
    credit = post.credit
    if credit is None:
        if post.embed:
            return "audio stream, no credit"
        return f"audio stream, credit unknown ({NO_EMBED})"
    artist = credit.get("artist") or "an unknown artist"
    song = "original audio" if credit.get("original") else credit.get("song")
    text = f"{song or 'unknown song'} by {artist}"
    return text + (f", {clock(post.duration)}" if post.duration is not None else "")


def audio_signal(post: Post) -> str:
    """Give the ``audio`` signal.

    Args:
        post: The post.

    Returns:
        The credit, the audio state of the video items, or ``none`` with a cause.
    """
    videos = _videos(post)
    if not videos:
        if post.kind == "carousel":
            return "none (the post has no video)"
        return "none (an image has no audio)"
    sounding = [item for item in videos if item.audio]
    if not sounding:
        return _silent(videos)
    if post.kind == "carousel":
        return (
            f"audio stream in {len(sounding)} of {_plural(len(videos), 'video item')}"
        )
    return _credit(post)


def transcript_signal(post: Post, made: tuple[int, int] | None = None) -> str:
    """Give the ``transcript`` signal.

    Args:
        post: The post.
        made: The segment count and the character count of the transcripts
            in the cache, or None when the cache has no transcript.

    Returns:
        ``<n> segments, <size> chars``, ``0 segments (no speech found in the audio)``,
        ``not made (...)``, or ``none`` with a cause.
    """
    videos = _videos(post)
    if not videos:
        return "none (the post has no video)"
    if not any(item.audio for item in videos):
        return _silent(videos)
    if made is None:
        return NO_CAPTIONS
    count, size = made
    if count == 0:
        return "0 segments (no speech found in the audio)"
    return f"{_plural(count, 'segment')}, {size} chars"


def creator_signal(post: Post) -> str:
    """Give the ``creator`` signal: the name, the handle and the verified state.

    Args:
        post: The post.

    Returns:
        For example ``Map Society (@fx_map), verified``.
    """
    who = f"{post.name} (@{post.handle})" if post.name else f"@{post.handle}"
    if not post.handle:
        who = post.name or "unknown"
    if post.verified is None:
        state = "verified state unknown"
    else:
        state = "verified" if post.verified else "not verified"
    return f"{who}, {state}"


def signals(post: Post, made: tuple[int, int] | None = None) -> list[tuple[str, str]]:
    """Give each signal of the post, in output order.

    ``access`` is ``login in use`` for a post read with a login.

    Args:
        post: The post.
        made: The segment count and the character count of the transcripts
            in the cache, or None when the cache has no transcript.

    Returns:
        (signal, value) pairs.
    """
    return [
        ("items", items_signal(post)),
        ("caption", caption_signal(post.caption)),
        ("counts", counts_signal(post)),
        ("comments", comments_signal(post)),
        ("audio", audio_signal(post)),
        ("transcript", transcript_signal(post, made)),
        ("access", "login in use" if post.login else "no login"),
        ("creator", creator_signal(post)),
    ]
