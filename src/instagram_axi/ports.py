"""Protocols for the external programs, the network, the cache and the clock.

The application layer calls only these protocols. Adapters implement them, and
the CLI wires an adapter to each protocol. ``Programs`` runs an external
program; the downloader adapter and ``doctor`` use it. ``Downloader`` gets the
post data. ``EmbedPage`` gets the fields of the embed page. ``ProfilePage``
gets the profile embed page. ``Cache`` keeps
the files of each post and profile, and ``doctor`` tests whether it can
write there. ``Clock`` waits between two requests, so that a test does not
sleep. ``MediaSource`` gets the image and the video files of a post, and
``FrameCutter`` makes the contact sheets from them. ``Transcriber`` makes a
transcript of a video file on this host. ``VideoCutter`` finds
the scene changes of a video and cuts its frames, for ``frames``.
``ConfigFiles`` reads and writes the harness files of ``setup hooks``, below
the home directory. ``LoginSetting`` keeps the browser selection of the
cookie mode, and ``LoginLedger`` keeps the record of the cookie requests.
``Installation`` reads the package data of a program and the local model
cache, for ``doctor``.
"""

import dataclasses
from collections.abc import Sequence
from typing import Protocol

from instagram_axi.domain.login import LoginState


class DownloadError(Exception):
    """The downloader or a direct request did not give the data.

    ``domain.failures.downloader_failure`` translates ``text`` into an error
    about the post. The text never reaches the output.

    Attributes:
        text (str): The error message of the downloader or of the request.
    """

    def __init__(self, text: str) -> None:
        """Record the message.

        Args:
            text: The error message of the downloader or of the request.
        """
        super().__init__(text)
        self.text = text


@dataclasses.dataclass(frozen=True)
class ProgramRun:
    """The result of one run of an external program.

    Attributes:
        code (int): The exit code.
        stdout (str): The standard output.
        stderr (str): The standard error.
        timed_out (bool): Whether the run stopped at its time limit.
    """

    code: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False


class Programs(Protocol):
    """Runs an external program on this host."""

    def run(self, argv: Sequence[str], timeout: float) -> ProgramRun | None:
        """Run one program without input and collect its output.

        Args:
            argv: The program name and its arguments.
            timeout: The maximum time in seconds.

        Returns:
            The result, or None when the program is not on PATH or cannot start.
        """
        ...


class Downloader(Protocol):
    """Gets the data of one post from Instagram, without a cookie by default."""

    def post_data(self, shortcode: str, browser: str | None = None) -> bytes:
        """Get the post data of one post: items, caption, counts, comments.

        Args:
            shortcode: The shortcode of the post.
            browser: The browser selection ``<browser>[:<profile>]`` whose
                cookies the downloader reads, or None for no cookie.

        Returns:
            The post data as JSON text, with media URLs.

        Raises:
            DownloadError: The downloader is absent or too old, or it did not
                give the data.
        """
        ...


class EmbedPage(Protocol):
    """Gets the embed page of one post, without a cookie."""

    def fields(self, shortcode: str) -> dict | None:
        """Get the embed page and keep the fields that the signals use.

        Args:
            shortcode: The shortcode of the post.

        Returns:
            The fields of ``domain.embed.summary``, without a URL, or None
            when the page gave no data.

        Raises:
            DownloadError: Instagram limits the requests (HTTP 429).
        """
        ...


class ProfilePage(Protocol):
    """Gets the profile embed page of one account, without a cookie."""

    def context(self, handle: str) -> dict | None:
        """Get the profile embed page and give its ``context`` object.

        Args:
            handle: The handle of the account.

        Returns:
            The ``context`` object, with media URLs, or None when no account
            has the handle.

        Raises:
            DownloadError: The request failed, Instagram limits the requests
                (HTTP 429), or the page gave no profile data.
        """
        ...


@dataclasses.dataclass(frozen=True)
class CacheEntry:
    """One post directory in the cache.

    Attributes:
        shortcode (str): The shortcode, which is the directory name.
        bytes (int): The size of all files of the post.
        modified (float): The newest modification time of a file, in seconds.
    """

    shortcode: str
    bytes: int
    modified: float


@dataclasses.dataclass(frozen=True)
class StoredEntry:
    """One post or profile directory in the cache, with the size of each file.

    Attributes:
        name (str): The directory name: a shortcode, or ``@`` and a handle.
        files (tuple[tuple[str, int], ...]): (path, bytes) for each regular
            file. The path is relative to the directory, with ``/``.
    """

    name: str
    files: tuple[tuple[str, int], ...]


