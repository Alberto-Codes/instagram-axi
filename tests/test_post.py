"""The ``post`` command on the constructed fixtures: output, cache and failures."""

import json

import pytest
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.domain.hints import SETUP_LOGIN_HINT
from instagram_axi.ports import ProgramRun

REEL = "FX_Post_001"
CAROUSEL = "FX_Post_017"
IMAGES = "FX_Post_009"
IMAGE = "FX_Post_020"
WRITE_HINT = (
    "Run the command again with `XDG_CACHE_HOME=<writable directory>`, or "
    "permit writes to the cache directory"
)
DOCTOR = "Run `instagram-axi doctor` if you think that this result is incorrect"
NO_LOGIN = "No command of instagram-axi reads this post without a login"
SETUP_LOGIN = SETUP_LOGIN_HINT.text


def invoke(capsys, *args):
    code = cli.run(list(args))
    captured = capsys.readouterr()
    assert captured.err == ""
    return code, decode(captured.out), captured.out


def test_a_reel_gives_the_contract_signals(capsys, ports):
    code, out, _ = invoke(capsys, "post", REEL)
    assert code == 0
    assert out["post"] == {
        "shortcode": REEL,
        "type": "reel",
        "posted": "2026-06-13",
        "caption": (
            "Along a quiet bend in our model river, we found a new species "
            "of lantern with a silver frame and two glass wings as two "
            "lanterns float past a painted bridge at dusk. One lamp casts a "
            "golden trail over deep water. 🏮\n\n#RiverLantern is on @fx_reef "
            "and @fx_bay."
        ),
        "caption_size": "257 chars",
    }
    assert out["signals"] == {
        "items": "1 video, 1080x1920, 0:35",
        "caption": "257 chars, 1 hashtag, 2 mentions",
        "counts": "228090 likes, 641 comments, 2136457 views",
        "comments": "12 of 641 loaded",
        "audio": "original audio by fx_map, 0:35",
        "transcript": "not made (Instagram gives no captions for a video)",
        "access": "no login",
        "creator": "Map Society (@fx_map), verified",
    }
    assert "items" not in out
    assert out["help"] == [
        f"Run `instagram-axi text {REEL}` to read the caption and the 12 loaded comments",
        f"Run `instagram-axi find {REEL} <term>` to find a word in the caption and the "
        + "comments",
        f"Run `instagram-axi transcribe {REEL}` to make a transcript of the 0:35 "
        + "video on this machine",
        "Run `instagram-axi profile fx_map` to see the creator and the recent posts",
        f"If you can read images, run `instagram-axi frames {REEL}` to see 12 frames "
        + "on 1 contact sheet, about 550000 bytes",
    ]


def test_a_mixed_carousel_cuts_the_caption_and_lists_the_items(capsys, ports):
    code, out, _ = invoke(capsys, "post", f"https://www.instagram.com/p/{CAROUSEL}/")
    assert code == 0
    assert out["post"]["type"] == "carousel"
    assert out["post"]["posted"] == "2026-10-09"
    assert out["post"]["caption"].endswith("slowly and adjust ...")
    assert out["post"]["caption_size"] == "782 chars and 500 shown"
    assert out["help"][0] == (
        f"Run `instagram-axi text {CAROUSEL}` to read the complete caption and the "
        "12 loaded comments"
    )
    assert out["signals"] == {
        "items": "carousel, 7 items (4 images, 3 videos)",
        "caption": "782 chars, 0 hashtags, 0 mentions",
        "counts": (
            "29156 likes, 1285 comments, no views (Instagram gives views only for "
            "a Reel)"
        ),
        "comments": "12 of 1285 loaded",
        "audio": "none (the 3 video items have no audio stream)",
        "transcript": "none (the 3 video items have no audio stream)",
        "access": "no login",
        "creator": "Craft Lab\u2019s Team (@fx_craft), verified",
    }
    assert out["items"] == [
        {"n": 1, "type": "image", "size": "1440x1800"},
        {"n": 2, "type": "image", "size": "1170x1463"},
        {"n": 3, "type": "video", "size": "1080x1350"},
        {"n": 4, "type": "video", "size": "1080x1350"},
        {"n": 5, "type": "image", "size": "1170x1463"},
        {"n": 6, "type": "video", "size": "1080x1350"},
        {"n": 7, "type": "image", "size": "1170x1463"},
    ]


