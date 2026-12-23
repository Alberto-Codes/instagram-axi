"""The ``frames`` command on a small local video that ``ffmpeg`` makes.

The post data comes from the constructed fixtures, and the video download is a
fake that copies the local video into the cache, so no test contacts the
network. The real frame cutter and the real video cutter run on the video.
"""

import json
import shutil
from pathlib import Path

import pytest
from fakes import embed_page
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.adapters.cutter import FfmpegCutter
from instagram_axi.adapters.frames import FfmpegFrames, parse_scan
from instagram_axi.adapters.programs import LocalPrograms
from instagram_axi.application.frames import FramesPorts
from instagram_axi.application.media import MediaPorts
from instagram_axi.application.transcribe import TranscribePorts
from instagram_axi.domain.frames import (
    at_time,
    cell_height,
    clock,
    distinct_changes,
    frame_count,
    scene_moments,
    window_moments,
)
from instagram_axi.domain.media import jpeg_size
from instagram_axi.ports import (
    CutError,
    DownloadError,
    ProgramRun,
    Transcription,
    VideoScan,
)

FFMPEG = shutil.which("ffmpeg")
pytestmark = pytest.mark.skipif(FFMPEG is None, reason="ffmpeg is not on PATH")
REEL = "FX_Post_001"
CAROUSEL = "FX_Post_017"
IMAGE = "FX_Post_020"
PAUSE = ("sleep", 4.0)
TRANSCRIBE_HINT = (
    "Run `instagram-axi transcribe FX_Post_001` to make a transcript, so that "
    "each moment shows what is said"
)


def make_video(path, shots):
    """Make a video of 64 x 112 pixels from (color, seconds) shots at 10 fps."""
    argv = [FFMPEG or "ffmpeg", "-nostdin", "-v", "error"]
    for color, seconds in shots:
        argv += ["-f", "lavfi", "-i", f"color=c={color}:s=64x112:d={seconds}:r=10"]
    inputs = "".join(f"[{n}]" for n in range(len(shots)))
    argv += [
        *("-filter_complex", f"{inputs}concat=n={len(shots)}:v=1:a=0"),
        *("-c:v", "libx264", "-pix_fmt", "yuv420p", "-y", str(path)),
    ]
    made = LocalPrograms().run(argv, 120)
    assert made is not None and made.code == 0, made
    return path


# The lengths and the scene changes of the sample posts, measured on
# 2026-11-13: the duration of the post data and the shots between the changes.
SHORT = (6.267, [("gray", 6.3)])
ONE_CHANGE = (13.746, [("red", 7), ("blue", 6.8)])
EIGHT_CHANGES = (
    53.45,
    [
        ("red", 7.9),
        ("blue", 9.3),
        ("white", 2.6),
        ("black", 5.8),
        ("green", 4.8),
        ("black", 4.7),
        ("yellow", 4.3),
        ("navy", 4.2),
        ("white", 9.9),
    ],
)


@pytest.fixture(scope="module")
def videos(tmp_path_factory):
    """Make the short video, the video with 1 change and the one with 8."""
    folder = tmp_path_factory.mktemp("lengths")
    return {
        name: make_video(folder / f"{name}.mp4", shots)
        for name, (_, shots) in [
            ("short", SHORT),
            ("one", ONE_CHANGE),
            ("eight", EIGHT_CHANGES),
        ]
    }


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    """Make a 6 s video of 64 x 112 pixels: red, blue, then a test pattern."""
    path = tmp_path_factory.mktemp("video") / "three-scenes.mp4"
    scenes = ["color=c=red:", "color=c=blue:", "testsrc="]
    argv = [FFMPEG or "ffmpeg", "-nostdin", "-v", "error"]
    for scene in scenes:
        argv += ["-f", "lavfi", "-i", f"{scene}s=64x112:d=2:r=10"]
    argv += [
        *("-filter_complex", "[0][1][2]concat=n=3:v=1:a=0"),
        *("-c:v", "libx264", "-pix_fmt", "yuv420p", "-y", str(path)),
    ]
    made = LocalPrograms().run(argv, 60)
    assert made is not None and made.code == 0, made
    return path


