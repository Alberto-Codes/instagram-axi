"""The use case of ``post``: get the post once, keep it in the cache, read it.

``load_post`` reads the cache first. Without ``info.json`` it gets the post
data. Without ``embed.json`` it gets the embed page, ``PAUSE`` (4) seconds
after the first request; ``domain.media`` keeps the planned pause. A
second call for the same post makes no request.

The first post data request has no cookie. Only when it gives the login
state or a removed answer and the cookie mode is on (``PostPorts.login``),
``_info`` makes one more post data request with the cookies of the selected
browser, after the pause (``application.login``). A removed answer with
cookies too is the definite error; a removed answer without a cookie request
is not definite. Each of these errors has the ``access`` line. When
the post data comes, ``access.json`` records that the post was read with a
login; it keeps no cookie. The embed request never has a cookie.
``text``, ``find``, ``slides``, ``frames`` and ``transcribe`` call
``load_post`` too. ``cached_posts`` lists the cache for the home view.
"""

import dataclasses
import json

from instagram_axi.application.login import LoginPorts, with_login
from instagram_axi.domain.failures import (
    ACCESS_OFF,
    ACCESS_REFUSED,
    LOGIN_MESSAGE,
    UNKNOWN_MESSAGE,
    Failure,
    confirmed,
    downloader_failure,
    removed_cause,
)
from instagram_axi.domain.hints import DOCTOR_HINT, SETUP_LOGIN_HINT
from instagram_axi.domain.media import PAUSE
from instagram_axi.domain.post import Post, build
from instagram_axi.ports import (
    Cache,
    CacheEntry,
    Clock,
    Downloader,
    DownloadError,
    EmbedPage,
)

INFO = "info.json"
EMBED = "embed.json"
ACCESS = "access.json"
LOGIN_RECORD = b'{"login": true}\n'
INVALID_DATA = "cannot get the data of this post"


@dataclasses.dataclass(frozen=True)
class PostPorts:
    """The ports that get a post and keep it.

    Attributes:
        downloader (Downloader): Gets the post data.
        embed (EmbedPage): Gets the embed fields.
        cache (Cache): Keeps the files of each post.
        clock (Clock): Gives the time and waits between two requests.
        login (LoginPorts | None): The cookie mode, or None when it is off.
    """

    downloader: Downloader
    embed: EmbedPage
    cache: Cache
    clock: Clock
    login: LoginPorts | None = None


def decode(raw: bytes) -> dict | None:
    """Decode one JSON object of the downloader or of the cache.

    Args:
        raw: The JSON text.

    Returns:
        The object, or None when the text is not a JSON object.
    """
    try:
        value = json.loads(raw)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def logged_in(cache: Cache, shortcode: str) -> bool:
    """Tell whether the cached post was read with a login.

    Args:
        cache: The cache port.
        shortcode: The shortcode.

    Returns:
        True when ``access.json`` records a login.

    Raises:
        OSError: The cache cannot be read.
    """
    raw = cache.read(shortcode, ACCESS)
    record = decode(raw) if raw is not None else None
    return bool(record and record.get("login") is True)


def _without_cookies(failure: Failure, refused: Failure | None) -> Failure:
    """Give the error of a post that the command did not read with cookies.

    Args:
        failure: The login state or the removed answer without cookies.
        refused: The refusal of the cookie mode, or None when the mode is off.

    Returns:
        With the mode off: the failure with ``ACCESS_OFF``; a removed answer
        also gets the ``setup login`` hint first. With a refusal: the login
        state is the refusal; a removed answer gets its note and its hint.
    """
    if refused is None:
        help = failure.help
        if str(failure) == UNKNOWN_MESSAGE:
            help = (SETUP_LOGIN_HINT, *help)
        return Failure(str(failure), help, failure.note, ACCESS_OFF)
    if str(failure) == LOGIN_MESSAGE:
        return refused
    note = f"{failure.note}; {refused.note}"
    return Failure(str(failure), (*refused.help, *failure.help), note, ACCESS_REFUSED)


