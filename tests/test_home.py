"""The home view with posts in the cache."""

import os

from toon_decoder import decode

from instagram_axi import cli


def home(capsys):
    assert cli.run([]) == 0
    return decode(capsys.readouterr().out)


def test_the_home_view_lists_the_cached_posts_newest_first(capsys, ports, cache_dir):
    for code in ("FX_Post_001", "FX_Post_017"):
        cli.run(["post", code])
    os.utime(cache_dir / "FX_Post_001" / "info.json", (1, 1))
    os.utime(cache_dir / "FX_Post_001" / "embed.json", (1, 1))
    capsys.readouterr()
    out = home(capsys)
    assert out["cached"] == 2
    assert out["posts"] == [
        {"shortcode": "FX_Post_017", "type": "carousel", "creator": "fx_craft"},
        {"shortcode": "FX_Post_001", "type": "reel", "creator": "fx_map"},
    ]


def test_the_home_view_shows_at_most_10_posts(capsys, cache_dir):
    for n in range(12):
        directory = cache_dir / f"Post{n:07d}"
        directory.mkdir(parents=True)
        (directory / "info.json").write_text('{"channel": "a", "formats": []}')
    out = home(capsys)
    assert out["cached"] == 12
    assert len(out["posts"]) == 10


def test_an_unreadable_entry_does_not_show(capsys, cache_dir):
    (cache_dir / "Broken00000").mkdir(parents=True)
    (cache_dir / "Broken00000" / "info.json").write_text("not json")
    (cache_dir / "NoInfo00000").mkdir()
    (cache_dir / "not a shortcode").mkdir()
    (cache_dir / "file.txt").write_text("x")
    (cache_dir / "Linked00000").symlink_to(cache_dir / "NoInfo00000")
    locked = cache_dir / "Locked00000"
    locked.mkdir()
    (locked / "info.json").write_text("{}")
    (locked / "info.json").chmod(0o000)
    try:
        out = home(capsys)
    finally:
        (locked / "info.json").chmod(0o600)
    assert (out["cached"], out["posts"]) == (0, [])


def test_a_cache_directory_that_cannot_be_listed_shows_as_empty(capsys, cache_dir):
    cache_dir.mkdir(parents=True)
    cache_dir.chmod(0o000)
    try:
        out = home(capsys)
    finally:
        cache_dir.chmod(0o700)
    assert (out["cached"], out["posts"]) == (0, [])
