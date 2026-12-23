"""The ``profile`` command on the fixtures: output, cache, states and failures.

All profile fixtures use constructed accounts.
"""

import io
import json
import urllib.error
from email.message import Message

import pytest
from fakes import FIXTURES
from test_adapters import Response
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.adapters import embed
from instagram_axi.adapters.profile_page import UrllibProfile, parse_profile
from instagram_axi.application.profile import ProfilePorts
from instagram_axi.ports import DownloadError

USAGE = "instagram-axi profile <handle>"
DOCTOR = "Run `instagram-axi doctor` if you think that this result is incorrect"
MAP_POSTS = [
    {
        "shortcode": "FX_Post_063",
        "type": "carousel",
        "posted": "2026-11-13",
        "likes": 3937,
    },
    {
        "shortcode": "FX_Post_057",
        "type": "video",
        "posted": "2026-11-12",
        "likes": 4091,
    },
    {
        "shortcode": "FX_Post_037",
        "type": "video",
        "posted": "2026-11-12",
        "likes": 22820,
    },
    {
        "shortcode": "FX_Post_036",
        "type": "video",
        "posted": "2026-11-11",
        "likes": "hidden",
    },
    {
        "shortcode": "FX_Post_024",
        "type": "video",
        "posted": "2026-11-11",
        "likes": 19279,
    },
    {
        "shortcode": "FX_Post_025",
        "type": "image",
        "posted": "2026-11-11",
        "likes": 15795,
    },
]


def page_of(handle: str) -> tuple[int, str]:
    """Build the HTML of a profile embed page from its fixture."""
    path = FIXTURES / handle / "embed.json"
    if not path.exists():
        path = FIXTURES / "profiles" / f"{handle}.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    if "body" in record:
        return record["status"], record["body"]
    return record["status"], '"contextJSON":' + json.dumps(
        json.dumps(record["context"])
    )


class FakeProfile:
    """The ``ProfilePage`` port on the fixtures, with the real parser."""

    def __init__(self) -> None:
        """Start with no calls and no replaced pages."""
        self.calls: list[str] = []
        self.pages: dict[str, tuple[int, str]] = {}

    def context(self, handle):
        self.calls.append(handle)
        status, body = self.pages.get(handle) or page_of(handle)
        return parse_profile(status, body)


@pytest.fixture
def page(monkeypatch):
    fake = FakeProfile()
    monkeypatch.setattr(
        cli, "make_profile_ports", lambda: ProfilePorts(fake, cli.make_cache())
    )
    return fake


def invoke(capsys, *args):
    code = cli.run(list(args))
    captured = capsys.readouterr()
    assert captured.err == ""
    return code, decode(captured.out)


def test_a_public_profile_gives_the_counts_and_the_recent_posts(capsys, page):
    code, out = invoke(capsys, "profile", "fx_map")
    assert code == 0
    assert out == {
        "profile": {
            "handle": "fx_map",
            "name": "Map Society",
            "verified": True,
            "followers": 268149093,
            "posts": 32163,
            "biography": "none (a login is necessary)",
            "links": "none (a login is necessary)",
        },
        "recent": "6 of 32163 posts (6 is the limit)",
        "posts": MAP_POSTS,
        "help": [
            (
                "Run `instagram-axi post FX_Post_063` to see the type and the "
                "signals of the newest post"
            )
        ],
    }
    assert page.calls == ["fx_map"], "one request"


def test_a_second_call_reads_the_cache_and_makes_no_request(capsys, page, cache_dir):
    first = invoke(capsys, "profile", "fx_map")
    second = invoke(capsys, "profile", "@Fx_Map")
    assert first == second
    assert page.calls == ["fx_map"]
    kept = (cache_dir / "@fx_map" / "profile.json").read_text(encoding="utf-8")
    assert "http" not in kept, "the cache keeps no URL"


def test_the_cache_is_not_a_post_in_the_home_view(capsys, page):
    invoke(capsys, "profile", "fx_map")
    _, out = invoke(capsys)
    assert out["cached"] == 0


def test_a_private_profile_is_an_empty_state(capsys, page):
    code, out = invoke(capsys, "profile", "private.example")
    assert code == 0
    assert out["profile"]["followers"] == 412
    assert out["profile"]["posts"] == 57
    assert out["recent"] == "0 (the account is private)"
    assert out["posts"] == []
    assert "help" not in out


def test_an_account_without_posts(capsys, page):
    context = {"context": {"username": "empty", "posts_count": 0, "graphql_media": []}}
    page.pages["empty"] = (200, '"contextJSON":' + json.dumps(json.dumps(context)))
    _, out = invoke(capsys, "profile", "empty")
    assert out["recent"] == "0 of 0 posts (the account has no posts)"
    assert out["profile"]["followers"] == "unknown"
    assert out["profile"]["name"] == "unknown"


