"""The ``slides`` command on the constructed fixtures: sheets, one slide, failures.

The image requests and the frame cutter are fakes, so no test contacts the
network. ``test_media.py`` tests the real adapters.
"""

import json

import pytest
from fakes import FIXTURES, jpeg
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.adapters.cutter import FfmpegCutter
from instagram_axi.application.media import MediaPorts
from instagram_axi.domain.slides import duration
from instagram_axi.ports import DownloadError, ProgramRun

CAROUSEL = "FX_Post_017"
IMAGE = "FX_Post_020"
REEL = "FX_Post_001"
SLIDE = jpeg(1440, 1800)
NOTHING = ProgramRun(0)


class FakeSource:
    """The ``MediaSource`` port: each image request gives ``SLIDE``."""

    def __init__(self, log):
        """Keep the shared log; no image request fails."""
        self.log = log
        self.failures: list[str] = []

    def image(self, url):
        assert url.startswith("https://")
        self.log.append(("image",))
        if self.failures:
            raise DownloadError(self.failures.pop(0))
        return SLIDE

    def video(self, shortcode, item, target, browser=None):
        raise AssertionError("slides never downloads a video")


class FakeCutter:
    """The ``FrameCutter`` port: it records each sheet and gives a small JPEG."""

    def __init__(self):
        """Start without sheets."""
        self.sheets = []

    def sheet(self, images, labels, layout):
        self.sheets.append((list(images), list(labels), layout))
        return jpeg(1286, 802)


class AbsentPrograms:
    def run(self, argv, timeout):
        return None


@pytest.fixture
def media(ports, monkeypatch):
    source, cutter = FakeSource(ports.log), FakeCutter()
    ports.source, ports.cutter = source, cutter
    monkeypatch.setattr(
        cli,
        "make_media_ports",
        lambda login=None: MediaPorts(cli.make_post_ports(login), source, ports.cutter),
    )
    return ports


def invoke(capsys, *args):
    code = cli.run(list(args))
    captured = capsys.readouterr()
    progress = [line for line in captured.err.splitlines() if line]
    assert all(line.startswith("slides: getting ") for line in progress)
    return code, decode(captured.out)


def test_a_mixed_carousel_gives_one_numbered_sheet(capsys, media, cache_dir):
    code, out = invoke(capsys, "slides", CAROUSEL)
    assert code == 0
    assert out["slides"] == "7 on 1 contact sheet (4 images and the covers of 3 videos)"
    sheet = cache_dir / CAROUSEL / "media" / "sheet-slides-1.jpg"
    assert out["files"] == [
        {"path": str(sheet), "covers": "1-7", "bytes": sheet.stat().st_size}
    ]
    assert [row["type"] for row in out["items"]] == [
        "image",
        "image",
        "video",
        "video",
        "image",
        "video",
        "image",
    ]
    assert out["downloaded"] == 7 * len(SLIDE)
    assert out["help"] == [
        "Run `instagram-axi slides FX_Post_017 --item 1` to see slide 1 at full size",
        (
            "If you can read images, run `instagram-axi frames FX_Post_017 --item 3` "
            "to see frames of video item 3"
        ),
        "Run `instagram-axi cache` to see the size of the files in the cache",
    ]
    images, labels, layout = media.cutter.sheets[0]
    assert labels == ["1", "2", "3", "4", "5", "6", "7"]
    names = [path.rsplit("/", 1)[-1] for path in images]
    assert names == [
        "slide-1.jpg",
        "slide-2.jpg",
        "cover-3.jpg",
        "cover-4.jpg",
        "slide-5.jpg",
        "cover-6.jpg",
        "slide-7.jpg",
    ]
    assert (layout.columns, layout.width, layout.height, layout.label_top) == (
        4,
        320,
        400,
        True,
    )
    pause = ("sleep", 4.0)
    assert media.log == [
        ("data", CAROUSEL),
        pause,
        ("embed", CAROUSEL),
        *[pause, ("image",)] * 7,
    ], "one request at a time, with the pause before each"


REASON = "one at a time with a planned pause of 4 s between requests"