def _with_cookies(shortcode: str, ports: PostPorts, exc: DownloadError) -> bytes:
    """Get the post data with a login after a login state or a removed answer.

    The removed answer without cookies is not definite. With the
    cookie mode on, one request with cookies decides it; when that request
    also gives a removed answer, the error is definite (``confirmed``).

    Args:
        shortcode: The shortcode.
        ports: The ports.
        exc: The failure of the request without cookies.

    Returns:
        The post data.

    Raises:
        Failure: The failure was not one of the two states, the cookie mode
            is off or refused the request, or the request with cookies
            failed.
    """
    failure = downloader_failure(exc.text)
    if str(failure) not in (LOGIN_MESSAGE, UNKNOWN_MESSAGE):
        raise failure from exc
    if ports.login is None:
        raise _without_cookies(failure, None) from exc

    def request(browser: str) -> bytes:
        return ports.downloader.post_data(shortcode, browser)

    try:
        return with_login(ports.login, ports.clock, request, True)
    except Failure as stop:
        if stop.access != ACCESS_REFUSED:
            raise
        raise _without_cookies(failure, stop) from exc
    except DownloadError as cookie_exc:
        second = removed_cause(cookie_exc.text)
        if second is None:
            raise downloader_failure(cookie_exc.text) from cookie_exc
        first = removed_cause(exc.text) or "a login refusal"
        raise confirmed(first, second) from cookie_exc


def _info(shortcode: str, ports: PostPorts) -> tuple[dict, bool]:
    """Read ``info.json``, or get the post data and keep it.

    A post that gave the login state or a removed answer is read again with
    cookies when the cookie mode is on; ``access.json`` then records the login.

    Args:
        shortcode: The shortcode.
        ports: The ports.

    Returns:
        The post data, and True when a request was made.

    Raises:
        Failure: The downloader failed, or its data is not valid.
        OSError: The cache cannot be written.
    """
    cached = ports.cache.read(shortcode, INFO)
    info = decode(cached) if cached is not None else None
    if info is not None:
        return info, False
    login = False
    try:
        raw = ports.downloader.post_data(shortcode)
    except DownloadError as exc:
        raw, login = _with_cookies(shortcode, ports, exc), True
    info = decode(raw)
    if info is None:
        raise Failure(INVALID_DATA, (DOCTOR_HINT,))
    if login:
        ports.cache.write(shortcode, ACCESS, LOGIN_RECORD)
    ports.cache.write(shortcode, INFO, raw)
    return info, True


def _embed(shortcode: str, ports: PostPorts, pause: bool) -> dict | None:
    """Read ``embed.json``, or get the embed fields and keep them.

    When the page gives no data, the cache keeps no ``embed.json``, so the
    next call tries again.

    Args:
        shortcode: The shortcode.
        ports: The ports.
        pause: Whether to wait ``PAUSE`` seconds before the request.

    Returns:
        The embed fields, or None when the page gave no data.

    Raises:
        Failure: Instagram limits the requests.
        OSError: The cache cannot be written.
    """
    cached = ports.cache.read(shortcode, EMBED)
    kept = decode(cached) if cached is not None else None
    if kept is not None:
        return kept
    if pause:
        ports.clock.sleep(PAUSE)
    try:
        fields = ports.embed.fields(shortcode)
    except DownloadError as exc:
        raise downloader_failure(exc.text) from exc
    if fields is not None:
        ports.cache.write(shortcode, EMBED, json.dumps(fields).encode())
    return fields


def load_post(shortcode: str, ports: PostPorts) -> Post:
    """Get one post, from the cache when it is there.

    Args:
        shortcode: The shortcode.
        ports: The ports.

    Returns:
        The post, with ``login`` from ``access.json``.

    Raises:
        Failure: The post data cannot be got.
        OSError: The cache cannot be read or written.
    """
    info, requested = _info(shortcode, ports)
    embed = _embed(shortcode, ports, requested)
    return build(shortcode, info, embed, logged_in(ports.cache, shortcode))


def cached_posts(cache: Cache) -> list[tuple[CacheEntry, Post]]:
    """List the posts in the cache, newest first.

    An entry without a readable ``info.json`` is left out.

    Args:
        cache: The cache port.

    Returns:
        (entry, post) pairs.
    """
    found = []
    for entry in cache.entries():
        try:
            raw = cache.read(entry.shortcode, INFO)
            extra = cache.read(entry.shortcode, EMBED)
        except OSError:
            continue
        info = decode(raw) if raw is not None else None
        if info is None:
            continue
        embed = decode(extra) if extra is not None else None
        found.append((entry, build(entry.shortcode, info, embed)))
    return found
