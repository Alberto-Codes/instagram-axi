"""The generated skill: its content, and the stale check of the generator."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

from instagram_axi import cli
from instagram_axi.cli.commands import names, shown
from instagram_axi.skill import JUDGMENT, RISK, skill

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "scripts/generate-skill"
COMMITTED = ROOT / "skills/instagram-axi/SKILL.md"


def generate(checkout: Path, *args: str) -> subprocess.CompletedProcess:
    script = checkout / "scripts/generate-skill"
    script.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(GENERATOR, script)
    return subprocess.run(
        [sys.executable, str(script), *args],
        text=True,
        capture_output=True,
        check=False,
    )


def test_committed_skill_is_current():
    assert COMMITTED.read_text() == skill()


def test_frontmatter_names_the_skill_and_its_triggers():
    text = skill()
    head, _, _ = text.removeprefix("---\n").partition("\n---\n")
    fields = dict(line.split(": ", 1) for line in head.splitlines())
    assert fields["name"] == "instagram-axi"
    for trigger in ("Instagram link", "shortcode", "Instagram post", "Reel", "who"):
        assert trigger in fields["description"]
    assert ": " not in fields["description"]  # a plain YAML scalar


def test_skill_repeats_the_help_of_each_command():
    text = skill()
    for name in names():
        command = cli.COMMANDS[name]
        assert f"### `instagram-axi {name}`" in text
        assert command.usage in text
        assert command.description in text
        for flag, detail in command.flags:
            assert f"| `{flag}` | {detail} |" in text
        for example in command.examples:
            assert example in text
    for hint in shown(cli.HOME_HINTS):
        assert hint in text


def test_a_registered_command_appears_without_a_change_to_the_generator(
    monkeypatch,
):
    later = cli.Command(
        "instagram-axi later <post>",
        "A new command",
        (("--item <n>", "the video item"),),
        ("instagram-axi later FX_Post_001",),
        ("<post>",),
    )
    assert "### `instagram-axi later`" not in skill()
    monkeypatch.setitem(cli.COMMANDS, "later", later)
    text = skill()
    assert "### `instagram-axi later`" in text
    assert "| `--item <n>` | the video item |" in text


def test_skill_names_only_commands_that_operate():
    text = skill()
    named = set(re.findall(r"instagram-axi ([a-z]+)", text))
    words = {word for name in names() for word in name.split()}
    assert named <= words


def test_the_generated_skill_tells_that_transcribed_names_can_be_incorrect():
    text = " ".join(skill().split())
    assert "Transcribed names can be incorrect" in text
    assert "Use the spelling of the caption" in text
    assert "When `find` gives 0 hits in the transcript for a name" in text
    assert "try how the name sounds" in text


def test_the_generated_skill_tells_how_to_say_each_removed_state():
    text = " ".join(skill().split())
    assert "`Instagram gave no data for this post without a login`" in text
    assert "cannot tell if the post was removed or needs a login" in text
    assert "Never say that the post was deleted" in text
    assert "`this post does not exist or was removed`" in text
    assert "You can say that the post is gone" in text


def test_skill_teaches_the_order_and_the_risk_rules():
    text = "".join(JUDGMENT)
    for step in (
        "instagram-axi post <post>",
        "instagram-axi slides <post> --item N",
        "instagram-axi transcribe <post>",
        "instagram-axi profile <handle>",
        "only if you can read images, run\n  `instagram-axi frames <post>` first",
        "instagram-axi frames <post> --at <time>",
        "instagram-axi doctor",
        "Stop at the first output",
    ):
        assert step in text
    for rule in ("one post at a time", "bulk reads", "no cookies", "Never write"):
        assert rule in RISK
    assert "cache is used first" in RISK


def test_check_passes_for_a_current_skill(tmp_path):
    (tmp_path / "skills/instagram-axi").mkdir(parents=True)
    (tmp_path / "skills/instagram-axi/SKILL.md").write_text(skill())
    result = generate(tmp_path, "--check")
    assert result.returncode == 0, result.stderr


def test_check_fails_for_a_stale_or_absent_skill(tmp_path):
    result = generate(tmp_path, "--check")
    assert result.returncode == 1
    assert "the skill is stale" in result.stderr
    (tmp_path / "skills/instagram-axi").mkdir(parents=True)
    (tmp_path / "skills/instagram-axi/SKILL.md").write_text(skill() + "edit\n")
    result = generate(tmp_path, "--check")
    assert result.returncode == 1
    assert "the skill is stale" in result.stderr


def test_generator_writes_the_skill_and_rejects_other_arguments(tmp_path):
    assert generate(tmp_path).returncode == 0
    assert (tmp_path / "skills/instagram-axi/SKILL.md").read_text() == skill()
    result = generate(tmp_path, "--bogus")
    assert result.returncode == 1
    assert "usage: scripts/generate-skill [--check]" in result.stderr