def test_an_image_post_has_no_audio_and_no_items_table(capsys, ports):
    code, out, _ = invoke(capsys, "post", IMAGE)
    assert code == 0
    assert out["post"]["type"] == "image"
    assert out["signals"]["items"] == "1 image"
    assert out["signals"]["counts"] == (
        "272623 likes, 817 comments, no views (Instagram gives views only for a Reel)"
    )
    assert out["signals"]["comments"] == "12 of 817 loaded"
    assert out["signals"]["audio"] == "none (an image has no audio)"
    assert out["signals"]["transcript"] == "none (the post has no video)"
    assert out["signals"]["creator"] == "Map Society (@fx_map), verified"
    assert "items" not in out


def test_a_carousel_of_images_only(capsys, ports):
    _, out, _ = invoke(capsys, "post", IMAGES)
    assert out["signals"]["items"] == "carousel, 5 items (5 images, 0 videos)"
    assert out["signals"]["audio"] == "none (the post has no video)"
    assert out["signals"]["comments"] == "9 of 2245 loaded"
    assert [row["size"] for row in out["items"]] == ["1440x1440"] * 5


@pytest.mark.parametrize("code", ["FX_Post_003", "FX_Post_022"])
def test_the_other_reels(capsys, ports, code):
    status, out, _ = invoke(capsys, "post", code)
    assert status == 0
    assert out["post"]["type"] == "reel"
    assert out["signals"]["audio"].startswith("original audio by ")


def test_the_output_and_the_embed_cache_have_no_url(capsys, ports, cache_dir):
    for code in (REEL, CAROUSEL, IMAGE):
        _, _, text = invoke(capsys, "post", code)
        assert "http" not in text
        assert "media.invalid" not in text
        embed = (cache_dir / code / "embed.json").read_text()
        assert "http" not in embed


def test_one_fetch_with_a_pause_then_the_cache(capsys, ports, cache_dir):
    invoke(capsys, "post", REEL)
    assert ports.log == [("data", REEL), ("sleep", 4.0), ("embed", REEL)]
    assert sorted(p.name for p in (cache_dir / REEL).iterdir()) == [
        "embed.json",
        "info.json",
    ]
    first = invoke(capsys, "post", REEL)
    second = invoke(capsys, "post", f"https://www.instagram.com/reel/{REEL}/")
    assert first == second
    assert ports.log == [("data", REEL), ("sleep", 4.0), ("embed", REEL)], (
        "a second call makes no request"
    )


def test_no_cookie_and_the_recorded_invocation(capsys, ports):
    invoke(capsys, "post", IMAGE)
    data = [argv for argv in ports.programs.calls if "-J" in argv]
    assert data == [
        (
            "yt-dlp",
            "--ignore-config",
            "--no-progress",
            "-J",
            "--skip-download",
            "--ignore-no-formats-error",
            "--",
            f"https://www.instagram.com/p/{IMAGE}/",
        )
    ]
    assert not any("cookie" in arg for argv in ports.programs.calls for arg in argv)


def test_an_embed_page_without_data_degrades_and_is_tried_again(
    capsys, ports, cache_dir
):
    ports.embed.pages[REEL] = (200, '{"pageID":"httpErrorPage"}')
    code, out, _ = invoke(capsys, "post", REEL)
    assert code == 0
    assert out["post"]["type"] == "reel", "the type comes from the post URL"
    assert out["signals"]["items"] == (
        "1 video, 1080x1920, duration unknown (the embed page gave no data)"
    )
    assert out["signals"]["counts"] == (
        "228090 likes, 641 comments, views unknown (the embed page gave no data)"
    )
    assert out["signals"]["audio"] == (
        "audio stream, credit unknown (the embed page gave no data)"
    )
    assert out["signals"]["creator"] == (
        "Map Society (@fx_map), verified state unknown"
    )
    assert not (cache_dir / REEL / "embed.json").exists()
    del ports.embed.pages[REEL]
    ports.log.clear()
    invoke(capsys, "post", REEL)
    assert ports.log == [("embed", REEL)], "only the embed page, without a pause"


def test_a_rate_limit_on_the_embed_page_stops(capsys, ports):
    ports.embed.pages[REEL] = (429, "")
    code, out, _ = invoke(capsys, "post", REEL)
    assert (code, out) == (
        1,
        {
            "error": "Instagram limits the requests from this host; wait one hour",
            "help": [DOCTOR],
        },
    )


def test_a_login_refusal_sends_no_cookie_and_says_so(capsys, ports, cache_dir):
    code, out, _ = invoke(capsys, "post", "login")
    assert code == 1
    assert out == {
        "error": "this post needs a login",
        "note": "without the cookie mode, instagram-axi sends no cookies",
        "access": "no cookie sent; the cookie mode is off",
        "help": [SETUP_LOGIN, NO_LOGIN],
    }
    assert ports.embed.calls == [], "no embed request after a refusal"
    assert not (cache_dir / "login").exists()


