"""The ``text`` and ``find`` commands on the constructed fixtures, without network."""

import json

import pytest
from fakes import FIXTURES
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.domain.hints import SETUP_LOGIN_HINT

REEL = "FX_Post_001"
CAROUSEL = "FX_Post_017"
IMAGE = "FX_Post_020"
FRAMES = cli.Command("instagram-axi frames <post>", "d", (), ("a", "b"))
DOCTOR_HINT = "Run `instagram-axi doctor` if you think that this result is incorrect"
TRANSCRIBE_HINT = (
    f"Run `instagram-axi transcribe {REEL}` to make a transcript, so that find "
    "also searches what is said"
)


def invoke(capsys, *args):
    code = cli.run(list(args))
    captured = capsys.readouterr()
    assert captured.err == ""
    return code, decode(captured.out)


def cache_post(cache_dir, code, change):
    """Write a changed copy of the constructed post data to the cache."""
    info = json.loads((FIXTURES / code / "yt-dlp.json").read_text())["data"]
    change(info)
    (cache_dir / code).mkdir(parents=True, exist_ok=True)
    (cache_dir / code / "info.json").write_text(json.dumps(info))


def cache_transcript(cache_dir, code, item, segments):
    (cache_dir / code).mkdir(parents=True, exist_ok=True)
    path = cache_dir / code / f"transcript-{item}.json"
    path.write_text(json.dumps({"version": 2, "segments": segments}))


def test_text_shows_the_caption_the_tags_and_the_comments(capsys, ports):
    code, out = invoke(capsys, "text", REEL)
    assert code == 0
    assert out["caption"].endswith("on @fx_reef and @fx_bay.")
    assert out["caption_size"] == "257 chars"
    assert out["hashtags"] == ["#RiverLantern"]
    assert out["mentions"] == ["@fx_reef", "@fx_bay"]
    assert out["comments"] == "12 of 641 total (a sample without a login)"
    assert len(out["loaded"]) == 12
    assert out["loaded"][1] == {
        "author": "@fx_guest_116",
        "likes": 0,
        "text": "Brilliant!",
    }
    assert "size" not in out
    assert out["help"] == [
        f"Run `instagram-axi find {REEL} <term>` to find a word in the caption and "
        + "the comments"
    ]


def test_text_does_not_cut_a_long_caption(capsys, ports):
    _, out = invoke(capsys, "text", CAROUSEL)
    assert len(out["caption"]) == 782
    assert out["caption"].endswith("Enjoy folding!")
    assert out["caption_size"] == "782 chars"
    assert (out["hashtags"], out["mentions"]) == ([], [])


def test_text_cuts_a_long_comment_and_gives_the_sizes(capsys, ports, cache_dir):
    long = "word " * 100

    def change(info):
        info["comments"][0]["text"] = "first\n\n  line " + long

    cache_post(cache_dir, REEL, change)
    _, out = invoke(capsys, "text", REEL)
    first = out["loaded"][0]["text"]
    assert first.startswith("first line word")
    assert first.endswith(" ...")
    assert len(first) <= 200
    others = sum(len(c["text"]) for c in out["loaded"][1:])
    complete = len("first line " + long.strip())
    assert out["size"] == (
        f"{complete + others} chars in comments, {len(first) + others} shown"
    )
    assert out["help"][0] == (
        f"Run `instagram-axi text {REEL} --full` to see the complete text of each "
        + "comment"
    )
    _, full = invoke(capsys, "text", REEL, "--full")
    assert full["loaded"][0]["text"] == "first line " + long.strip()
    assert "size" not in full
    assert ports.log == [("embed", REEL)], "the cached post data needs no request"


def test_text_without_comments_is_a_definite_empty_state(capsys, ports, cache_dir):
    def change(info):
        info["comments"] = []
        info["comment_count"] = 0

    cache_post(cache_dir, REEL, change)
    code, out = invoke(capsys, "text", REEL)
    assert code == 0
    assert out["comments"] == "0 of 0 total (the post has no comments)"
    assert out["loaded"] == []


def test_text_with_a_total_but_no_comment_text(capsys, ports, cache_dir):
    cache_post(cache_dir, REEL, lambda info: info.update(comments=[]))
    _, out = invoke(capsys, "text", REEL)
    assert out["comments"] == "0 of 641 total (Instagram gave no comment text)"


def test_text_of_a_post_without_a_caption(capsys, ports, cache_dir):
    cache_post(cache_dir, IMAGE, lambda info: info.update(description=""))
    ports.embed.pages[IMAGE] = (200, '{"pageID":"httpErrorPage"}')
    _, out = invoke(capsys, "text", IMAGE)
    assert out["caption"] == "none (the post has no caption)"
    assert out["caption_size"] == "0 chars"
    assert (out["hashtags"], out["mentions"]) == ([], [])