def test_the_first_line_gives_the_time_on_stderr_before_the_images(capsys, media):
    _, out = invoke(capsys, "post", CAROUSEL)
    hint_time = out["help"][-1].rsplit(", in ", 1)[1]
    media.log.clear()
    source = media.source
    lines_then = []

    def image(url):
        lines_then.append(capsys.readouterr().err)
        return FakeSource.image(source, url)

    source.image = image
    code = cli.run(["slides", CAROUSEL])
    captured = capsys.readouterr()
    assert code == 0
    first = f"slides: getting 7 images, {REASON}; about 25 s\n"
    assert hint_time == "about 25 s", "the hint and the line give the same time"
    assert lines_then[0] == first, "the line comes before the first image request"
    pause = ("sleep", 4.0)
    assert media.log == [("image",), *[pause, ("image",)] * 6], (
        "after post, each image request after the first waits 4 s"
    )
    assert "".join(lines_then) + captured.err == first, "one line only"
    assert decode(captured.out)["downloaded"] > 0, "the result is on stdout"
    assert cli.run(["slides", CAROUSEL]) == 0
    assert capsys.readouterr().err == "", "from the cache, no line"


def test_the_line_counts_the_pause_after_the_post_requests(capsys, media):
    assert cli.run(["slides", CAROUSEL, "--item", "2"]) == 0
    err = capsys.readouterr().err
    assert err == f"slides: getting 1 image, {REASON}; about 5 s\n"
    assert media.log[-2:] == [("sleep", 4.0), ("image",)]
    assert cli.run(["slides", CAROUSEL]) == 0
    err = capsys.readouterr().err
    assert err == f"slides: getting 6 images, {REASON}; about 21 s\n"


def test_the_time_agrees_with_the_measured_carousels():
    assert duration(9) == "about 33 s", "measured 32.8 s on 2026-11-13"
    assert duration(15) == "about 58 s", "measured 57.3 s on 2026-11-13"
    assert duration(1) == "about 1 s"


def test_a_second_call_uses_the_cache_and_makes_no_request(capsys, media):
    invoke(capsys, "slides", CAROUSEL)
    media.log.clear()
    code, out = invoke(capsys, "slides", CAROUSEL)
    assert code == 0
    assert out["downloaded"] == 0
    assert media.log == []
    assert len(media.cutter.sheets) == 1


def test_the_hints_name_frames_and_cache_when_they_operate(capsys, media, monkeypatch):
    for name in ("frames", "cache"):
        monkeypatch.setitem(cli.COMMANDS, name, cli.COMMANDS["post"])
    _, out = invoke(capsys, "slides", CAROUSEL)
    assert out["help"] == [
        "Run `instagram-axi slides FX_Post_017 --item 1` to see slide 1 at full size",
        (
            "If you can read images, run `instagram-axi frames FX_Post_017 --item 3` "
            "to see frames of video item 3"
        ),
        "Run `instagram-axi cache` to see the size of the files in the cache",
    ]


def test_an_image_post_gives_its_image_at_full_size(capsys, media, cache_dir):
    code, out = invoke(capsys, "slides", IMAGE)
    assert code == 0
    assert out["slides"] == "item 1 of 1 at full size (image, 1440x1800)"
    path = cache_dir / IMAGE / "media" / "slide-1.jpg"
    assert path.read_bytes() == SLIDE
    assert out["files"] == [{"path": str(path), "covers": 1, "bytes": len(SLIDE)}]
    assert out["downloaded"] == len(SLIDE)
    assert "items" not in out
    assert "help" not in out, "the last item has no next-slide hint"
    assert media.cutter.sheets == []


def test_a_video_item_gives_its_cover_and_the_next_slide(capsys, media):
    code, out = invoke(capsys, "slides", CAROUSEL, "--item", "3")
    assert code == 0
    assert out["slides"] == (
        "item 3 of 7 at full size (the cover of a video, 1440x1800)"
    )
    assert out["files"][0]["path"].endswith("/media/cover-3.jpg")
    assert out["help"][1] == (
        "Run `instagram-axi slides FX_Post_017 --item 4` to see slide 4 at full size"
    )
    _, out = invoke(capsys, "slides", CAROUSEL, "--item=3")
    assert out["downloaded"] == 0
    assert out["help"][0] == (
        "If you can read images, run `instagram-axi frames FX_Post_017 --item 3` "
        "to see frames of video item 3"
    )