class FakeSource:
    """The ``MediaSource`` port: each video download copies the local video."""

    def __init__(self, log, video):
        """Keep the shared log and the local video; no download fails."""
        self.log, self.video_file, self.failure = log, video, ""

    def image(self, url):
        raise AssertionError("frames never gets an image")

    def video(self, shortcode, item, target, browser=None):
        self.log.append(("video", item))
        if self.failure:
            raise DownloadError(self.failure)
        Path(target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.video_file, target)


class AbsentPrograms:
    def run(self, argv, timeout):
        return None


class EmptyVideo:
    """A video cutter that finds a video without frames."""

    def scan(self, video, threshold):
        return VideoScan(0.0, 64, 112, ())

    def frame(self, video, seconds):
        raise AssertionError("no frame to cut")


@pytest.fixture
def media(ports, monkeypatch, video):
    source = FakeSource(ports.log, video)
    programs = LocalPrograms()
    ports.source = source
    ports.cutter, ports.video = FfmpegCutter(programs), FfmpegFrames(programs)
    monkeypatch.setattr(
        cli,
        "make_frames_ports",
        lambda login=None: FramesPorts(
            MediaPorts(cli.make_post_ports(login), source, ports.cutter), ports.video
        ),
    )
    return ports


def invoke(capsys, *args):
    code = cli.run(list(args))
    captured = capsys.readouterr()
    assert captured.err == ""
    return code, decode(captured.out)


def test_scene_changes_come_first_and_gaps_fill_up_to_max(capsys, media, video):
    code, out = invoke(capsys, "frames", REEL)
    assert code == 0
    assert out["frames"] == "12 from scenes (2 changes above 0.3 and 10 to fill gaps)"
    assert out["source"] == "video 64x112, 0:06"
    sheet = Path(out["files"][0]["path"])
    assert sheet.name == "sheet-frames-1-count12-1.jpg"
    assert out["files"][0]["covers"] == "0:00.4-0:05.5"
    assert out["files"][0]["bytes"] == sheet.stat().st_size
    width, height = jpeg_size(sheet.read_bytes()) or (0, 0)
    assert width > 4 * 320, "4 frames of 320 pixels in a row"
    assert height > 3 * 568, "3 rows of 9:16 frames with their label strips"
    reasons = {row["time"]: row["reason"] for row in out["moments"]}
    assert (reasons["0:02"], reasons["0:04"]) == ("scene", "scene")
    assert list(reasons.values()).count("gap") == 10
    assert {row["text"] for row in out["moments"]} == {"-"}
    assert out["downloaded"] == video.stat().st_size
    assert out["help"] == [
        (
            "If you can read images, run `instagram-axi frames FX_Post_001 --at 0:00` "
            "to see 4 frames near 0:00 on 1 contact sheet, about 180000 bytes"
        ),
        TRANSCRIBE_HINT,
        "Run `instagram-axi cache` to see the size of the files in the cache",
    ], "the Reel has an audio stream and no transcript"
    assert media.log == [("data", REEL), PAUSE, ("embed", REEL), PAUSE, ("video", None)]


def test_max_keeps_the_largest_changes_and_hints_the_rest(capsys, media):
    _, out = invoke(capsys, "frames", REEL, "--max", "1")
    assert out["frames"] == "1 from scenes (1 of 2 changes above 0.3)"
    assert out["moments"] == [{"time": "0:04", "reason": "scene", "text": "-"}]
    assert out["help"][0] == (
        "Run `instagram-axi frames FX_Post_001 --max 2` to see all 2 scene changes"
    )
    _, out = invoke(capsys, "frames", REEL, "--max=3")
    assert [(row["time"], row["reason"]) for row in out["moments"]] == [
        ("0:01", "gap"),
        ("0:02", "scene"),
        ("0:04", "scene"),
    ], "the middle of the longest gap, the first at the same length"


def test_a_second_call_uses_the_video_and_the_frames_in_the_cache(capsys, media):
    invoke(capsys, "frames", REEL)
    media.log.clear()
    code, out = invoke(capsys, "frames", REEL)
    assert (code, media.log) == (0, [])
    assert out["downloaded"] == "0 (the video is in the cache)"