def test_a_limited_audience_is_the_login_state(capsys, ports, cache_dir):
    code, out, _ = invoke(capsys, "post", "audience")
    assert code == 1
    assert out == {
        "error": "this post needs a login",
        "note": (
            "Instagram limits the audience of this post, for example by age or "
            "by region; without the cookie mode, instagram-axi sends no cookies"
        ),
        "access": "no cookie sent; the cookie mode is off",
        "help": [SETUP_LOGIN, NO_LOGIN],
    }
    assert ports.embed.calls == [], "no embed request after a refusal"
    assert not (cache_dir / "audience").exists()


@pytest.mark.parametrize(
    "fixture,message",
    [
        ("private", "this post is from a private account"),
        ("rate_limit", "Instagram limits the requests from this host; wait one hour"),
    ],
)
def test_recorded_refusals(capsys, ports, fixture, message):
    code, out, _ = invoke(capsys, "post", fixture)
    assert (code, out) == (1, {"error": message, "help": [DOCTOR]})


def test_no_network_names_the_sandbox(capsys, ports):
    code, out, _ = invoke(capsys, "post", "network")
    assert code == 1
    assert out["error"] == "cannot reach Instagram"
    assert out["help"][0].startswith("If this session is in a sandbox")
    assert out["help"][1] == DOCTOR


def test_a_timeout_is_a_network_failure(capsys, ports):
    ports.programs.runs[IMAGE] = ProgramRun(-1, timed_out=True)
    _, out, _ = invoke(capsys, "post", IMAGE)
    assert out["error"] == "cannot reach Instagram"


def test_a_downloader_that_cannot_start(capsys, ports):
    ports.programs.runs[IMAGE] = None
    _, out, _ = invoke(capsys, "post", IMAGE)
    assert out == {"error": "cannot start the post downloader", "help": [DOCTOR]}


def test_an_absent_downloader_fails_at_the_version_check(capsys, ports, monkeypatch):
    monkeypatch.setattr(ports.programs, "run", lambda argv, timeout: None)
    code, out, _ = invoke(capsys, "post", IMAGE)
    assert (code, out) == (
        1,
        {"error": "cannot start the post downloader", "help": [DOCTOR]},
    )


def test_an_old_downloader_is_refused_before_the_request(capsys, ports):
    ports.programs.version = "2025.12.31"
    code, out, _ = invoke(capsys, "post", IMAGE)
    assert (code, out) == (
        1,
        {
            "error": "the post downloader is older than version 2026.10.26",
            "help": [DOCTOR],
        },
    )
    assert ports.programs.requests == []


@pytest.mark.parametrize("stdout", ["not json", "[1, 2]"])
def test_invalid_downloader_data(capsys, ports, cache_dir, stdout):
    ports.programs.runs[IMAGE] = ProgramRun(0, stdout, "")
    _, out, _ = invoke(capsys, "post", IMAGE)
    assert out == {"error": "cannot get the data of this post", "help": [DOCTOR]}
    assert not (cache_dir / IMAGE).exists()


def test_an_unknown_downloader_message(capsys, ports):
    ports.programs.runs[IMAGE] = ProgramRun(1, "", "ERROR: something new")
    _, out, _ = invoke(capsys, "post", IMAGE)
    assert out == {"error": "cannot get the data of this post", "help": [DOCTOR]}


def test_a_cache_that_cannot_be_written(capsys, ports, cache_dir):
    cache_dir.parent.mkdir()
    cache_dir.parent.chmod(0o500)
    try:
        code, out, _ = invoke(capsys, "post", IMAGE)
    finally:
        cache_dir.parent.chmod(0o700)
    assert code == 1
    assert out["error"] == (
        f"cannot write the cache directory {cache_dir}: permission denied"
    )
    assert out["help"] == [WRITE_HINT, DOCTOR]


def test_a_cache_file_that_cannot_be_read(capsys, ports, cache_dir):
    (cache_dir / IMAGE).mkdir(parents=True)
    info = cache_dir / IMAGE / "info.json"
    info.write_text("{}")
    info.chmod(0o000)
    try:
        code, out, _ = invoke(capsys, "post", IMAGE)
    finally:
        info.chmod(0o600)
    assert (code, out) == (
        1,
        {"error": "cannot read the cache: permission denied", "help": [DOCTOR]},
    )


def test_a_damaged_cache_file_is_fetched_again(capsys, ports, cache_dir):
    (cache_dir / IMAGE).mkdir(parents=True)
    (cache_dir / IMAGE / "info.json").write_text("not json")
    code, _, _ = invoke(capsys, "post", IMAGE)
    assert code == 0
    assert ports.programs.requests == [IMAGE]
    assert json.loads((cache_dir / IMAGE / "info.json").read_text())["id"] == IMAGE