class Cache(Protocol):
    """Keeps the files of each post and each profile, below the cache directory.

    ``stored`` and ``remove`` serve ``cache`` and ``cache clear``. The media
    files are below ``media/`` in the directory of the post; ``file_path``
    and ``size`` serve them.
    """

    @property
    def root(self) -> str:
        """The cache directory, for display."""
        ...

    def read(self, shortcode: str, name: str) -> bytes | None:
        """Read one file of a post.

        Args:
            shortcode: The shortcode.
            name: The file name, for example ``info.json``.

        Returns:
            The content, or None when the file does not exist.
        """
        ...

    def write(self, shortcode: str, name: str, data: bytes) -> None:
        """Replace one file of a post.

        Args:
            shortcode: The shortcode.
            name: The file name.
            data: The new content.

        Raises:
            OSError: The file cannot be written; ``filename`` is the cache
                directory.
        """
        ...

    def entries(self) -> list[CacheEntry]:
        """List the post directories, newest first.

        Returns:
            One entry for each post directory.
        """
        ...

    def stored(self, name: str | None = None) -> list[StoredEntry]:
        """List the post and profile directories with their files.

        Args:
            name: Only this directory, or None for all directories.

        Returns:
            One entry for each directory. A symbolic link is not an entry.

        Raises:
            OSError: The cache cannot be read.
        """
        ...

    def remove(self, name: str | None = None) -> None:
        """Remove post and profile directories. An absent entry is not an error.

        Args:
            name: Only this directory, or None for all directories.

        Raises:
            OSError: A directory cannot be removed.
        """
        ...

    def file_path(self, shortcode: str, name: str) -> str:
        """Give the absolute path of one file of a post. The file can be absent.

        Args:
            shortcode: The shortcode.
            name: The file name, for example ``media/slide-1.jpg``.

        Returns:
            The absolute path.
        """
        ...

    def size(self, shortcode: str, name: str) -> int | None:
        """Give the byte size of one file of a post, without reading it.

        Args:
            shortcode: The shortcode.
            name: The file name.

        Returns:
            The size, or None when the file does not exist.
        """
        ...

    def writable(self) -> bool:
        """Make the cache directory, and write and remove one test file in it.

        Returns:
            True when the test file was written and removed.
        """
        ...


class Clock(Protocol):
    """Gives the time and waits between two requests."""

    def now(self) -> float:
        """Give the time now.

        Returns:
            Seconds since the epoch.
        """
        ...

    def sleep(self, seconds: float) -> None:
        """Wait.

        Args:
            seconds: The time to wait.
        """
        ...


class MediaSource(Protocol):
    """Gets the media files of a post; only a video can need a cookie."""

    def image(self, url: str) -> bytes:
        """Get one image with a direct request.

        Args:
            url: The ``https`` URL of the image. It never goes into an error.

        Returns:
            The JPEG image.

        Raises:
            DownloadError: The request failed, or it gave no JPEG image.
        """
        ...

    def video(
        self, shortcode: str, item: int | None, target: str, browser: str | None = None
    ) -> None:
        """Download the video of one item to a file in the cache.

        Args:
            shortcode: The shortcode of the post.
            item: The item number in a carousel, or None for a single video.
            target: The absolute path of the video file.
            browser: The browser selection whose cookies the downloader reads,
                or None for no cookie.

        Raises:
            DownloadError: The downloader is absent or too old, or it did not
                write the file.
        """
        ...


class TranscribeError(Exception):
    """A program of the transcription is absent, or the transcription failed.

    Attributes:
        absent (str): The name of the program that is not on PATH, or ``""``
            when the program ran and failed.
    """

    def __init__(self, cause: str, absent: str = "") -> None:
        """Record the cause and the absent program.

        Args:
            cause: The last line of the program message, or the problem.
            absent: The name of the absent program, or ``""``.
        """
        super().__init__(cause)
        self.absent = absent


@dataclasses.dataclass(frozen=True)
class Transcription:
    """The result of one transcription run on this host.

    Attributes:
        output (dict | None): The JSON object that the program wrote, or None
            when the video has no audio stream.
        seconds (float): The time that the audio extraction and the program
            took.
    """

    output: dict | None
    seconds: float


class Transcriber(Protocol):
    """Makes a transcript of a video file on this host, never on a network service."""

    def transcribe(self, video: str, language: str | None) -> Transcription:
        """Extract the audio of the video and run the transcription program.

        Args:
            video: The absolute path of the video file in the cache.
            language: The language code of the speech, or None to detect it.

        Returns:
            The program output. The temporary audio and output files are
            deleted.

        Raises:
            TranscribeError: A program is absent, or it failed.
        """
        ...


class CutError(Exception):
    """The frame cutter is absent, or it did not make the image."""


@dataclasses.dataclass(frozen=True)
class SheetLayout:
    """The grid of a contact sheet.

    Attributes:
        columns (int): The images in one row.
        width (int): The width of each cell in pixels.
        height (int): The height of each cell in pixels. An image fits in its
            cell with its aspect ratio, on a black ground.
        label_top (bool): Whether the label strip is above the image. If
            not, it is below the image. The strip is outside the cell, so
            that the label hides no part of the image.
    """

    columns: int
    width: int
    height: int
    label_top: bool


