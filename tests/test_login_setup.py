"""`setup login`, `doctor` with the cookie mode, the video of a login post, the files.

No test runs an external program, contacts the network or reads a cookie.
"""

import json
import os
import stat

import pytest
from fakes import FakeClock, FakePrograms, downloader_run
from test_doctor import TablePrograms, host
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.adapters.cutter import FfmpegCutter
from instagram_axi.adapters.downloader import YtDlp, failure_text
from instagram_axi.adapters.login import FileLedger, FileSetting
from instagram_axi.application.doctor import DoctorPorts
from instagram_axi.application.login import LoginPorts, LoginReport
from instagram_axi.application.media import MediaPorts, open_media
from instagram_axi.application.post import load_post
from instagram_axi.domain.login import (
    DAY,
    InvalidRecord,
    LoginState,
    browser_selection,
    counted,
    state_from,
)
from instagram_axi.ports import DownloadError

CODE = "FX_Post_023"
START = FakeClock.START
CUTTER = FfmpegCutter(FakePrograms([]))


def invoke(capsys, *args):
    code = cli.run(list(args))
    return code, decode(capsys.readouterr().out)


def test_setup_login_keeps_only_the_selection(capsys, tmp_path):
    code, out = invoke(capsys, "setup", "login", "firefox:~")
    assert code == 0
    assert out["cookie_mode"] == "on"
    assert out["browser"] == "firefox:~"
    assert "Instagram can block the account" in out["note"]
    assert "20 cookie requests in 24 hours" in out["limits"]
    path = cli.make_setting().location
    with open(path, encoding="utf-8") as handle:
        assert json.load(handle) == {"cookies_from_browser": "firefox:~"}
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    assert path.startswith(str(tmp_path / "xdg-config"))


def test_setup_login_off_removes_the_selection(capsys):
    invoke(capsys, "setup", "login", "chrome")
    code, out = invoke(capsys, "setup", "login", "--off")
    assert (code, out["cookie_mode"]) == (0, "off")
    assert not os.path.exists(cli.make_setting().location)
    assert invoke(capsys, "setup", "login", "--off")[0] == 0, "a no-op is a success"


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ([], "give a browser[:profile], or --off"),
        (["firefox", "--off"], "give a browser or --off, not both"),
        (
            ["netscape"],
            (
                "unknown browser 'netscape'; use one of brave, chrome, "
                "chromium, edge, firefox, opera, safari, vivaldi, whale"
            ),
        ),
        (["firefox:"], "give a profile name or a profile path after ':'"),
        (["firefox:x::work"], "a browser container (::) is not supported"),
        (["firefox:/absent/profile"], "the profile path is not a directory"),
    ],
)
def test_setup_login_usage_errors(capsys, args, message):
    code, out = invoke(capsys, "setup", "login", *args)
    assert (code, out["error"]) == (2, message)
    assert not os.path.exists(cli.make_setting().location)


def test_an_invalid_flag_value_is_a_usage_error_before_any_request(capsys, ports):
    code, out = invoke(capsys, "post", CODE, "--cookies-from-browser", "lynx")
    assert code == 2
    assert out["error"].startswith("unknown browser 'lynx'")
    assert ports.log == []


class CorrectInstallation:
    """An ``Installation`` with the transcription program and its model."""

    def program_version(self, program, package):
        return "0.5.9"

    def has_model(self, repository):
        return True


def doctor_out(monkeypatch, capsys, clock):
    fake = TablePrograms(host())
    report = LoginReport(cli.make_setting(), cli.make_ledger(), clock)
    ports = DoctorPorts(
        fake, YtDlp(fake), cli.make_cache(), CorrectInstallation(), report
    )
    monkeypatch.setattr(cli, "make_doctor_ports", lambda: ports)
    assert cli.run(["doctor"]) == 0
    return decode(capsys.readouterr().out), fake


def test_doctor_shows_the_mode_off(monkeypatch, capsys):
    out, _ = doctor_out(monkeypatch, capsys, FakeClock([]))
    assert out["cookie_mode"] == "off"


def test_doctor_shows_the_mode_and_makes_no_cookie_request(monkeypatch, capsys):
    invoke(capsys, "setup", "login", "firefox")
    cli.make_ledger().save(
        LoginState((START - 10,), START + 3600, "a challenge or a checkpoint")
    )
    out, fake = doctor_out(monkeypatch, capsys, FakeClock([]))
    assert out["cookie_mode"] == {
        "state": "on",
        "browser": "firefox",
        "requests": "1 of 20 in the last 24 hours",
        "refusal": "until 2026-11-13 21:00 UTC, after a challenge or a checkpoint",
    }
    assert all("--cookies-from-browser" not in call for call in fake.calls)
    assert out["problems"] == 0


