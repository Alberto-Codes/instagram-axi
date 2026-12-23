"""`setup hooks` for each harness, always below a temporary HOME."""

import json
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.adapters.hooks import hook_command
from instagram_axi.application.hooks import (
    PLUGIN_MANAGED,
    opencode_plugin,
    session_start_update,
)
from instagram_axi.application.hooks import managed as is_managed
from instagram_axi.application.unhooks import session_start_removal
from instagram_axi.cli.commands import shown

CLAUDE = ".claude/settings.json"
CODEX = ".codex/hooks.json"
OPENCODE = ".config/opencode/plugins/axi-instagram-axi.js"
SETTINGS = {"claude": CLAUDE, "codex": CODEX}
DIRECTORIES = {"claude": ".claude", "codex": ".codex", "opencode": ".config/opencode"}
FILES = {**SETTINGS, "opencode": OPENCODE}
SCRIPT = Path(sys.executable).with_name("instagram-axi")


def launcher(directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "instagram-axi"
    path.write_text("#!/bin/sh\n")
    path.chmod(0o755)
    return path


@pytest.fixture
def bare_home(tmp_path, monkeypatch):
    """A fresh empty HOME, with the running binary on PATH as `instagram-axi`."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    monkeypatch.setattr(sys, "argv", [str(launcher(tmp_path / "bin"))])
    return home


@pytest.fixture
def home(bare_home):
    """A fresh HOME with the configuration directory of each harness."""
    for directory in DIRECTORIES.values():
        (bare_home / directory).mkdir(parents=True)
    return bare_home


def setup(capsys, *flags):
    code = cli.run(["setup", "hooks", *flags])
    captured = capsys.readouterr()
    assert captured.err == ""
    return code, decode(captured.out)


def statuses(out):
    return {row["harness"]: row["status"] for row in out["hooks"]}


def managed(path):
    groups = json.loads(path.read_text())["hooks"]["SessionStart"]
    return [h for g in groups for h in g["hooks"] if "instagram-axi" in h["command"]]


def snapshot(home):
    return {
        name: ((home / path).read_text(), (home / path).stat().st_mtime_ns)
        for name, path in FILES.items()
    }


def test_installs_each_harness_then_a_repeat_changes_nothing(home, capsys):
    code, out = setup(capsys)
    assert code == 0
    assert out["command"] == "instagram-axi"
    assert out["hooks"] == [
        {"harness": name, "path": f"~/{path}", "status": "installed"}
        for name, path in FILES.items()
    ]
    assert out["help"] == ["Run `instagram-axi` to see the output of the hook"]
    for path in SETTINGS.values():
        assert managed(home / path) == [
            {"type": "command", "command": "instagram-axi", "timeout": 10}
        ]
    plugin = (home / OPENCODE).read_text()
    assert PLUGIN_MANAGED in plugin and 'const argv = ["instagram-axi"];' in plugin
    before = snapshot(home)
    code, out = setup(capsys)
    assert code == 0
    assert set(statuses(out).values()) == {"unchanged"}
    assert snapshot(home) == before


def test_a_moved_binary_repairs_the_path_and_keeps_other_hooks(
    home, tmp_path, capsys, monkeypatch
):
    other = {"type": "command", "command": "gh-axi", "timeout": 10}
    for path in SETTINGS.values():
        settings = {"model": "x", "hooks": {"SessionStart": [{"hooks": [other]}]}}
        (home / path).write_text(json.dumps(settings))
    assert setup(capsys)[0] == 0
    moved = launcher(tmp_path / "elsewhere")  # not on PATH
    monkeypatch.setattr(sys, "argv", [str(moved)])
    code, out = setup(capsys)
    assert code == 0
    assert out["command"] == str(moved)
    assert statuses(out) == dict.fromkeys(FILES, "repaired")
    for path in SETTINGS.values():
        data = json.loads((home / path).read_text())
        assert data["model"] == "x"
        assert data["hooks"]["SessionStart"] == [
            {"hooks": [other]},
            {
                "matcher": "",
                "hooks": [{"type": "command", "command": str(moved), "timeout": 10}],
            },
        ]
    assert f'const argv = ["{moved}"];' in (home / OPENCODE).read_text()
    assert setup(capsys)[1]["hooks"][0]["status"] == "unchanged"


@pytest.mark.parametrize("linked", ["file", "directory"])
@pytest.mark.parametrize("harness", list(FILES))
def test_never_writes_through_a_symlink(home, tmp_path, capsys, harness, linked):
    path = home / FILES[harness]
    dotfiles = tmp_path / "dotfiles"
    dotfiles.mkdir()
    original = "// kept by a dotfiles repository\n"
    (dotfiles / path.name).write_text(original)
    path.parent.parent.mkdir(parents=True, exist_ok=True)
    path.parent.mkdir(exist_ok=True)
    if linked == "file":
        path.symlink_to(dotfiles / path.name)
    else:
        path.parent.rmdir()
        path.parent.symlink_to(dotfiles)
    code, out = setup(capsys)
    assert code == 1
    assert out["error"] == "1 of 3 files were not written"
    assert statuses(out)[harness] == "symlink"
    assert (dotfiles / path.name).read_text() == original
    assert out["manual"][0]["path"] == f"~/{FILES[harness]}"
    assert "instagram-axi" in out["manual"][0]["add"]
    assert out["help"] == [cli.SETUP_AGAIN]
    others = {name for name in FILES if name != harness}
    assert {statuses(out)[name] for name in others} == {"installed"}


def test_the_manual_text_for_a_settings_file_is_its_hook(home, tmp_path, capsys):
    (tmp_path / "real.json").write_text("{}")
    (home / CLAUDE).symlink_to(tmp_path / "real.json")
    _, out = setup(capsys)
    assert (
        json.loads(out["manual"][0]["add"])
        == session_start_update({}, "instagram-axi")[0]
    )


def test_invalid_settings_and_a_foreign_plugin_do_not_change(home, capsys):
    contents = {
        "claude": "{not json",
        "codex": '{"hooks": []}',
        "opencode": "// a plugin of a different tool\n",
    }
    for name, text in contents.items():
        (home / FILES[name]).parent.mkdir(exist_ok=True)
        (home / FILES[name]).write_text(text)
    code, out = setup(capsys)
    assert code == 1
    assert out["error"] == "3 of 3 files were not written"
    assert statuses(out) == {
        "claude": "invalid",
        "codex": "invalid",
        "opencode": "foreign",
    }
    assert "manual" not in out
    assert {n: (home / FILES[n]).read_text() for n in FILES} == contents


def test_an_unwritable_home_is_a_failure(home, capsys):
    (home / ".claude").rmdir()
    (home / ".claude").write_text("a file, not a directory")
    code, out = setup(capsys)
    assert code == 1
    assert out["error"].startswith("cannot write the harness files: ")
    assert out["help"] == [cli.SETUP_AGAIN]


def test_the_hook_command_is_the_name_only_when_path_finds_this_binary(
    tmp_path, monkeypatch
):
    this = launcher(tmp_path / "bin")
    other = launcher(tmp_path / "other")
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    assert hook_command(this) == "instagram-axi"
    assert hook_command(other) == str(other)
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert hook_command(this) == str(this)
    spaced = launcher(tmp_path / "a b")
    assert hook_command(spaced) == f"'{spaced}'"


def test_session_start_update_removes_a_duplicate_and_its_empty_group():
    hook = {"type": "command", "command": "instagram-axi", "timeout": 10}
    settings = {"hooks": {"SessionStart": [{"hooks": [hook]}, {"hooks": [hook]}]}}
    updated, status = session_start_update(settings, "instagram-axi")
    assert status == "repaired"
    assert updated["hooks"]["SessionStart"] == [{"hooks": [hook]}]
    same, status = session_start_update(updated, "instagram-axi")
    assert (same, status) == (updated, "unchanged") and same is updated


def test_session_start_update_keeps_groups_it_does_not_understand():
    settings = {"hooks": {"SessionStart": ["odd", {"matcher": "x"}, {"hooks": []}]}}
    updated, status = session_start_update(settings, "instagram-axi")
    assert status == "installed"
    assert updated["hooks"]["SessionStart"][:3] == [
        "odd",
        {"matcher": "x"},
        {"hooks": []},
    ]
    replaced, _ = session_start_update({"hooks": {"SessionStart": {}}}, "instagram-axi")
    assert len(replaced["hooks"]["SessionStart"]) == 1


def test_ordinary_commands_never_install_a_hook(home, capsys):
    for args in ([], ["--help"], ["setup", "hooks", "--help"], ["--bogus"]):
        cli.run(args)
    capsys.readouterr()
    assert not any((home / path).exists() for path in FILES.values())


def test_setup_hooks_has_its_own_help(home, capsys):
    code = cli.run(["setup", "hooks", "--help"])
    out = decode(capsys.readouterr().out)
    assert code == 0
    assert out["usage"] == "instagram-axi setup hooks [--uninstall]"
    assert out["examples"] == [
        "instagram-axi setup hooks",
        "instagram-axi setup hooks --uninstall",
        "instagram-axi",
    ]
    assert cli.run(["setup", "hooks", "--bogus"]) == 2
    assert decode(capsys.readouterr().out)["flags"] == ["--uninstall", "--help"]


def test_the_installed_hook_prints_the_compact_home_view_and_exits_0(tmp_path):
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    env = {"HOME": str(home), "PATH": str(SCRIPT.parent)}
    install = subprocess.run(
        [str(SCRIPT), "setup", "hooks"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert install.returncode == 0, install.stdout
    (hook,) = managed(home / CLAUDE)
    assert hook["command"] == "instagram-axi"
    result = subprocess.run(
        shlex.split(hook["command"]),
        env=env,
        cwd=home,
        capture_output=True,
        text=True,
        check=False,
    )
    assert (result.returncode, result.stderr) == (0, "")
    out = decode(result.stdout)
    assert set(out) == {"bin", "description", "commands", "cached", "posts", "help"}
    assert out["description"] == cli.DESCRIPTION
    assert "setup hooks" in out["commands"]
    assert (out["cached"], out["posts"]) == (0, [])
    assert out["help"] == shown(cli.HOME_HINTS)


def uninstall(capsys):
    return setup(capsys, "--uninstall")


def mode(path):
    return path.stat().st_mode & 0o777


def test_a_file_written_again_keeps_its_mode_and_a_new_file_is_private(
    home, capsys, monkeypatch, tmp_path
):
    secret = {"env": {"TOKEN": "x"}}
    (home / CLAUDE).write_text(json.dumps(secret))
    (home / CLAUDE).chmod(0o600)
    (home / CODEX).write_text("{}")
    (home / CODEX).chmod(0o640)
    assert setup(capsys)[0] == 0
    assert (mode(home / CLAUDE), mode(home / CODEX)) == (0o600, 0o640)
    assert mode(home / OPENCODE) == 0o600
    monkeypatch.setattr(sys, "argv", [str(launcher(tmp_path / "moved"))])
    assert set(statuses(setup(capsys)[1]).values()) == {"repaired"}
    assert (mode(home / CLAUDE), mode(home / CODEX)) == (0o600, 0o640)
    assert uninstall(capsys)[0] == 0
    assert json.loads((home / CLAUDE).read_text()) == secret
    assert mode(home / CLAUDE) == 0o600


@pytest.mark.parametrize(
    "command",
    ["echo instagram-axi find never", "instagram-axi find x never", "my-instagram-axi"],
)
def test_a_hook_of_the_user_that_contains_the_name_stays(home, capsys, command):
    user = {"type": "command", "command": command}
    before = {"hooks": {"SessionStart": [{"matcher": "", "hooks": [user]}]}}
    (home / CLAUDE).write_text(json.dumps(before, indent=2) + "\n")
    assert setup(capsys)[0] == 0
    groups = json.loads((home / CLAUDE).read_text())["hooks"]["SessionStart"]
    assert groups[0] == {"matcher": "", "hooks": [user]}
    assert [h for g in groups for h in g["hooks"] if is_managed(h)] == [
        {"type": "command", "command": "instagram-axi", "timeout": 10}
    ]
    assert statuses(uninstall(capsys)[1])["claude"] == "removed"
    assert json.loads((home / CLAUDE).read_text()) == before


def test_the_managed_hook_is_exactly_the_name_or_a_path_to_it():
    def hook(command):
        return {"type": "command", "command": command}

    assert is_managed(hook("instagram-axi"))
    assert is_managed(hook("/opt/bin/instagram-axi"))
    assert is_managed(hook("'/a b/instagram-axi'"))
    assert not is_managed(hook("echo instagram-axi"))
    assert not is_managed(hook("instagram-axi video x"))
    assert not is_managed(hook("/opt/instagram-axi/run"))
    assert not is_managed(hook("'unclosed instagram-axi"))
    assert not is_managed({"command": 1})
    assert not is_managed("instagram-axi")


def test_an_absent_harness_directory_is_not_created(bare_home, capsys):
    code, out = setup(capsys)
    assert code == 0
    assert set(statuses(out).values()) == {"not installed"}
    assert list(bare_home.iterdir()) == []
    (bare_home / ".codex").mkdir()
    code, out = setup(capsys)
    assert code == 0
    assert statuses(out) == {
        "claude": "not installed",
        "codex": "installed",
        "opencode": "not installed",
    }
    assert sorted(p.name for p in bare_home.rglob("*")) == [".codex", "hooks.json"]
    code, out = uninstall(capsys)
    assert code == 0
    assert statuses(out)["codex"] == "removed"
    assert list(bare_home.rglob("*")) == [bare_home / ".codex"]


def test_uninstall_restores_the_content_from_before_the_install(home, capsys):
    other = {"type": "command", "command": "gh-axi", "timeout": 10}
    before = {
        "model": "x",
        "hooks": {
            "SessionStart": [{"matcher": "", "hooks": [other]}],
            "Stop": [{"hooks": [other]}],
        },
    }
    (home / CLAUDE).write_text(json.dumps(before, indent=2) + "\n")
    original = (home / CLAUDE).read_text()
    (home / CODEX).write_text('{"model":"y"}')
    assert setup(capsys)[0] == 0
    code, out = uninstall(capsys)
    assert code == 0
    assert out["hooks"] == [
        {"harness": name, "path": f"~/{path}", "status": "removed"}
        for name, path in FILES.items()
    ]
    assert out["help"] == ["Run `instagram-axi setup hooks` to install the hook again"]
    assert "error" not in out and "manual" not in out
    assert (home / CLAUDE).read_text() == original
    assert json.loads((home / CODEX).read_text()) == {"model": "y"}
    assert not (home / OPENCODE).exists()
    assert (home / OPENCODE).parent.is_dir()
    code, out = uninstall(capsys)
    assert code == 0
    assert set(statuses(out).values()) == {"absent"}


def test_uninstall_deletes_a_settings_file_that_only_the_install_made(home, capsys):
    assert setup(capsys)[0] == 0
    assert uninstall(capsys)[0] == 0
    assert not any((home / path).exists() for path in FILES.values())
    assert all((home / d).is_dir() for d in DIRECTORIES.values())


@pytest.mark.parametrize("harness", list(FILES))
def test_a_symlink_stays_a_link_to_the_same_unchanged_file(
    home, tmp_path, capsys, harness
):
    path = home / FILES[harness]
    path.parent.mkdir(exist_ok=True)
    real = tmp_path / "dotfiles" / path.name
    real.parent.mkdir()
    if harness == "opencode":
        real.write_text(opencode_plugin("instagram-axi"))
    else:
        settings = session_start_update({"env": {"A": "1"}}, "instagram-axi")[0]
        real.write_text(json.dumps(settings))
    real.chmod(0o600)
    original = real.read_text()
    path.symlink_to(real)
    for flags in ((), ("--uninstall",)):
        code, out = setup(capsys, *flags)
        assert code == 1
        assert statuses(out)[harness] == "symlink"
        assert path.is_symlink() and path.readlink() == real
        assert (real.read_text(), mode(real)) == (original, 0o600)
    assert out["error"] == "1 of 3 files were not changed"
    assert list(out["manual"][0]) == ["path", "remove"]
    assert out["help"] == [cli.UNINSTALL_AGAIN]
    real.write_text("// no hook\n" if harness == "opencode" else "{}")
    status = statuses(uninstall(capsys)[1])[harness]
    assert status == ("foreign" if harness == "opencode" else "absent")


def test_uninstall_keeps_invalid_settings_and_a_foreign_plugin(home, capsys):
    contents = {
        "claude": "{not json",
        "codex": '{"hooks": []}',
        "opencode": "// a plugin of a different tool\n",
    }
    for name, text in contents.items():
        (home / FILES[name]).parent.mkdir(exist_ok=True)
        (home / FILES[name]).write_text(text)
    code, out = uninstall(capsys)
    assert code == 1
    assert out["error"] == "3 of 3 files were not changed"
    assert statuses(out) == {
        "claude": "invalid",
        "codex": "invalid",
        "opencode": "foreign",
    }
    assert out["help"] == [cli.UNINSTALL_AGAIN]
    assert {n: (home / FILES[n]).read_text() for n in FILES} == contents


def test_session_start_removal_keeps_what_it_does_not_manage():
    hook = {"type": "command", "command": "instagram-axi", "timeout": 10}
    user = {"type": "command", "command": "echo instagram-axi"}
    group = {"hooks": [user, hook]}
    groups = ["odd", {"matcher": "x"}, group]
    settings = {"hooks": {"SessionStart": groups}}
    updated, removed = session_start_removal(settings)
    assert removed == [hook]
    assert updated["hooks"]["SessionStart"] == [
        "odd",
        {"matcher": "x"},
        {"hooks": [user]},
    ]
    assert group["hooks"] == [user, hook]
    stop = {"hooks": {"Stop": []}}
    assert session_start_removal(stop) == (stop, [])
    kept = {"hooks": {"SessionStart": [{"hooks": [hook]}], "Stop": []}}
    assert session_start_removal(kept)[0] == stop