class FrameCutter(Protocol):
    """Makes image files from the media files in the cache."""

    def sheet(
        self, images: Sequence[str], labels: Sequence[str], layout: SheetLayout
    ) -> bytes:
        """Put the images in a grid, in order, each with its label.

        Args:
            images: The absolute paths of the images, in order.
            labels: The label of each image, for example ``3`` or ``0:12``.
            layout: The grid.

        Returns:
            The JPEG contact sheet.

        Raises:
            CutError: The program is absent, or it did not make the image.
        """
        ...


@dataclasses.dataclass(frozen=True)
class VideoScan:
    """What one pass of the frame cutter over a video found.

    Attributes:
        duration (float): The duration in seconds.
        width (int): The width of the video in pixels, 0 when unknown.
        height (int): The height of the video in pixels, 0 when unknown.
        changes (tuple[tuple[float, float], ...]): (time, score) of each
            frame with a scene score of the threshold or more, in time order.
    """

    duration: float
    width: int
    height: int
    changes: tuple[tuple[float, float], ...]


class VideoCutter(Protocol):
    """Finds the scene changes of a video and cuts single frames from it."""

    def scan(self, video: str, threshold: float) -> VideoScan:
        """Read the video once and give its duration, its size and its changes.

        Args:
            video: The absolute path of the video file.
            threshold: The minimum scene score of a change, from 0 to 1.

        Returns:
            The scan.

        Raises:
            CutError: The program is absent, or it cannot read the video.
        """
        ...

    def frame(self, video: str, seconds: float) -> bytes:
        """Cut the frame at one time, at the size of the video.

        Args:
            video: The absolute path of the video file.
            seconds: The time in the video.

        Returns:
            The JPEG frame.

        Raises:
            CutError: The program is absent, or it did not make the image.
        """
        ...


class ConfigFiles(Protocol):
    """The configuration files of the harnesses, below the home directory.

    Each path is relative to the home directory, for example
    ``.claude/settings.json``. The setup writes the files, and the removal
    writes or deletes them.
    """

    def read(self, path: str) -> str | None:
        """Read one file.

        Args:
            path: File path relative to the home directory.

        Returns:
            The text, or None when the file does not exist.
        """
        ...

    def write(self, path: str, text: str) -> None:
        """Replace one file atomically, and make its directories.

        A file that exists keeps its mode. A new file gets mode 600.

        Args:
            path: File path relative to the home directory.
            text: The new content.
        """
        ...

    def remove(self, path: str) -> None:
        """Delete one file.

        Args:
            path: File path relative to the home directory.
        """
        ...

    def exists(self, path: str) -> bool:
        """Tell whether a file or a directory exists.

        Args:
            path: Path relative to the home directory.

        Returns:
            True when the path exists.
        """
        ...

    def linked(self, path: str) -> bool:
        """Tell whether a different tool manages the file through a link.

        Args:
            path: File path relative to the home directory.

        Returns:
            True when the file, or a directory between it and the home
            directory, is a symbolic link.
        """
        ...


class Installation(Protocol):
    """Reads the package data and the model cache on this host.

    It runs no program and makes no network request. ``doctor`` uses it for
    the transcription program.
    """

    def program_version(self, program: str, package: str) -> str | None:
        """Find the version of the package that installed a program on PATH.

        Args:
            program: The program name, for example ``whisper-ctranslate2``.
            package: The Python package name, for example
                ``whisper-ctranslate2``.

        Returns:
            The version from the package data, an empty text when the program
            is on PATH without package data, or None when the program is not
            on PATH.
        """
        ...

    def has_model(self, repository: str) -> bool:
        """Tell whether the local model cache has the model files.

        Args:
            repository: The model repository, for example
                ``mobiuslabsgmbh/faster-whisper-large-v3-turbo``.

        Returns:
            True when a complete model file is in the cache.
        """
        ...


class LoginSetting(Protocol):
    """The durable browser selection of the cookie mode, in a user file.

    Only ``setup login`` writes it. It keeps the selection, never a cookie.
    """

    @property
    def location(self) -> str:
        """The setting file, for display."""
        ...

    def read(self) -> str | None:
        """Read the browser selection.

        Returns:
            The selection ``<browser>[:<profile>]``, or None when the mode is
            off.

        Raises:
            ValueError: The file is not a valid setting.
            OSError: The file cannot be read.
        """
        ...

    def write(self, browser: str | None) -> None:
        """Replace the browser selection, or remove it.

        Args:
            browser: The selection, or None to turn off the mode.

        Raises:
            OSError: The file cannot be written.
        """
        ...


class LoginLedger(Protocol):
    """The record of the cookie requests and of a running refusal time."""

    @property
    def location(self) -> str:
        """The record file, for display."""
        ...

    def load(self) -> LoginState:
        """Read the record. An absent file is an empty record.

        Returns:
            The record.

        Raises:
            ValueError: The file is not a valid record.
            OSError: The file cannot be read.
        """
        ...

    def save(self, state: LoginState) -> None:
        """Replace the record.

        Args:
            state: The new record.

        Raises:
            OSError: The file cannot be written.
        """
        ...
