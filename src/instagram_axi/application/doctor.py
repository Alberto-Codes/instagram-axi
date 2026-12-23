"""The use case of ``doctor``: examine the programs, the access state and the cache.

Nothing is installed or updated, and no cookie is read. The version of the
transcription program and the state of its model come from files, through the
``Installation`` port; no program runs for them. The reachability check
is one metadata request for one fixed public post, through the ``Downloader``
port that ``post`` uses. It runs only when the downloader is correct. Each
problem gets one action. The cookie mode comes from its setting and its
record (``application.login.describe``): ``doctor`` reads no cookie and makes
no request with a login.
"""

import dataclasses

from instagram_axi.application.login import LoginReport, describe
from instagram_axi.domain.doctor import (
    CUTTER_MINIMUM,
    DOWNLOADER_MINIMUM,
    IMPERSONATION_MINIMUM,
    NO_MINIMUM,
    ModelCheck,
    ProgramCheck,
    check_model,
    check_program,
    library_version,
    reachability,
)
from instagram_axi.domain.transcript import MODEL_REPOSITORY
from instagram_axi.ports import (
    Cache,
    Downloader,
    DownloadError,
    Installation,
    ProgramRun,
    Programs,
)

PROBE_POST = "DZiDEvlgLRS"
TRANSCRIBER = "whisper-ctranslate2"
VERSION_TIMEOUT = 30
WITHOUT_BREW = "Without Homebrew"
DOWNLOADER_PACKAGE = f'{WITHOUT_BREW}: `uv tool install --upgrade "yt-dlp[default]"`.'
INSTALL = {
    "yt-dlp": ("`brew install yt-dlp`.", DOWNLOADER_PACKAGE),
    "curl_cffi": (
        "`brew install yt-dlp`. The Homebrew formula of yt-dlp contains it.",
        f'{WITHOUT_BREW}: `uv tool install --upgrade "yt-dlp[default,curl-cffi]"`.',
    ),
    "ffmpeg": (
        "`brew install ffmpeg`.",
        f"{WITHOUT_BREW}, use the package manager of the operating system.",
    ),
}
TRANSCRIBER_ACTION = (
    "Install the transcription program: `uv tool install whisper-ctranslate2`. "
    "Only transcribe needs it."
)
ACCESS_ACTIONS = {
    "login is necessary": (
        "Instagram refused a public post without a login. Wait one hour, or use "
        "a different network."
    ),
    "rate limit": (
        "Instagram limits the requests from this host. Wait one hour before the "
        "next command."
    ),
    "network failure": (
        "Examine the network connection of this host. A sandbox without network "
        "access is a possible cause. Permit network access for instagram-axi."
    ),
}
CACHE_ACTION = (
    "Permit writes to the cache directory, or set "
    "`XDG_CACHE_HOME=<writable directory>` for each command."
)


@dataclasses.dataclass(frozen=True)
class DoctorPorts:
    """The ports that ``doctor`` examines.

    Attributes:
        programs (Programs): Runs the external programs.
        downloader (Downloader): Makes the one metadata request.
        cache (Cache): The cache directory.
        installation (Installation): The package data of the transcription
            program and the local model cache.
        login (LoginReport | None): The setting and the record of the cookie
            mode, or None when the mode is off.
    """

    programs: Programs
    downloader: Downloader
    cache: Cache
    installation: Installation
    login: LoginReport | None = None


@dataclasses.dataclass(frozen=True)
class Diagnosis:
    """The result of ``doctor``.

    Attributes:
        programs (tuple[ProgramCheck, ...]): One row for each program, in a
            fixed order: downloader, impersonation, frame cutter,
            transcription program.
        model (ModelCheck): The transcription model in the local model
            cache. An absent model is not a problem.
        reachability (str): ``correct``, ``login is necessary``, ``rate
            limit``, ``network failure`` or ``not checked``.
        cookie_mode (str): ``off``, ``on`` or ``unknown``.
        login (tuple[tuple[str, str], ...]): The fields of the cookie mode:
            the browser selection, the cookie requests of the last 24 hours
            and the refusal time; empty when the mode is off.
        cache (str): The cache directory.
        cache_writable (bool): Whether the cache directory accepts a new file.
        actions (tuple[str, ...]): One action for each problem.
    """

    programs: tuple[ProgramCheck, ...]
    model: ModelCheck
    reachability: str
    cookie_mode: str
    login: tuple[tuple[str, str], ...]
    cache: str
    cache_writable: bool
    actions: tuple[str, ...]