def test_doctor_reports_an_invalid_setting(monkeypatch, capsys):
    path = cli.make_setting().location
    os.makedirs(os.path.dirname(path))
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("{")
    out, _ = doctor_out(monkeypatch, capsys, FakeClock([]))
    assert out["cookie_mode"]["cause"].startswith("the setting file is not valid")
    assert out["problems"] == 1


class VideoSource:
    """A ``MediaSource`` that records the browser selection of each video."""

    def __init__(self):
        """Start with no video request."""
        self.browsers = []

    def image(self, url):
        raise AssertionError("no image request")

    def video(self, shortcode, item, target, browser=None):
        self.browsers.append(browser)
        with open(target, "wb") as handle:
            handle.write(b"video")


def test_the_video_of_a_login_post_has_the_cookies_once(ports):
    ports.programs.runs[CODE] = downloader_run("audience")
    ports.embed.pages[CODE] = (200, "")
    login = LoginPorts("firefox", cli.make_ledger())
    post = cli.make_post_ports(login)
    source = VideoSource()
    media = open_media(CODE, MediaPorts(post, source, CUTTER))
    assert media.post.login
    os.makedirs(post.cache.file_path(CODE, "media"), exist_ok=True)
    media.video(media.post.items[0])
    media.video(media.post.items[0])
    assert source.browsers == ["firefox"], "one video request, with the cookies"
    assert len(cli.make_ledger().load().requests) == 2, "post data and video"


def test_the_video_of_a_login_post_without_the_mode_has_no_cookie(ports):
    ports.programs.runs[CODE] = downloader_run("audience")
    ports.embed.pages[CODE] = (200, "")
    login = LoginPorts("firefox", cli.make_ledger())
    load_post(CODE, cli.make_post_ports(login))
    source = VideoSource()
    media = open_media(CODE, MediaPorts(cli.make_post_ports(), source, CUTTER))
    os.makedirs(media.cache.file_path(CODE, "media"), exist_ok=True)
    media.video(media.post.items[0])
    assert source.browsers == [None]


def test_the_downloader_gets_the_selection_only_when_given():
    fake = FakePrograms([])
    fake.runs[CODE] = downloader_run("audience")
    with pytest.raises(DownloadError, match="available to everyone"):
        YtDlp(fake).post_data(CODE)
    assert json.loads(YtDlp(fake).post_data(CODE, "firefox:x"))["id"] == CODE
    assert fake.browsers == [None, "firefox:x"]
    assert fake.calls[-1][-4:-1] == ("--cookies-from-browser", "firefox:x", "--")


def test_a_warning_of_invalid_cookies_names_an_expired_login():
    stderr = (
        "WARNING: The provided Instagram account cookies are no longer valid\n"
        "ERROR: This content isn't available to everyone"
    )
    assert failure_text(stderr, "firefox").startswith("login expired: ")
    assert not failure_text(stderr, None).startswith("login expired: ")


def test_the_setting_file_keeps_other_keys(tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"other": 1}')
    setting = FileSetting(path)
    setting.write("firefox")
    assert setting.read() == "firefox"
    setting.write(None)
    assert json.loads(path.read_text()) == {"other": 1}
    path.write_text('{"cookies_from_browser": 5}')
    with pytest.raises(ValueError, match="is not text"):
        setting.read()


def test_the_record_file_round_trips(tmp_path):
    ledger = FileLedger(tmp_path / "state" / "login.json")
    assert ledger.load() == LoginState()
    state = LoginState((START,), START + DAY, "a rate limit")
    ledger.save(state)
    assert ledger.load() == state
    with pytest.raises(InvalidRecord):
        state_from([])


def test_old_requests_leave_the_record():
    state = counted(LoginState((START - DAY - 1, START - 5)), START)
    assert state.requests == (START - 5, START)


def test_a_selection_is_a_browser_and_an_optional_profile():
    assert browser_selection("firefox") == "firefox"
    assert browser_selection("firefox:abcd1234.default-release")
    with pytest.raises(ValueError, match="unknown browser"):
        browser_selection("firefox+gnomekeyring")
