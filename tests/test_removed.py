"""The removed answer and the cookie mode: one cookie request decides it.

Without cookies, the post ``FX_Post_023`` gives one of the three removed
answers of the constructed fixtures: ``refusals/removed.json`` (an empty media
response), ``refusals/not_found.json`` (HTTP 404) and
``refusals/unavailable.json`` (``not available``). With cookies it gives the
constructed post data, or ``refusals/not_found_cookies.json``. The fakes are the
fakes of ``test_login.py``.
"""

import os

import pytest
from fakes import FakeClock, downloader_run
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.domain.failures import (
    ACCESS_GONE,
    ACCESS_OFF,
    ACCESS_REFUSED,
    ACCESS_SENT,
    REMOVED_MESSAGE,
    UNKNOWN_MESSAGE,
)
from instagram_axi.domain.hints import (
    GONE_HINT,
    SETUP_LOGIN_HINT,
    UNKNOWN_DOCTOR_HINT,
)
from instagram_axi.domain.login import DAILY_MAXIMUM, DAY, LoginState, moment
from instagram_axi.ports import ProgramRun

CODE = "FX_Post_023"
START = FakeClock.START
ANSWERS = [
    ("removed", "an empty media response"),
    ("not_found", "HTTP 404"),
    ("unavailable", "the answer 'not available'"),
]
UNKNOWN = "the post was removed, or it needs a login"


def invoke(capsys, *args):
    code = cli.run(list(args))
    return code, decode(capsys.readouterr().out)


def record():
    return cli.make_ledger().load()


def cookie_runs(ports):
    return [entry for entry in ports.log if entry[0] == "cookies"]


@pytest.fixture
def gone(ports):
    """The post gives the empty media response without cookies."""
    ports.programs.runs[CODE] = downloader_run("removed")
    ports.embed.pages[CODE] = (200, "")
    return ports


@pytest.fixture
def selected(tmp_path, capsys):
    """Turn on the cookie mode with a profile directory, as the account owner does."""
    profile = tmp_path / "profile"
    profile.mkdir()
    browser = f"firefox:{profile}"
    assert invoke(capsys, "setup", "login", browser)[0] == 0
    return browser


@pytest.mark.parametrize(("fixture", "cause"), ANSWERS)
def test_without_the_mode_the_removed_answer_is_not_definite(
    capsys, gone, cache_dir, fixture, cause
):
    gone.programs.runs[CODE] = downloader_run(fixture)
    code, out = invoke(capsys, "post", CODE)
    assert code == 1
    assert out == {
        "error": UNKNOWN_MESSAGE,
        "note": f"Instagram gave {cause} without a login; {UNKNOWN}",
        "access": ACCESS_OFF,
        "help": [SETUP_LOGIN_HINT.text, UNKNOWN_DOCTOR_HINT.text],
    }
    assert "removed" not in out["error"]
    assert gone.programs.browsers == [None], "no cookie with the mode off"
    assert not os.path.exists(cli.make_ledger().location)
    assert not (cache_dir / CODE).exists()


@pytest.mark.parametrize(
    "args",
    [
        ("text", CODE),
        ("find", CODE, "word"),
        ("slides", CODE),
        ("frames", CODE),
        ("transcribe", CODE),
    ],
)
def test_each_command_that_reads_a_post_gives_the_same_error(capsys, gone, args):
    expected = invoke(capsys, "post", CODE)
    assert invoke(capsys, *args) == expected


@pytest.mark.parametrize(("fixture", "cause"), ANSWERS)
def test_with_the_mode_one_cookie_request_reads_the_post(
    capsys, gone, selected, cache_dir, fixture, cause
):
    gone.programs.runs[CODE] = downloader_run(fixture)
    code, out = invoke(capsys, "post", CODE)
    assert code == 0
    assert out["signals"]["access"] == "login in use"
    assert gone.log == [
        ("data", CODE),
        ("sleep", 4),
        ("cookies", CODE),
        ("sleep", 4),
        ("embed", CODE),
    ], "the pause, one cookie request, and no cookie to the embed page"
    assert gone.programs.browsers == [None, selected]
    assert record().requests == (START,), "one request in the record"
    assert (cache_dir / CODE / "access.json").exists()


def test_the_flag_also_makes_the_cookie_request(capsys, gone):
    code, out = invoke(capsys, "post", CODE, "--cookies-from-browser", "firefox")
    assert (code, out["signals"]["access"]) == (0, "login in use")
    assert gone.programs.browsers == [None, "firefox"]


@pytest.mark.parametrize(("fixture", "cause"), ANSWERS)
def test_the_same_answer_with_cookies_is_definite(
    capsys, gone, selected, cache_dir, fixture, cause
):
    gone.programs.runs[CODE] = downloader_run(fixture)
    gone.programs.cookie_runs[CODE] = downloader_run("not_found_cookies")
    code, out = invoke(capsys, "post", CODE)
    assert code == 1
    assert out == {
        "error": REMOVED_MESSAGE,
        "note": (
            f"without a login: {cause}; with the login of the selected browser: "
            "HTTP 404; the two answers agree"
        ),
        "access": ACCESS_GONE,
        "help": [GONE_HINT.text],
    }
    assert len(cookie_runs(gone)) == 1, "one cookie request, no second try"
    assert record().refused_until == 0, "a removed answer is no stop"
    assert len(record().requests) == 1
    assert not (cache_dir / CODE).exists(), "the cache keeps no removed answer"


def test_a_refusal_time_prevents_the_cookie_request(capsys, gone, selected):
    until = START + 3600
    cli.make_ledger().save(LoginState((), until, "a challenge or a checkpoint"))
    code, out = invoke(capsys, "post", CODE)
    assert code == 1
    assert out == {
        "error": UNKNOWN_MESSAGE,
        "note": (
            f"Instagram gave an empty media response without a login; {UNKNOWN}; "
            f"the cookie mode refuses cookie requests until {moment(until)}, after "
            "a challenge or a checkpoint"
        ),
        "access": ACCESS_REFUSED,
        "help": [
            f"Run the command again after {moment(until)}",
            UNKNOWN_DOCTOR_HINT.text,
        ],
    }
    assert cookie_runs(gone) == []


def test_a_full_day_prevents_the_cookie_request(capsys, gone, selected):
    made = tuple(START - DAY + 60 + n for n in range(DAILY_MAXIMUM))
    cli.make_ledger().save(LoginState(made))
    code, out = invoke(capsys, "post", CODE)
    assert (code, out["error"], out["access"]) == (1, UNKNOWN_MESSAGE, ACCESS_REFUSED)
    assert out["note"].endswith(
        f"the cookie mode made {DAILY_MAXIMUM} cookie requests in 24 hours, the "
        f"maximum; the next is possible at {moment(made[0] + DAY)}"
    )
    assert cookie_runs(gone) == []
    assert record().requests == made


def test_expired_cookies_with_a_removed_answer_are_a_stop(capsys, gone, selected):
    gone.programs.cookie_runs[CODE] = ProgramRun(
        1,
        "",
        "WARNING: [Instagram] The provided Instagram account cookies are no longer "
        "valid\n" + downloader_run("removed").stderr,
    )
    code, out = invoke(capsys, "post", CODE)
    assert code == 1
    assert (
        out["error"] == "the login of the selected browser gave no access to this post"
    )
    assert out["access"] == ACCESS_SENT
    assert record().refused_until > START, "the login refusal rule stays"
