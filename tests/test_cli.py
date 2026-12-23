"""The command line: home view, help, version, usage errors and failures."""

import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.domain import Failure
from instagram_axi.entry import main

ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
SCRIPT = Path(sys.executable).with_name("instagram-axi")
HOME_USAGE = "instagram-axi [--help] [--version]"


def invoke(capsys, *args):
    code = cli.run(list(args))
    captured = capsys.readouterr()
    assert captured.err == "", "these views write nothing to stderr"
    return code, decode(captured.out)


def console(*args):
    return subprocess.run(
        [str(SCRIPT), *args], capture_output=True, text=True, check=False
    )


def test_home_view_identifies_the_tool(capsys):
    code, out = invoke(capsys)
    assert code == 0
    assert out["description"] == cli.DESCRIPTION
    assert out["bin"]
    assert out["commands"] == [
        "post",
        "cache",
        "cache clear",
        "doctor",
        "text",
        "find",
        "profile",
        "slides",
        "transcribe",
        "frames",
        "setup hooks",
        "setup login",
    ]
    assert out["cached"] == 0
    assert out["posts"] == []
    assert out["help"] == [
        "Run `instagram-axi post <post>` to see the type and the signals of a post",
        "Run `instagram-axi --help` to see the flags and the examples",
    ]


def test_home_view_collapses_the_home_directory(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(sys, "argv", [str(tmp_path / ".local/bin/instagram-axi")])
    _, out = invoke(capsys)
    assert out["bin"] == "~/.local/bin/instagram-axi"


def test_home_view_keeps_a_path_outside_home(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setattr(sys, "argv", [str(tmp_path / "bin/instagram-axi")])
    _, out = invoke(capsys)
    assert out["bin"] == str(tmp_path / "bin/instagram-axi")


@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_help_is_a_concise_reference(capsys, flag):
    code, out = invoke(capsys, flag)
    assert code == 0
    assert out["usage"] == HOME_USAGE
    assert [row["flag"] for row in out["flags"]] == ["--version", "--help"]
    assert out["commands"] == [
        "post",
        "cache",
        "cache clear",
        "doctor",
        "text",
        "find",
        "profile",
        "slides",
        "transcribe",
        "frames",
        "setup hooks",
        "setup login",
    ]
    assert 2 <= len(out["examples"]) <= 3


def test_help_examples_name_only_operating_invocations(capsys):
    _, out = invoke(capsys, "--help")
    for example in out["examples"]:
        args = example.split()[1:]
        assert cli.run(args) == 0
    capsys.readouterr()


@pytest.mark.parametrize("flag", ["--version", "-v", "-V"])
def test_version_prints_only_the_version(capsys, flag):
    assert cli.run([flag]) == 0
    assert capsys.readouterr().out == f"{VERSION}\n"


@pytest.mark.parametrize(
    "args,message",
    [
        (["--bogus"], "unknown flag --bogus for `instagram-axi`"),
        (["--bogus=1"], "unknown flag --bogus for `instagram-axi`"),
        (["--help", "-x"], "unknown flag -x for `instagram-axi`"),
        (["--version", "--help"], "--version must be used alone"),
        (["--help", "-v"], "-v must be used alone"),
        (["--help=yes"], "--help takes no value"),
    ],
)
def test_unknown_or_misused_flags_list_the_valid_flags(capsys, args, message):
    code, out = invoke(capsys, *args)
    assert code == 2
    assert out["error"] == message
    assert out["usage"] == HOME_USAGE
    assert out["flags"] == ["--version", "--help"]
    assert out["help"] == ["Run `instagram-axi --help` for the examples"]


def test_an_unexpected_argument_is_a_usage_error(capsys):
    code, out = invoke(capsys, "--help", "extra")
    assert (code, out["error"]) == (2, "unexpected argument 'extra'")


def test_unknown_command_is_a_usage_error(capsys):
    code, out = invoke(capsys, "posts", "C0ffee")
    assert code == 2
    assert out["error"] == "unknown command 'posts'"
    assert out["commands"] == [
        "post",
        "cache",
        "cache clear",
        "doctor",
        "text",
        "find",
        "profile",
        "slides",
        "transcribe",
        "frames",
        "setup hooks",
        "setup login",
    ]
    assert out["help"] == [
        "Run `instagram-axi --help` to see the flags and the examples"
    ]


DEMO = cli.Command(
    "instagram-axi demo [--full]",
    "A later command",
    (("--full", "show everything"),),
    ("instagram-axi demo", "instagram-axi demo --full"),
)


def test_a_later_command_gets_its_own_help(monkeypatch, capsys):
    monkeypatch.setitem(cli.COMMANDS, "demo", DEMO)
    code, out = invoke(capsys, "demo", "--help")
    assert code == 0
    assert out == {
        "description": "A later command",
        "usage": "instagram-axi demo [--full]",
        "flags": [
            {"flag": "--full", "detail": "show everything"},
            {"flag": "--help", "detail": "show this reference (also -h)"},
        ],
        "examples": ["instagram-axi demo", "instagram-axi demo --full"],
    }


def test_a_later_command_lists_its_own_flags(monkeypatch, capsys):
    monkeypatch.setitem(cli.COMMANDS, "demo", DEMO)
    code, out = invoke(capsys, "demo", "--bogus")
    assert code == 2
    assert out["error"] == "unknown flag --bogus for `instagram-axi demo`"
    assert out["flags"] == ["--full", "--help"]
    assert out["help"] == ["Run `instagram-axi demo --help` for the examples"]


@pytest.mark.parametrize(
    "args,message",
    [
        (["demo", "extra"], "unexpected argument 'extra'"),
        (["demo", "--full=yes"], "--full takes no value"),
    ],
)
def test_a_later_command_validates_its_switches(monkeypatch, capsys, args, message):
    monkeypatch.setitem(cli.COMMANDS, "demo", DEMO)
    code, out = invoke(capsys, *args)
    assert (code, out["error"]) == (2, message)
    assert out["usage"] == "instagram-axi demo [--full]"


def test_a_two_word_command_receives_its_switches(monkeypatch):
    monkeypatch.setitem(cli.COMMANDS, "demo all", DEMO)
    seen = []
    monkeypatch.setattr(cli, "_dispatch", lambda inv: seen.append(inv) or 0)
    assert cli.run(["demo", "all", "--full"]) == 0
    assert seen == [cli.Invocation("demo all", frozenset({"--full"}))]


def test_the_first_word_of_a_two_word_command_is_not_a_command(monkeypatch, capsys):
    monkeypatch.setitem(cli.COMMANDS, "demo all", DEMO)
    code, out = invoke(capsys, "demo")
    assert (code, out["error"]) == (2, "unknown command 'demo'")
    assert out["commands"] == [
        "post",
        "cache",
        "cache clear",
        "doctor",
        "text",
        "find",
        "profile",
        "slides",
        "transcribe",
        "frames",
        "setup hooks",
        "setup login",
        "demo all",
    ]


def test_a_failure_is_structured_on_stdout_with_exit_1(monkeypatch, capsys):
    def fail(invocation):
        raise Failure("this post is private", ("Run `instagram-axi --help`",), "a note")

    monkeypatch.setattr(cli, "_dispatch", fail)
    code, out = invoke(capsys)
    assert code == 1
    assert out == {
        "error": "this post is private",
        "note": "a note",
        "help": ["Run `instagram-axi --help`"],
    }


def test_a_failure_without_hints_prints_only_the_error(monkeypatch, capsys):
    def fail(invocation):
        raise Failure("no hint")

    monkeypatch.setattr(cli, "_dispatch", fail)
    code, out = invoke(capsys)
    assert (code, out) == (1, {"error": "no hint"})


def test_console_script_rejects_an_unknown_flag():
    result = console("--bogus")
    assert result.returncode == 2
    assert result.stderr == ""
    assert decode(result.stdout)["flags"] == ["--version", "--help"]


def test_console_script_version_flags_print_one_identical_line():
    outputs = [console(flag) for flag in ("-v", "-V", "--version")]
    assert {r.returncode for r in outputs} == {0}
    assert {r.stdout for r in outputs} == {f"{VERSION}\n"}


def test_console_script_home_view():
    result = console()
    assert result.returncode == 0
    assert decode(result.stdout)["bin"].endswith("instagram-axi")


def test_version_fast_path_does_not_import_the_commands():
    probe = (
        "import sys; sys.argv = ['instagram-axi', '--version'];"
        "from instagram_axi.entry import main; code = main();"
        "print(code, 'instagram_axi.cli' in sys.modules)"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe], capture_output=True, text=True, check=True
    )
    assert result.stdout == f"{VERSION}\n0 False\n"


def test_entry_runs_the_cli_for_other_arguments(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["instagram-axi", "--bogus"])
    assert main() == 2
    assert decode(capsys.readouterr().out)["error"].startswith("unknown flag")