def _output(run: ProgramRun | None) -> str | None:
    # The text that carries the version, or None for an absent program.
    if run is None:
        return None
    return "" if run.timed_out or run.code != 0 else run.stdout


def _impersonation(programs: Programs, downloader: ProgramRun | None) -> str | None:
    # yt-dlp -v names curl_cffi-<version> on its "Optional libraries" line. It
    # exits with code 2 without a URL, and writes the line on stderr.
    if downloader is None:
        return None
    run = programs.run(("yt-dlp", "--ignore-config", "-v"), VERSION_TIMEOUT)
    text = "" if run is None else run.stdout + run.stderr
    return library_version(text, "curl_cffi")


def _cutter(programs: Programs) -> str | None:
    # ffmpeg -version starts with "ffmpeg version 9.0.2 Copyright ...".
    output = _output(programs.run(("ffmpeg", "-version"), VERSION_TIMEOUT))
    return None if output is None else output.partition("Copyright")[0]


def _reach(downloader: Downloader, checks: tuple[ProgramCheck, ...]) -> str:
    """Make the one metadata request without a login, if the downloader works.

    Args:
        downloader: The port that gets the post data.
        checks: The program rows; the first row is the downloader.

    Returns:
        The reachability state, or ``not checked`` when the downloader is not
        correct.
    """
    if checks[0].state != "correct":
        return "not checked"
    try:
        downloader.post_data(PROBE_POST)
    except DownloadError as exc:
        return reachability(exc.text)
    return reachability(None)


def _action(check: ProgramCheck) -> str:
    if check.program == TRANSCRIBER:
        return TRANSCRIBER_ACTION
    verb = "Update" if check.state == "too old" else "Install"
    command, alternative = INSTALL[check.program]
    return f"{verb} {check.program}: {command} {alternative}"


def diagnose(ports: DoctorPorts) -> Diagnosis:
    """Examine the programs, make one request to Instagram, test the cache.

    Nothing is installed or updated, the cache does not move, and no cookie
    is read. The minimum versions are in ``domain.doctor``. The cookie mode
    comes from its setting and its record; an invalid file gives one action.

    Args:
        ports: The programs, the downloader, the cache, the installation and
            the cookie mode.

    Returns:
        The programs, the model, the reachability, the cookie mode, the cache and one
        action for each problem.
    """
    programs = ports.programs
    downloader = programs.run(("yt-dlp", "--version"), VERSION_TIMEOUT)
    checks = (
        check_program("yt-dlp", "downloader", DOWNLOADER_MINIMUM, _output(downloader)),
        check_program(
            "curl_cffi",
            "browser impersonation",
            IMPERSONATION_MINIMUM,
            _impersonation(programs, downloader),
        ),
        check_program("ffmpeg", "frame cutter", CUTTER_MINIMUM, _cutter(programs)),
        check_program(
            TRANSCRIBER,
            "transcription program",
            NO_MINIMUM,
            ports.installation.program_version(TRANSCRIBER, TRANSCRIBER),
        ),
    )
    model = check_model(ports.installation.has_model(MODEL_REPOSITORY))
    reach = _reach(ports.downloader, checks)
    actions = [_action(check) for check in checks if check.problem]
    if reach in ACCESS_ACTIONS:
        actions.append(ACCESS_ACTIONS[reach])
    mode, login, problem = describe(ports.login) if ports.login else ("off", (), "")
    if problem:
        actions.append(problem)
    writable = ports.cache.writable()
    if not writable:
        actions.append(CACHE_ACTION)
    return Diagnosis(
        checks, model, reach, mode, login, ports.cache.root, writable, tuple(actions)
    )