class SilentTranscriber:
    """The ``Transcriber`` port: a transcript without speech, no program."""

    def transcribe(self, video, language):
        assert Path(video).exists(), "transcribe got the video into the cache"
        return Transcription({"segments": []}, 1.0)


def test_frames_after_transcribe_names_the_cache(capsys, media, monkeypatch):
    def make(login=None):
        source = MediaPorts(cli.make_post_ports(login), media.source, media.cutter)
        return TranscribePorts(source, SilentTranscriber())

    monkeypatch.setattr(cli, "make_transcribe_ports", make)
    assert cli.run(["transcribe", REEL]) == 0
    capsys.readouterr()
    assert media.log[-1] == ("video", None), "transcribe downloaded the video"
    media.log.clear()
    code, out = invoke(capsys, "frames", REEL)
    assert (code, media.log) == (0, [])
    assert out["downloaded"] == "0 (the video is in the cache)"


def test_post_after_frames_gives_the_real_size(capsys, media):
    _, before = invoke(capsys, "post", REEL)
    assert before["help"][-1].endswith("about 550000 bytes")
    _, out = invoke(capsys, "frames", REEL)
    size = out["files"][0]["bytes"]
    _, after = invoke(capsys, "post", REEL)
    assert after["help"][-1] == (
        f"If you can read images, run `instagram-axi frames {REEL}` to see "
        f"12 frames on 1 contact sheet, {size} bytes"
    )
    _, again = invoke(capsys, "frames", REEL)
    assert again["files"][0]["bytes"] == size, "the sheet has the same bytes"


def test_a_sheet_of_the_older_frame_rule_is_no_record(capsys, media, cache_dir):
    invoke(capsys, "post", REEL)
    # A name with --max does not identify the frame count.
    old = cache_dir / REEL / "media" / "sheet-frames-1-max12-1.jpg"
    old.parent.mkdir(parents=True, exist_ok=True)
    old.write_bytes(b"x" * 200613)
    _, before = invoke(capsys, "post", REEL)
    assert before["help"][-1].endswith(
        "12 frames on 1 contact sheet, about 550000 bytes"
    )
    _, out = invoke(capsys, "frames", REEL)
    _, after = invoke(capsys, "post", REEL)
    size = out["files"][0]["bytes"]
    assert after["help"][-1].endswith(f"12 frames on 1 contact sheet, {size} bytes")
    assert size != old.stat().st_size


def test_at_gives_one_frame_each_second_in_the_window(capsys, media):
    _, out = invoke(capsys, "frames", REEL, "--at", "0:03")
    assert out["frames"] == "6 at 0:03 (3 s before and after each time)"
    assert [row["time"] for row in out["moments"]] == [
        "0:00",
        "0:01",
        "0:02",
        "0:03",
        "0:04",
        "0:05",
    ], "the window stops at the start and the end of the video"
    assert {row["reason"] for row in out["moments"]} == {"at"}
    assert out["files"][0]["path"].endswith("/media/sheet-at3-1-window3-max12-1.jpg")
    assert out["files"][0]["covers"] == "0:00-0:05"
    assert out["help"][0] == (
        "Run `instagram-axi frames FX_Post_001 --at 0:03 --no-sheet` to see the "
        "6 frames at full size"
    )
    _, out = invoke(capsys, "frames", REEL, "--at", "3", "--max", "2")
    assert [row["time"] for row in out["moments"]] == ["0:02", "0:03"]


def test_each_at_gives_its_own_files_and_no_sheet_gives_full_frames(capsys, media):
    args = ("--at", "1", "--at", "0:04", "--window", "1", "--no-sheet")
    _, out = invoke(capsys, "frames", REEL, *args)
    assert out["frames"] == "3 at 0:01 and 3 at 0:04 (1 s before and after each time)"
    assert [row["covers"] for row in out["files"]] == [
        "0:00",
        "0:01",
        "0:02",
        "0:03",
        "0:04",
        "0:05",
    ]
    first = Path(out["files"][0]["path"])
    assert first.name == "frame-1-0.jpg"
    assert jpeg_size(first.read_bytes()) == (64, 112), "the size of the video"
    assert out["help"] == [
        TRANSCRIBE_HINT,
        "Run `instagram-axi cache` to see the size of the files in the cache",
    ]
    _, out = invoke(capsys, "frames", REEL, "--at", "1", "--at", "4")
    assert len(out["files"]) == 2


