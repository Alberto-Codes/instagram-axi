"""The cookie mode on the constructed fixtures: when cookies go, the stops, the limits.

The post ``FX_Post_023`` gives the constructed audience refusal without cookies
(``refusals/audience.json``) and the constructed post data with cookies
(``FX_Post_023/yt-dlp.cookies.json``). The fake downloader logs each run with
cookies as ``("cookies", <shortcode>)``. The clock is fake; the setting and the
record are the real file adapters below the temporary XDG directories.
"""

import json
import os

import pytest
from fakes import FakeClock, downloader_run
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.domain.hints import LOGIN_HINT, SETUP_LOGIN_HINT
from instagram_axi.domain.login import (
    DAILY_MAXIMUM,
    DAY,
    EXPIRED_NOTE,
    REFUSAL,
    LoginState,
    moment,
)
from instagram_axi.ports import ProgramRun

CODE = "FX_Post_023"
REEL = "FX_Post_001"
START = FakeClock.START
EXPIRED_RUN = ProgramRun(
    1,
    "",
    "WARNING: [Instagram] The provided Instagram account cookies are no longer valid\n"
    f"ERROR: [Instagram] {CODE}: This content isn't available to everyone: "
    "It can't be seen by certain audiences.",
)


def invoke(capsys, *args):
    code = cli.run(list(args))
    return code, decode(capsys.readouterr().out)


@pytest.fixture
def limited(ports):
    """The post with a limited audience, and an embed page without data."""
    ports.programs.runs[CODE] = downloader_run("audience")
    ports.embed.pages[CODE] = (200, "")
    return ports


@pytest.fixture
def selected(tmp_path, capsys):
    """Turn on the cookie mode with a profile directory, as the account owner does."""
    profile = tmp_path / "profile"
    profile.mkdir()
    browser = f"firefox:{profile}"
    code, _ = invoke(capsys, "setup", "login", browser)
    assert code == 0
    return browser


def record():
    return cli.make_ledger().load()


def cookie_runs(ports):
    return [entry for entry in ports.log if entry[0] == "cookies"]


def test_without_the_mode_no_command_sends_a_cookie(capsys, limited):
    code, out = invoke(capsys, "post", CODE)
    assert code == 1
    assert out["error"] == "this post needs a login"
    assert out["help"] == [SETUP_LOGIN_HINT.text, LOGIN_HINT.text]
    assert limited.programs.browsers == [None]
    assert not os.path.exists(cli.make_ledger().location)


def test_the_setting_sends_cookies_only_after_a_login_refusal(
    capsys, limited, selected, cache_dir
):
    assert invoke(capsys, "post", REEL)[0] == 0
    code, out = invoke(capsys, "post", CODE)
    assert code == 0
    assert limited.programs.browsers == [None, None, selected]
    assert limited.log[-5:] == [
        ("data", CODE),
        ("sleep", 4),
        ("cookies", CODE),
        ("sleep", 4),
        ("embed", CODE),
    ], "cookies only after the refusal, and no cookie to the embed page"
    assert limited.embed.calls == [REEL, CODE]
    assert out["signals"]["access"] == "login in use"
    assert (
        out["signals"]["comments"] == "0 of 37 loaded (Instagram gave no comment text)"
    )
    assert out["signals"]["items"] == "1 video, 1440x2560, 0:14"
    assert json.loads((cache_dir / CODE / "access.json").read_text()) == {"login": True}
    assert "cookies" not in (cache_dir / CODE / "info.json").read_text().lower()
    assert record().requests == (START,), "the request counts before it is made"


def test_a_cached_login_post_makes_no_request(capsys, limited, selected):
    invoke(capsys, "post", CODE)
    calls = len(limited.programs.calls)
    code, out = invoke(capsys, "text", CODE)
    assert code == 0
    assert out["comments"] == "0 of 37 total (Instagram gave no comment text)"
    assert len(limited.programs.calls) == calls
    assert len(record().requests) == 1


def test_a_public_post_keeps_the_access_state_no_login(capsys, ports, selected):
    code, out = invoke(capsys, "post", REEL)
    assert (code, out["signals"]["access"]) == (0, "no login")
    assert ports.programs.browsers == [None]


def test_the_flag_gives_the_selection_for_one_call(capsys, limited):
    code, out = invoke(capsys, "post", CODE, "--cookies-from-browser", "firefox")
    assert (code, out["signals"]["access"]) == (0, "login in use")
    assert limited.programs.browsers == [None, "firefox"]
    assert not os.path.exists(cli.make_setting().location)


def test_the_flag_wins_over_the_setting(capsys, limited, selected):
    invoke(capsys, "post", CODE, "--cookies-from-browser=chrome:Default")
    assert limited.programs.browsers == [None, "chrome:Default"]


