"""The use case of ``slides``: the contact sheets, or one slide at full size.

``make_slides`` gets the image of each item, or the cover of a video item,
with ``application.media``, and puts them on sheets with the frame cutter.
A sheet in the cache is used again, and then the command makes no request.
A post with one item gives that item at full size, without a sheet.
Before the first image request, ``announce`` gets the number of images that
the command gets and whether the first image request waits, so that the
caller can give the planned time. ``application.cost`` counts these images,
with the rule that the ``slides`` hint of ``post`` also uses.
"""

import dataclasses
from collections.abc import Callable

from instagram_axi.application.cost import absent_images, sheet_images
from instagram_axi.application.media import Media, MediaFile, MediaPorts, open_media
from instagram_axi.domain.failures import Failure
from instagram_axi.domain.hints import EXAMINE_HINT
from instagram_axi.domain.media import jpeg_size
from instagram_axi.domain.post import Item, Post
from instagram_axi.domain.slides import (
    CELL_HEIGHT,
    CELL_WIDTH,
    COLUMNS,
    CUT_MESSAGE,
    check_item,
    covers,
    groups,
    sheet_name,
)
from instagram_axi.ports import CutError, SheetLayout


@dataclasses.dataclass(frozen=True)
class SlideFile:
    """One file that the command writes.

    Attributes:
        path (str): The absolute path.
        covers (int | str): The item number, or the first and the last on a
            sheet.
        bytes (int): The byte size.
    """

    path: str
    covers: int | str
    bytes: int


@dataclasses.dataclass(frozen=True)
class Slides:
    """The result of ``slides``.

    Attributes:
        post (Post): The post.
        files (tuple[SlideFile, ...]): The files; empty when Instagram gave
            no image.
        downloaded (int): The bytes got in this call.
        item (Item | None): The item at full size, or None for the sheets.
        size (str): The size of the full-size file, ``""`` for the sheets.
        shown (tuple[Item, ...]): The items on the sheets.
        missing (tuple[Item, ...]): The items without an image.
    """

    post: Post
    files: tuple[SlideFile, ...]
    downloaded: int
    item: Item | None = None
    size: str = ""
    shown: tuple[Item, ...] = ()
    missing: tuple[Item, ...] = ()


def layout(count: int) -> SheetLayout:
    """Give the grid of a sheet of slides.

    Args:
        count: The slides on the sheet.

    Returns:
        A maximum of 4 columns of 320 x 400 cells, labels in the upper left.
    """
    return SheetLayout(min(count, COLUMNS), CELL_WIDTH, CELL_HEIGHT, label_top=True)


def _wanted(media: Media, n: int | None) -> int:
    """Count the images that the command gets: of the item, or of the sheets.

    Args:
        media: The media of the post.
        n: The checked item number, or None for the sheets.

    Returns:
        The number of images that are not in the cache, from
        ``absent_images`` or ``sheet_images``.
    """
    if n is not None:
        return absent_images(media.post, media.cache, (media.post.items[n - 1],))
    return sheet_images(media.post, media.cache)


def _one(media: Media, item: Item) -> Slides:
    got = media.still(item)
    if got is None:
        return Slides(media.post, (), 0, item)
    file, data = got
    found = jpeg_size(data)
    size = f"{found[0]}x{found[1]}" if found else item.size
    slide = SlideFile(file.path, item.n, file.bytes)
    return Slides(media.post, (slide,), file.downloaded, item, size)


def _sheet(
    media: Media, group: tuple[Item, ...], number: int
) -> tuple[SlideFile | None, list[MediaFile], list[Item]]:
    """Write one sheet from the images of its items.

    Args:
        media: The media of the post.
        group: The items of the sheet.
        number: The sheet number.

    Returns:
        The sheet file, or None when no item has an image; the image files;
        the items without an image.

    Raises:
        Failure: An image cannot be got, or the sheet cannot be made.
        OSError: The cache cannot be read or written.
    """
    code, name = media.post.shortcode, sheet_name(number)
    stills, present, missing = [], [], []
    for item in group:
        got = media.still(item)
        if got is None:
            missing.append(item)
        else:
            stills.append(got[0])
            present.append(item)
    if not present:
        return None, stills, missing
    try:
        data = media.ports.cutter.sheet(
            [file.path for file in stills],
            [str(item.n) for item in present],
            layout(len(present)),
        )
    except CutError as exc:
        raise Failure(CUT_MESSAGE, (EXAMINE_HINT,)) from exc
    media.cache.write(code, name, data)
    sheet = SlideFile(
        media.cache.file_path(code, name), covers(tuple(present)), len(data)
    )
    return sheet, stills, missing


def _sheets(media: Media) -> Slides:
    code = media.post.shortcode
    files, shown, missing, downloaded = [], [], [], 0
    for number, group in enumerate(groups(media.post.items), start=1):
        name = sheet_name(number)
        size = media.cache.size(code, name)
        if size is not None:
            files.append(
                SlideFile(media.cache.file_path(code, name), covers(group), size)
            )
            shown.extend(group)
            continue
        sheet, stills, absent = _sheet(media, group, number)
        downloaded += sum(file.downloaded for file in stills)
        missing.extend(absent)
        if sheet is not None:
            files.append(sheet)
            shown.extend(item for item in group if item not in absent)
    return Slides(
        media.post, tuple(files), downloaded, shown=tuple(shown), missing=tuple(missing)
    )


def make_slides(
    shortcode: str,
    n: int | None,
    ports: MediaPorts,
    announce: Callable[[int, bool], None] = lambda count, waits: None,
) -> Slides:
    """Write the contact sheets, or one slide at full size.

    Args:
        shortcode: The shortcode.
        n: The item number of ``--item``, or None for the sheets.
        ports: The ports.
        announce: Gets the number of images to get and whether the first
            image request waits, before the first image request; it is not
            called when all images are in the cache.

    Returns:
        The files. A post with one item gives that item at full size.

    Raises:
        OutOfRange: The post has no item ``n``.
        Failure: The post or an image cannot be got, or a sheet cannot be
            made.
        OSError: The cache cannot be read or written.
    """
    media = open_media(shortcode, ports)
    if n is None and len(media.post.items) == 1:
        n = 1
    item = check_item(media.post, n) if n is not None else None
    count = _wanted(media, n)
    if count:
        announce(count, media.waits)
    if item is not None:
        return _one(media, item)
    return _sheets(media)