def test_an_at_time_after_the_end_is_a_usage_error(capsys, media):
    code, out = invoke(capsys, "frames", REEL, "--at", "0:06")
    assert (code, out["error"]) == (
        2,
        "--at 0:06 is not before the end of the video (0:06)",
    )
    assert out["help"] == ["Run `instagram-axi frames --help` for the examples"]


@pytest.mark.parametrize(
    ("args", "error"),
    [
        (["--max", "0"], "--max needs a whole number from 1 to 100"),
        (["--max", "101"], "--max needs a whole number from 1 to 100"),
        (["--max"], "--max needs a whole number from 1 to 100"),
        (["--at", "4.5"], "invalid --at '4.5': use seconds or m:ss"),
        (["--at", "1:75"], "invalid --at '1:75': use seconds or m:ss"),
        (["--window", "2"], "--window needs --at"),
        (["--at", "1", "--window", "11"], "--window needs a whole number from 1 to 10"),
        (["--item", "0"], "--item needs a whole number from 1"),
        (["--no-sheet=yes"], "--no-sheet takes no value"),
    ],
)
def test_an_invalid_flag_is_a_usage_error_before_any_request(
    capsys, media, args, error
):
    code, out = invoke(capsys, "frames", REEL, *args)
    assert (code, out["error"]) == (2, error)
    assert media.log == []


def test_a_carousel_uses_its_first_video_item_or_the_item(capsys, media):
    _, out = invoke(capsys, "frames", CAROUSEL, "--max", "2")
    assert out["frames"] == "2 from scenes in item 3 (2 changes above 0.3)"
    assert out["files"][0]["path"].endswith("/media/sheet-frames-3-count2-1.jpg")
    assert ("video", 3) in media.log
    assert out["help"][0].startswith(
        "If you can read images, run `instagram-axi frames FX_Post_017 --item 3 --at "
    )
    _, out = invoke(capsys, "frames", CAROUSEL, "--item", "4", "--max", "2")
    assert out["frames"] == "2 from scenes (2 changes above 0.3)"
    code, out = invoke(capsys, "frames", CAROUSEL, "--item", "9")
    assert (code, out["error"]) == (2, "--item 9 is out of range; the post has 7 items")


def test_an_image_item_or_a_post_without_video_is_an_empty_result(capsys, media):
    code, out = invoke(capsys, "frames", CAROUSEL, "--item", "1")
    assert (code, out) == (
        0,
        {
            "frames": "0 (item 1 is an image)",
            "help": [
                (
                    "Run `instagram-axi slides FX_Post_017 --item 1` to see slide 1 "
                    "at full size"
                )
            ],
        },
    )
    code, out = invoke(capsys, "frames", IMAGE)
    assert (code, out) == (
        0,
        {
            "frames": "0 (the post has no video)",
            "help": [
                (
                    "If you can read images, run `instagram-axi slides FX_Post_020` "
                    "to see the image"
                )
            ],
        },
    )
    assert ("video", None) not in media.log


def test_a_video_without_frames_is_an_empty_result(capsys, media):
    media.video = EmptyVideo()
    code, out = invoke(capsys, "frames", REEL)
    assert (code, out["frames"]) == (0, "0 (the video has no frames to cut)")
    assert out["help"] == [
        "Run `instagram-axi post FX_Post_001` to see the signals of the post"
    ]


def test_an_absent_frame_cutter_cannot_make_the_image_files(capsys, media):
    media.video = FfmpegFrames(AbsentPrograms())
    code, out = invoke(capsys, "frames", REEL)
    assert (code, out) == (
        1,
        {
            "error": "cannot make the image files",
            "help": ["Run `instagram-axi doctor` to examine the external programs"],
        },
    )


