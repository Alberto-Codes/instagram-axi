"""The byte estimate of the image hints against the measured sheets.

The rows are numbers measured on 2026-11-13 with the cached media of the
posts, offline: the frame or slide count, the video size and the bytes of
the sheet that the command wrote. The repository keeps no media of a post.
"""

import pytest

from instagram_axi.adapters.cache import FileCache
from instagram_axi.application.cost import recorded
from instagram_axi.domain import frames, slides
from instagram_axi.domain.post import Item, Post

# The real size of a sheet is from LOW to HIGH times the estimate
# (commands.md, "Image cost").
LOW, HIGH = 0.25, 1.25

# (shortcode, command, count, width, height, bytes): the default command of
# the hint of each post of the measurement table.
ISSUE_ROWS = [
    ("FX_Post_026", "frames", 12, 1080, 1920, 247435),
    ("FX_Post_056", "frames", 4, 1080, 1920, 64031),
    ("FX_Post_002", "frames", 12, 1440, 2560, 273447),
    ("FX_Post_055", "frames", 12, 1080, 1920, 398878),
    ("FX_Post_019", "frames", 9, 1080, 1920, 333281),
    ("FX_Post_054", "slides", 9, 0, 0, 309126),
    ("FX_Post_053", "slides", 15, 0, 0, 620389),
]

# The measured sheets with the largest and the smallest ratio of 2 frames or
# more: a --at sheet of a 720x1280 video, and a --at sheet of dark frames.
EXTREME_ROWS = [
    ("FX_Post_021", "frames", 7, 720, 1280, 397892),
    ("FX_Post_026", "frames", 7, 1080, 1920, 92104),
]


def estimate(command, count, width, height):
    if command == "slides":
        return slides.estimate(count)
    return frames.estimate(count, width, height)


@pytest.mark.parametrize(
    ("code", "command", "count", "width", "height", "size"),
    ISSUE_ROWS + EXTREME_ROWS,
)
def test_each_estimate_is_in_the_documented_range_of_the_result(
    code, command, count, width, height, size
):
    guess = estimate(command, count, width, height)
    assert LOW * guess <= size <= HIGH * guess, (code, size, guess)


def test_the_estimates_of_the_issue_rows():
    guesses = [estimate(*row[1:5]) for row in ISSUE_ROWS]
    assert guesses == [550000, 190000, 550000, 550000, 410000, 400000, 660000]


def test_a_frame_of_a_wider_video_costs_less():
    assert frames.estimate(1, 1080, 1920) == 50000, "45440 bytes, rounded up"
    assert frames.estimate(1, 1920, 1080) == 20000, "a cell of 320 x 180"
    assert frames.estimate(12, 0, 0) == frames.estimate(12, 1080, 1920)


def a_cache(folder, sizes):
    """Write a file of each size below the post ``C`` of a file cache."""
    cache = FileCache(folder)
    for name, size in sizes.items():
        cache.write("C", name, b"x" * size)
    return cache


def a_post(kind, count, duration=None):
    numbers = range(1, count + 1)
    items = tuple(Item(n, kind == "reel", 1080, 1920, False) for n in numbers)
    return Post(
        shortcode="C",
        kind=kind,
        posted="",
        caption="",
        name="",
        handle="",
        verified=None,
        likes=None,
        comments=None,
        loaded=0,
        same_text=None,
        views=None,
        duration=duration,
        credit=None,
        items=items,
        embed=True,
    )


def test_the_record_is_the_sum_of_the_sheets_of_the_hint(tmp_path):
    two = {"media/sheet-slides-1.jpg": 500, "media/sheet-slides-2.jpg": 30}
    assert recorded(a_post("carousel", 21), a_cache(tmp_path / "a", two)) == 530
    one = {"media/sheet-slides-1.jpg": 500}
    assert recorded(a_post("carousel", 21), a_cache(tmp_path / "b", one)) is None
    scenes = a_cache(tmp_path / "c", {"media/sheet-frames-1-count12-1.jpg": 700})
    assert recorded(a_post("reel", 1, 35.0), scenes) == 700
    assert recorded(a_post("reel", 1), scenes) is None, "no duration"
    assert recorded(a_post("image", 1), a_cache(tmp_path / "a", two)) is None
