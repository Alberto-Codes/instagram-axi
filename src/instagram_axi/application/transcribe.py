"""The use case of ``transcribe``: a transcript of one video item, cache first.

``make_transcript`` loads the post with ``application.media``, selects the
video item, and reads ``transcript-<n>.json`` from the cache. Without a
transcript in the cache, it gets the video once with ``Media.video`` and gives
it to the ``Transcriber`` port, which runs the programs on this host. The
cache keeps only the segments (docs/reference/commands.md, ``transcribe``).
An item without an audio stream in the post data needs no download.
"""

import dataclasses
import json

from instagram_axi.application.media import MediaPorts, open_media
from instagram_axi.application.post import decode
from instagram_axi.application.text import transcript_name
from instagram_axi.domain.failures import Failure
from instagram_axi.domain.hints import EXAMINE_HINT, Hint
from instagram_axi.domain.post import Item, Post
from instagram_axi.domain.transcript import (
    Span,
    cached,
    document,
    select,
    silent,
    spans,
)
from instagram_axi.ports import TranscribeError, Transcriber

INSTALL = {
    "whisper-ctranslate2": "Install it: `uv tool install whisper-ctranslate2`",
    "ffmpeg": (
        "Install ffmpeg: brew install ffmpeg. Without Homebrew, use the package "
        "manager of the operating system."
    ),
}


@dataclasses.dataclass(frozen=True)
class TranscribePorts:
    """The ports that get the video and make its transcript.

    Attributes:
        media (MediaPorts): The ports that get the post and its video.
        transcriber (Transcriber): Runs the programs on this host.
    """

    media: MediaPorts
    transcriber: Transcriber


@dataclasses.dataclass(frozen=True)
class Transcript:
    """The result of ``transcribe``.

    Attributes:
        post (Post): The post.
        item (Item | None): The item, or None for a post without a video.
        spans (list[Span]): The segments; empty for no speech.
        seconds (float | None): The time of the run, or None from the cache.
        empty (str): The cause of an empty state without a transcript, or
            ``""`` when the command made or read a transcript.
    """

    post: Post
    item: Item | None
    spans: list[Span]
    seconds: float | None = None
    empty: str = ""


def transcribe_failure(exc: TranscribeError) -> Failure:
    """Translate a failed transcription into an error.

    Args:
        exc: The error of the port.

    Returns:
        ``<program> is not on PATH`` with its install hint, or
        ``the transcription failed: <cause>``. Both give the ``doctor`` hint.
    """
    if exc.absent:
        install = Hint("", INSTALL.get(exc.absent, f"Install {exc.absent}"))
        return Failure(f"{exc.absent} is not on PATH", (install, EXAMINE_HINT))
    return Failure(f"the transcription failed: {exc}", (EXAMINE_HINT,))


def make_transcript(
    shortcode: str, n: int | None, code: str | None, ports: TranscribePorts
) -> Transcript:
    """Give the transcript of one video item; make it once on this host.

    Args:
        shortcode: The shortcode.
        n: The value of ``--item``, or None for the first video item with an
            audio stream.
        code: The value of ``--language``, or None to detect the language.
        ports: The ports.

    Returns:
        The transcript, or an empty state with its cause.

    Raises:
        OutOfRange: The post has no item ``n``.
        Failure: The post or the video cannot be got, or the transcription
            failed.
        OSError: The cache cannot be read or written.
    """
    media = open_media(shortcode, ports.media)
    post = media.post
    item, empty = select(post, n)
    if empty or item is None:
        return Transcript(post, item, [], empty=empty)
    name = transcript_name(item.n)
    raw = media.cache.read(shortcode, name)
    kept = decode(raw) if raw is not None else None
    found = cached(kept, code) if kept is not None else None
    if found is not None:
        return Transcript(post, item, found)
    video = media.video(item)
    try:
        run = ports.transcriber.transcribe(video.path, code)
    except TranscribeError as exc:
        raise transcribe_failure(exc) from exc
    if run.output is None:
        return Transcript(post, item, [], empty=silent(post, item))
    found = spans(run.output)
    if found is None:
        raise transcribe_failure(TranscribeError("the program gave no segments"))
    media.cache.write(shortcode, name, json.dumps(document(found, code)).encode())
    return Transcript(post, item, found, run.seconds)
