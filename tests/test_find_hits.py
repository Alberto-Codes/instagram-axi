"""``find`` gives one hit for each text with a match, without network.

The fixture ``cache/FX_Post_026`` is the cache of a Reel of 53 seconds: a
trimmed ``info.json`` with 7 loaded comments, the embed fields and the
transcript. A cached post needs no request.
"""

import shutil

from fakes import FIXTURES
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.domain.search import sentences

REEL = "FX_Post_026"
CAPTION = "Send “WEAVE” for a skill card. #weaver #loom"


def find(capsys, ports, cache_dir, *args):
    shutil.copytree(FIXTURES / "cache" / REEL, cache_dir / REEL)
    code = cli.run(["find", REEL, *args])
    captured = capsys.readouterr()
    assert (code, captured.err, ports.log) == (0, "", [])
    return decode(captured.out)


def test_a_segment_with_two_matches_is_one_hit(capsys, ports, cache_dir):
    out = find(capsys, ports, cache_dir, "skill")
    assert out["matches"] == "6 for 'skill' (7 occurrences)"
    times = [hit["time"] for hit in out["hits"]]
    assert times == ["-", "0:00", "0:08", "0:14", "0:40", "0:48"]
    assert out["hits"][3] == {
        "in": "transcript",
        "time": "0:14",
        "text": "Each skill card has a skill number and a color.",
    }


def test_a_caption_sentence_with_two_matches_is_one_hit(capsys, ports, cache_dir):
    out = find(capsys, ports, cache_dir, "weave")
    assert out["matches"] == "3 for 'weave' (10 occurrences)"
    caption = [hit for hit in out["hits"] if hit["in"] == "caption"]
    assert caption == [{"in": "caption", "time": "-", "text": CAPTION}]
    assert out["hits"][1] == {"in": "7 comments", "time": "-", "text": "WEAVE"}
    assert out["hits"][-1]["in"] == "transcript"


def test_matches_and_limit_count_hits(capsys, ports, cache_dir):
    out = find(capsys, ports, cache_dir, "weave", "amber", "--limit", "2")
    assert out["matches"] == (
        "3 for 'weave' (10 occurrences, 2 of 3 shown), 2 for 'amber'"
    )
    assert (len(out["hits_1"]), len(out["hits_2"])) == (2, 2)
    assert out["help"][0] == (
        f"Run `instagram-axi find {REEL} weave amber --limit 3` to see all 3 hits"
    )


def test_a_comment_of_two_lines_is_one_hit(capsys, ports, cache_dir):
    shutil.copytree(FIXTURES / "cache" / REEL, cache_dir / REEL)
    info = cache_dir / REEL / "info.json"
    info.write_text(info.read_text().replace('"WEAVE"', '"weave\\n\\nWEAVE"', 1))
    code = cli.run(["find", REEL, "weave"])
    out = decode(capsys.readouterr().out)
    assert code == 0
    assert out["matches"] == "4 for 'weave' (11 occurrences)"
    assert out["hits"][1] == {
        "in": "comment @fx_guest_045",
        "time": "-",
        "text": "weave WEAVE",
    }
    assert out["hits"][2] == {"in": "6 comments", "time": "-", "text": "WEAVE"}


def test_sentences_keep_the_hashtags_after_a_sentence():
    caption = "Free. Want it? Ask me!\n\nGo. #ai #weaving\nA 1.5 m  tank"
    assert sentences(caption) == [
        "Free.",
        "Want it?",
        "Ask me!",
        "Go. #ai #weaving",
        "A 1.5 m tank",
    ]
