"""The ``transcribe`` command on the constructed fixtures, without network or model.

The real ``WhisperTranscriber`` adapter runs on fake programs: the fake
``whisper-ctranslate2`` writes the constructed output
(``fixtures/whisper/FX_Post_003.json``, trimmed to 4 segments). The video
source is a fake, so no test contacts the network. One test runs the adapter
with fake programs on PATH through ``LocalPrograms``.
"""

import json
import os
import re
import shutil
from pathlib import Path

import pytest
from fakes import FIXTURES
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.adapters.cutter import FfmpegCutter
from instagram_axi.adapters.programs import LocalPrograms
from instagram_axi.adapters.transcriber import PROGRESS, WhisperTranscriber, cause
from instagram_axi.application.media import MediaPorts
from instagram_axi.application.transcribe import TranscribePorts
from instagram_axi.domain import speech, transcript
from instagram_axi.domain.hints import transcribe_hint
from instagram_axi.domain.post import Item, Post
from instagram_axi.ports import ProgramRun

SPOKEN = "FX_Post_003"
CAROUSEL = "FX_Post_017"
IMAGE = "FX_Post_020"
RECORDED = FIXTURES / "whisper" / "FX_Post_003.json"
NO_SPEECH = FIXTURES / "whisper" / "no-speech.json"
FRAMES = cli.Command("instagram-axi frames <post>", "d", (), ("a", "b"))
EXAMINE = "Run `instagram-axi doctor` to examine the external programs"
FIND_HINT = (
    f"Run `instagram-axi find {SPOKEN} <term>` to find a word in the caption, the "
    "comments and the transcript"
)
NO_STREAM = ProgramRun(
    234, "", "Stream map '' matches no streams.\nError opening output files\n"
)


class FakeRunner:
    """The ``Programs`` port of the transcriber: fake ``ffmpeg`` and program.

    Attributes:
        calls (list[list[str]]): The argv of each run.
        output (Path): The constructed JSON that the program writes.
        absent (set[str]): The programs that are not on PATH.
        runs (dict[str, ProgramRun]): A run that replaces the normal run.
        folders (list[Path]): The temporary directories of the program runs.
    """

    def __init__(self):
        """Start with the constructed output, all programs present, no calls."""
        self.calls, self.folders = [], []
        self.output = RECORDED
        self.absent: set[str] = set()
        self.runs: dict[str, ProgramRun] = {}

    def run(self, argv, timeout):
        self.calls.append(list(argv))
        name = argv[0]
        if name in self.absent:
            return None
        if name in self.runs:
            return self.runs[name]
        if name == "ffmpeg":
            Path(argv[-1]).write_bytes(b"RIFF")
            return ProgramRun(0)
        folder = Path(argv[argv.index("--output_dir") + 1])
        self.folders.append(folder)
        assert (folder / "audio.wav").exists()
        shutil.copy(self.output, folder / "audio.json")
        return ProgramRun(0, "[00:01.420 --> 00:04.020]  Our harbor wakes up.\n")


class FakeVideo:
    """The ``MediaSource`` port: each video request writes a small file."""

    def __init__(self):
        """Start without requests."""
        self.requests = []

    def image(self, url):
        raise AssertionError("transcribe never gets an image")

    def video(self, shortcode, item, target, browser=None):
        self.requests.append((shortcode, item))
        Path(target).parent.mkdir(parents=True, exist_ok=True)
        Path(target).write_bytes(b"\x00\x00\x00\x18ftypmp42")


@pytest.fixture
def media(ports, monkeypatch):
    runner, video = FakeRunner(), FakeVideo()
    ports.runner, ports.video = runner, video

    def make(login=None):
        source = MediaPorts(cli.make_post_ports(login), video, FfmpegCutter(runner))
        return TranscribePorts(source, WhisperTranscriber(runner))

    monkeypatch.setattr(cli, "make_transcribe_ports", make)
    return ports


def invoke(capsys, *args):
    code = cli.run(list(args))
    captured = capsys.readouterr()
    assert captured.err in ("", PROGRESS + "\n")
    return code, decode(captured.out)


def program_calls(media):
    return [call for call in media.runner.calls if call[0] == "whisper-ctranslate2"]


