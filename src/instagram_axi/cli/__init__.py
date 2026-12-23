"""CLI composition root: argument validation, wiring and TOON rendering.

All command output, errors included, goes to stdout through ``adapters.toon``.
Progress and diagnostics go to stderr. Exit codes: 0 for success, 1 when a
command cannot complete (``domain.Failure``), 2 for incorrect usage.
``commands`` declares the flags and the operands of each command, and
``arguments`` validates a command line against it before any work. A hint
shows only when its command operates (``commands.shown``). ``_dispatch``
gives the ports to the view of the command: one module for each command;
``cli.cache`` has the views of ``cache`` and ``cache clear``. ``text`` and
``find`` use the post ports.
The ``make_*`` functions connect each adapter to its port, ``profile`` included;
tests replace them.
``doctor`` shares the program runner of its downloader, and gets the
installation adapter for the transcription program. ``slides`` gets the
media ports, and can raise ``Usage`` after the parse for an item out of range.
``transcribe`` gets the media ports and the transcription programs.
``frames`` gets the media ports and the video cutter, and can raise ``Usage`` after the parse
for an item out of range or an ``--at`` time after the end of the video.
``setup hooks`` gets no port; only it writes the harness files.
``setup login`` gets the setting of the cookie mode; only it writes it. The
commands that read a post get the cookie mode of ``login.selection``: the
``--cookies-from-browser`` flag, else the setting. ``doctor`` reads the
setting and the record of the cookie requests, and makes no request with them.

Attributes:
    __all__ (list[str]): The names that ``entry`` and the tests use.
"""

import os
from pathlib import Path

from instagram_axi._version import answer
from instagram_axi.adapters.cache import FileCache, cache_root
from instagram_axi.adapters.clock import SystemClock
from instagram_axi.adapters.cutter import FfmpegCutter
from instagram_axi.adapters.downloader import YtDlp
from instagram_axi.adapters.embed import UrllibEmbed
from instagram_axi.adapters.frames import FfmpegFrames
from instagram_axi.adapters.installation import LocalInstallation
from instagram_axi.adapters.login import (
    FileLedger,
    FileSetting,
    ledger_path,
    setting_path,
)
from instagram_axi.adapters.media import DownloadedMedia
from instagram_axi.adapters.profile_page import UrllibProfile
from instagram_axi.adapters.programs import LocalPrograms
from instagram_axi.adapters.toon import field, lines
from instagram_axi.adapters.transcriber import WhisperTranscriber
from instagram_axi.application.doctor import DoctorPorts
from instagram_axi.application.frames import FramesPorts
from instagram_axi.application.login import LoginPorts, LoginReport
from instagram_axi.application.media import MediaPorts
from instagram_axi.application.post import PostPorts
from instagram_axi.application.profile import ProfilePorts
from instagram_axi.application.transcribe import TranscribePorts
from instagram_axi.cli import (
    cache,
    doctor,
    find,
    frames,
    home,
    login,
    post,
    profile,
    setup,
    slides,
    text,
    transcribe,
)
from instagram_axi.cli.arguments import Invocation, Usage, parse
from instagram_axi.cli.commands import COMMANDS, DESCRIPTION, HOME_HINTS, Command, shown
from instagram_axi.cli.reference import report_usage, show_help
from instagram_axi.cli.setup import SETUP_AGAIN, UNINSTALL_AGAIN
from instagram_axi.domain.failures import Failure
from instagram_axi.ports import Cache, LoginLedger, LoginSetting

__all__ = [
    "COMMANDS",
    "DESCRIPTION",
    "HOME_HINTS",
    "SETUP_AGAIN",
    "UNINSTALL_AGAIN",
    "Command",
    "Invocation",
    "make_cache",
    "make_doctor_ports",
    "make_frames_ports",
    "make_ledger",
    "make_media_ports",
    "make_post_ports",
    "make_profile_ports",
    "make_setting",
    "make_transcribe_ports",
    "run",
]


def make_cache() -> Cache:
    """Connect the cache adapter to its port.

    Returns:
        The cache below ``$XDG_CACHE_HOME`` or ``~/.cache``.
    """
    return FileCache(cache_root(dict(os.environ), Path.home()))


def make_setting() -> LoginSetting:
    """Connect the setting adapter of the cookie mode to its port.

    Returns:
        The setting below ``$XDG_CONFIG_HOME`` or ``~/.config``.
    """
    return FileSetting(setting_path(dict(os.environ), Path.home()))


def make_ledger() -> LoginLedger:
    """Connect the record adapter of the cookie requests to its port.

    Returns:
        The record below ``$XDG_STATE_HOME`` or ``~/.local/state``.
    """
    return FileLedger(ledger_path(dict(os.environ), Path.home()))


