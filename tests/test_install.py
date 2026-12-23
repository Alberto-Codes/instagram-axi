"""`scripts/install` on a copied checkout, always below a temporary HOME."""

import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALL = ROOT / "scripts/install"
SKILL = "skills/instagram-axi/SKILL.md"


def run_install(script: Path, prefix: Path, *extra: str, env=None, cwd=None):
    return subprocess.run(
        [sys.executable, str(script), "--prefix", str(prefix), *extra],
        env=env,
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )


def copied_checkout(tmp_path: Path):
    """A copy of the sources, a prefix and an empty HOME; returns `install`."""
    source = tmp_path / "checkout"
    source.mkdir()
    shutil.copytree(
        ROOT / "src", source / "src", ignore=shutil.ignore_patterns("__pycache__")
    )
    (source / "scripts").mkdir()
    (source / "skills/instagram-axi").mkdir(parents=True)
    for name in ("pyproject.toml", "README.md", "LICENSE", "scripts/install", SKILL):
        shutil.copy2(ROOT / name, source / name)
    prefix = tmp_path / "user prefix"
    home = tmp_path / "home"
    home.mkdir()
    uv = shutil.which("uv")
    assert uv
    python_dir = subprocess.check_output([uv, "python", "dir"], text=True).strip()
    cache_dir = subprocess.check_output([uv, "cache", "dir"], text=True).strip()
    env = dict(
        os.environ,
        HOME=str(home),
        XDG_CONFIG_HOME=str(home / ".config"),
        XDG_DATA_HOME=str(home / ".local/share"),
        UV_PYTHON_INSTALL_DIR=python_dir,
        UV_CACHE_DIR=cache_dir,
        PYTHONDONTWRITEBYTECODE="1",
    )
    # Coverage of the copied checkout is not coverage of this source tree.
    for name in [key for key in env if key.startswith("COVERAGE")]:
        del env[name]

    def install(*extra: str):
        script = source / "scripts/install"
        return run_install(script, prefix, *extra, env=env, cwd=tmp_path)

    return source, prefix, home, install


def test_install_noop_update_uninstall_leave_home_unchanged(tmp_path):
    source, prefix, home, install = copied_checkout(tmp_path)
    result = install()
    assert result.returncode == 0, result.stdout + result.stderr
    assert "status: installed" in result.stdout
    assert "skills[0]:" in result.stdout  # no harness in this HOME
    binary = prefix / "bin/instagram-axi"
    version = tomllib.loads((source / "pyproject.toml").read_text())["project"][
        "version"
    ]
    assert (
        subprocess.check_output([str(binary), "--version"], text=True) == f"{version}\n"
    )

    result = install()
    assert result.returncode == 0, result.stdout + result.stderr
    assert "already installed (no-op)" in result.stdout

    # The installed wheel does not follow later source edits.
    project = source / "pyproject.toml"
    project.write_text(project.read_text().replace(f'"{version}"', '"99.0.0"', 1))
    assert (
        subprocess.check_output([str(binary), "--version"], text=True) == f"{version}\n"
    )
    result = install()
    assert "status: installed" in result.stdout, result.stdout + result.stderr
    assert subprocess.check_output([str(binary), "--version"], text=True) == "99.0.0\n"

    assert install("--uninstall").returncode == 0
    assert not binary.exists()
    assert install("--uninstall").returncode == 0
    assert list(home.iterdir()) == []


def test_install_links_the_skill_for_each_harness_in_use(tmp_path):
    source, _, home, install = copied_checkout(tmp_path)
    (home / ".claude").mkdir()
    foreign = home / ".agents/skills/instagram-axi"
    foreign.mkdir(parents=True)
    result = install()
    assert result.returncode == 0, result.stdout + result.stderr
    link = home / ".claude/skills/instagram-axi"
    assert link.is_symlink()
    assert link.resolve() == (source / "skills/instagram-axi").resolve()
    assert (link / "SKILL.md").read_text() == (ROOT / SKILL).read_text()
    assert f"{link},linked" in result.stdout
    assert f'{foreign},"kept, not a link"' in result.stdout
    assert not foreign.is_symlink()

    result = install()
    assert "already installed (no-op)" in result.stdout
    assert f"{link},unchanged" in result.stdout

    # A link to a different checkout is repaired without a new build.
    link.unlink()
    link.symlink_to(tmp_path)
    result = install()
    assert "status: skill linked" in result.stdout, result.stdout
    assert f"{link},repaired" in result.stdout
    assert link.resolve() == (source / "skills/instagram-axi").resolve()

    result = install("--uninstall")
    assert result.returncode == 0
    assert f"{link},removed" in result.stdout
    assert not link.is_symlink()
    assert foreign.is_dir()
    assert not (home / ".claude/settings.json").exists()


def test_install_refuses_foreign_launcher(tmp_path):
    binary = tmp_path / "bin/instagram-axi"
    binary.parent.mkdir()
    binary.write_text("unrelated")
    result = run_install(INSTALL, tmp_path)
    assert result.returncode == 1
    assert "not owned" in result.stdout
    assert binary.read_text() == "unrelated"


def test_install_rejects_relative_prefix(tmp_path):
    result = run_install(INSTALL, Path("relative"), cwd=tmp_path)
    assert result.returncode == 2 and "absolute" in result.stdout


def test_install_rejects_unknown_flag(tmp_path):
    result = run_install(INSTALL, tmp_path, "--force")
    assert result.returncode == 2
    assert "valid flags" in result.stdout


def test_install_help_names_the_skill_directories(tmp_path):
    result = run_install(INSTALL, tmp_path, "--help")
    assert result.returncode == 0
    assert "~/.claude/skills" in result.stdout