def test_a_reel_with_speech_gives_the_segments_with_times(capsys, media, cache_dir):
    code, out = invoke(capsys, "transcribe", SPOKEN)
    assert code == 0
    assert re.fullmatch(
        r"4 segments in item 1, made on this machine in \d+ s", out["transcript"]
    )
    texts = [
        "Our harbor wakes up. A bell starts to ring.",
        "Small boats move past a row of blue houses and under a wooden bridge,",
        "each with a little flag and a lamp to guide it back to port.",
        "Our teams are rowing as one.",
    ]
    assert out["size"] == f"{sum(map(len, texts))} chars"
    assert out["segments"][0] == {"start": "0:01", "end": "0:04", "text": texts[0]}
    assert [row["text"] for row in out["segments"]] == texts
    assert out["help"] == [FIND_HINT, AT_HINT]
    kept = json.loads((cache_dir / SPOKEN / "transcript-1.json").read_text())
    assert kept["language"] is None
    assert kept["segments"][0] == {"start": 1.42, "end": 4.02, "text": texts[0]}
    assert media.video.requests == [(SPOKEN, None)]


def test_the_programs_get_the_decided_command_lines(capsys, media):
    invoke(capsys, "transcribe", SPOKEN)
    audio, program = media.runner.calls
    assert audio[0] == "ffmpeg"
    assert audio[audio.index("-i") + 1].endswith(f"/{SPOKEN}/media/video-1.mp4")
    assert audio[audio.index("-map") + 1] == "0:a:0"
    assert (audio[audio.index("-ac") + 1], audio[audio.index("-ar") + 1]) == (
        "1",
        "16000",
    )
    folder = str(media.runner.folders[0])
    assert program == [
        "whisper-ctranslate2",
        f"{folder}/audio.wav",
        *("--model", "large-v3-turbo", "--device", "cpu", "--compute_type", "int8"),
        *("--vad_filter", "True", "--output_format", "json", "--output_dir", folder),
    ]
    assert not Path(folder).exists(), "the audio and the program output are deleted"


def test_the_program_gets_no_prompt_also_for_a_post_with_a_caption(capsys, media):
    # The prompt added words that are not in the speech (transcription.md,
    # "Names and an initial prompt"), so the caption never goes to the program.
    _, post = invoke(capsys, "post", SPOKEN)
    assert "#PaperHarbor" in post["post"]["caption"]
    invoke(capsys, "transcribe", SPOKEN)
    (program,) = program_calls(media)
    for flag in ("--initial_prompt", "--hotwords", "--prefix"):
        assert flag not in program
    assert not any("PaperHarbor" in word for word in program)


def test_a_second_call_reads_the_cache_and_runs_nothing(capsys, media):
    invoke(capsys, "transcribe", SPOKEN)
    calls, log = len(media.runner.calls), len(media.log)
    code, out = invoke(capsys, "transcribe", SPOKEN)
    assert code == 0
    assert out["transcript"] == "4 segments in item 1, from the cache"
    assert len(out["segments"]) == 4
    assert len(media.runner.calls) == calls
    assert len(media.log) == log, "no request and no pause"
    assert media.video.requests == [(SPOKEN, None)]


def test_find_searches_the_transcript_after_transcribe(capsys, media):
    _, before = invoke(capsys, "find", SPOKEN, "rowing")
    assert before["hits"] == []
    invoke(capsys, "transcribe", SPOKEN)
    code, out = invoke(capsys, "find", SPOKEN, "rowing")
    assert code == 0
    assert out["matches"] == "1 for 'rowing'"
    assert out["searched"] == "the caption, 12 comments and the transcript of item 1"
    assert out["hits"] == [
        {"in": "transcript", "time": "0:14", "text": "Our teams are rowing as one."}
    ]


def test_post_reports_the_cached_transcript(capsys, media):
    _, before = invoke(capsys, "post", SPOKEN)
    assert before["signals"]["transcript"] == (
        "not made (Instagram gives no captions for a video)"
    )
    assert any("instagram-axi transcribe" in hint for hint in before["help"])
    invoke(capsys, "transcribe", SPOKEN)
    _, after = invoke(capsys, "post", SPOKEN)
    assert after["signals"]["transcript"] == "4 segments, 200 chars"
    assert not any("instagram-axi transcribe" in hint for hint in after["help"])
    assert FIND_HINT in after["help"]


