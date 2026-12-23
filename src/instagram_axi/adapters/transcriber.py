"""The ``Transcriber`` port with ``ffmpeg`` and ``whisper-ctranslate2`` on PATH.

docs/explanation/transcription.md gives the decision. ``ffmpeg`` writes one
mono 16 kHz WAV file from the first audio stream of the video. Then
``whisper-ctranslate2`` reads the file on the CPU with ``int8`` and writes
``<audio>.json``. The program gets no prompt: a prompt made from the
caption added words that are not in the speech (transcription.md, "Names
and an initial prompt"). Both files go to a temporary directory that is deleted
after the run, so the cache keeps only the segments that the caller writes.
The audio never goes to a network service. One progress line goes to
stderr. A failed program gives the last
line of its message, a maximum of ``CAUSE_LIMIT`` characters. Nothing is
tried again. The model name comes from ``domain.transcript``, which
``doctor`` also uses.
"""

import json
import sys
import tempfile
import time
from pathlib import Path

from instagram_axi.domain.transcript import MODEL
from instagram_axi.ports import ProgramRun, Programs, TranscribeError, Transcription

CUTTER = "ffmpeg"
PROGRAM = "whisper-ctranslate2"
AUDIO = "audio.wav"
AUDIO_TIMEOUT = 600
PROGRAM_TIMEOUT = 3600
CAUSE_LIMIT = 200
PROGRESS = (
    "transcribe: making the transcript on this machine; "
    "1 minute of audio takes about 15 s on the CPU"
)
NO_AUDIO = "matches no streams"  # ffmpeg, when -map 0:a:0 finds no audio stream


def audio_argv(video: str, target: str) -> list[str]:
    """Write the command line that extracts the audio as a mono 16 kHz WAV file.

    Args:
        video: The path of the video file.
        target: The path of the WAV file.

    Returns:
        The argv of ``ffmpeg``.
    """
    return [
        *(CUTTER, "-nostdin", "-hide_banner", "-v", "error", "-i", video),
        *("-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le"),
        *("-y", target),
    ]


def program_argv(audio: str, folder: str, language: str | None) -> list[str]:
    """Write the command line of the transcription program.

    Args:
        audio: The path of the WAV file.
        folder: The directory for the JSON output.
        language: The language code, or None to detect it.

    Returns:
        The argv of ``whisper-ctranslate2``; ``--language`` only when given.
    """
    argv = [
        *(PROGRAM, audio, "--model", MODEL, "--device", "cpu"),
        *("--compute_type", "int8", "--vad_filter", "True"),
        *("--output_format", "json", "--output_dir", folder),
    ]
    if language is not None:
        argv += ["--language", language]
    return argv


def cause(run: ProgramRun, timeout: float) -> str:
    """Give the cause of a failed run: the last line of the program message.

    Args:
        run: The failed run.
        timeout: The time limit of the run.

    Returns:
        The cause, a maximum of ``CAUSE_LIMIT`` characters.
    """
    if run.timed_out:
        return f"the program did not finish in {timeout:g} s"
    for text in (run.stderr, run.stdout):
        found = [line.strip() for line in text.splitlines() if line.strip()]
        if found:
            return found[-1][:CAUSE_LIMIT]
    return f"the program stopped with exit code {run.code}"


class WhisperTranscriber:
    """The ``Transcriber`` port on this host.

    Attributes:
        programs (Programs): The port that runs the programs.
    """

    def __init__(self, programs: Programs) -> None:
        """Keep the port that runs the programs.

        Args:
            programs: The external programs.
        """
        self.programs = programs

    def _run(self, argv: list[str], timeout: float) -> ProgramRun:
        run = self.programs.run(argv, timeout)
        if run is None:
            raise TranscribeError(f"{argv[0]} is not on PATH", absent=argv[0])
        return run

    def transcribe(self, video: str, language: str | None) -> Transcription:
        """Extract the audio of the video and run the transcription program.

        Args:
            video: The absolute path of the video file in the cache.
            language: The language code of the speech, or None to detect it.

        Returns:
            The program output, or no output when the video has no audio
            stream. The temporary directory is deleted.

        Raises:
            TranscribeError: A program is absent, or it failed.
        """
        print(PROGRESS, file=sys.stderr)
        began = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="instagram-axi-") as folder:
            audio = str(Path(folder) / AUDIO)
            run = self._run(audio_argv(video, audio), AUDIO_TIMEOUT)
            if run.code != 0 and NO_AUDIO in run.stderr:
                return Transcription(None, time.monotonic() - began)
            if run.code != 0 or run.timed_out:
                raise TranscribeError(cause(run, AUDIO_TIMEOUT))
            run = self._run(program_argv(audio, folder, language), PROGRAM_TIMEOUT)
            if run.code != 0 or run.timed_out:
                raise TranscribeError(cause(run, PROGRAM_TIMEOUT))
            output = Path(folder) / f"{Path(AUDIO).stem}.json"
            try:
                data = json.loads(output.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise TranscribeError("the program wrote no JSON transcript") from exc
        if not isinstance(data, dict):
            raise TranscribeError("the program wrote no JSON transcript")
        return Transcription(data, time.monotonic() - began)
