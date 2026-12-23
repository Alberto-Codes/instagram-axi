"""Test-only ports that read tests/fixtures/ and count each request.

They never contact the network and never run the downloader. ``FakePrograms``
answers the real ``YtDlp`` adapter with the constructed output of a fixture, so
the tests run the real adapter. ``FakeEmbed`` builds an embed page from the
constructed ``contextJSON`` and the visible badge, and parses it with the real
``parse_page``.
"""

import json
import struct
from pathlib import Path

from instagram_axi.adapters.embed import parse_page
from instagram_axi.ports import ProgramRun

FIXTURES = Path(__file__).resolve().parent / "fixtures"
VERSION = "2026.10.26"


def jpeg(width: int, height: int) -> bytes:
    """Build the markers of a JPEG image: a header, a frame of the size, an end."""
    header = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00" + bytes(9)
    frame = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, height, width, 1) + bytes(3)
    return b"\xff\xd8" + header + frame + b"\xff\xd9"


def shortcode_of(url: str) -> str:
    return url.rstrip("/").split("/")[-1]


def downloader_run(name: str, cookies: bool = False) -> ProgramRun:
    """Give the constructed downloader run of a post or of a refusal fixture.

    With ``cookies``, the run is the recording with cookies,
    ``<shortcode>/yt-dlp.cookies.json``.
    """
    path = FIXTURES / name / ("yt-dlp.cookies.json" if cookies else "yt-dlp.json")
    if not path.exists():
        path = FIXTURES / "refusals" / f"{name}.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    data = record.get("data")
    stdout = json.dumps(data) if data is not None else ""
    return ProgramRun(record["exit_code"], stdout, record["stderr"])


def embed_page(name: str, duration: float | None = None) -> tuple[int, str]:
    """Build the HTML of an embed page from its fixture.

    A ``duration`` replaces the video duration of the fixture, for a test
    video of a different length.
    """
    record = json.loads((FIXTURES / name / "embed.json").read_text(encoding="utf-8"))
    context = record["context"]
    if duration is not None:
        context["gql_data"]["shortcode_media"]["video_duration"] = duration
    parts = ['<div class="UsernameText">', record["visible"]["username"], "</div>"]
    if record["visible"]["verified_badge"]:
        parts.append('<span aria-label="Verified"></span>')
    if context is None:
        parts.append('"contextJSON":null')
    else:
        parts.append('"contextJSON":' + json.dumps(json.dumps(context)))
    return record["status"], "".join(parts)


class FakePrograms:
    """The ``Programs`` port with constructed runs.

    Attributes:
        calls (list[tuple[str, ...]]): The argv of each run.
        runs (dict[str, ProgramRun | None]): Runs by shortcode that replace a
            fixture; None means that the program cannot start.
        cookie_runs (dict[str, ProgramRun | None]): The same for a run with
            ``--cookies-from-browser``.
        version (str): The output of ``--version``.
    """

    def __init__(self, log: list) -> None:
        """Start with no calls, no replaced runs and the minimum version."""
        self.calls: list[tuple[str, ...]] = []
        self.runs: dict[str, ProgramRun | None] = {}
        self.cookie_runs: dict[str, ProgramRun | None] = {}
        self.version = VERSION
        self.log = log

    def run(self, argv, timeout):
        self.calls.append(tuple(argv))
        if argv[-1] == "--version":
            return ProgramRun(0, self.version + "\n")
        code = shortcode_of(argv[-1])
        if "--cookies-from-browser" in argv:
            self.log.append(("cookies", code))
            if code in self.cookie_runs:
                return self.cookie_runs[code]
            return downloader_run(code, cookies=True)
        self.log.append(("data", code))
        if code in self.runs:
            return self.runs[code]
        return downloader_run(code)

    @property
    def requests(self) -> list[str]:
        return [shortcode_of(argv[-1]) for argv in self.calls if "-J" in argv]

    @property
    def browsers(self) -> list[str | None]:
        """The browser selection of each post data run, None without cookies."""
        found = []
        for argv in self.calls:
            if "-J" in argv:
                flag = "--cookies-from-browser"
                found.append(argv[argv.index(flag) + 1] if flag in argv else None)
        return found


class FakeEmbed:
    """The ``EmbedPage`` port with constructed pages.

    Attributes:
        calls (list[str]): The shortcode of each request.
        pages (dict[str, tuple[int, str]]): Pages by shortcode that replace a
            fixture.
    """

    def __init__(self, log: list) -> None:
        """Start with no calls and no replaced pages."""
        self.calls: list[str] = []
        self.pages: dict[str, tuple[int, str]] = {}
        self.log = log

    def fields(self, shortcode):
        self.calls.append(shortcode)
        self.log.append(("embed", shortcode))
        status, body = self.pages.get(shortcode) or embed_page(shortcode)
        return parse_page(status, body)


class FakeClock:
    """The ``Clock`` port that records each wait in the log and does not sleep.

    ``time`` is the fake time now; a wait moves it forward.
    """

    START = 1_794_600_000.0  # 2026-11-13 20:00 UTC

    def __init__(self, log: list, time: float = START) -> None:
        """Keep the shared log and the fake time."""
        self.log = log
        self.time = time

    def now(self):
        return self.time

    def sleep(self, seconds):
        self.log.append(("sleep", seconds))
        self.time += seconds
