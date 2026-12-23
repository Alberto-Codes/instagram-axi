"""Comments with equal text are one row of ``text``, ``post`` and ``find``.

The fixtures ``cache/FX_Post_054`` (a carousel: 12 of 12 loaded comments are
one word) and ``cache/FX_Post_053`` (a carousel with different comments) are
constructed cache entries. A cached post needs no request.
"""

import json
import shutil

import pytest
from fakes import FIXTURES
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.domain.caption import cut
from instagram_axi.domain.comments import (
    COMMENT_LIMIT,
    Comment,
    groups,
    same_key,
    same_text,
)
from instagram_axi.domain.text import shown_comments

ONE_WORD = "FX_Post_054"
DIFFERENT = "FX_Post_053"
REEL = "FX_Post_026"


def run(capsys, ports, cache_dir, code, *args):
    shutil.copytree(FIXTURES / "cache" / code, cache_dir / code)
    result = cli.run([*args[:1], code, *args[1:]])
    captured = capsys.readouterr()
    assert (result, captured.err, ports.log) == (0, "", [])
    return decode(captured.out)


def test_text_shows_twelve_equal_comments_as_one_row(capsys, ports, cache_dir):
    out = run(capsys, ports, cache_dir, ONE_WORD, "text")
    assert out["comments"] == "12 of 365 total (a sample without a login)"
    assert out["repeated"] == [{"comments": 12, "text": "Ribbons"}]
    assert out["loaded"] == []


def test_text_shows_seven_equal_comments_of_a_reel_as_one_row(capsys, ports, cache_dir):
    out = run(capsys, ports, cache_dir, REEL, "text")
    assert out["repeated"] == [{"comments": 7, "text": "WEAVE"}]


def test_text_of_different_comments_does_not_change(capsys, ports, cache_dir):
    out = run(capsys, ports, cache_dir, DIFFERENT, "text", "--full")
    info = json.loads((FIXTURES / "cache" / DIFFERENT / "info.json").read_text())
    raw = info["entries"][0]["comments"]
    assert "repeated" not in out
    assert out["loaded"] == [
        {
            "author": f"@{c['author']}",
            "likes": c["like_count"],
            "text": " ".join(c["text"].split()),
        }
        for c in raw
    ]


def test_post_says_that_all_loaded_comments_have_one_text(capsys, ports, cache_dir):
    out = run(capsys, ports, cache_dir, ONE_WORD, "post")
    assert out["signals"]["comments"] == (
        "12 of 365 loaded, all with the text 'Ribbons'"
    )


def test_post_of_different_comments_gives_the_count(capsys, ports, cache_dir):
    out = run(capsys, ports, cache_dir, DIFFERENT, "post")
    assert out["signals"]["comments"] == "10 of 50 loaded"


def test_find_gives_one_line_for_a_group(capsys, ports, cache_dir):
    out = run(capsys, ports, cache_dir, ONE_WORD, "find", "ribbons")
    assert out["matches"] == "2 for 'ribbons' (13 occurrences)"
    assert out["hits"][-1] == {"in": "12 comments", "time": "-", "text": "Ribbons"}


@pytest.mark.parametrize(
    "text",
    [
        "Ribbons",
        "RIBBONS",
        "  ribbons  ",
        "Ribbons 🙏",
        "ribbons!!",
        "Ribbons 👍🏽",
    ],
)
def test_equal_text_ignores_case_spaces_emoji_and_punctuation_at_the_end(text):
    assert same_key(text) == "ribbons"


def test_equal_text_keeps_the_other_differences():
    assert same_key("A  b") == same_key("a b")
    assert same_key("rib bons") != same_key("ribbons")
    assert same_key("!ribbons") != same_key("ribbons")
    assert same_key("👏") != same_key("🔥")
    assert same_key("👏") == same_key(" 👏 ")


def comment(author, text):
    return Comment(author, 1, text)


def test_a_group_shows_once_and_the_other_comments_stay():
    loaded = (
        comment("a", "Yes"),
        comment("b", "Nice post"),
        comment("c", "yes!"),
        comment("d", "No"),
    )
    assert [(g.first.author, g.count) for g in groups(loaded)] == [
        ("a", 2),
        ("b", 1),
        ("d", 1),
    ]
    rows = shown_comments(loaded, False)
    assert rows.repeated == [(2, "Yes")]
    assert rows.loaded == [("@b", 1, "Nice post"), ("@d", 1, "No")]
    assert rows.size is None


def test_the_size_counts_each_comment_and_each_shown_row():
    long = " ".join(["word"] * 60)
    rows = shown_comments((comment("a", long), comment("b", long.upper())), False)
    shown = cut(long, COMMENT_LIMIT)[0]
    assert rows.repeated == [(2, shown)]
    assert rows.size == f"{2 * len(long)} chars in comments, {len(shown)} shown"


def test_one_comment_or_different_comments_have_no_one_text():
    assert same_text((comment("a", "Yes"),)) is None
    assert same_text((comment("a", "Yes"), comment("b", "No"))) is None
    assert same_text((comment("a", "Yes"), comment("b", "YES"))) == "Yes"
