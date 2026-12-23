"""The installation adapter on fake environments and fake model caches.

Each test builds the files in a temporary directory. No program runs, and no
test reads the real home directory.
"""

from pathlib import Path

import pytest

from instagram_axi.adapters.installation import (
    LocalInstallation,
    hub_cache,
    model_present,
    package_version,
)

PACKAGE = "whisper-ctranslate2"
REPOSITORY = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
METADATA = "Metadata-Version: 2.4\nName: whisper-ctranslate2\nVersion: {}\n\nBody\n"
HOME = "/home/user"


def write(path, text=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def environment(prefix, version="0.5.9", folder="whisper_ctranslate2"):
    """Write a package and its program below a prefix, as an installer does."""
    site = prefix / "lib/python3.12/site-packages"
    write(site / f"{folder}-{version}.dist-info/METADATA", METADATA.format(version))
    write(site / "faster_whisper-1.2.1.dist-info/METADATA", METADATA.format("1.2.1"))
    program = write(prefix / "bin/whisper-ctranslate2", "#!/bin/sh\n")
    program.chmod(0o755)
    return program


def linked(link, target):
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(target)
    return link


@pytest.mark.parametrize("installer", ["uv tool", "pipx", "venv", "pip --user"])
def test_the_version_comes_from_the_package_data_of_each_installer(tmp_path, installer):
    home = tmp_path / "home"
    if installer == "uv tool":
        target = environment(home / ".local/share/uv/tools/whisper-ctranslate2")
        program = linked(home / ".local/bin/whisper-ctranslate2", target)
    elif installer == "pipx":
        target = environment(home / ".local/share/pipx/venvs/whisper-ctranslate2")
        program = linked(home / ".local/bin/whisper-ctranslate2", target)
    elif installer == "venv":
        program = environment(tmp_path / "project/.venv")
    else:
        program = environment(home / ".local")
    assert package_version(program, PACKAGE) == "0.5.9"


def test_an_old_installer_name_with_capitals_is_the_same_package(tmp_path):
    program = environment(tmp_path / "env", "0.4.2", "Whisper_CTranslate2")
    assert package_version(program, PACKAGE) == "0.4.2"


def test_an_environment_without_package_data_gives_no_version(tmp_path):
    program = write(tmp_path / "usr/bin/whisper-ctranslate2", "#!/bin/sh\n")
    assert package_version(program, PACKAGE) == ""


def test_package_data_without_a_version_header_gives_no_version(tmp_path):
    program = environment(tmp_path / "env")
    metadata = next(program.parent.parent.glob("lib/*/*/whisper*/METADATA"))
    metadata.write_text("Metadata-Version: 2.4\n\nVersion: 9.9.9 in the body\n")
    assert package_version(program, PACKAGE) == ""


def test_a_program_on_path_gives_its_version(tmp_path, monkeypatch):
    program = environment(tmp_path / "env", "0.5.10")
    monkeypatch.setenv("PATH", str(program.parent))
    assert LocalInstallation().program_version(PACKAGE, PACKAGE) == "0.5.10"


def test_a_program_not_on_path_is_absent(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert LocalInstallation().program_version(PACKAGE, PACKAGE) is None


@pytest.mark.parametrize(
    ("environ", "expected"),
    [
        ({}, "/home/user/.cache/huggingface/hub"),
        ({"XDG_CACHE_HOME": "/xdg"}, "/xdg/huggingface/hub"),
        ({"XDG_CACHE_HOME": "/xdg", "HF_HOME": "/hf"}, "/hf/hub"),
        ({"HF_HOME": "/hf", "HUGGINGFACE_HUB_CACHE": "/legacy"}, "/legacy"),
        ({"HUGGINGFACE_HUB_CACHE": "/legacy", "HF_HUB_CACHE": "/hub"}, "/hub"),
    ],
)
def test_the_hub_cache_follows_the_huggingface_variables(environ, expected):
    assert hub_cache(environ, Path(HOME)) == Path(expected)


def snapshot(cache):
    model = cache / ("models--" + REPOSITORY.replace("/", "--"))
    return model, model / "snapshots/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf"


def test_a_snapshot_with_a_model_file_is_a_present_model(tmp_path):
    model, folder = snapshot(tmp_path)
    blob = write(model / "blobs/0a1b", "model")
    folder.mkdir(parents=True)
    (folder / "model.bin").symlink_to(blob)
    assert model_present(tmp_path, REPOSITORY)


@pytest.mark.parametrize("files", ["none", "empty snapshot", "broken link"])
def test_a_model_without_a_complete_file_is_absent(tmp_path, files):
    model, folder = snapshot(tmp_path)
    if files != "none":
        folder.mkdir(parents=True)
        write(model / "blobs/0a1b.incomplete", "part")
    if files == "broken link":
        (folder / "model.bin").symlink_to(model / "blobs/0a1b")
    assert not model_present(tmp_path, REPOSITORY)


def test_the_port_reads_the_hub_cache_of_the_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path))
    assert not LocalInstallation().has_model(REPOSITORY)
    _, folder = snapshot(tmp_path)
    write(folder / "model.bin", "model")
    assert LocalInstallation().has_model(REPOSITORY)