def test_find_gives_one_hit_for_each_caption_sentence(capsys, ports):
    code, out = invoke(capsys, "find", REEL, "LANTERN")
    assert code == 0
    assert out["matches"] == "2 for 'LANTERN' (3 occurrences)"
    assert out["searched"] == "the caption and 12 comments (no transcript)"
    assert [hit["in"] for hit in out["hits"]] == ["caption"] * 2
    assert {hit["time"] for hit in out["hits"]} == {"-"}
    assert out["hits"][0]["text"] == (
        "in our model river, we found a new species of lantern "
        + "with a silver frame and two glass wings as two"
    )
    assert out["hits"][1]["text"] == ("#RiverLantern is on @fx_reef and @fx_bay.")
    assert out["help"] == [TRANSCRIBE_HINT]


def test_find_names_the_comment_author(capsys, ports):
    _, out = invoke(capsys, "find", REEL, "brilliant")
    assert out["matches"] == "3 for 'brilliant'"
    assert out["hits"][0] == {
        "in": "comment @fx_guest_116",
        "time": "-",
        "text": "Brilliant!",
    }


def test_find_with_zero_matches_is_a_definite_empty_state(capsys, ports):
    code, out = invoke(capsys, "find", REEL, "squid")
    assert code == 0
    assert out == {
        "matches": "0 for 'squid' in the caption and 12 comments (no transcript)",
        "hits": [],
        "help": [
            f"Run `instagram-axi text {REEL}` to read the caption and the comments",
            TRANSCRIBE_HINT,
        ],
    }


def test_find_with_two_terms_gives_one_table_for_each(capsys, ports):
    _, out = invoke(capsys, "find", REEL, "new species", "squid")
    assert out["matches"] == "1 for 'new species', 0 for 'squid'"
    assert len(out["hits_1"]) == 1
    assert out["hits_2"] == []
    assert "hits" not in out


def test_find_cuts_a_table_at_the_limit(capsys, ports):
    _, out = invoke(capsys, "find", CAROUSEL, "the", "--limit", "2")
    assert out["matches"] == "4 for 'the' (6 occurrences, 2 of 4 shown)"
    assert len(out["hits"]) == 2
    assert out["help"] == [
        f"Run `instagram-axi find {CAROUSEL} the --limit 4` to see all 4 hits"
    ]
    _, out = invoke(capsys, "find", CAROUSEL, "the", "--limit=4")
    assert out["matches"] == "4 for 'the' (6 occurrences)"
    assert "help" not in out


def test_find_searches_a_cached_transcript_in_time_order(
    capsys, ports, cache_dir, monkeypatch
):
    monkeypatch.setitem(cli.COMMANDS, "frames", FRAMES)
    invoke(capsys, "post", REEL)
    cache_transcript(
        cache_dir,
        REEL,
        1,
        [
            {"start": 7.2, "end": 11.0, "text": "a string of paper lanterns"},
            {"start": 4.0, "end": 7.0, "text": "a new species of lantern"},
            {"start": "bad", "text": "lantern"},
            "not a segment",
        ],
    )
    ports.log.clear()
    _, out = invoke(capsys, "find", REEL, "lantern")
    assert ports.log == [], "a cached post needs no request"
    assert out["matches"] == "4 for 'lantern' (5 occurrences)"
    assert out["searched"] == "the caption, 12 comments and the transcript of item 1"
    assert out["hits"][2:] == [
        {"in": "transcript", "time": "0:04", "text": "a new species of lantern"},
        {"in": "transcript", "time": "0:07", "text": "a string of paper lanterns"},
    ]
    assert out["help"] == [
        f"If you can read images, run `instagram-axi frames {REEL} --at 0:04` to "
        + "see the frames near 0:04"
    ]
    _, text = invoke(capsys, "text", REEL)
    assert text["help"][-1].endswith("the caption, the comments and the transcript")


def test_find_names_the_item_of_a_carousel_transcript(
    capsys, ports, cache_dir, monkeypatch
):
    monkeypatch.setitem(cli.COMMANDS, "frames", FRAMES)
    invoke(capsys, "post", CAROUSEL)
    cache_transcript(cache_dir, CAROUSEL, 3, [{"start": 1, "text": "paper"}])
    cache_transcript(cache_dir, CAROUSEL, 4, [{"start": 2, "text": "paper"}])
    (cache_dir / CAROUSEL / "transcript-6.json").write_text("not json")
    _, out = invoke(capsys, "find", CAROUSEL, "Paper")
    assert out["searched"] == (
        "the caption, 12 comments and the transcripts of items 3 and 4"
    )
    assert out["hits"][-2:] == [
        {"in": "transcript 3", "time": "0:01", "text": "paper"},
        {"in": "transcript 4", "time": "0:02", "text": "paper"},
    ]
    assert out["help"][-1].startswith(
        f"If you can read images, run `instagram-axi frames {CAROUSEL} --item 3 --at "
    )


def test_find_gives_the_transcribe_hint_only_for_a_video_with_audio(capsys, ports):
    _, reel = invoke(capsys, "find", REEL, "lantern")
    assert reel["help"] == [TRANSCRIBE_HINT]
    _, carousel = invoke(capsys, "find", CAROUSEL, "paper")
    assert "help" not in carousel, "the video items have no audio stream"


