"""``cache`` and ``cache clear`` on a temporary cache directory, without network."""

import pytest
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.adapters.cache import FileCache
from instagram_axi.domain.cache import is_media

REEL = "FX_Post_001"
CAROUSEL = "FX_Post_017"
CLEAR_HINT = (
    "Run `instagram-axi cache clear` to remove the cache, or "
    "`instagram-axi cache clear <post>` to remove one post"
)
EXAMINE_HINT = "Run `instagram-axi doctor` to examine the cache directory"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail the test when a cache command asks for the ports of a request."""

    def refuse():
        raise AssertionError("a cache command must not contact the network")

    monkeypatch.setattr(cli, "make_post_ports", refuse)


def invoke(capsys, *args):
    code = cli.run(list(args))
    captured = capsys.readouterr()
    assert captured.err == ""
    return code, decode(captured.out)


def put(path, size):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)


@pytest.fixture
def filled(cache_dir):
    """Two posts with text and media, and one profile."""
    put(cache_dir / REEL / "info.json", 1000)
    put(cache_dir / REEL / "embed.json", 200)
    put(cache_dir / REEL / "transcript-1.json", 300)
    put(cache_dir / REEL / "media" / "video-1.mp4", 50000)
    put(cache_dir / REEL / "media" / "frames-1.jpg", 7000)
    put(cache_dir / CAROUSEL / "info.json", 2000)
    put(cache_dir / CAROUSEL / "media" / "slides-1.jpg", 9000)
    put(cache_dir / "@fx_craft" / "profile.json", 400)
    return cache_dir


def test_an_absent_cache_is_empty(capsys, cache_dir):
    code, out = invoke(capsys, "cache")
    assert code == 0
    assert out == {
        "cache": str(cache_dir),
        "posts": 0,
        "profiles": 0,
        "bytes": 0,
        "media_bytes": 0,
    }
    assert invoke(capsys, "cache", "clear") == (
        0,
        {"cleared": "0 bytes (the cache is already empty)"},
    )
    assert not cache_dir.exists()


def test_an_empty_cache_directory_is_empty(capsys, cache_dir):
    cache_dir.mkdir(parents=True)
    _, out = invoke(capsys, "cache")
    assert (out["posts"], out["bytes"], "help" in out) == (0, 0, False)


def test_the_cache_gives_the_size_of_media_apart_from_text(capsys, filled):
    code, out = invoke(capsys, "cache")
    assert code == 0
    assert out == {
        "cache": str(filled),
        "posts": 2,
        "profiles": 1,
        "bytes": 69900,
        "media_bytes": 66000,
        "help": [CLEAR_HINT],
    }


def test_a_file_that_is_not_json_is_media_outside_media_too():
    assert is_media("media/sheet-1.jpg")
    assert is_media("media/notes.json")
    assert is_media("frames-1.jpg")
    assert not is_media("info.json")
    assert not is_media("transcript-2.json")


def test_other_files_in_the_cache_directory_are_not_entries(capsys, filled):
    put(filled / "stray.txt", 5)
    put(filled / "not a shortcode" / "x.jpg", 5)
    _, out = invoke(capsys, "cache")
    assert (out["posts"], out["profiles"], out["bytes"]) == (2, 1, 69900)


def test_clear_removes_all_entries_and_a_second_call_is_a_no_op(capsys, filled):
    put(filled / "stray.txt", 5)
    code, out = invoke(capsys, "cache", "clear")
    assert code == 0
    assert out == {"cleared": str(filled), "posts": 2, "profiles": 1, "bytes": 69900}
    assert [p.name for p in filled.iterdir()] == ["stray.txt"]
    assert invoke(capsys, "cache", "clear") == (
        0,
        {"cleared": "0 bytes (the cache is already empty)"},
    )
    _, out = invoke(capsys, "cache")
    assert (out["posts"], out["profiles"], out["bytes"]) == (0, 0, 0)


def test_clear_of_one_post_keeps_the_other_entries(capsys, filled):
    url = f"https://www.instagram.com/reel/{REEL}/?igsh=abc"
    code, out = invoke(capsys, "cache", "clear", url)
    assert code == 0
    assert out == {
        "cleared": str(filled / REEL),
        "posts": 1,
        "profiles": 0,
        "bytes": 58500,
    }
    assert sorted(p.name for p in filled.iterdir()) == ["@fx_craft", CAROUSEL]
    assert invoke(capsys, "cache", "clear", REEL) == (
        0,
        {"cleared": f"0 bytes ({REEL} is not in the cache)"},
    )
    _, out = invoke(capsys, "cache")
    assert (out["posts"], out["profiles"], out["media_bytes"]) == (1, 1, 9000)


def test_clear_never_removes_a_file_outside_the_cache(capsys, filled, tmp_path):
    outside = tmp_path / "outside"
    put(outside / "keep.jpg", 123)
    put(tmp_path / "keep.json", 9)
    (filled / REEL / "media" / "link-dir").symlink_to(outside)
    (filled / REEL / "link-file.jpg").symlink_to(outside / "keep.jpg")
    (filled / "Dfake000000").symlink_to(outside)
    (filled / "@linked").symlink_to(outside)
    _, out = invoke(capsys, "cache")
    assert (out["posts"], out["profiles"], out["bytes"]) == (2, 1, 69900)
    _, out = invoke(capsys, "cache", "clear")
    assert (out["posts"], out["bytes"]) == (2, 69900)
    assert (outside / "keep.jpg").read_bytes() == b"x" * 123
    assert (tmp_path / "keep.json").exists()
    assert sorted(p.name for p in filled.iterdir()) == ["@linked", "Dfake000000"]
    assert invoke(capsys, "cache", "clear", "Dfake000000") == (
        0,
        {"cleared": "0 bytes (Dfake000000 is not in the cache)"},
    )
    assert (outside / "keep.jpg").exists()


def test_the_adapter_refuses_a_name_that_is_not_an_entry(filled, tmp_path):
    put(tmp_path / "victim" / "keep.json", 1)
    cache = FileCache(filled)
    for name in ("..", "../victim", "/etc", "media/..", ""):
        assert cache.stored(name) == []
        cache.remove(name)
    assert (tmp_path / "victim" / "keep.json").exists()
    assert len(cache.stored()) == 3


@pytest.mark.parametrize(
    "args,message",
    [
        (["cache", "clear", "../../etc"], "not an Instagram post URL"),
        (["cache", "clear", REEL, CAROUSEL], f"unexpected argument {CAROUSEL!r}"),
        (["cache", "extra"], "unexpected argument 'extra'"),
        (
            ["cache", "clear", "--all"],
            "unknown flag --all for `instagram-axi cache clear`",
        ),
    ],
)
def test_incorrect_usage_removes_nothing(capsys, filled, args, message):
    code, out = invoke(capsys, *args)
    assert (code, out["error"]) == (2, message)
    assert len(list(filled.iterdir())) == 3


def test_a_cache_that_cannot_be_read_is_an_error(capsys, filled):
    (filled / REEL / "media").chmod(0o000)
    try:
        code, out = invoke(capsys, "cache")
    finally:
        (filled / REEL / "media").chmod(0o755)
    assert (code, out) == (
        1,
        {"error": "cannot read the cache: permission denied", "help": [EXAMINE_HINT]},
    )


def test_a_cache_that_cannot_be_written_is_an_error(capsys, filled):
    filled.chmod(0o555)
    try:
        code, out = invoke(capsys, "cache", "clear", CAROUSEL)
    finally:
        filled.chmod(0o755)
    assert (code, out) == (
        1,
        {"error": "cannot remove the cache: permission denied", "help": [EXAMINE_HINT]},
    )
    assert (filled / CAROUSEL).is_dir()
