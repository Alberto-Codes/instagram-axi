"""The media use case: get the media file of one item into the cache.

``open_media`` loads the post with ``load_post``. ``Media.still`` gives the
image of an item, or the cover of a video item. ``Media.video`` gives the
video of a video item. ``slides``, ``frames`` and ``transcribe`` use them.

Each method reads the cache first. A file in the cache costs no request.
The requests go one at a time, with ``PAUSE`` seconds between two requests.
The video goes directly into the cache, and stays only there.

The media URLs in ``info.json`` expire. When a media request is refused, the
use case gets the post data again one time, replaces ``info.json`` and
tries again (docs/reference/commands.md, "Cache files").

A post that was read with a login (``Post.login``) needs the cookies for each
downloader request: the video download and the new post data. ``_request``
gives them through ``application.login``. An image request never has a
cookie: it goes to the CDN with the signed URL of the post data.
"""

import dataclasses
from collections.abc import Callable

from instagram_axi.application.login import with_login
from instagram_axi.application.post import (
    EMBED,
    INFO,
    INVALID_DATA,
    PAUSE,
    PostPorts,
    decode,
    load_post,
)
from instagram_axi.domain.failures import OTHER_MESSAGE, Failure, downloader_failure
from instagram_axi.domain.hints import DOCTOR_HINT
from instagram_axi.domain.media import is_jpeg, still_name, still_url, video_name
from instagram_axi.domain.post import Item, Post
from instagram_axi.ports import Cache, DownloadError, FrameCutter, MediaSource

IMAGE_MESSAGE = "cannot get the images of this post"
VIDEO_MESSAGE = "cannot get the video of this post"


@dataclasses.dataclass(frozen=True)
class MediaPorts:
    """The ports that get the media files of a post and cut images from them.

    Attributes:
        post (PostPorts): The ports that get the post and keep it.
        source (MediaSource): Gets the image and the video files.
        cutter (FrameCutter): Makes the contact sheets.
    """

    post: PostPorts
    source: MediaSource
    cutter: FrameCutter


@dataclasses.dataclass(frozen=True)
class MediaFile:
    """One media file in the cache.

    Attributes:
        name (str): The cache name, for example ``media/slide-1.jpg``.
        path (str): The absolute path.
        bytes (int): The byte size.
        downloaded (int): The bytes got in this call; 0 from the cache.
    """

    name: str
    path: str
    bytes: int
    downloaded: int


def media_failure(text: str, message: str) -> Failure:
    """Translate a failed media request into an error about the post.

    Args:
        text: The message of the request or of the downloader.
        message: The error when the downloader table has no specific row.

    Returns:
        The failure, with the ``doctor`` hint.
    """
    failure = downloader_failure(text)
    if str(failure) == OTHER_MESSAGE:
        return Failure(message, (DOCTOR_HINT,))
    return failure


