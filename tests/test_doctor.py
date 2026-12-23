"""`doctor` on constructed program runs: programs, reachability, cookie mode, cache.

No test runs an external program or contacts the network. The real downloader
adapter answers the one metadata request from the constructed fixtures. The real
installation adapter reads a fake ``uv tool`` environment and a fake model
cache in a temporary directory.
"""

import shutil

import pytest
from fakes import downloader_run
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.adapters.downloader import MINIMUM_VERSION, YtDlp
from instagram_axi.adapters.installation import LocalInstallation
from instagram_axi.application.doctor import PROBE_POST, DoctorPorts
from instagram_axi.domain.doctor import DOWNLOADER_MINIMUM
from instagram_axi.ports import ProgramRun

PROBE = PROBE_POST
PROBE_ANSWER = "FX_Post_001"
VERBOSE = (
    "[debug] yt-dlp version stable@2026.10.26 from yt-dlp/yt-dlp\n"
    "[debug] Optional libraries: Cryptodome-3.24.1, brotli-1.2.1, "
    "curl_cffi-{version}, websockets-17.3, yt_dlp_ejs-0.8.0\n"
)
METADATA = (
    "yt-dlp",
    "--ignore-config",
    "--no-progress",
    "-J",
    "--skip-download",
    "--ignore-no-formats-error",
    "--",
    f"https://www.instagram.com/p/{PROBE}/",
)
AGAIN = ["Run `instagram-axi doctor` again after each action"]
NETWORK_ACTION = (
    "Examine the network connection of this host. A sandbox without network "
    "access is a possible cause. Permit network access for instagram-axi."
)
CACHE_ACTION = (
    "Permit writes to the cache directory, or set "
    "`XDG_CACHE_HOME=<writable directory>` for each command."
)
TRANSCRIBER_ACTION = (
    "Install the transcription program: `uv tool install whisper-ctranslate2`. "
    "Only transcribe needs it."
)


def host(metadata=None):
    """Give the program runs of a correct host, keyed by command line."""
    return {
        "yt-dlp --version": ProgramRun(0, "2026.10.26\n"),
        "yt-dlp --ignore-config -v": ProgramRun(
            2, "", VERBOSE.format(version="0.17.0")
        ),
        "ffmpeg -version": ProgramRun(
            0, "ffmpeg version 9.0.2 Copyright (c) 2000-2026 the FFmpeg developers\n"
        ),
        "metadata": metadata or downloader_run(PROBE_ANSWER),
    }


class TablePrograms:
    """The ``Programs`` port from a table of runs; it records each call."""

    def __init__(self, runs):
        """Keep the table of runs by command line."""
        self.runs = runs
        self.calls = []

    def run(self, argv, timeout):
        self.calls.append(tuple(argv))
        if "-J" in argv:
            assert tuple(argv) == METADATA
            return self.runs["metadata"]
        return self.runs[" ".join(argv)]

    @property
    def requests(self):
        return [call for call in self.calls if "-J" in call]


def doctor(monkeypatch, capsys, runs):
    fake = TablePrograms(runs)
    monkeypatch.setattr(
        cli,
        "make_doctor_ports",
        lambda: DoctorPorts(fake, YtDlp(fake), cli.make_cache(), LocalInstallation()),
    )
    code = cli.run(["doctor"])
    captured = capsys.readouterr()
    assert captured.err.startswith("doctor: ")
    assert captured.out.rstrip().splitlines()[-1].startswith("problems: ")
    return code, decode(captured.out), fake


def write(path, text=""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


@pytest.fixture(autouse=True)
def transcriber(tmp_path, monkeypatch):
    """Install a fake whisper-ctranslate2 0.5.9 as ``uv tool`` does, with its model.

    The program is a link in ``bin`` to the environment of the tool. The model
    is a snapshot in the hub cache below ``HF_HOME``. ``PATH`` has only ``bin``.
    """
    tool = tmp_path / "uv/tools/whisper-ctranslate2"
    site = tool / "lib/python3.14/site-packages"
    write(
        site / "whisper_ctranslate2-0.5.9.dist-info/METADATA",
        "Metadata-Version: 2.4\nName: whisper-ctranslate2\nVersion: 0.5.9\n",
    )
    program = write(tool / "bin/whisper-ctranslate2", "#!/bin/sh\n")
    program.chmod(0o755)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "whisper-ctranslate2").symlink_to(program)
    monkeypatch.setenv("PATH", str(bin_dir))
    hf_home = tmp_path / "hf-home"
    monkeypatch.setenv("HF_HOME", str(hf_home))
    monkeypatch.delenv("HF_HUB_CACHE", raising=False)
    monkeypatch.delenv("HUGGINGFACE_HUB_CACHE", raising=False)
    model = hf_home / "hub/models--mobiuslabsgmbh--faster-whisper-large-v3-turbo"
    blob = write(model / "blobs/0a1b2c", "model")
    snapshot = model / "snapshots/0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf"
    snapshot.mkdir(parents=True)
    (snapshot / "model.bin").symlink_to(blob)
    return {"bin": bin_dir, "site": site, "model": model}