def test_a_language_is_a_different_cache_entry(capsys, media, cache_dir):
    invoke(capsys, "transcribe", SPOKEN, "--language", "EN")
    assert program_calls(media)[0][-2:] == ["--language", "en"]
    kept = json.loads((cache_dir / SPOKEN / "transcript-1.json").read_text())
    assert kept["language"] == "en"
    _, out = invoke(capsys, "transcribe", SPOKEN, "--language=en")
    assert out["transcript"].endswith("from the cache")
    _, out = invoke(capsys, "transcribe", SPOKEN)
    assert out["transcript"].startswith("4 segments in item 1, made")
    assert "--language" not in program_calls(media)[1]
    assert media.video.requests == [(SPOKEN, None)], "the video is got once"


AT_HINT = (
    f"If you can read images, run `instagram-axi frames {SPOKEN} --at 0:01` to "
    "see the frames near 0:01"
)
VIDEO_HINT = (
    f"If you can read images, run `instagram-axi frames {SPOKEN}` to see 12 frames "
    "on 1 contact sheet, about 550000 bytes"
)
ITEM_HINT = (
    f"If you can read images, run `instagram-axi frames {CAROUSEL} --item 3` to "
    "see frames of video item 3"
)


def test_a_long_transcript_is_cut_at_a_segment(capsys, media, monkeypatch):
    monkeypatch.setattr(transcript, "TEXT_LIMIT", 120)
    _, out = invoke(capsys, "transcribe", SPOKEN)
    assert out["size"] == "200 chars and 112 shown"
    assert len(out["segments"]) == 2
    assert out["help"][0] == (
        f"Run `instagram-axi transcribe {SPOKEN} --full` to see the complete transcript"
    )
    _, full = invoke(capsys, "transcribe", SPOKEN, "--full")
    assert (full["size"], len(full["segments"])) == ("200 chars", 4)
    assert full["help"] == [FIND_HINT, AT_HINT]


def test_the_frames_hint_names_the_first_segment(capsys, media, monkeypatch):
    monkeypatch.setitem(cli.COMMANDS, "frames", FRAMES)
    _, out = invoke(capsys, "transcribe", SPOKEN)
    assert out["help"][-1] == (
        f"If you can read images, run `instagram-axi frames {SPOKEN} --at 0:01` to "
        "see the frames near 0:01"
    )


def test_no_speech_is_a_definite_empty_state(capsys, media, cache_dir, monkeypatch):
    media.runner.output = NO_SPEECH
    code, out = invoke(capsys, "transcribe", SPOKEN)
    assert (code, out) == (
        0,
        {
            "transcript": "0 segments in item 1 (no speech found in the audio)",
            "help": [VIDEO_HINT],
        },
    )
    kept = json.loads((cache_dir / SPOKEN / "transcript-1.json").read_text())
    assert kept == {"version": 2, "language": None, "segments": []}
    _, again = invoke(capsys, "transcribe", SPOKEN)
    assert again == out
    assert len(program_calls(media)) == 1
    _, post = invoke(capsys, "post", SPOKEN)
    assert post["signals"]["transcript"] == "0 segments (no speech found in the audio)"
    monkeypatch.setitem(cli.COMMANDS, "frames", FRAMES)
    _, hinted = invoke(capsys, "transcribe", SPOKEN)
    assert hinted["help"] == [VIDEO_HINT]


def test_video_items_without_audio_need_no_download(capsys, media):
    code, out = invoke(capsys, "transcribe", CAROUSEL)
    assert (code, out) == (
        0,
        {
            "transcript": "0 segments (the 3 video items have no audio stream)",
            "help": [ITEM_HINT],
        },
    )
    _, item = invoke(capsys, "transcribe", CAROUSEL, "--item", "3")
    assert item == {
        "transcript": "0 segments (item 3 has no audio stream)",
        "help": [ITEM_HINT],
    }
    _, image = invoke(capsys, "transcribe", CAROUSEL, "--item", "1")
    assert image == {
        "transcript": "0 segments (item 1 is an image)",
        "help": [
            f"Run `instagram-axi slides {CAROUSEL} --item 1` to see slide 1 at full size"
        ],
    }
    _, single = invoke(capsys, "transcribe", IMAGE)
    assert single == {
        "transcript": "0 segments (the post has no video)",
        "help": [
            (
                f"If you can read images, run `instagram-axi slides {IMAGE}` to see "
                "the image at full size"
            )
        ],
    }
    assert (media.video.requests, media.runner.calls) == ([], [])


def test_a_video_file_without_an_audio_stream_is_an_empty_state(
    capsys, media, cache_dir
):
    media.runner.runs["ffmpeg"] = NO_STREAM
    code, out = invoke(capsys, "transcribe", SPOKEN)
    assert (code, out) == (
        0,
        {
            "transcript": "0 segments (the video has no audio stream)",
            "help": [VIDEO_HINT],
        },
    )
    assert program_calls(media) == []
    assert not (cache_dir / SPOKEN / "transcript-1.json").exists()


