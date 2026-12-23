"""The hint registry: each hint names the command that it tells the agent to run.

A hint shows only when its command operates (AGENTS.md, rule 2). The domain
does not know which commands operate, so it gives each hint with the name of
its command, and the CLI removes the hints of the commands that do not
operate. A hint with the command ``""`` names no command and always shows.
``LOGIN_HINT`` is such a hint. ``SETUP_LOGIN_HINT`` comes before it: it names
``setup login``, the cookie mode. ``UNKNOWN_DOCTOR_HINT`` and
``GONE_HINT`` are the hints of the removed answer without and with cookies.

``post_hints`` gives the hints of ``post``: ``text_hint`` and ``find_hint``,
``transcribe_hint``, ``profile_hint``, and last the image
hint ``slides_hint`` or ``video_hint``. ``slides_hint`` gives the
byte estimate and the expected time of a carousel. The image hint of
``post`` gives the recorded bytes in place of the estimate when the sheets of
the command are in the cache.
``slide_hint`` and ``frames_hint`` are the hints of ``slides``. ``frames_hint``
gives the number of frames of ``frame_count`` for a single video; ``post``
and ``transcribe`` use it too. ``profile_hints`` gives the hints of
``profile``. The change that adds a command adds its hint to the builders here.
Then the hint shows when the command is in ``COMMANDS``.
"""

import dataclasses

from instagram_axi.domain.frames import DEFAULT_MAX, frame_count
from instagram_axi.domain.frames import estimate as frames_estimate
from instagram_axi.domain.post import Item, Post
from instagram_axi.domain.signals import clock
from instagram_axi.domain.slides import duration, estimate, plural, sheet_count


@dataclasses.dataclass(frozen=True)
class Hint:
    """One next step for the agent.

    Attributes:
        command (str): The command that the hint names, or ``""`` when the
            hint names no command.
        text (str): The complete hint.
    """

    command: str
    text: str


DOCTOR_HINT = Hint(
    "doctor", "Run `instagram-axi doctor` if you think that this result is incorrect"
)
SANDBOX_HINT = Hint(
    "",
    "If this session is in a sandbox, permit network access for `instagram-axi`; "
    "a sandbox without network access is a possible cause",
)
WRITE_HINT = Hint(
    "",
    "Run the command again with `XDG_CACHE_HOME=<writable directory>`, or "
    "permit writes to the cache directory",
)
POST_HINT = Hint(
    "post", "Run `instagram-axi post <post>` to see the type and the signals of a post"
)
HELP_HINT = Hint("", "Run `instagram-axi --help` to see the flags and the examples")
# The hints of the login state. ``SETUP_LOGIN_HINT`` comes first: it names the
# cookie mode, which only the account owner turns on, and the account risk in one line.
# ``LOGIN_HINT`` names no command: no command reads the post without a login.
SETUP_LOGIN_HINT = Hint(
    "setup login",
    "Only the account owner can turn on the cookie mode: "
    "`instagram-axi setup login <browser>[:<profile>]`, or "
    "`--cookies-from-browser <browser>[:<profile>]` for one command; it uses the "
    "login of that browser, and Instagram can block the account",
)
LOGIN_HINT = Hint("", "No command of instagram-axi reads this post without a login")
# The hints of the removed answer. Without a cookie request it is not definite,
# so ``doctor`` tells whether Instagram refuses all posts without a login, and
# the cookie mode (``SETUP_LOGIN_HINT``) can decide. With the same answer with
# cookies, ``GONE_HINT`` names no command: the answer is definite.
UNKNOWN_DOCTOR_HINT = Hint(
    "doctor",
    "Run `instagram-axi doctor` to see if Instagram refuses all posts from this "
    "host without a login",
)
GONE_HINT = Hint(
    "",
    "Do not run a command for this post again: the login of the browser also "
    "gave no post",
)
COOKIES_HINT = Hint(
    "setup login",
    "Only the account owner can correct the selection: "
    "`instagram-axi setup login <browser>[:<profile>]`; for a Flatpak or Snap "
    "browser, give the path of the profile directory",
)
EXAMINE_HINT = Hint(
    "doctor", "Run `instagram-axi doctor` to examine the external programs"
)