def test_a_failed_video_download_stops_the_command(capsys, media, cache_dir):
    media.source.failure = "ERROR: [Instagram] FX_Post_001: no video formats"
    code, out = invoke(capsys, "frames", REEL)
    assert (code, out["error"]) == (1, "cannot get the video of this post")
    assert not (cache_dir / REEL / "media").exists()


def test_the_text_of_each_moment_comes_from_the_transcript(capsys, media, cache_dir):
    _, out = invoke(capsys, "frames", REEL, "--at", "1", "--window", "1")
    assert out["help"][1] == TRANSCRIBE_HINT
    path = cache_dir / REEL / "transcript-1.json"
    empty = {"version": 2, "language": None, "segments": []}
    path.write_text(json.dumps(empty), encoding="utf-8")
    _, out = invoke(capsys, "frames", REEL, "--at", "1", "--window", "1")
    assert all(set(row) == {"time", "reason"} for row in out["moments"]), (
        "no speech in the audio gives no text column"
    )
    assert TRANSCRIBE_HINT not in out["help"], "an empty transcript is a transcript"
    segments = [
        {"start": 0.5, "end": 1.5, "text": " Along a quiet\n river bend"},
        {"start": 1.5, "end": 9, "text": "word " * 40},
        {"start": 1.8, "end": 2, "text": "  "},
    ]
    data = {"version": 2, "language": "en", "segments": segments}
    path.write_text(json.dumps(data), encoding="utf-8")
    _, out = invoke(capsys, "frames", REEL, "--at", "1", "--window", "1")
    texts = [row["text"] for row in out["moments"]]
    assert texts[0] == "-"
    assert texts[1] == "Along a quiet river bend"
    assert texts[2].endswith(" ...")
    assert len(texts[2]) <= 124
    assert not any("transcribe" in hint for hint in out["help"])


def test_parse_scan_reads_the_duration_the_size_and_the_changes():
    log = (
        "  Duration: 00:01:02.50, start: 0.000000, bitrate: 8 kb/s\n"
        "  Stream #0:0[0x1](und): Video: h264 (High) (avc1 / 0x31637661), "
        "yuv420p(progressive), 1080x1920 [SAR 1:1 DAR 9:16], 30 fps\n"
        "[Parsed_metadata_2 @ 0x1] frame:0    pts:20480   pts_time:2.377\n"
        "[Parsed_metadata_2 @ 0x1] lavfi.scene_score=0.351000\n"
        "[Parsed_metadata_2 @ 0x1] lavfi.scene_score=0.9\n"
    )
    assert parse_scan(log) == VideoScan(62.5, 1080, 1920, ((2.377, 0.351),))
    assert parse_scan("no input") is None


def a_reel_of(media, videos, name, duration):
    """Make the Reel fixture give ``duration`` and download the video ``name``."""
    media.embed.pages[REEL] = embed_page(REEL, duration)
    media.source.video_file = videos[name]


def test_a_short_video_without_a_change_gives_fewer_frames_and_the_cause(
    capsys, media, videos
):
    a_reel_of(media, videos, "short", SHORT[0])
    _, out = invoke(capsys, "frames", REEL)
    assert out["frames"] == (
        "4 from scenes (0 changes above 0.3 and 4 to fill gaps; the video is 0:06)"
    )
    assert [(row["time"], row["reason"]) for row in out["moments"]] == [
        ("0:01.3", "gap"),
        ("0:02.5", "gap"),
        ("0:03.8", "gap"),
        ("0:05", "gap"),
    ], "the gap frames divide the video into equal parts"
    _, out = invoke(capsys, "frames", REEL, "--max", "20")
    assert len(out["moments"]) == 4, "--max is a maximum, not a target"
    _, out = invoke(capsys, "frames", REEL, "--max", "2")
    assert out["frames"] == "2 from scenes (0 changes above 0.3 and 2 to fill gaps)"


