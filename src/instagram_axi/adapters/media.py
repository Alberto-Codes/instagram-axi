"""The ``MediaSource`` port: a direct image request, and the downloader for video.

docs/explanation/access-path.md ("Commands", "Media files") records both
paths. An image comes from the ``thumbnail`` URL of its item with a direct
request, without a cookie. A video comes from the downloader with
``--playlist-items <n>`` for a carousel item, and the downloader writes it
directly to its file in the cache. For a post that needs a login, the video
download gets the browser selection of the cookie mode: the downloader gets
the post data again for the video, and that one request needs the cookies.

A URL never goes into an error, because a media URL names the CDN site near
the host and contains signed tokens. HTTP 429 gives the rate-limit text of the
downloader table. A different HTTP status gives a refusal without a marker,
so that the use case gets new URLs one time.
"""

import urllib.error
import urllib.request

from instagram_axi.adapters.downloader import (
    PROGRAM,
    YtDlp,
    cookie_options,
    failure_text,
)
from instagram_axi.adapters.embed import USER_AGENT
from instagram_axi.domain.media import is_jpeg
from instagram_axi.ports import DownloadError, Programs

TIMEOUT = 60
VIDEO_TIMEOUT = 600
TOO_MANY_REQUESTS = 429
MAXIMUM_IMAGE = 50_000_000
HEADERS = {"User-Agent": USER_AGENT, "Accept": "image/jpeg,image/*"}
VIDEO = (
    "--ignore-config",
    "--no-progress",
    "--quiet",
    "--ignore-no-formats-error",
    "-f",
    "bv*+ba/b",
    "--merge-output-format",
    "mp4",
)


def read_image(url: str) -> bytes:
    """Get one image with a direct ``https`` request, without a cookie.

    Args:
        url: The image URL.

    Returns:
        The JPEG image.

    Raises:
        DownloadError: The URL is not ``https``, the request failed, or it gave
            no JPEG image.
    """
    if not url.startswith("https://"):
        raise DownloadError("media request refused: the URL is not https")
    request = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            data = response.read(MAXIMUM_IMAGE + 1)
    except urllib.error.HTTPError as exc:
        if exc.code == TOO_MANY_REQUESTS:
            raise DownloadError("HTTP Error 429: Too Many Requests") from None
        raise DownloadError(f"media request refused: status {exc.code}") from None
    except OSError:
        raise DownloadError("network failure: the media request failed") from None
    if len(data) > MAXIMUM_IMAGE or not is_jpeg(data):
        raise DownloadError("media request refused: the answer is not a JPEG image")
    return data


class DownloadedMedia:
    """The ``MediaSource`` port on this host.

    Attributes:
        programs (Programs): The port that runs the downloader.
        program (str): The downloader name or path.
    """

    def __init__(self, programs: Programs, program: str = PROGRAM) -> None:
        """Keep the program runner and the downloader name.

        Args:
            programs: The port that runs the downloader.
            program: The downloader name or path.
        """
        self.programs = programs
        self.program = program

    def image(self, url: str) -> bytes:
        """Get one image with a direct request.

        Args:
            url: The ``https`` URL of the image.

        Returns:
            The JPEG image.

        Raises:
            DownloadError: The request failed, or it gave no JPEG image.
        """
        return read_image(url)

    def video(
        self, shortcode: str, item: int | None, target: str, browser: str | None = None
    ) -> None:
        """Download the video of one item to its file in the cache.

        Args:
            shortcode: The shortcode of the post.
            item: The item number in a carousel, or None for a single video.
            target: The absolute path of the video file.
            browser: The browser selection whose cookies the downloader
                reads, or None for no cookie.

        Raises:
            DownloadError: The downloader is absent, too old, timed out or
                failed.
        """
        YtDlp(self.programs, self.program).check_version()
        select = ("--playlist-items", str(item)) if item is not None else ()
        url = f"https://www.instagram.com/p/{shortcode}/"
        argv = (
            self.program,
            *VIDEO,
            *select,
            *cookie_options(browser),
            "-o",
            target.replace("%", "%%"),
            "--",
            url,
        )
        done = self.programs.run(argv, VIDEO_TIMEOUT)
        if done is None:
            raise DownloadError("downloader not found")
        if done.timed_out:
            raise DownloadError("network failure: the downloader timed out")
        if done.code != 0:
            raise DownloadError(failure_text(done.stderr, browser))
