"""The signal rules for the states that no fixture has."""

import dataclasses

import pytest
from toon_decoder import decode

from instagram_axi import cli
from instagram_axi.domain.caption import caption_signal, cut, mentions
from instagram_axi.domain.post import Item, Post, build, kind
from instagram_axi.domain.signals import (
    audio_signal,
    comments_signal,
    counts_signal,
    creator_signal,
    transcript_signal,
)

VIDEO = Item(1, True, 1080, 1920, True)
REEL = Post(
    shortcode="FX_Post_001",
    kind="reel",
    posted="2026-06-13",
    caption="",
    name="Map Society",
    handle="fx_map",
    verified=True,
    likes=10,
    comments=0,
    loaded=0,
    same_text=None,
    views=5,
    duration=90.4,
    credit={"artist": "Artist", "song": "Song", "original": False},
    items=(VIDEO,),
    embed=True,
)


def test_a_song_credit_with_the_duration():
    assert audio_signal(REEL) == "Song by Artist, 1:30"


def test_a_video_with_audio_and_no_credit():
    post = dataclasses.replace(REEL, credit=None)
    assert audio_signal(post) == "audio stream, no credit"


def test_a_silent_single_video():
    post = dataclasses.replace(REEL, items=(dataclasses.replace(VIDEO, audio=False),))
    assert audio_signal(post) == "none (the video has no audio stream)"
    assert transcript_signal(post) == "none (the video has no audio stream)"


def test_a_carousel_with_some_audio():
    items = (VIDEO, dataclasses.replace(VIDEO, n=2, audio=False))
    post = dataclasses.replace(REEL, kind="carousel", items=items)
    assert audio_signal(post) == "audio stream in 1 of 2 video items"
    assert transcript_signal(post).startswith("not made")


def test_hidden_likes_and_no_comments():
    post = dataclasses.replace(REEL, likes=None, comments=None)
    assert counts_signal(post) == "likes hidden by the creator, 0 comments, 5 views"
    assert comments_signal(post) == "0 of 0 loaded (the post has no comments)"


def test_comments_without_text():
    post = dataclasses.replace(REEL, comments=7)
    assert comments_signal(post) == "0 of 7 loaded (Instagram gave no comment text)"


@pytest.mark.parametrize(
    "name,handle,verified,expected",
    [
        ("", "fx_map", False, "@fx_map, not verified"),
        ("Name", "", None, "Name, verified state unknown"),
        ("", "", None, "unknown, verified state unknown"),
    ],
)
def test_creator_states(name, handle, verified, expected):
    post = dataclasses.replace(REEL, name=name, handle=handle, verified=verified)
    assert creator_signal(post) == expected


def test_no_caption():
    assert caption_signal("") == "0 chars (the post has no caption)"


def test_a_cut_without_a_space_and_the_mention_rules():
    assert cut("x" * 600, 500) == ("x" * 500 + " ...", True)
    assert mentions("@a.b. @A.B @c_d") == ["a.b", "c_d"]


def test_a_video_that_is_not_a_reel_and_the_date_fallback():
    info = {"formats": [{"acodec": "aac"}], "upload_date": "20260102"}
    assert kind(info, {}) == "video"
    assert kind(info, {"typename": "GraphVideo"}) == "video"
    post = build("Abc", info, None)
    assert post.posted == "2026-01-02"
    assert post.items[0].size == "unknown"
    assert build("Abc", {}, None).posted == "unknown"


def test_a_post_hint_shows_only_when_its_command_operates(monkeypatch, capsys, ports):
    monkeypatch.delitem(cli.COMMANDS, "find")
    monkeypatch.delitem(cli.COMMANDS, "profile")
    monkeypatch.delitem(cli.COMMANDS, "slides")
    assert cli.run(["post", "FX_Post_020"]) == 0
    hint = "Run `instagram-axi text FX_Post_020` to read the caption and the 12 "
    assert decode(capsys.readouterr().out)["help"] == [hint + "loaded comments"]