def test_expired_cookies_give_a_definite_error_and_a_refusal_time(
    capsys, limited, selected, cache_dir
):
    limited.programs.cookie_runs[CODE] = EXPIRED_RUN
    code, out = invoke(capsys, "post", CODE)
    until = moment(START + 4 + REFUSAL)
    assert code == 1
    assert out == {
        "error": "the login of the selected browser gave no access to this post",
        "note": EXPIRED_NOTE,
        "access": "a cookie was sent; the cookie mode is on",
        "help": [
            (
                "Log in to Instagram again in the selected browser; the cookie "
                f"mode refuses cookie requests until {until}"
            )
        ],
    }
    assert len(cookie_runs(limited)) == 1, "no second try"
    assert not (cache_dir / CODE).exists()
    assert record().refused_until == START + 4 + REFUSAL
    code, out = invoke(capsys, "post", CODE)
    assert (code, out["error"]) == (1, "this post needs a login")
    assert out["note"] == (
        f"the cookie mode refuses cookie requests until {until}, after a login "
        "refusal with cookies"
    )
    assert out["help"] == [f"Run the command again after {until}"]
    assert out["access"] == (
        "no cookie sent; the cookie mode is on, but refused the cookie request"
    )
    assert len(cookie_runs(limited)) == 1, "no cookie request in the refusal time"


@pytest.mark.parametrize(
    ("stderr", "message"),
    [
        (
            "ERROR: [Instagram] x: Video info extraction failed: challenge_required",
            "Instagram asked the login of the browser for a check",
        ),
        (
            "ERROR: checkpoint_required",
            "Instagram asked the login of the browser for a check",
        ),
        (
            "ERROR: HTTP Error 429: Too Many Requests",
            "Instagram limits the requests of the login",
        ),
    ],
)
def test_a_challenge_or_a_rate_limit_starts_the_refusal_time(
    capsys, limited, selected, stderr, message
):
    limited.programs.cookie_runs[CODE] = ProgramRun(1, "", stderr)
    code, out = invoke(capsys, "post", CODE)
    assert (code, out["error"]) == (1, message)
    assert record().refused_until == START + 4 + REFUSAL
    assert len(cookie_runs(limited)) == 1


def test_the_refusal_time_ends(capsys, limited, selected):
    cli.make_ledger().save(LoginState((), START - 1, "a challenge or a checkpoint"))
    code, _ = invoke(capsys, "post", CODE)
    assert code == 0
    assert len(cookie_runs(limited)) == 1


def test_the_maximum_for_each_day_holds(capsys, limited, selected):
    made = tuple(START - DAY + 60 + n for n in range(DAILY_MAXIMUM))
    cli.make_ledger().save(LoginState(made))
    code, out = invoke(capsys, "post", CODE)
    assert (code, out["error"]) == (1, "this post needs a login")
    assert out["note"] == (
        f"the cookie mode made {DAILY_MAXIMUM} cookie requests in 24 hours, the "
        f"maximum; the next is possible at {moment(made[0] + DAY)}"
    )
    assert cookie_runs(limited) == []
    cli.make_ledger().save(LoginState(made[1:]))
    assert invoke(capsys, "post", CODE)[0] == 0
    assert len(record().requests) == DAILY_MAXIMUM


def test_unreadable_cookies_are_no_stop(capsys, limited, selected):
    limited.programs.cookie_runs[CODE] = ProgramRun(
        1, "", "ERROR: failed to load cookies"
    )
    code, out = invoke(capsys, "post", CODE)
    assert (code, out["error"]) == (
        1,
        "cannot read the cookies of the selected browser",
    )
    assert "setup login" in out["help"][0]
    assert record().refused_until == 0
    assert len(record().requests) == 1, "each try with cookies counts"


def test_a_removed_post_with_cookies_is_the_common_error(capsys, limited, selected):
    limited.programs.cookie_runs[CODE] = downloader_run("removed")
    code, out = invoke(capsys, "post", CODE)
    assert (code, out["error"]) == (1, "this post does not exist or was removed")
    assert record().refused_until == 0


def test_an_invalid_setting_stops_a_command_that_reads_a_post(capsys, ports):
    path = cli.make_setting().location
    os.makedirs(os.path.dirname(path))
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("[1]")
    code, out = invoke(capsys, "post", REEL)
    assert code == 1
    assert out["error"].startswith("cannot read the setting of the cookie mode ")
    assert ports.log == []


def test_an_invalid_record_sends_no_cookie(capsys, limited, selected):
    os.makedirs(os.path.dirname(cli.make_ledger().location))
    with open(cli.make_ledger().location, "w", encoding="utf-8") as handle:
        handle.write('{"requests": "x"}')
    code, out = invoke(capsys, "post", CODE)
    assert code == 1
    assert out["error"].startswith("cannot use the record of the cookie mode ")
    assert cookie_runs(limited) == []
