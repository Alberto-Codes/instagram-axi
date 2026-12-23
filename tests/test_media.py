"""The media adapters, the video of the media use case and the sheet rules.

No test contacts the network. The real frame cutter runs on tiny local images
that ``ffmpeg`` makes, when ``ffmpeg`` is on PATH.
"""

import dataclasses
import io
import shutil
import urllib.error
from email.message import Message
from pathlib import Path

import pytest
from fakes import jpeg

from instagram_axi import cli
from instagram_axi.adapters import media as media_adapter
from instagram_axi.adapters.cutter import FfmpegCutter, graph
from instagram_axi.adapters.media import DownloadedMedia, read_image
from instagram_axi.adapters.programs import LocalPrograms
from instagram_axi.application.media import MediaPorts, open_media
from instagram_axi.application.post import load_post
from instagram_axi.domain.failures import Failure
from instagram_axi.domain.hints import slides_hint
from instagram_axi.domain.media import jpeg_size
from instagram_axi.domain.post import Item
from instagram_axi.domain.slides import groups, sheet_count, sheet_line
from instagram_axi.ports import CutError, DownloadError, ProgramRun, SheetLayout

CAROUSEL = "FX_Post_017"
REEL = "FX_Post_001"
VERSION = ProgramRun(0, "2026.10.26\n")


class ScriptedPrograms:
    """The ``Programs`` port with one scripted result for each run.

    A result of 0 for a run with ``-o`` or a last path writes that file.
    """

    def __init__(self, results, content=b"video"):
        """Keep the results in order and the content of a written video."""
        self.results = list(results)
        self.calls = []
        self.content = content

    def run(self, argv, timeout):
        self.calls.append(list(argv))
        result = self.results.pop(0)
        if not isinstance(result, ProgramRun) and result is not None:
            result = ProgramRun(result)
        if result is not None and result.code == 0 and "-o" in argv:
            target = Path(argv[argv.index("-o") + 1].replace("%%", "%"))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self.content)
        if result is not None and result.code == 0 and argv[-1].endswith(".jpg"):
            with open(argv[-1], "wb") as file:
                file.write(jpeg(4, 4))
        return result


def test_read_image_refuses_a_url_that_is_not_https():
    with pytest.raises(DownloadError, match="not https"):
        read_image("http://example.invalid/a.jpg")


def test_read_image_gives_a_jpeg_and_refuses_other_answers(monkeypatch):
    answers = [io.BytesIO(jpeg(2, 3)), io.BytesIO(b"<html>")]
    monkeypatch.setattr(
        media_adapter.urllib.request, "urlopen", lambda r, timeout: answers.pop(0)
    )
    assert read_image("https://cdn.invalid/a.jpg") == jpeg(2, 3)
    with pytest.raises(DownloadError, match="not a JPEG"):
        read_image("https://cdn.invalid/a.jpg")


@pytest.mark.parametrize(
    ("error", "text"),
    [
        (urllib.error.HTTPError("u", 429, "", Message(), None), "HTTP Error 429"),
        (urllib.error.HTTPError("u", 403, "", Message(), None), "status 403"),
        (urllib.error.URLError("down"), "network failure"),
    ],
)
def test_read_image_translates_a_failure_without_the_url(monkeypatch, error, text):
    def fail(request, timeout):
        raise error

    monkeypatch.setattr(media_adapter.urllib.request, "urlopen", fail)
    with pytest.raises(DownloadError, match=text) as caught:
        read_image("https://cdn.invalid/secret-token.jpg")
    assert "secret" not in caught.value.text


def test_the_video_download_goes_to_its_file(tmp_path):
    programs = ScriptedPrograms([VERSION, 0])
    target = tmp_path / "100%" / "video-3.mp4"
    target.parent.mkdir()
    DownloadedMedia(programs).video(CAROUSEL, 3, str(target))
    argv = programs.calls[1]
    assert argv[0] == "yt-dlp"
    assert argv[argv.index("--playlist-items") + 1] == "3"
    assert argv[argv.index("-o") + 1] == str(target).replace("%", "%%")
    assert argv[-2:] == ["--", f"https://www.instagram.com/p/{CAROUSEL}/"]
    assert target.read_bytes() == b"video"
    programs = ScriptedPrograms([VERSION, 0])
    DownloadedMedia(programs).video(REEL, None, str(tmp_path / "v.mp4"))
    assert "--playlist-items" not in programs.calls[1]


@pytest.mark.parametrize(
    ("results", "text"),
    [
        ([None], "downloader not found"),
        ([ProgramRun(0, "2025.01.01")], "downloader too old"),
        ([VERSION, None], "downloader not found"),
        ([VERSION, ProgramRun(-1, timed_out=True)], "timed out"),
        ([VERSION, ProgramRun(1, "", "ERROR: HTTP Error 429: Too Many")], "429"),
    ],
)
def test_the_video_download_reports_each_failure(tmp_path, results, text):
    with pytest.raises(DownloadError, match=text):
        DownloadedMedia(ScriptedPrograms(results)).video(REEL, None, str(tmp_path))