def states(out):
    return {row["program"]: row["state"] for row in out["programs"]}


def test_all_programs_present_and_a_reachable_post(monkeypatch, capsys, cache_dir):
    code, out, fake = doctor(monkeypatch, capsys, host())
    assert code == 0
    assert out["programs"] == [
        {
            "program": "yt-dlp",
            "purpose": "downloader",
            "version": "2026.10.26",
            "minimum": "2026.10.26",
            "state": "correct",
        },
        {
            "program": "curl_cffi",
            "purpose": "browser impersonation",
            "version": "0.17.0",
            "minimum": "0.17.0",
            "state": "correct",
        },
        {
            "program": "ffmpeg",
            "purpose": "frame cutter",
            "version": "9.0.2",
            "minimum": "9.0.2",
            "state": "correct",
        },
        {
            "program": "whisper-ctranslate2",
            "purpose": "transcription program",
            "version": "0.5.9",
            "minimum": "none",
            "state": "present",
        },
    ]
    assert out["model"] == {"name": "large-v3-turbo", "state": "present"}
    assert out["reachability"] == "correct"
    assert out["cookie_mode"] == "off"
    assert out["cache"] == {"directory": str(cache_dir), "state": "writable"}
    assert "actions" not in out
    assert out["help"] == [
        "Run `instagram-axi post <post>` to see the type and the signals of a post",
        "Run `instagram-axi --help` to see the commands",
    ]
    assert out["problems"] == 0
    assert len(fake.requests) == 1, "one request to Instagram"
    assert not any("whisper" in arg for call in fake.calls for arg in call)
    assert not any("cookie" in arg for call in fake.calls for arg in call)
    assert list(cache_dir.iterdir()) == [], "the test file is removed"
    assert not (cache_dir / PROBE).exists(), "the probe writes no cache entry"


def test_an_absent_transcriber_and_a_refusal_match_the_contract(
    monkeypatch, capsys, transcriber
):
    (transcriber["bin"] / "whisper-ctranslate2").unlink()
    code, out, _ = doctor(monkeypatch, capsys, host(metadata=downloader_run("login")))
    assert code == 0
    assert out["programs"][3] == {
        "program": "whisper-ctranslate2",
        "purpose": "transcription program",
        "version": "none",
        "minimum": "none",
        "state": "absent",
    }
    assert out["reachability"] == "login is necessary"
    assert out["actions"] == [
        TRANSCRIBER_ACTION,
        (
            "Instagram refused a public post without a login. Wait one hour, or "
            "use a different network."
        ),
    ]
    assert out["help"] == AGAIN
    assert out["problems"] == 2


def test_a_limited_audience_for_the_public_post_is_a_refusal(monkeypatch, capsys):
    _, out, _ = doctor(monkeypatch, capsys, host(metadata=downloader_run("audience")))
    assert out["reachability"] == "login is necessary"


def test_an_empty_media_response_for_the_public_post_is_a_refusal(monkeypatch, capsys):
    _, out, _ = doctor(monkeypatch, capsys, host(metadata=downloader_run("removed")))
    assert out["reachability"] == "login is necessary"


def test_a_rate_limit_is_a_state_with_one_action(monkeypatch, capsys):
    code, out, _ = doctor(
        monkeypatch, capsys, host(metadata=downloader_run("rate_limit"))
    )
    assert code == 0
    assert out["reachability"] == "rate limit"
    assert out["actions"] == [
        (
            "Instagram limits the requests from this host. Wait one hour before the "
            "next command."
        )
    ]


def test_an_absent_downloader_makes_no_request(monkeypatch, capsys):
    runs = host()
    runs["yt-dlp --version"] = None
    code, out, fake = doctor(monkeypatch, capsys, runs)
    assert code == 0
    assert states(out)["yt-dlp"] == "absent"
    assert states(out)["curl_cffi"] == "absent"
    assert out["programs"][0]["version"] == "none"
    assert out["reachability"] == "not checked"
    assert out["actions"] == [
        (
            "Install yt-dlp: `brew install yt-dlp`. Without Homebrew: `uv tool "
            'install --upgrade "yt-dlp[default]"`.'
        ),
        (
            "Install curl_cffi: `brew install yt-dlp`. The Homebrew formula of "
            "yt-dlp contains it. Without Homebrew: `uv tool install --upgrade "
            '"yt-dlp[default,curl-cffi]"`.'
        ),
    ]
    assert out["problems"] == 2
    assert fake.calls == [
        ("yt-dlp", "--version"),
        ("ffmpeg", "-version"),
    ]


def test_an_absent_frame_cutter(monkeypatch, capsys):
    runs = host()
    runs["ffmpeg -version"] = None
    _, out, _ = doctor(monkeypatch, capsys, runs)
    assert states(out)["ffmpeg"] == "absent"
    assert out["actions"] == [
        (
            "Install ffmpeg: `brew install ffmpeg`. Without Homebrew, use the package "
            "manager of the operating system."
        )
    ]