def test_one_change_is_singular_and_the_video_length_limits_the_frames(
    capsys, media, videos
):
    a_reel_of(media, videos, "one", ONE_CHANGE[0])
    _, out = invoke(capsys, "frames", REEL)
    assert out["frames"] == (
        "9 from scenes (1 change above 0.3 and 8 to fill gaps; the video is 0:14)"
    )
    _, out = invoke(capsys, "frames", REEL, "--max", "1")
    assert out["frames"] == "1 from scenes (1 change above 0.3)"


def test_a_video_of_0_53_with_8_changes_continues_to_give_12(capsys, media, videos):
    a_reel_of(media, videos, "eight", EIGHT_CHANGES[0])
    _, out = invoke(capsys, "frames", REEL)
    assert out["frames"] == "12 from scenes (8 changes above 0.3 and 4 to fill gaps)"
    assert len(out["moments"]) == 12


@pytest.mark.parametrize(
    ("name", "length", "count", "size"),
    [
        ("short", SHORT, 4, 190000),
        ("one", ONE_CHANGE, 9, 410000),
        ("eight", EIGHT_CHANGES, 12, 550000),
    ],
)
def test_the_hint_of_post_agrees_with_the_count_of_frames(
    capsys, media, videos, name, length, count, size
):
    a_reel_of(media, videos, name, length[0])
    _, post = invoke(capsys, "post", REEL)
    assert post["help"][-1] == (
        f"If you can read images, run `instagram-axi frames {REEL}` to see "
        f"{count} frames on 1 contact sheet, about {size} bytes"
    )
    _, out = invoke(capsys, "frames", REEL)
    assert len(out["moments"]) == count


def test_the_max_hint_shows_only_when_a_larger_max_writes_more_frames(
    capsys, media, videos
):
    a_reel_of(media, videos, "eight", EIGHT_CHANGES[0])
    _, out = invoke(capsys, "frames", REEL, "--max", "4")
    assert out["help"][0] == (
        "Run `instagram-axi frames FX_Post_001 --max 8` to see all 8 scene changes"
    )


def test_the_selection_rules():
    assert at_time("75") == 75
    assert at_time("1:04") == 64
    assert (clock(4.0), clock(4.25), clock(64.0)) == ("0:04", "0:04.2", "1:04")
    assert cell_height(0, 0) == cell_height(1080, 1920) == 568
    assert distinct_changes(((30.82, 0.68), (30.86, 0.32), (31.07, 0.49))) == [30.82], (
        "the frames of one flash are one change"
    )
    assert scene_moments([], 0.2, 12) == [], "no gap is longer than 2 steps"
    assert (frame_count(0.2, 12), frame_count(1.0, 12), frame_count(60.0, 12)) == (
        0,
        1,
        12,
    )
    assert frame_count(60.0, 100) == 40, "one frame for each 1.5 s"
    assert [m.time for m in window_moments(0, 3, 2.5, 12)] == [0.0, 1.0, 2.0]


class OneRun:
    """The ``Programs`` port with one result for each run."""

    def __init__(self, result):
        """Keep the result."""
        self.result = result

    def run(self, argv, timeout):
        return self.result


@pytest.mark.parametrize(
    "result", [None, ProgramRun(1, "", "Invalid data"), ProgramRun(0, "", "no log")]
)
def test_the_video_cutter_reports_a_failed_or_absent_program(result, video):
    cutter = FfmpegFrames(OneRun(result))
    with pytest.raises(CutError):
        cutter.scan(str(video), 0.3)
    with pytest.raises(CutError):
        cutter.frame(str(video), 1.0)


def test_a_cache_that_cannot_be_written_is_a_cache_error(capsys, media, cache_dir):
    cache_dir.parent.mkdir(parents=True)
    cache_dir.write_text("not a directory", encoding="utf-8")
    code, out = invoke(capsys, "frames", REEL)
    assert code == 1
    assert out["error"] == "cannot read the cache: not a directory"


def test_without_a_duration_the_hint_of_post_gives_the_maximum(capsys, media):
    media.embed.pages[REEL] = (200, '{"pageID":"httpErrorPage"}')
    _, post = invoke(capsys, "post", REEL)
    assert post["help"][-1] == (
        f"If you can read images, run `instagram-axi frames {REEL}` to see "
        "up to 12 frames on 1 contact sheet, about 550000 bytes"
    )