def find_hint(shortcode: str, transcript: bool) -> Hint:
    """Give the ``find`` hint of ``post`` and ``text``.

    Args:
        shortcode: The shortcode.
        transcript: Whether a transcript is in the cache.

    Returns:
        The hint; it names the transcript when one is in the cache.
    """
    places = "the caption, the comments and the transcript"
    if not transcript:
        places = "the caption and the comments"
    return Hint(
        "find",
        f"Run `instagram-axi find {shortcode} <term>` to find a word in {places}",
    )


def text_hint(shortcode: str, loaded: int, caption_cut: bool) -> Hint:
    """Give the ``text`` hint of ``post``.

    Args:
        shortcode: The shortcode.
        loaded: The number of loaded comments.
        caption_cut: Whether ``post`` cut the caption.

    Returns:
        The hint; it names the complete caption when ``post`` cut it.
    """
    caption = "the complete caption" if caption_cut else "the caption"
    comments = {0: "", 1: " and the loaded comment"}.get(
        loaded, f" and the {loaded} loaded comments"
    )
    return Hint(
        "text", f"Run `instagram-axi text {shortcode}` to read {caption}{comments}"
    )


def transcribe_hint(post: Post, transcribed: tuple[int, ...]) -> Hint | None:
    """Give the ``transcribe`` hint of ``post``.

    Args:
        post: The post.
        transcribed: The video items with a transcript in the cache.

    Returns:
        The hint for the first video item with an audio stream and without a
        transcript, or None when no such item exists.
    """
    waiting = [
        item
        for item in post.items
        if item.video and item.audio and item.n not in transcribed
    ]
    if not waiting:
        return None
    code = post.shortcode
    if post.kind == "carousel":
        n = waiting[0].n
        return Hint(
            "transcribe",
            f"Run `instagram-axi transcribe {code} --item {n}` to make a transcript "
            f"of video item {n} on this machine",
        )
    length = f"the {clock(post.duration)} video" if post.duration else "the video"
    return Hint(
        "transcribe",
        f"Run `instagram-axi transcribe {code}` to make a transcript of {length} "
        "on this machine",
    )


def byte_size(estimated: int, recorded: int | None) -> str:
    """Give the byte size of an image hint.

    Args:
        estimated: The estimate of the command.
        recorded: The bytes of the sheets in the cache, or None.

    Returns:
        For example ``309126 bytes``, or ``about 400000 bytes`` without a
        record.
    """
    if recorded is not None:
        return f"{recorded} bytes"
    return f"about {estimated} bytes"


def post_hints(
    post: Post,
    caption_cut: bool,
    transcribed: tuple[int, ...] = (),
    recorded: int | None = None,
    absent: int | None = None,
) -> list[Hint]:
    """Give the hints of ``post`` for one post, in output order.

    The contract (docs/reference/commands.md, ``post``) gives the hints of
    ``text``, ``find``, ``transcribe``, ``profile``, and last the image hint of
    ``slides`` (a carousel or an image post) or ``frames`` (a Reel or a
    video). The change that adds each command adds its builder here.

    Args:
        post: The post: its shortcode, loaded comments, creator and items.
        caption_cut: Whether ``post`` cut the caption.
        transcribed: The video items with a transcript in the cache.
        recorded: The bytes of the sheets of the image hint in the cache,
            or None.
        absent: The images that ``slides`` gets for its sheets, or None
            when not counted: then all slides.

    Returns:
        The hints.
    """
    hints = [
        text_hint(post.shortcode, post.loaded, caption_cut),
        find_hint(post.shortcode, transcript=bool(transcribed)),
    ]
    spoken = transcribe_hint(post, transcribed)
    if spoken is not None:
        hints.append(spoken)
    if post.handle:
        hints.append(profile_hint(post.handle))
    image = slides_hint(post, recorded, absent) or video_hint(post, recorded)
    if image is not None:
        hints.append(image)
    return hints