@pytest.mark.parametrize(
    ("key", "run", "program"),
    [
        ("yt-dlp --version", ProgramRun(0, "2025.12.31\n"), "yt-dlp"),
        (
            "yt-dlp --ignore-config -v",
            ProgramRun(2, "", VERBOSE.format(version="0.16.9")),
            "curl_cffi",
        ),
        ("ffmpeg -version", ProgramRun(0, "ffmpeg version n7.1 Copyright\n"), "ffmpeg"),
    ],
)
def test_a_program_that_is_too_old_needs_an_update(
    monkeypatch, capsys, key, run, program
):
    runs = host()
    runs[key] = run
    code, out, fake = doctor(monkeypatch, capsys, runs)
    assert code == 0
    assert states(out)[program] == "too old"
    problems = [s for s in states(out).values() if s not in ("correct", "present")]
    assert problems == ["too old"]
    assert len(out["actions"]) == 1
    assert out["actions"][0].startswith(f"Update {program}: `brew install ")
    assert out["problems"] == 1
    if program == "yt-dlp":
        assert out["reachability"] == "not checked"
        assert fake.requests == [], "an old downloader makes no request"


def test_a_downloader_without_a_version(monkeypatch, capsys):
    runs = host()
    runs["yt-dlp --version"] = ProgramRun(1, "", "broken")
    _, out, fake = doctor(monkeypatch, capsys, runs)
    assert out["programs"][0]["version"] == "-"
    assert states(out)["yt-dlp"] == "unknown version"
    assert out["reachability"] == "not checked"
    assert fake.requests == []


@pytest.mark.parametrize(
    "run",
    [downloader_run("network"), ProgramRun(-1, timed_out=True)],
)
def test_a_sandbox_without_network_is_a_network_failure(monkeypatch, capsys, run):
    code, out, _ = doctor(monkeypatch, capsys, host(metadata=run))
    assert code == 0
    assert set(states(out).values()) == {"correct", "present"}
    assert out["reachability"] == "network failure"
    assert out["actions"] == [NETWORK_ACTION]
    assert out["problems"] == 1


def test_a_cache_that_is_not_writable(monkeypatch, capsys, cache_dir):
    cache_dir.parent.mkdir()
    cache_dir.parent.chmod(0o555)
    try:
        code, out, _ = doctor(monkeypatch, capsys, host())
    finally:
        cache_dir.parent.chmod(0o755)
    assert code == 0
    assert out["cache"] == {"directory": str(cache_dir), "state": "not writable"}
    assert out["actions"] == [CACHE_ACTION]
    assert out["help"] == AGAIN
    assert out["problems"] == 1


def test_a_sandbox_without_network_and_with_a_read_only_cache(
    monkeypatch, capsys, cache_dir
):
    cache_dir.parent.mkdir()
    cache_dir.parent.chmod(0o555)
    try:
        code, out, _ = doctor(
            monkeypatch, capsys, host(metadata=downloader_run("network"))
        )
    finally:
        cache_dir.parent.chmod(0o755)
    assert code == 0
    assert out["reachability"] == "network failure"
    assert out["cache"]["state"] == "not writable"
    assert out["actions"] == [NETWORK_ACTION, CACHE_ACTION]
    assert out["problems"] == 2


def test_the_doctor_minimum_is_the_minimum_of_the_downloader():
    assert ".".join(map(str, MINIMUM_VERSION)) == DOWNLOADER_MINIMUM


def test_doctor_rejects_an_argument(capsys):
    code = cli.run(["doctor", "extra"])
    out = decode(capsys.readouterr().out)
    assert code == 2
    assert out["error"] == "unexpected argument 'extra'"


def test_a_downloader_without_impersonation(monkeypatch, capsys):
    runs = host()
    runs["yt-dlp --ignore-config -v"] = ProgramRun(
        2, "", "[debug] Optional libraries: brotli-1.2.1, websockets-17.3\n"
    )
    _, out, fake = doctor(monkeypatch, capsys, runs)
    assert states(out)["curl_cffi"] == "absent"
    assert out["actions"][0].startswith("Install curl_cffi: `brew install yt-dlp`.")
    assert out["problems"] == 1
    assert len(fake.requests) == 1, "the request still runs without impersonation"


def test_an_empty_model_directory_is_an_absent_model_without_a_problem(
    monkeypatch, capsys, transcriber
):
    shutil.rmtree(transcriber["model"])
    transcriber["model"].mkdir()
    code, out, _ = doctor(monkeypatch, capsys, host())
    assert code == 0
    assert out["programs"][3]["version"] == "0.5.9"
    assert out["model"] == {
        "name": "large-v3-turbo",
        "state": "absent",
        "download": "1.6 GB at the first transcribe",
    }
    assert "actions" not in out
    assert out["problems"] == 0


def test_a_transcriber_without_package_data_has_no_version(
    monkeypatch, capsys, transcriber
):
    metadata = next(transcriber["site"].glob("*.dist-info"))
    (metadata / "METADATA").unlink()
    _, out, _ = doctor(monkeypatch, capsys, host())
    assert out["programs"][3]["version"] == "-"
    assert out["programs"][3]["state"] == "present"
    assert out["problems"] == 0