def test_a_reel_gives_its_cover(capsys, media, monkeypatch):
    monkeypatch.setitem(cli.COMMANDS, "frames", cli.COMMANDS["post"])
    _, out = invoke(capsys, "slides", REEL)
    assert out["slides"] == (
        "item 1 of 1 at full size (the cover of a video, 1440x1800)"
    )
    assert out["help"] == [
        (
            "If you can read images, run `instagram-axi frames FX_Post_001` to see "
            "12 frames on 1 contact sheet, about 550000 bytes"
        )
    ]


def test_an_item_out_of_range_is_a_usage_error(capsys, media):
    code, out = invoke(capsys, "slides", CAROUSEL, "--item", "9")
    assert code == 2
    assert out == {
        "error": "--item 9 is out of range; the post has 7 items",
        "usage": "instagram-axi slides <post> [--item <n>]",
        "flags": ["--item", "--cookies-from-browser", "--help"],
        "help": [
            (
                "Run `instagram-axi slides FX_Post_017` to see all 7 slides on 1 "
                "contact sheet"
            ),
            "Run `instagram-axi slides --help` for the examples",
        ],
    }
    assert ("image",) not in media.log
    code, out = invoke(capsys, "slides", IMAGE, "--item", "2")
    assert (code, out["error"]) == (2, "--item 2 is out of range; the post has 1 item")
    assert out["help"][0] == "Run `instagram-axi slides FX_Post_020` to see all 1 slide"


@pytest.mark.parametrize(
    ("args", "error"),
    [
        (["--item", "0"], "--item needs a whole number from 1"),
        (["--item", "two"], "--item needs a whole number from 1"),
        (["--item", "٣"], "--item needs a whole number from 1"),
        (["--item"], "--item needs a whole number from 1"),
        (["--full"], "unknown flag --full for `instagram-axi slides`"),
    ],
)
def test_an_invalid_item_is_a_usage_error_before_any_request(
    capsys, media, args, error
):
    code, out = invoke(capsys, "slides", CAROUSEL, *args)
    assert (code, out["error"]) == (2, error)
    assert media.log == []


def test_an_absent_frame_cutter_cannot_make_the_sheet(capsys, media):
    media.cutter = FfmpegCutter(AbsentPrograms())
    code, out = invoke(capsys, "slides", CAROUSEL)
    assert code == 1
    assert out == {
        "error": "cannot make the image files",
        "help": ["Run `instagram-axi doctor` to examine the external programs"],
    }


def test_a_refused_image_gets_the_post_data_again_one_time(capsys, media):
    invoke(capsys, "post", CAROUSEL)
    media.log.clear()
    media.source.failures = ["media request refused: status 403"]
    code, out = invoke(capsys, "slides", CAROUSEL, "--item", "1")
    assert code == 0
    assert out["downloaded"] == len(SLIDE)
    pause = ("sleep", 4.0)
    assert media.log == [("image",), pause, ("data", CAROUSEL), pause, ("image",)]


def test_a_download_failure_stops_the_command(capsys, media):
    media.source.failures = ["media request refused: status 403"] * 2
    code, out = invoke(capsys, "slides", CAROUSEL, "--item", "1")
    assert (code, out) == (
        1,
        {
            "error": "cannot get the images of this post",
            "help": [
                "Run `instagram-axi doctor` if you think that this result is incorrect"
            ],
        },
    )
    assert [entry for entry in media.log if entry[0] == "data"] == [
        ("data", CAROUSEL),
        ("data", CAROUSEL),
    ], "the post data is got again only one time"


@pytest.mark.parametrize(
    ("text", "error"),
    [
        (
            "HTTP Error 429: Too Many Requests",
            "Instagram limits the requests from this host; wait one hour",
        ),
        ("network failure: the media request failed", "cannot reach Instagram"),
    ],
)
def test_a_rate_limit_or_a_network_failure_stops_at_once(capsys, media, text, error):
    media.source.failures = [text]
    code, out = invoke(capsys, "slides", CAROUSEL)
    assert (code, out["error"]) == (1, error)
    assert media.log.count(("image",)) == 1
    assert media.log.count(("data", CAROUSEL)) == 1