def test_an_unknown_handle_fails_and_writes_no_cache(capsys, page, cache_dir):
    code, out = invoke(capsys, "profile", "fx_map_not_real")
    assert (code, out) == (
        1,
        {
            "error": "no account has the handle 'fx_map_not_real'",
            "help": [DOCTOR],
        },
    )
    assert not (cache_dir / "@fx_map_not_real").exists()


@pytest.mark.parametrize(
    "status,body,message",
    [
        (404, "", "no account has the handle 'gone'"),
        (429, "", "Instagram limits the requests from this host; wait one hour"),
        (500, "", "cannot get the data of this profile"),
        (200, "<html>login</html>", "cannot get the data of this profile"),
        (200, '"contextJSON":"not json"', "cannot get the data of this profile"),
    ],
)
def test_page_failures(capsys, page, status, body, message):
    page.pages["gone"] = (status, body)
    code, out = invoke(capsys, "profile", "gone")
    assert (code, out) == (1, {"error": message, "help": [DOCTOR]})


@pytest.mark.parametrize(
    "value",
    [
        "fx_map",
        "@fx_map",
        "Fx_Map",
        "https://www.instagram.com/fx_map/",
        "instagram.com/fx_map",
    ],
)
def test_handle_forms(capsys, page, value):
    code, out = invoke(capsys, "profile", value)
    assert code == 0
    assert out["profile"]["handle"] == "fx_map"


@pytest.mark.parametrize(
    "value,message",
    [
        ("https://www.instagram.com/p/FX_Post_020/", "not an Instagram profile URL"),
        ("https://www.youtube.com/fx_map", "not an Instagram profile URL"),
        (
            "https://www.instagram.com/stories/fx_map/",
            "stories and highlights are not in the first version",
        ),
        ("bad-handle", "not a handle or a profile URL: 'bad-handle'"),
        ("a" * 31, f"not a handle or a profile URL: '{'a' * 31}'"),
    ],
)
def test_an_invalid_handle_is_a_usage_error(capsys, page, value, message):
    code, out = invoke(capsys, "profile", value)
    assert code == 2
    assert out["error"] == message
    assert out["usage"] == USAGE
    assert page.calls == []


def test_a_missing_handle(capsys, page):
    code, out = invoke(capsys, "profile")
    assert (code, out["error"]) == (2, "missing argument <handle>")


def test_a_profile_url_as_post_hints_profile(capsys):
    code, out = invoke(capsys, "post", "https://www.instagram.com/fx_map/")
    assert code == 2
    assert out["help"] == [
        "Run `instagram-axi profile fx_map` to see the creator and the recent posts",
        "Run `instagram-axi post --help` for the examples",
    ]


def test_a_cache_that_cannot_be_written(capsys, page, cache_dir):
    cache_dir.parent.mkdir()
    cache_dir.parent.chmod(0o500)
    try:
        code, out = invoke(capsys, "profile", "fx_map")
    finally:
        cache_dir.parent.chmod(0o700)
    assert code == 1
    assert out["error"].startswith("cannot write the cache directory")


def test_the_adapter_requests_the_profile_embed_page_without_a_cookie(monkeypatch):
    seen = []
    _, body = page_of("fx_map")

    def urlopen(request, timeout):
        seen.append(request)
        return Response(body.encode())

    monkeypatch.setattr(embed.urllib.request, "urlopen", urlopen)
    context = UrllibProfile().context("fx_map")
    assert context is not None
    assert context["username"] == "fx_map"
    assert seen[0].full_url == "https://www.instagram.com/fx_map/embed/"
    headers = {key.lower(): value for key, value in seen[0].header_items()}
    assert headers["sec-fetch-dest"] == "iframe"
    assert "cookie" not in headers


def test_the_adapter_reports_an_http_error_status(monkeypatch):
    error = urllib.error.HTTPError("u", 404, "Not Found", Message(), io.BytesIO())

    def urlopen(request, timeout):
        raise error

    monkeypatch.setattr(embed.urllib.request, "urlopen", urlopen)
    assert UrllibProfile().context("gone") is None


def test_no_network_names_the_sandbox(monkeypatch, capsys):
    def urlopen(request, timeout):
        raise urllib.error.URLError("no network")

    monkeypatch.setattr(embed.urllib.request, "urlopen", urlopen)
    with pytest.raises(DownloadError, match="network failure"):
        UrllibProfile().context("fx_map")
    code, out = invoke(capsys, "profile", "fx_map")
    assert code == 1
    assert out["error"] == "cannot reach Instagram"
    assert out["help"][0].startswith("If this session is in a sandbox")