def slides_hint(
    post: Post, recorded: int | None = None, absent: int | None = None
) -> Hint | None:
    """Give the image hint of ``post`` that names ``slides``.

    Args:
        post: The post.
        recorded: The bytes of the sheets in the cache, or None.
        absent: The images that the command gets, or None for all slides.

    Returns:
        The hint for a carousel or an image post, or None for a video. The
        hint of a carousel gives the byte size, and the planned time of the
        images to get; no time when each image is in the cache.
    """
    code = post.shortcode
    if post.kind == "image":
        return Hint(
            "slides",
            f"If you can read images, run `instagram-axi slides {code}` to see "
            "the image at full size",
        )
    if post.kind != "carousel":
        return None
    count = len(post.items)
    wanted = count if absent is None else absent
    time = f", in {duration(wanted)}" if wanted else ""
    sheets = sheet_count(count)
    word = "contact sheet" if sheets == 1 else "contact sheets"
    return Hint(
        "slides",
        f"If you can read images, run `instagram-axi slides {code}` to see "
        f"{plural(count, 'slide')} on {sheets} {word}, "
        f"{byte_size(estimate(count), recorded)}{time}",
    )


def video_hint(post: Post, recorded: int | None = None) -> Hint | None:
    """Give the image hint of ``post`` that names ``frames``.

    Args:
        post: The post.
        recorded: The bytes of the sheets in the cache, or None.

    Returns:
        The hint of ``frames_hint`` for a Reel or a video, with the number of
        frames, or None for a different post.
    """
    if post.kind not in ("reel", "video"):
        return None
    return frames_hint(post, post.items[0], recorded)


def slide_hint(code: str, n: int) -> Hint:
    """Give the hint that shows one slide at full size.

    Args:
        code: The shortcode.
        n: The item number.

    Returns:
        The hint.
    """
    return Hint(
        "slides",
        f"Run `instagram-axi slides {code} --item {n}` to see slide {n} at full size",
    )


def frames_hint(post: Post, item: Item, recorded: int | None = None) -> Hint:
    """Give the hint of ``frames`` for one video item.

    For a single video, the hint gives the number of frames that ``frames``
    writes, from ``frame_count`` with the duration of the post data, the
    value that the command uses. Without a duration, the number is the
    maximum, ``up to 12``. The byte size is the estimate for the size of
    the video, or the recorded bytes.

    Args:
        post: The post: its shortcode, its type and its duration.
        item: A video item.
        recorded: The bytes of the sheets in the cache, or None.

    Returns:
        The hint; it shows when ``frames`` operates.
    """
    code, duration = post.shortcode, post.duration
    if post.kind != "carousel":
        count = frame_count(duration, DEFAULT_MAX) if duration else DEFAULT_MAX
        what = plural(count, "frame") if duration else f"up to {count} frames"
        guess = frames_estimate(count, item.width or 0, item.height or 0)
        return Hint(
            "frames",
            f"If you can read images, run `instagram-axi frames {code}` to see "
            f"{what} on 1 contact sheet, {byte_size(guess, recorded)}",
        )
    return Hint(
        "frames",
        f"If you can read images, run `instagram-axi frames {code} --item "
        f"{item.n}` to see frames of video item {item.n}",
    )


def profile_hint(handle: str) -> Hint:
    """Give the hint of ``profile`` for the creator of a post.

    Args:
        handle: The handle of the creator.

    Returns:
        The hint.
    """
    return Hint(
        "profile",
        f"Run `instagram-axi profile {handle}` to see the creator and the recent posts",
    )


def profile_hints(newest: str) -> list[Hint]:
    """Give the hints of ``profile``: ``post`` for the newest recent post.

    The profile gives no hint for more posts; 6 is a hard limit.

    Args:
        newest: The shortcode of the newest recent post, or ``""``.

    Returns:
        The hints.
    """
    if not newest:
        return []
    return [
        Hint(
            "post",
            f"Run `instagram-axi post {newest}` to see the type and the signals "
            "of the newest post",
        )
    ]


def visible(hints: tuple[Hint | str, ...], operating: set[str]) -> list[str]:
    """Keep the hints whose command operates, as text.

    A plain string is a hint that names no command.

    Args:
        hints: The hints, in output order.
        operating: The names of the commands that operate.

    Returns:
        The text of each hint that shows.
    """
    shown = []
    for hint in hints:
        if isinstance(hint, str):
            shown.append(hint)
        elif not hint.command or hint.command in operating:
            shown.append(hint.text)
    return shown
