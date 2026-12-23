"""The ``<post>`` argument and the usage errors of ``post``, before any request."""

import pytest
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.cli.commands import LOGIN_FLAG

USAGE = "instagram-axi post <post>"


def invoke(capsys, *args):
    code = cli.run(list(args))
    return code, decode(capsys.readouterr().out)


@pytest.mark.parametrize(
    "value,expected",
    [
        ("FX_Post_001", "FX_Post_001"),
        ("https://www.instagram.com/p/FX_Post_020/", "FX_Post_020"),
        ("https://www.instagram.com/reel/FX_Post_001/", "FX_Post_001"),
        ("https://www.instagram.com/reels/FX_Post_001", "FX_Post_001"),
        ("https://www.instagram.com/tv/FX_Post_001/", "FX_Post_001"),
        ("instagram.com/p/FX_Post_020", "FX_Post_020"),
        ("http://m.instagram.com/p/FX_Post_020/", "FX_Post_020"),
        ("https://www.instagram.com/p/FX_Post_017/?img_index=3", "FX_Post_017"),
        ("https://www.instagram.com/reel/FX_Post_001/?igsh=abc", "FX_Post_001"),
        ("https://www.instagram.com/fx_map/p/FX_Post_020/", "FX_Post_020"),
        ("-AbCdEfGhIjK", "-AbCdEfGhIjK"),
    ],
)
def test_each_valid_form_gives_the_shortcode(monkeypatch, value, expected):
    seen = []
    monkeypatch.setattr(cli, "_dispatch", lambda inv: seen.append(inv) or 0)
    assert cli.run(["post", value]) == 0
    assert seen[0].arguments == (expected,)


def test_the_end_of_flags_marker_is_not_needed_for_a_dash_shortcode(monkeypatch):
    seen = []
    monkeypatch.setattr(cli, "_dispatch", lambda inv: seen.append(inv) or 0)
    assert cli.run(["post", "-AbCdEfGhIjK"]) == 0
    assert seen[0].flags == frozenset()


@pytest.mark.parametrize(
    "value,message",
    [
        (
            "https://www.instagram.com/stories/fx_map/123/",
            "stories and highlights are not in the first version",
        ),
        (
            "https://www.instagram.com/stories/highlights/123/",
            "stories and highlights are not in the first version",
        ),
        ("https://www.instagram.com/fx_map/", "this is a profile URL, not a post URL"),
        ("https://www.youtube.com/watch?v=abc", "not an Instagram post URL"),
        ("https://www.instagram.com/explore/tags/a/", "not an Instagram post URL"),
        ("https://www.instagram.com/p/bad*code/", "not a shortcode: 'bad*code'"),
        ("not a shortcode", "not a post URL or a shortcode: 'not a shortcode'"),
    ],
)
def test_an_invalid_post_is_a_usage_error(capsys, ports, value, message):
    code, out = invoke(capsys, "post", value)
    assert code == 2
    assert out["error"] == message
    assert out["usage"] == USAGE
    assert out["flags"] == ["--cookies-from-browser", "--help"]
    assert ports.log == [], "no request before the arguments are valid"


def test_the_contract_unknown_flag_example(capsys):
    code, out = invoke(capsys, "post", "--ful")
    assert code == 2
    assert out == {
        "error": "unknown flag --ful for `instagram-axi post`",
        "usage": USAGE,
        "flags": ["--cookies-from-browser", "--help"],
        "help": ["Run `instagram-axi post --help` for the examples"],
    }


@pytest.mark.parametrize(
    "args,message",
    [
        (["post"], "missing argument <post>"),
        (["post", "FX_Post_020", "FX_Post_001"], "unexpected argument 'FX_Post_001'"),
        (["post", "-x"], "unknown flag -x for `instagram-axi post`"),
        (["post", "FX_Post_020", "--version"], "--version must be used alone"),
    ],
)
def test_post_usage_errors(capsys, args, message):
    code, out = invoke(capsys, *args)
    assert (code, out["error"]) == (2, message)


@pytest.mark.parametrize("args", [["post", "--help"], ["post", "FX_Post_020", "-h"]])
def test_post_help(capsys, args):
    code, out = invoke(capsys, *args)
    assert code == 0
    assert out["usage"] == USAGE
    assert out["flags"] == [
        {"flag": "--cookies-from-browser <browser>", "detail": LOGIN_FLAG[1]},
        {"flag": "--help", "detail": "show this reference (also -h)"},
    ]
    assert 2 <= len(out["examples"]) <= 3
    assert "commands" not in out