def make_post_ports(login: LoginPorts | None = None) -> PostPorts:
    """Connect the adapters that get a post and keep it.

    Args:
        login: The cookie mode, or None when it is off.

    Returns:
        The downloader, the embed page, the cache and the clock of this host.
    """
    return PostPorts(
        YtDlp(LocalPrograms()), UrllibEmbed(), make_cache(), SystemClock(), login
    )


def make_doctor_ports() -> DoctorPorts:
    """Connect the adapters that ``doctor`` examines.

    Returns:
        The programs, the downloader, the cache, the installation and the
        setting and the record of the cookie mode of this host.
    """
    programs = LocalPrograms()
    report = LoginReport(make_setting(), make_ledger(), SystemClock())
    return DoctorPorts(
        programs, YtDlp(programs), make_cache(), LocalInstallation(), report
    )


def make_profile_ports() -> ProfilePorts:
    """Connect the adapters that get a profile and keep it.

    Returns:
        The profile embed page and the cache of this host.
    """
    return ProfilePorts(UrllibProfile(), make_cache())


def make_media_ports(login: LoginPorts | None = None) -> MediaPorts:
    """Connect the adapters that get the media files and cut images.

    Args:
        login: The cookie mode, or None when it is off.

    Returns:
        The post ports, the media source and the frame cutter of this host.
    """
    programs = LocalPrograms()
    return MediaPorts(
        make_post_ports(login), DownloadedMedia(programs), FfmpegCutter(programs)
    )


def make_transcribe_ports(login: LoginPorts | None = None) -> TranscribePorts:
    """Connect the adapters that get a video and make its transcript.

    Args:
        login: The cookie mode, or None when it is off.

    Returns:
        The media ports and the transcription programs of this host.
    """
    return TranscribePorts(make_media_ports(login), WhisperTranscriber(LocalPrograms()))


def make_frames_ports(login: LoginPorts | None = None) -> FramesPorts:
    """Connect the adapters of ``frames``.

    Args:
        login: The cookie mode, or None when it is off.

    Returns:
        The media ports and the video cutter of this host.
    """
    return FramesPorts(make_media_ports(login), FfmpegFrames(LocalPrograms()))


def _dispatch(invocation: Invocation) -> int:
    """Run one validated command with its ports.

    The ports are made only for the command that runs. ``cache`` and
    ``cache clear`` get only the cache, so they cannot contact the network.
    ``doctor`` gets the programs, the downloader and the cache.
    ``post``, ``text`` and ``find`` use the post ports. ``profile`` gets the
    profile embed page and the cache. ``slides`` gets the media ports.
    ``transcribe`` also gets the transcription programs, and ``frames``
    the video cutter. ``setup hooks`` installs the session hook, or
    removes it with ``--uninstall``. ``setup login`` turns the cookie mode
    on or off. The commands that read a post get the cookie mode.

    Args:
        invocation: The validated command line.

    Returns:
        The exit code.
    """

    def mode() -> LoginPorts | None:
        return login.selection(invocation, make_setting(), make_ledger())

    views = {
        "post": lambda: post.show(invocation, make_post_ports(mode())),
        "cache": lambda: cache.show(make_cache()),
        "cache clear": lambda: cache.show_clear(invocation, make_cache()),
        "doctor": lambda: doctor.show(make_doctor_ports()),
        "text": lambda: text.show(invocation, make_post_ports(mode())),
        "find": lambda: find.show(invocation, make_post_ports(mode())),
        "profile": lambda: profile.show(invocation, make_profile_ports()),
        "slides": lambda: slides.show(invocation, make_media_ports(mode())),
        "transcribe": lambda: transcribe.show(
            invocation, make_transcribe_ports(mode())
        ),
        "frames": lambda: frames.show(invocation, make_frames_ports(mode())),
        "setup hooks": lambda: setup.show(invocation),
        "setup login": lambda: login.show(invocation, make_setting()),
        "": lambda: home.show(make_cache()),
    }
    return views[invocation.name]()


def _report(exc: Failure) -> int:
    """Report a failure: the error, the note, the access facts and the hints.

    Only the hints whose command operates show.

    Args:
        exc: The failure.

    Returns:
        1.
    """
    field("error", str(exc))
    if exc.note:
        field("note", exc.note)
    if exc.access:
        field("access", exc.access)
    hints = shown(exc.help)
    if hints:
        lines("help", hints)
    return 1


def run(args: list[str]) -> int:
    """Validate the arguments into an invocation, then run one command.

    A ``Failure`` of the command is reported by ``_report``. A ``Usage``
    error of the command, for example an item out of range, is reported as
    incorrect usage.

    Args:
        args: CLI arguments without the executable name.

    Returns:
        0 for success, 1 when the command cannot complete, 2 for incorrect
        usage.
    """
    if answer(args):
        return 0
    try:
        invocation = parse(args)
    except Usage as exc:
        return report_usage(exc)
    if invocation.wants_help:
        show_help(invocation.name)
        return 0
    try:
        return _dispatch(invocation)
    except Usage as exc:
        return report_usage(exc)
    except Failure as exc:
        return _report(exc)