class Media:
    """The media files of one loaded post, cache first, one request at a time.

    ``waits`` tells whether the next request waits ``PAUSE`` seconds, so that
    ``slides`` can give the planned time before its first request. A
    downloader request of a post read with a login goes through ``_request``.

    Attributes:
        post (Post): The post.
        ports (MediaPorts): The ports.
    """

    def __init__(
        self, post: Post, info: dict, ports: MediaPorts, requested: bool
    ) -> None:
        """Keep the post, its data and the request state.

        Args:
            post: The post.
            info: The downloader data, with the media URLs.
            ports: The ports.
            requested: Whether this call already made a request.
        """
        self.post = post
        self.ports = ports
        self._info = info
        self._requested = requested
        self._refreshed = False

    @property
    def waits(self) -> bool:
        """Whether the next request waits ``PAUSE`` seconds."""
        return self._requested

    @property
    def cache(self) -> Cache:
        """The cache port."""
        return self.ports.post.cache

    def _wait(self) -> None:
        if self._requested:
            self.ports.post.clock.sleep(PAUSE)
        self._requested = True

    def _file(self, name: str, size: int, downloaded: int) -> MediaFile:
        path = self.cache.file_path(self.post.shortcode, name)
        return MediaFile(name, path, size, downloaded)

    def _request[T](self, request: Callable[[str | None], T]) -> T:
        """Make one downloader request; with cookies for a post read with a login.

        The pause is already made. A post that was read with a login needs
        the login again, when the cookie mode is on. Without the mode, the
        request has no cookie, and Instagram gives the login state.

        Args:
            request: The request; it gets the browser selection or None.

        Returns:
            The result of the request.

        Raises:
            Failure: The cookie mode refused the request or stopped.
            DownloadError: The request failed without a stop.
        """
        login = self.ports.post.login
        if not self.post.login or login is None:
            return request(None)
        return with_login(login, self.ports.post.clock, request, False)

    def _refresh(self) -> None:
        """Get the post data again one time and replace ``info.json``.

        A post read with a login gets the new post data with cookies.

        Raises:
            Failure: The post data cannot be got.
            OSError: The cache cannot be written.
        """
        self._refreshed = True
        self._wait()
        code, downloader = self.post.shortcode, self.ports.post.downloader
        try:
            raw = self._request(lambda browser: downloader.post_data(code, browser))
        except DownloadError as exc:
            raise downloader_failure(exc.text) from exc
        info = decode(raw)
        if info is None:
            raise Failure(INVALID_DATA, (DOCTOR_HINT,))
        self.cache.write(self.post.shortcode, INFO, raw)
        self._info = info

    def _image(self, item: Item, url: str) -> bytes:
        """Get one image; after a refusal, get new URLs one time and try again.

        Args:
            item: The item.
            url: The URL of its image in the current post data.

        Returns:
            The JPEG image.

        Raises:
            Failure: The image cannot be got.
            OSError: The cache cannot be written.
        """
        carousel = self.post.kind == "carousel"
        while True:
            self._wait()
            try:
                return self.ports.source.image(url)
            except DownloadError as exc:
                failure = media_failure(exc.text, IMAGE_MESSAGE)
                if self._refreshed or str(failure) != IMAGE_MESSAGE:
                    raise failure from exc
            self._refresh()
            fresh = still_url(self._info, item, carousel)
            if fresh is None:
                raise Failure(IMAGE_MESSAGE, (DOCTOR_HINT,))
            url = fresh

    def still(self, item: Item) -> tuple[MediaFile, bytes] | None:
        """Give the image of an item, or the cover image of a video item.

        Args:
            item: The item.

        Returns:
            The file and its JPEG content, or None when the post data gives
            no image for the item.

        Raises:
            Failure: The image cannot be got.
            OSError: The cache cannot be read or written.
        """
        code, name = self.post.shortcode, still_name(item)
        data = self.cache.read(code, name)
        if data is not None and is_jpeg(data):
            return self._file(name, len(data), 0), data
        url = still_url(self._info, item, self.post.kind == "carousel")
        if url is None:
            return None
        data = self._image(item, url)
        self.cache.write(code, name, data)
        return self._file(name, len(data), len(data)), data

    def video(self, item: Item) -> MediaFile:
        """Give the video of a video item; download it into the cache once.

        The download of a post read with a login gets the cookies.

        Args:
            item: A video item.

        Returns:
            The video file.

        Raises:
            Failure: The video cannot be got.
            OSError: The cache cannot be examined.
        """
        code, name = self.post.shortcode, video_name(item)
        size = self.cache.size(code, name)
        if size:
            return self._file(name, size, 0)
        number = item.n if self.post.kind == "carousel" else None
        self._wait()
        target, source = self.cache.file_path(code, name), self.ports.source
        try:
            self._request(lambda browser: source.video(code, number, target, browser))
        except DownloadError as exc:
            raise media_failure(exc.text, VIDEO_MESSAGE) from exc
        size = self.cache.size(code, name)
        if not size:
            raise Failure(VIDEO_MESSAGE, (DOCTOR_HINT,))
        return self._file(name, size, size)


def _kept(cache: Cache, shortcode: str, name: str) -> bool:
    raw = cache.read(shortcode, name)
    return raw is not None and decode(raw) is not None


def open_media(shortcode: str, ports: MediaPorts) -> Media:
    """Load the post, from the cache when it is there, for its media files.

    Args:
        shortcode: The shortcode.
        ports: The ports.

    Returns:
        The media of the post. When ``load_post`` made a request, the first
        media request waits ``PAUSE`` seconds.

    Raises:
        Failure: The post data cannot be got.
        OSError: The cache cannot be read or written.
    """
    cache = ports.post.cache
    requested = not (_kept(cache, shortcode, INFO) and _kept(cache, shortcode, EMBED))
    post = load_post(shortcode, ports.post)
    info = decode(cache.read(shortcode, INFO) or b"")
    if info is None:
        raise Failure(INVALID_DATA, (DOCTOR_HINT,))
    return Media(post, info, ports, requested)