@pytest.mark.parametrize(
    ("program", "install"),
    [
        ("whisper-ctranslate2", "Install it: `uv tool install whisper-ctranslate2`"),
        (
            "ffmpeg",
            (
                "Install ffmpeg: brew install ffmpeg. Without Homebrew, use the "
                "package manager of the operating system."
            ),
        ),
    ],
)
def test_an_absent_program_gives_the_install_hint(capsys, media, program, install):
    media.runner.absent.add(program)
    code, out = invoke(capsys, "transcribe", SPOKEN)
    assert code == 1
    assert out == {"error": f"{program} is not on PATH", "help": [install, EXAMINE]}


def test_a_failed_program_gives_its_last_line_and_no_retry(capsys, media, cache_dir):
    media.runner.runs["whisper-ctranslate2"] = ProgramRun(
        1, "", "Traceback (most recent call last):\nRuntimeError: CUDA out of memory\n"
    )
    code, out = invoke(capsys, "transcribe", SPOKEN)
    assert code == 1
    assert out == {
        "error": "the transcription failed: RuntimeError: CUDA out of memory",
        "help": [EXAMINE],
    }
    assert len(program_calls(media)) == 1
    assert not (cache_dir / SPOKEN / "transcript-1.json").exists()


def test_a_program_without_a_json_output_is_a_failure(capsys, media, tmp_path):
    media.runner.output = tmp_path / "broken.json"
    media.runner.output.write_text("[]")
    code, out = invoke(capsys, "transcribe", SPOKEN)
    assert code == 1
    assert (
        out["error"] == "the transcription failed: the program wrote no JSON transcript"
    )


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ((CAROUSEL, "--item", "9"), "--item 9 is out of range; the post has 7 items"),
        ((SPOKEN, "--item", "2"), "--item 2 is out of range; the post has 1 item"),
        ((SPOKEN, "--item", "0"), "--item needs a whole number from 1"),
        (
            (SPOKEN, "--language", "english"),
            "--language needs a language code of 2 or 3 letters, for example en",
        ),
        ((SPOKEN, "--language"), transcript.LANGUAGE_MESSAGE),
        ((SPOKEN, "--full=yes"), "--full takes no value"),
    ],
)
def test_usage_errors_exit_2(capsys, media, args, message):
    code, out = invoke(capsys, "transcribe", *args)
    assert (code, out["error"]) == (2, message)
    assert out["flags"] == [
        "--item",
        "--language",
        "--full",
        "--cookies-from-browser",
        "--help",
    ]
    assert media.runner.calls == []


def test_the_cause_of_a_run_that_timed_out():
    assert cause(ProgramRun(-1, timed_out=True), 3600) == (
        "the program did not finish in 3600 s"
    )
    assert cause(ProgramRun(3), 60) == "the program stopped with exit code 3"
    assert len(cause(ProgramRun(1, "", "x" * 500), 60)) == 200


def write_program(folder: Path, name: str, body: str) -> None:
    path = folder / name
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(0o755)


def test_the_adapter_runs_programs_on_path_and_deletes_its_files(tmp_path, monkeypatch):
    folder = tmp_path / "bin"
    folder.mkdir()
    seen = tmp_path / "seen"
    write_program(folder, "ffmpeg", 'for last; do :; done; printf RIFF > "$last"\n')
    write_program(
        folder,
        "whisper-ctranslate2",
        'while [ "$1" != "--output_dir" ]; do shift; done\n'
        f'echo "$2" > "{seen}"; cp "{RECORDED}" "$2/audio.json"\n',
    )
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")
    video = tmp_path / "video.mp4"
    video.write_bytes(b"video")
    result = WhisperTranscriber(LocalPrograms()).transcribe(str(video), None)
    assert result.output is not None
    assert len(result.output["segments"]) == 4
    assert result.seconds >= 0
    assert not Path(seen.read_text().strip()).exists()


def video_post(kind, *audio):
    items = tuple(Item(n, True, 1080, 1920, sound) for n, sound in enumerate(audio, 1))
    return Post(
        *("C0ffeeCode1", kind, "", "", "", "", None, None, None, 0),
        same_text=None,
        views=None,
        duration=30.0,
        credit=None,
        items=items,
        embed=True,
    )


