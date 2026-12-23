"""The rules of ``doctor``: versions, program, model and reachability states.

docs/reference/commands.md (``doctor``) gives the states. The minimum versions
come from docs/explanation/access-path.md ("Programs"). ``REFUSED`` lists
the errors that are ``login is necessary`` for the public post of the
reachability check, also the removed answer without a login.
"""

import dataclasses
import re

from instagram_axi.domain.failures import (
    LOGIN_MESSAGE,
    RATE_LIMIT_MESSAGE,
    UNKNOWN_MESSAGE,
    downloader_failure,
)
from instagram_axi.domain.transcript import MODEL, MODEL_DOWNLOAD

VERSION = re.compile(r"\d+(?:\.\d+)+")
DOWNLOADER_MINIMUM = "2026.10.26"
IMPERSONATION_MINIMUM = "0.17.0"
CUTTER_MINIMUM = "9.0.2"
NO_MINIMUM = "none"
PROBLEM_STATES = ("absent", "too old", "unknown version")
# The fixed post is public, so a removed answer without a login (an empty
# media response, HTTP 404, "not available") is a refusal too.
REFUSED = (LOGIN_MESSAGE, UNKNOWN_MESSAGE, "this post is from a private account")


def parse_version(text: str) -> tuple[str, tuple[int, ...]] | None:
    """Find the first dotted version number in a text.

    Args:
        text: Program output, for example ``ffmpeg version 9.0.2 Copyright``.

    Returns:
        The version as written and its numbers, or None when the text has no
        version.
    """
    match = VERSION.search(text)
    if match is None:
        return None
    return match.group(), tuple(int(part) for part in match.group().split("."))


@dataclasses.dataclass(frozen=True)
class ProgramCheck:
    """The examination of one external program.

    Attributes:
        program (str): The program name, for example ``yt-dlp``.
        purpose (str): What the tool uses the program for.
        version (str): The version found, ``-`` without a version, or
            ``none`` for an absent program.
        minimum (str): The minimum version, or ``none``.
        state (str): ``correct``, ``present``, ``absent``, ``too old`` or
            ``unknown version``.
    """

    program: str
    purpose: str
    version: str
    minimum: str
    state: str

    @property
    def problem(self) -> bool:
        """Whether the program needs an action.

        Returns:
            True for ``absent``, ``too old`` and ``unknown version``.
        """
        return self.state in PROBLEM_STATES


def check_program(
    program: str, purpose: str, minimum: str, output: str | None
) -> ProgramCheck:
    """Compare the version in the output of a program with the minimum version.

    A program without a minimum version is ``present``; its version shows
    when the output gives one.

    Args:
        program: The program name.
        purpose: What the tool uses the program for.
        minimum: The minimum version, for example ``9.0.2``, or ``none``.
        output: The text that gives the version, or None when the program is
            absent.

    Returns:
        The examination of the program.
    """
    if output is None:
        return ProgramCheck(program, purpose, "none", minimum, "absent")
    found = parse_version(output)
    if minimum == NO_MINIMUM:
        version = "-" if found is None else found[0]
        return ProgramCheck(program, purpose, version, minimum, "present")
    wanted = parse_version(minimum)
    if found is None or wanted is None:
        return ProgramCheck(program, purpose, "-", minimum, "unknown version")
    state = "correct" if found[1] >= wanted[1] else "too old"
    return ProgramCheck(program, purpose, found[0], minimum, state)


@dataclasses.dataclass(frozen=True)
class ModelCheck:
    """The examination of the transcription model in the local model cache.

    An absent model is not a problem: the first ``transcribe`` downloads it.

    Attributes:
        name (str): The model name, for example ``large-v3-turbo``.
        state (str): ``present`` or ``absent``.
        download (str | None): The download size of the first
            ``transcribe``, or None when the model is present.
    """

    name: str
    state: str
    download: str | None


def check_model(present: bool) -> ModelCheck:
    """Give the state of the transcription model and the cost of its absence.

    Args:
        present: Whether the local model cache has the model file.

    Returns:
        The examination of the model.
    """
    if present:
        return ModelCheck(MODEL, "present", None)
    return ModelCheck(MODEL, "absent", f"{MODEL_DOWNLOAD} at the first transcribe")


def library_version(verbose: str, library: str) -> str | None:
    """Find the version of an optional library in the verbose downloader output.

    Args:
        verbose: The output of ``yt-dlp -v``. One line starts with
            ``[debug] Optional libraries:``, for example
            ``curl_cffi-0.17.0, websockets-17.3``.
        library: The library name, for example ``curl_cffi``.

    Returns:
        The version, or None when the line does not name the library.
    """
    for line in verbose.splitlines():
        if "Optional libraries" not in line:
            continue
        for item in line.partition(":")[2].split(","):
            name, _, version = item.strip().rpartition("-")
            if name == library:
                return version
    return None


def reachability(error: str | None) -> str:
    """Translate the result of the one metadata request into a state.

    The downloader message goes through the one table of
    ``domain.failures``.

    Args:
        error: The downloader message, or None when the request gave data.

    Returns:
        ``correct``, ``login is necessary``, ``rate limit`` or ``network
        failure``. A message that the table does not know is a network
        failure.
    """
    if error is None:
        return "correct"
    message = str(downloader_failure(error))
    if message in REFUSED:
        return "login is necessary"
    if message == RATE_LIMIT_MESSAGE:
        return "rate limit"
    return "network failure"
