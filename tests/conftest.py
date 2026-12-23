"""Shared fixtures: an empty cache for each test and the fake ports of ``post``."""

import dataclasses

import pytest
from fakes import FakeClock, FakeEmbed, FakePrograms

from instagram_axi import cli
from instagram_axi.adapters.downloader import YtDlp
from instagram_axi.application.post import PostPorts


@pytest.fixture(autouse=True)
def command_order():
    """Restore the order of ``COMMANDS`` after a test that removes an entry.

    ``monkeypatch.delitem`` puts the entry back at the end, and the generated
    skill follows the order of ``COMMANDS``.
    """
    saved = dict(cli.COMMANDS)
    yield
    cli.COMMANDS.clear()
    cli.COMMANDS.update(saved)


@pytest.fixture(autouse=True)
def cache_dir(tmp_path, monkeypatch):
    """Give each test its own cache directory, so no test reads the real one."""
    path = tmp_path / "xdg-cache"
    monkeypatch.setenv("XDG_CACHE_HOME", str(path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg-config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "xdg-state"))
    return path / "instagram-axi"


@dataclasses.dataclass
class Ports:
    """The fake ports of one test, and the log of their requests and waits."""

    programs: FakePrograms
    embed: FakeEmbed
    log: list


@pytest.fixture
def ports(monkeypatch):
    """Wire the real downloader adapter on constructed runs, and the fake embed."""
    log: list = []
    fake = Ports(FakePrograms(log), FakeEmbed(log), log)

    def make(login=None):
        return PostPorts(
            YtDlp(fake.programs), fake.embed, cli.make_cache(), FakeClock(log), login
        )

    monkeypatch.setattr(cli, "make_post_ports", make)
    return fake