def test_the_rules_for_a_carousel_and_a_silent_video():
    carousel = video_post("carousel", False, True)
    assert transcript.select(carousel, None) == (carousel.items[1], "")
    assert transcribe_hint(carousel, (2,)) is None
    hint = transcribe_hint(carousel, ())
    assert hint is not None
    assert hint.text == (
        "Run `instagram-axi transcribe C0ffeeCode1 --item 2` to make a transcript of "
        "video item 2 on this machine"
    )
    silent = video_post("reel", False)
    assert transcript.select(silent, None) == (
        silent.items[0],
        "the video has no audio stream",
    )
    found = [transcript.Span(0.0, 1.0, "word " * 10)]
    hint = transcript.made_hints(carousel, carousel.items[1], found, True, "en")[0]
    assert hint.text.startswith(
        "Run `instagram-axi transcribe C0ffeeCode1 --item 2 --language en --full`"
    )


def test_a_segment_without_times_or_text_is_left_out():
    data = {"segments": [{"start": 1, "end": 2, "text": " "}, "x", {"text": "a"}]}
    assert transcript.spans(data) == []
    assert transcript.spans({"segments": None}) is None
    assert transcript.cached({"language": "en", "segments": []}, None) is None


WHISPER = FIXTURES / "whisper"
NO_SPEECH_LINE = "0 segments in item 1 (no speech found in the audio)"


def test_the_clip_without_speech_gives_0_segments_with_the_cause(
    capsys, media, cache_dir
):
    media.runner.output = WHISPER / "FX_Post_056.json"
    code, out = invoke(capsys, "transcribe", SPOKEN)
    assert (code, out["transcript"]) == (0, NO_SPEECH_LINE)
    assert "segments" not in out
    kept = json.loads((cache_dir / SPOKEN / "transcript-1.json").read_text())
    assert kept == {"version": 2, "language": None, "segments": []}
    _, again = invoke(capsys, "transcribe", SPOKEN)
    assert again == out
    assert len(program_calls(media)) == 1, "the cache keeps the no-speech result"
    _, found = invoke(capsys, "find", SPOKEN, "you")
    assert not any(hit["in"] == "transcript" for hit in found["hits"])


def test_the_music_only_reel_with_a_false_i_gives_0_segments(capsys, media):
    media.runner.output = WHISPER / "FX_Post_001.json"
    _, out = invoke(capsys, "transcribe", SPOKEN)
    assert out["transcript"] == NO_SPEECH_LINE


def test_the_reel_with_speech_keeps_its_18_segments(capsys, media):
    media.runner.output = WHISPER / "FX_Post_026.json"
    _, out = invoke(capsys, "transcribe", SPOKEN, "--full")
    assert re.fullmatch(
        r"18 segments in item 1, made on this machine in \d+ s", out["transcript"]
    )
    assert len(out["segments"]) == 18
    assert out["segments"][1]["text"] == "basket."


def test_a_short_true_utterance_stays(capsys, media):
    media.runner.output = WHISPER / "yes-constructed.json"
    _, out = invoke(capsys, "transcribe", SPOKEN)
    assert out["segments"] == [{"start": "0:01", "end": "0:01", "text": "Yes."}]


def test_a_cache_file_before_the_rule_is_made_again(capsys, media, cache_dir):
    media.runner.output = WHISPER / "FX_Post_056.json"
    path = cache_dir / SPOKEN / "transcript-1.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    old = {"language": None, "segments": [{"start": 0.0, "end": 2.0, "text": "You"}]}
    path.write_text(json.dumps(old))
    _, searched = invoke(capsys, "find", SPOKEN, "you")
    assert not any(hit["in"] == "transcript" for hit in searched["hits"])
    assert searched["searched"].endswith("(no transcript)")
    _, out = invoke(capsys, "transcribe", SPOKEN)
    assert out["transcript"] == NO_SPEECH_LINE
    assert len(program_calls(media)) == 1
    assert json.loads(path.read_text())["version"] == 2


@pytest.mark.parametrize(
    ("text", "logprob", "false"),
    [
        (" You", -0.867, True),
        ("Thanks for watching!", -0.9, True),
        (" Thank you.", -0.2, False),
        (" You", None, False),
        (" You", True, False),
        (" Yes.", -0.9, False),
        (" You know it.", -0.9, False),
    ],
)
def test_a_false_segment_needs_a_known_phrase_and_a_low_logprob(text, logprob, false):
    assert speech.false_segment(text, logprob) is false