def test_find_of_a_post_without_a_caption(capsys, ports, cache_dir):
    def change(info):
        info.update(description="", comments=info["comments"][:1])

    cache_post(cache_dir, IMAGE, change)
    ports.embed.pages[IMAGE] = (200, '{"pageID":"httpErrorPage"}')
    _, out = invoke(capsys, "find", IMAGE, "owl")
    assert out["matches"] == "0 for 'owl' in 1 comment (no caption, no transcript)"


def test_text_and_find_fetch_an_uncached_post_once(capsys, ports):
    invoke(capsys, "text", IMAGE)
    invoke(capsys, "find", IMAGE, "owl")
    invoke(capsys, "post", IMAGE)
    assert ports.log == [("data", IMAGE), ("sleep", 4.0), ("embed", IMAGE)]


def test_a_refusal_uses_the_common_errors(capsys, ports):
    for args in (["text", "login"], ["find", "audience", "x"]):
        code, out = invoke(capsys, *args)
        assert (code, out["error"]) == (1, "this post needs a login")
        assert out["help"] == [
            SETUP_LOGIN_HINT.text,
            "No command of instagram-axi reads this post without a login",
        ]


def test_an_unreadable_transcript_is_a_cache_error(capsys, ports, cache_dir):
    invoke(capsys, "post", REEL)
    cache_transcript(cache_dir, REEL, 1, [])
    path = cache_dir / REEL / "transcript-1.json"
    path.chmod(0o000)
    try:
        code, out = invoke(capsys, "find", REEL, "x")
    finally:
        path.chmod(0o600)
    assert (code, out) == (
        1,
        {"error": "cannot read the cache: permission denied", "help": [DOCTOR_HINT]},
    )


FIND_USAGE = "instagram-axi find <post> <term>... [--limit <n>]"


@pytest.mark.parametrize(
    "args,message",
    [
        (["find", REEL], "find needs a term after <post>"),
        (["find", REEL, "  "], "a term cannot be empty"),
        (["find", REEL, ""], "a term cannot be empty"),
        (["find", REEL, "x", "--limit"], "--limit needs a whole number from 1 to 1000"),
        (
            ["find", REEL, "x", "--limit", "0"],
            "--limit needs a whole number from 1 to 1000",
        ),
        (
            ["find", REEL, "x", "--limit=1001"],
            "--limit needs a whole number from 1 to 1000",
        ),
        (
            ["find", REEL, "x", "--limit", "-3"],
            "--limit needs a whole number from 1 to 1000",
        ),
        (
            ["find", REEL, "x", "--limit", "two"],
            "--limit needs a whole number from 1 to 1000",
        ),
        (
            ["find", REEL, "x", "--limit", "--help"],
            "--limit needs a whole number from 1 to 1000",
        ),
        (["find", REEL, "x", "--lim"], "unknown flag --lim for `instagram-axi find`"),
        (["find"], "missing argument <post>"),
    ],
)
def test_find_usage_errors(capsys, ports, args, message):
    code, out = invoke(capsys, *args)
    assert code == 2
    assert out == {
        "error": message,
        "usage": FIND_USAGE,
        "flags": ["--limit", "--cookies-from-browser", "--help"],
        "help": ["Run `instagram-axi find --help` for the examples"],
    }
    assert ports.log == [], "no request before the arguments are valid"


@pytest.mark.parametrize(
    "args,message",
    [
        (["text"], "missing argument <post>"),
        (["text", REEL, "extra"], "unexpected argument 'extra'"),
        (["text", REEL, "--full=yes"], "--full takes no value"),
        (["text", REEL, "--ful"], "unknown flag --ful for `instagram-axi text`"),
    ],
)
def test_text_usage_errors(capsys, ports, args, message):
    code, out = invoke(capsys, *args)
    assert (code, out["error"], out["flags"]) == (
        2,
        message,
        ["--full", "--cookies-from-browser", "--help"],
    )
    assert ports.log == []


@pytest.mark.parametrize("name", ["text", "find"])
def test_each_command_has_its_help(capsys, name):
    code, out = invoke(capsys, name, "--help")
    assert code == 0
    assert out["usage"] == cli.COMMANDS[name].usage
    assert 2 <= len(out["examples"]) <= 3
    assert "commands" not in out


def test_text_with_all_comments_loaded(capsys, ports, cache_dir):
    def change(info):
        info.update(comment_count=2, comments=[*info["comments"][:2], "not a comment"])

    cache_post(cache_dir, REEL, change)
    _, out = invoke(capsys, "text", REEL)
    assert out["comments"] == "2 of 2 total"


def test_text_reports_a_cache_that_cannot_be_written(capsys, ports, cache_dir):
    cache_dir.parent.mkdir()
    cache_dir.parent.chmod(0o500)
    try:
        code, out = invoke(capsys, "text", IMAGE)
    finally:
        cache_dir.parent.chmod(0o700)
    assert code == 1
    assert out["error"].startswith("cannot write the cache directory")
