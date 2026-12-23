"""The ``Downloader`` port on the external downloader program.

The invocation is the one that docs/explanation/access-path.md records:
``--ignore-config`` so that a configuration file of the user cannot change
the output, and ``--ignore-no-formats-error`` so that an image post and the
image items of a carousel do not fail. No cookie is given, except in the
cookie mode: then ``--cookies-from-browser`` gives the browser selection, and
the downloader reads the cookies of that browser itself. The adapter never
reads a cookie. ``cookie_options`` gives the option to the media adapter too.

Before the request, the adapter runs ``--version`` and refuses a version
older than ``MINIMUM_VERSION``. A failure raises ``DownloadError`` with the
last error line of the downloader; the application translates it.
"""

import re

from instagram_axi.ports import DownloadError, Programs

PROGRAM = "yt-dlp"
MINIMUM_VERSION = (2026, 10, 26)
POST_DATA = (
    "--ignore-config",
    "--no-progress",
    "-J",
    "--skip-download",
    "--ignore-no-formats-error",
)
TIMEOUT = 120
VERSION_TIMEOUT = 30
VERSION = re.compile(r"(\d{4})\.(\d{1,2})\.(\d{1,2})")
# The warning of the downloader when the cookies of the browser give no login.
EXPIRED = "cookies are no longer valid"


def cookie_options(browser: str | None) -> tuple[str, ...]:
    """Give the downloader option of a browser selection.

    Args:
        browser: The selection ``<browser>[:<profile>]``, or None.

    Returns:
        ``--cookies-from-browser`` and the selection, or nothing for None.
    """
    return ("--cookies-from-browser", browser) if browser else ()


def failure_text(stderr: str, browser: str | None) -> str:
    """Select the message of a failed run; name an expired login.

    Args:
        stderr: The standard error of the downloader.
        browser: The browser selection of the run, or None.

    Returns:
        The last error line, after ``login expired:`` when the run had
        cookies and the downloader found that they give no login.
    """
    text = last_error(stderr)
    if browser and EXPIRED in stderr.lower():
        return f"login expired: {text}"
    return text


def last_error(stderr: str) -> str:
    """Select the message of a failed downloader run.

    Args:
        stderr: The standard error of the downloader.

    Returns:
        The last ``ERROR:`` line, or else the last line that is not empty.
    """
    lines = [line for line in stderr.splitlines() if line.strip()]
    errors = [line for line in lines if line.startswith("ERROR:")]
    return (errors or lines or ["the downloader failed without a message"])[-1]


def version_ok(text: str) -> bool:
    """Tell whether a version string is ``MINIMUM_VERSION`` or newer.

    Args:
        text: The output of ``--version``, for example ``2026.10.26``.

    Returns:
        True for the minimum version or a newer one.
    """
    match = VERSION.search(text)
    if match is None:
        return False
    return tuple(int(part) for part in match.groups()) >= MINIMUM_VERSION


class YtDlp:
    """The ``Downloader`` port on the downloader program.

    Attributes:
        programs (Programs): The port that runs the program.
        program (str): The program name or path.
    """

    def __init__(self, programs: Programs, program: str = PROGRAM) -> None:
        """Keep the program runner and the program name.

        Args:
            programs: The port that runs the program.
            program: The program name or path.
        """
        self.programs = programs
        self.program = program

    def check_version(self) -> None:
        """Refuse an absent downloader, or a version older than the minimum.

        The media adapter runs the same check before a video download.

        Raises:
            DownloadError: The program is absent, fails, or is too old.
        """
        done = self.programs.run((self.program, "--version"), VERSION_TIMEOUT)
        if done is None or done.timed_out or done.code != 0:
            raise DownloadError("downloader not found")
        if not version_ok(done.stdout):
            raise DownloadError(f"downloader too old: {done.stdout.strip()[:40]}")

    def post_data(self, shortcode: str, browser: str | None = None) -> bytes:
        """Get the post data of one post, in one run.

        ``check_version`` runs first.

        Args:
            shortcode: The shortcode of the post.
            browser: The browser selection whose cookies the downloader
                reads, or None for no cookie.

        Returns:
            The post data as JSON text.

        Raises:
            DownloadError: The program is absent, too old, timed out or failed.
        """
        self.check_version()
        url = f"https://www.instagram.com/p/{shortcode}/"
        argv = (self.program, *POST_DATA, *cookie_options(browser), "--", url)
        done = self.programs.run(argv, TIMEOUT)
        if done is None:
            raise DownloadError("downloader not found")
        if done.timed_out:
            raise DownloadError("network failure: the downloader timed out")
        if done.code != 0 or not done.stdout.strip():
            raise DownloadError(failure_text(done.stderr, browser))
        return done.stdout.encode()