def video_ports(ports, programs):
    post = cli.make_post_ports()
    return MediaPorts(post, DownloadedMedia(programs), FfmpegCutter(programs))


def test_the_video_of_an_item_stays_in_the_cache(ports, cache_dir):
    media = open_media(CAROUSEL, video_ports(ports, ScriptedPrograms([VERSION, 0])))
    item = media.post.items[2]
    first = media.video(item)
    path = cache_dir / CAROUSEL / "media" / "video-3.mp4"
    assert (first.path, first.bytes, first.downloaded) == (str(path), 5, 5)
    assert ports.log[-1] == ("sleep", 4.0), "the pause after the post requests"
    again = media.video(item)
    assert (again.bytes, again.downloaded) == (5, 0)


@pytest.mark.parametrize(
    ("results", "error"),
    [
        ([VERSION, ProgramRun(1, "", "ERROR: boom")], "cannot get the video"),
        ([VERSION, ProgramRun(1, "", "ERROR: timed out")], "cannot reach Instagram"),
        ([VERSION, ProgramRun(0, "", "")], "cannot get the video"),
    ],
)
def test_a_failed_video_download_is_an_error(ports, results, error):
    programs = ScriptedPrograms(results, content=b"")
    media = open_media(REEL, video_ports(ports, programs))
    with pytest.raises(Failure, match=error):
        media.video(media.post.items[0])


def test_the_graph_fits_labels_and_tiles_each_image():
    text = graph(["1", "0:12"], SheetLayout(2, 320, 400, label_top=False))
    assert "scale=320:400:force_original_aspect_ratio=decrease" in text
    assert "drawtext=text='0\\:12'" in text
    assert "pad=320:440:0:0:color=0x202020" in text, "the strip is below the image"
    assert "y=400+(40-th)/2" in text
    assert text.endswith("concat=n=2:v=1:a=0,tile=2x1:padding=2[out]")


def test_the_cutter_reports_a_failed_run():
    with pytest.raises(CutError, match="did not make"):
        FfmpegCutter(ScriptedPrograms([1])).sheet(
            ["a.jpg"], ["1"], SheetLayout(1, 320, 400, label_top=True)
        )
    sheet = FfmpegCutter(ScriptedPrograms([0])).sheet(
        ["a.jpg"], ["1"], SheetLayout(1, 320, 400, label_top=True)
    )
    assert jpeg_size(sheet) == (4, 4)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="the frame cutter is absent")
def test_the_real_cutter_makes_a_numbered_sheet(tmp_path):
    images = []
    for n, size in enumerate(["1440x1800", "1170x1463", "1080x1350", "1920x1080"]):
        path = tmp_path / f"slide-{n}.jpg"
        run = LocalPrograms().run(
            [
                *("ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi"),
                *("-i", f"color=c=blue:s={size}", "-frames:v", "1", str(path)),
            ],
            30,
        )
        assert run is not None and run.code == 0
        images.append(str(path))
    layout = SheetLayout(4, 320, 400, label_top=True)
    sheet = FfmpegCutter(LocalPrograms()).sheet(images * 2, list("12345678"), layout)
    assert jpeg_size(sheet) == (4 * 320 + 3 * 2, 2 * 440 + 2)


def test_jpeg_size_reads_the_frame_header_or_gives_none():
    assert jpeg_size(jpeg(1439, 960)) == (1439, 960)
    assert jpeg_size(b"\xff\xd8\xff\xff\xd0" + jpeg(5, 6)[2:]) == (5, 6)
    assert jpeg_size(b"\xff\xd8" + b"\x00" * 20) is None


def test_more_than_20_items_give_more_sheets():
    items = tuple(Item(n, False, None, None, False) for n in range(1, 22))
    assert [len(group) for group in groups(items)] == [20, 1]
    assert sheet_count(21) == 2
    assert sheet_line(items[:1], 2, ()) == "1 on 2 contact sheets (1 image)"
    video = Item(2, True, None, None, False)
    assert sheet_line((video,), 1, ()) == "1 on 1 contact sheet (the cover of 1 video)"


def test_the_post_hint_counts_the_sheets_of_a_long_carousel(ports):
    post = load_post(CAROUSEL, cli.make_post_ports())
    long = dataclasses.replace(post, items=post.items * 3)
    hint = slides_hint(long)
    assert hint is not None
    assert hint.text.endswith(
        "21 slides on 2 contact sheets, about 930000 bytes, in about 83 s"
    )
