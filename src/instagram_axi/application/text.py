"""The use case of ``text`` and ``find``: the post, its comments and transcripts.

``load_text`` calls ``load_post``, so a post that is not in the cache is got
once, and a cached post needs no request. Then it reads the loaded comments
from ``info.json`` (``domain.comments``) and each transcript from ``transcript-<n>.json``. A
transcript file is a JSON object ``{"segments": [{"start", "end", "text"}]}``
(docs/reference/commands.md, "Cache files"); ``transcribe`` writes it.
A file without the current ``version`` is not a transcript, because it can
keep a false segment of sound without speech. No transcript is a normal state.
"""

import dataclasses

from instagram_axi.application.post import INFO, PostPorts, decode, load_post
from instagram_axi.domain.comments import Comment, comments
from instagram_axi.domain.post import Post
from instagram_axi.domain.search import Segment, segments
from instagram_axi.domain.transcript import current
from instagram_axi.ports import Cache


@dataclasses.dataclass(frozen=True)
class PostText:
    """The texts of one post that ``text`` shows and ``find`` searches.

    Attributes:
        post (Post): The post.
        comments (tuple[Comment, ...]): The loaded comments.
        spoken (list[Segment]): The transcript segments, in item and time
            order; empty when no transcript is in the cache.
        transcribed (list[int]): The numbers of the video items that have a
            transcript in the cache.
    """

    post: Post
    comments: tuple[Comment, ...]
    spoken: list[Segment]
    transcribed: list[int]


def transcript_name(item: int) -> str:
    """Give the cache file name of the transcript of one video item.

    Args:
        item: The number of the video item; the first item is 1.

    Returns:
        ``transcript-<n>.json``.
    """
    return f"transcript-{item}.json"


def transcripts(post: Post, cache: Cache) -> tuple[list[Segment], list[int]]:
    """Read the transcript of each video item that has one in the cache.

    A file that is not a JSON object, or a file without the current
    ``version``, is not a transcript. ``post`` uses it for the
    ``transcript`` signal.

    Args:
        post: The post.
        cache: The cache port.

    Returns:
        The segments in item and time order, and the items with a transcript.
    """
    spoken, transcribed = [], []
    for item in post.items:
        if not item.video:
            continue
        raw = cache.read(post.shortcode, transcript_name(item.n))
        data = decode(raw) if raw is not None else None
        if data is not None and current(data):
            transcribed.append(item.n)
            spoken += segments(data, item.n)
    return spoken, transcribed


def load_text(shortcode: str, ports: PostPorts) -> PostText:
    """Get one post with its loaded comments and its transcripts.

    The transcripts come from ``transcripts``.

    Args:
        shortcode: The shortcode.
        ports: The ports.

    Returns:
        The texts of the post.

    Raises:
        Failure: The post data cannot be got.
        OSError: The cache cannot be read or written.
    """
    post = load_post(shortcode, ports)
    raw = ports.cache.read(shortcode, INFO)
    info = (decode(raw) if raw is not None else None) or {}
    spoken, transcribed = transcripts(post, ports.cache)
    return PostText(post, comments(info), spoken, transcribed)