def test_a_post_without_an_image_is_an_empty_result(capsys, media):
    record = json.loads((FIXTURES / IMAGE / "yt-dlp.json").read_text())
    record["data"]["thumbnail"] = None
    media.programs.runs[IMAGE] = ProgramRun(0, json.dumps(record["data"]), "")
    code, out = invoke(capsys, "slides", IMAGE)
    assert code == 0
    assert out == {
        "slides": "0 (Instagram gave no image for this post)",
        "help": ["Run `instagram-axi post FX_Post_020` to see the signals of the post"],
    }


def test_a_carousel_item_without_an_image_is_named(capsys, media):
    record = json.loads((FIXTURES / CAROUSEL / "yt-dlp.json").read_text())
    record["data"]["entries"][1]["thumbnail"] = None
    media.programs.runs[CAROUSEL] = ProgramRun(0, json.dumps(record["data"]), "")
    _, out = invoke(capsys, "slides", CAROUSEL)
    assert out["slides"] == (
        "6 on 1 contact sheet (3 images and the covers of 3 videos); "
        "Instagram gave no image for item 2"
    )
    assert media.cutter.sheets[0][1] == ["1", "3", "4", "5", "6", "7"]
    _, out = invoke(capsys, "slides", CAROUSEL, "--item", "2")
    assert out["slides"] == "0 (Instagram gave no image for item 2)"


def test_post_hints_slides_last_with_the_slide_count_and_the_size(capsys, media):
    _, out = invoke(capsys, "post", CAROUSEL)
    assert out["help"][0].startswith("Run `instagram-axi text FX_Post_017`")
    assert out["help"][-1] == (
        "If you can read images, run `instagram-axi slides FX_Post_017` to see 7 "
        "slides on 1 contact sheet, about 310000 bytes, in about 25 s"
    )
    _, out = invoke(capsys, "post", IMAGE)
    assert out["help"][-1] == (
        "If you can read images, run `instagram-axi slides FX_Post_020` to see the "
        "image at full size"
    )
    _, out = invoke(capsys, "post", REEL)
    assert not any("slides" in hint for hint in out["help"]), "a Reel names frames"


def test_post_after_slides_gives_the_real_size_and_no_time(capsys, media):
    _, before = invoke(capsys, "post", CAROUSEL)
    assert before["help"][-1].endswith("about 310000 bytes, in about 25 s"), (
        "post before slides gives the planned time"
    )
    _, out = invoke(capsys, "slides", CAROUSEL)
    size = out["files"][0]["bytes"]
    _, after = invoke(capsys, "post", CAROUSEL)
    assert after["help"][-1] == (
        "If you can read images, run `instagram-axi slides FX_Post_017` to see 7 "
        f"slides on 1 contact sheet, {size} bytes"
    ), "each image of the hint is in the cache: no planned time"


def test_the_time_of_the_hint_counts_only_the_images_to_get(capsys, media, cache_dir):
    invoke(capsys, "slides", CAROUSEL)
    media_dir = cache_dir / CAROUSEL / "media"
    (media_dir / "sheet-slides-1.jpg").unlink()
    _, out = invoke(capsys, "post", CAROUSEL)
    assert out["help"][-1].endswith("on 1 contact sheet, about 310000 bytes"), (
        "the images are in the cache, and slides makes the sheet without a request"
    )
    (media_dir / "slide-1.jpg").unlink()
    _, out = invoke(capsys, "post", CAROUSEL)
    assert out["help"][-1].endswith(f"about 310000 bytes, in {duration(1)}")


def test_cache_counts_and_clears_the_media_files(capsys, media, cache_dir):
    invoke(capsys, "slides", CAROUSEL)
    media_dir = cache_dir / CAROUSEL / "media"
    size = sum(path.stat().st_size for path in media_dir.iterdir())
    _, out = invoke(capsys, "cache")
    assert out["media_bytes"] == size
    code, _ = invoke(capsys, "cache", "clear", CAROUSEL)
    assert code == 0
    assert not media_dir.exists()
