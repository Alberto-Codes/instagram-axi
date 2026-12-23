"""The rules of ``slides``: the sheets, the item range, the lines, the cost, the time.

docs/reference/commands.md (``slides``) gives the contract. A contact sheet
has a maximum of 20 slides, in rows of a maximum of 4, in item order. Each
slide fits in a cell of 320 x 400 pixels, the 4:5 portrait limit of
Instagram, with its item number in the upper-left corner. ``estimate`` gives
the bytes of the sheets from the number of slides.
``domain.hints`` builds the hints that name ``slides``.
"""

import math

from instagram_axi.domain.media import PAUSE
from instagram_axi.domain.post import Item, Post

SLIDES_PER_SHEET = 20
COLUMNS = 4
CELL_WIDTH = 320
CELL_HEIGHT = 400
# The bytes of one slide on a sheet, the measured upper end; commands.md
# ("Image cost") has the measurement.
BYTES_PER_SLIDE = 44000
ESTIMATE_STEP = 10000
# The measured transfer time of one slide from the CDN, without the pause;
# access-path.md ("Pauses") has the measurement.
SECONDS_PER_SLIDE = 0.1
CUT_MESSAGE = "cannot make the image files"


ITEM_MESSAGE = "--item needs a whole number from 1"


def item_number(value: str) -> int:
    """Read the value of ``--item``.

    Args:
        value: The text after ``--item``.

    Returns:
        The item number.

    Raises:
        ValueError: The value is not a whole number from 1.
    """
    if not value.isascii() or not value.isdigit() or int(value) < 1:
        raise ValueError(ITEM_MESSAGE)
    return int(value)


class OutOfRange(ValueError):
    """An item number that the post does not have; a usage error.

    Attributes:
        count (int): The number of items of the post.
    """

    def __init__(self, message: str, count: int) -> None:
        """Record the problem and the item count.

        Args:
            message: What is incorrect.
            count: The number of items of the post.
        """
        super().__init__(message)
        self.count = count


def sheet_count(count: int) -> int:
    """Give the number of sheets for a number of slides.

    Args:
        count: The number of slides.

    Returns:
        The sheets, with a maximum of 20 slides on each.
    """
    return -(-count // SLIDES_PER_SHEET)


def groups(items: tuple[Item, ...]) -> list[tuple[Item, ...]]:
    """Divide the items into sheets of a maximum of 20 slides.

    Args:
        items: The items in order.

    Returns:
        The items of each sheet.
    """
    return [
        items[start : start + SLIDES_PER_SHEET]
        for start in range(0, len(items), SLIDES_PER_SHEET)
    ]


def sheet_name(number: int) -> str:
    """Give the cache name of one sheet.

    Args:
        number: The sheet number; the first sheet is 1.

    Returns:
        ``media/sheet-slides-<number>.jpg``.
    """
    return f"media/sheet-slides-{number}.jpg"


def plural(count: int, word: str) -> str:
    """Write a count with its word, for example ``1 item`` or ``7 items``.

    Args:
        count: The count.
        word: The word for one.

    Returns:
        The count and the word.
    """
    return f"{count} {word}" + ("" if count == 1 else "s")


def check_item(post: Post, n: int) -> Item:
    """Select one item of the post.

    Args:
        post: The post.
        n: The item number from ``--item``.

    Returns:
        The item.

    Raises:
        OutOfRange: The post has no item ``n``.
    """
    if n > len(post.items):
        count = plural(len(post.items), "item")
        raise OutOfRange(
            f"--item {n} is out of range; the post has {count}", len(post.items)
        )
    return post.items[n - 1]


def covers(items: tuple[Item, ...]) -> int | str:
    """Give the ``covers`` cell: one item number, or the first and the last.

    Args:
        items: The items of one file.

    Returns:
        For example ``3`` or ``1-7``.
    """
    first, last = items[0].n, items[-1].n
    return first if first == last else f"{first}-{last}"


def sheet_line(shown: tuple[Item, ...], sheets: int, missing: tuple[Item, ...]) -> str:
    """Give the ``slides`` line of the sheet output.

    Args:
        shown: The items on the sheets.
        sheets: The number of sheets.
        missing: The items without an image in the post data.

    Returns:
        For example ``7 on 1 contact sheet (4 images and the covers of 3
        videos)``.
    """
    videos = sum(1 for item in shown if item.video)
    parts = []
    if len(shown) - videos:
        parts.append(plural(len(shown) - videos, "image"))
    if videos == 1:
        parts.append("the cover of 1 video")
    elif videos:
        parts.append(f"the covers of {videos} videos")
    sheet_word = "contact sheet" if sheets == 1 else "contact sheets"
    line = f"{len(shown)} on {sheets} {sheet_word} ({' and '.join(parts)})"
    if missing:
        numbers = ", ".join(str(item.n) for item in missing)
        line += f"; Instagram gave no image for item {numbers}"
    return line


def item_line(item: Item, count: int, size: str) -> str:
    """Give the ``slides`` line of one slide at full size.

    Args:
        item: The item.
        count: The number of items of the post.
        size: The size of the file, for example ``1440x1800``.

    Returns:
        For example ``item 3 of 7 at full size (the cover of a video,
        1080x1350)``.
    """
    what = "the cover of a video" if item.video else "image"
    return f"item {item.n} of {count} at full size ({what}, {size})"


def estimate(count: int) -> int:
    """Estimate the bytes of the sheets of a post, rounded up.

    Args:
        count: The number of slides.

    Returns:
        The estimate, a multiple of 10000.
    """
    total = count * BYTES_PER_SLIDE
    return -(-total // ESTIMATE_STEP) * ESTIMATE_STEP


def duration(count: int, first_waits: bool = False) -> str:
    """Give the planned time to get the images of a number of slides.

    Each image request after the first request of the command waits
    ``PAUSE`` seconds, a planned risk rule. The ``slides`` hint of ``post``
    and the progress line of ``slides`` both give this time.

    Args:
        count: The number of images to get.
        first_waits: Whether the first image request waits too, because the
            command already made a request for the post data.

    Returns:
        For example ``about 33 s`` for 9 images; a minimum of 1 s.
    """
    pauses = count if first_waits else count - 1
    seconds = max(0, pauses) * PAUSE + count * SECONDS_PER_SLIDE
    return f"about {max(1, math.ceil(seconds))} s"


def progress_line(count: int, first_waits: bool) -> str:
    """Give the line that ``slides`` writes on stderr before the requests.

    Args:
        count: The number of images to get.
        first_waits: Whether the first image request waits too.

    Returns:
        The line, with the reason of the time and the planned time.
    """
    images = plural(count, "image")
    return (
        f"slides: getting {images}, one at a time with a planned pause of "
        f"{PAUSE:g} s between requests; {duration(count, first_waits)}"
    )
