"""The adapters without the network: programs, downloader, embed page, cache."""

import io
import sys
import urllib.error
from email.message import Message
from pathlib import Path

import pytest
from fakes import embed_page

from instagram_axi.adapters import embed
from instagram_axi.adapters.cache import FileCache, cache_root
from instagram_axi.adapters.clock import SystemClock
from instagram_axi.adapters.downloader import YtDlp, last_error, version_ok
from instagram_axi.adapters.programs import LocalPrograms
from instagram_axi.ports import DownloadError, ProgramRun


def test_local_programs_runs_a_program_and_collects_its_output():
    done = LocalPrograms().run(
        (
            sys.executable,
            "-c",
            "import sys; print('out'); print('err', file=sys.stderr)",
        ),
        30,
    )
    assert done is not None
    assert (done.code, done.stdout, done.stderr) == (0, "out\n", "err\n")


def test_local_programs_reports_an_absent_program_and_a_timeout():
    assert LocalPrograms().run(("no-such-program-instagram-axi",), 5) is None
    done = LocalPrograms().run(
        (sys.executable, "-c", "import time; time.sleep(5)"), 0.2
    )
    assert done is not None
    assert done.timed_out


def test_local_programs_reports_a_program_that_cannot_start(tmp_path, monkeypatch):
    script = tmp_path / "broken"
    script.write_text("#!/no/such/interpreter\n")
    script.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert LocalPrograms().run(("broken",), 5) is None


def test_the_system_clock_waits():
    SystemClock().sleep(0)


@pytest.mark.parametrize(
    "text,ok",
    [("2026.10.26\n", True), ("2027.01.02", True), ("2026.10.25", False), ("", False)],
)
def test_the_minimum_downloader_version(text, ok):
    assert version_ok(text) is ok


def test_the_last_error_line_is_the_message():
    assert last_error("WARNING: a\nERROR: b\nERROR: c\n") == "ERROR: c"
    assert last_error("only a warning\n\n") == "only a warning"
    assert last_error("") == "the downloader failed without a message"


def test_empty_downloader_output_is_a_failure():
    class Empty:
        def run(self, argv, timeout):
            out = "2026.10.26" if argv[-1] == "--version" else ""
            return ProgramRun(0, out, "ERROR: nothing")

    with pytest.raises(DownloadError, match="nothing"):
        YtDlp(Empty()).post_data("FX_Post_020")


class Response:
    """A successful HTTP response with a fixed body."""

    status = 200

    def __init__(self, body: bytes) -> None:
        """Keep the body."""
        self.body = body

    def read(self) -> bytes:
        """Give the body."""
        return self.body

    def __enter__(self):
        """Give the response itself, as urlopen does."""
        return self

    def __exit__(self, *exc):
        """Do not suppress an error."""
        return False


def test_the_embed_request_sends_iframe_headers_and_no_cookie(monkeypatch):
    seen = []
    _, body = embed_page("FX_Post_001")

    def urlopen(request, timeout):
        seen.append(request)
        return Response(body.encode())

    monkeypatch.setattr(embed.urllib.request, "urlopen", urlopen)
    fields = embed.UrllibEmbed().fields("FX_Post_001")
    assert fields is not None
    assert fields["views"] == 2136457
    request = seen[0]
    assert request.full_url == (
        "https://www.instagram.com/p/FX_Post_001/embed/captioned/"
    )
    headers = {key.lower(): value for key, value in request.header_items()}
    assert headers["sec-fetch-dest"] == "iframe"
    assert headers["sec-fetch-mode"] == "navigate"
    assert headers["sec-fetch-site"] == "cross-site"
    assert "cookie" not in headers


def _raise(error):
    def urlopen(request, timeout):
        raise error

    return urlopen


def test_the_embed_request_stops_at_a_rate_limit(monkeypatch):
    error = urllib.error.HTTPError("u", 429, "Too Many", Message(), io.BytesIO())
    monkeypatch.setattr(embed.urllib.request, "urlopen", _raise(error))
    with pytest.raises(DownloadError, match="429"):
        embed.UrllibEmbed().fields("FX_Post_001")


@pytest.mark.parametrize(
    "error",
    [
        urllib.error.HTTPError("u", 404, "Not Found", Message(), io.BytesIO()),
        urllib.error.URLError("no network"),
        TimeoutError("timed out"),
    ],
)
def test_other_embed_failures_give_no_data(monkeypatch, error):
    monkeypatch.setattr(embed.urllib.request, "urlopen", _raise(error))
    assert embed.UrllibEmbed().fields("FX_Post_001") is None


@pytest.mark.parametrize(
    "body",
    [
        '{"pageID":"httpErrorPage"}',
        "<html>no post</html>",
        '<div class="UsernameText">a</div>"contextJSON":"not json"',
    ],
)
def test_pages_without_post_data(body):
    fields = embed.parse_page(200, body)
    assert fields is None or fields == {"version": 1, "verified": False}


def test_an_image_page_keeps_only_the_badge():
    status, body = embed_page("FX_Post_020")
    assert embed.parse_page(status, body) == {"version": 1, "verified": True}


def test_cache_root_uses_an_absolute_xdg_cache_home(tmp_path):
    assert cache_root({"XDG_CACHE_HOME": str(tmp_path)}, Path("/h")) == (
        tmp_path / "instagram-axi"
    )
    assert cache_root({"XDG_CACHE_HOME": "relative"}, Path("/h")) == Path(
        "/h/.cache/instagram-axi"
    )
    assert cache_root({}, Path("/h")) == Path("/h/.cache/instagram-axi")


def test_the_file_cache_writes_reads_and_lists(tmp_path):
    cache = FileCache(tmp_path / "c")
    assert cache.root == str(tmp_path / "c")
    assert cache.entries() == []
    assert cache.read("FX_Post_020", "info.json") is None
    cache.write("FX_Post_020", "info.json", b"{}")
    assert cache.read("FX_Post_020", "info.json") == b"{}"
    [entry] = cache.entries()
    assert (entry.shortcode, entry.bytes) == ("FX_Post_020", 2)
    assert list((tmp_path / "c" / "FX_Post_020").iterdir()) == [
        tmp_path / "c" / "FX_Post_020" / "info.json"
    ], "no partial file stays"
