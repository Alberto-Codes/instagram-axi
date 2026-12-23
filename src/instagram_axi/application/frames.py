"""The use case of ``frames``: the frames of one video item as image files.

``make_frames`` gets the video into the cache once with ``Media.video``,
reads it once with the video cutter, selects the moments, cuts each frame
into the cache, and puts the frames on contact sheets with the frame
cutter. A frame in the cache is used again. A sheet is made again on each
call, because it is fast and it must show the moments of the call. With
``--no-sheet``, the files are the frames at the size of the video. The scene
sheets of the command without flags are the record of the real size that
``post`` gives.

The number of scene frames comes from ``frame_count`` with the duration of
the post data, the value that ``post`` gives its hint with. Only an item
without that duration, for example a carousel item, uses the duration of
the video file.

The ``text`` of each moment comes from ``transcript-<n>.json`` in the
cache, when ``transcribe`` made it, through ``application.text.transcripts``,
the reader of ``find``. No transcript gives ``-``. A transcript without
speech gives no text: ``Frames.spoken`` is False, and the view shows no
``text`` column.
"""

import dataclasses

from instagram_axi.application.media import Media, MediaPorts, open_media
from instagram_axi.application.text import transcripts
from instagram_axi.domain.caption import cut
from instagram_axi.domain.failures import Failure
from instagram_axi.domain.frames import (
    CELL_WIDTH,
    COLUMNS,
    THRESHOLD,
    Moment,
    cell_height,
    check_at,
    clock,
    covers,
    distinct_changes,
    frame_count,
    frame_name,
    groups,
    scene_moments,
    scene_sheet_name,
    window_moments,
)
from instagram_axi.domain.hints import EXAMINE_HINT
from instagram_axi.domain.post import Item, Post
from instagram_axi.domain.search import Segment
from instagram_axi.domain.slides import CUT_MESSAGE, check_item
from instagram_axi.ports import CutError, SheetLayout, VideoCutter, VideoScan

TEXT_LIMIT = 120


@dataclasses.dataclass(frozen=True)
class FramesPorts:
    """The ports of ``frames``: the media ports and the video cutter.

    The media ports get the post and the video into the cache and make the
    sheets. The video cutter reads the video and cuts each frame.

    Attributes:
        media (MediaPorts): Get the post and the video, and make the sheets.
        video (VideoCutter): Find the scene changes and cut the frames.
    """

    media: MediaPorts
    video: VideoCutter


@dataclasses.dataclass(frozen=True)
class Request:
    """The validated flags of ``frames``.

    Attributes:
        item (int | None): ``--item``, or None for the first video item.
        limit (int): ``--max``.
        at (tuple[int, ...]): Each ``--at`` time in seconds.
        window (int): ``--window``.
        sheet (bool): False with ``--no-sheet``.
    """

    item: int | None
    limit: int
    at: tuple[int, ...]
    window: int
    sheet: bool


@dataclasses.dataclass(frozen=True)
class FrameFile:
    """One file that the command writes.

    Attributes:
        path (str): The absolute path.
        covers (str): The time of the frame, or the first and the last time.
        bytes (int): The byte size.
    """

    path: str
    covers: str
    bytes: int


@dataclasses.dataclass(frozen=True)
class Frames:
    """The result of ``frames``.

    Attributes:
        post (Post): The post.
        item (Item | None): The video item, or the image item of ``--item``;
            None when the post has no video.
        scan (VideoScan | None): The scan of the video; None for an empty
            result before the scan.
        moments (tuple[tuple[Moment, str], ...]): Each moment and its
            transcript text, ``-`` without a transcript.
        files (tuple[FrameFile, ...]): The files; empty for an empty result.
        downloaded (int): The bytes of the video download in this call.
        transcript (bool): Whether the transcript of the item is in the cache.
        sizes (tuple[int, ...]): The number of moments of each selection:
            one for the scenes, or one for each ``--at`` time.
        found (int): The number of distinct scene changes in the video.
        spoken (bool): Whether the transcript of the item has a segment.
        length (float): The duration in seconds that gives the number of
            scene frames: from the post data, else from the video file.
    """

    post: Post
    item: Item | None
    scan: VideoScan | None = None
    moments: tuple[tuple[Moment, str], ...] = ()
    files: tuple[FrameFile, ...] = ()
    downloaded: int = 0
    transcript: bool = False
    sizes: tuple[int, ...] = ()
    found: int = 0
    spoken: bool = False
    length: float = 0.0


def _video_item(post: Post, n: int | None) -> Item | None:
    if n is not None:
        return check_item(post, n)
    return next((item for item in post.items if item.video), None)


def _spoken(media: Media, item: Item) -> tuple[list[Segment], bool]:
    """Read the transcript of the item with the reader of ``find``.

    Args:
        media: The media of the post.
        item: The video item.

    Returns:
        The segments of the item that have text, and whether the cache has
        a transcript of the item. An empty transcript is a normal state.
    """
    spoken, transcribed = transcripts(media.post, media.cache)
    said = [s for s in spoken if s.item == item.n and s.text.strip()]
    return said, item.n in transcribed


def _text(spoken: list[Segment], time: float) -> str:
    said = [segment.text for segment in spoken if segment.start <= time]
    return cut(" ".join(said[-1].split()), TEXT_LIMIT)[0] if said else "-"


def _selection(scan: VideoScan, request: Request, length: float) -> list[list[Moment]]:
    """Select the moments: one list for the scenes, or one for each time.

    Args:
        scan: The scan of the video.
        request: The flags.
        length: The duration that gives the number of scene frames.

    Returns:
        The moments of each selection, in time order.

    Raises:
        AfterEnd: An ``--at`` time is at or after the end of the video.
    """
    if not request.at:
        scenes = distinct_changes(scan.changes)
        count = frame_count(length, request.limit)
        return [scene_moments(scenes, scan.duration, count)]
    for at in request.at:
        check_at(at, scan.duration)
    return [
        window_moments(at, request.window, scan.duration, request.limit)
        for at in request.at
    ]


def sheet_name(
    item: int, request: Request, at: int | None, count: int, number: int
) -> str:
    """Give the cache name of one contact sheet.

    Args:
        item: The number of the video item.
        request: The flags.
        at: The ``--at`` time of the sheet, or None for the scenes.
        count: The number of moments of the selection.
        number: The sheet number of the selection; the first is 1.

    Returns:
        ``media/sheet-frames-<item>-count<c>-<number>.jpg`` of
        ``scene_sheet_name``, or
        ``media/sheet-at<s>-<item>-window<w>-max<m>-<number>.jpg``.
    """
    if at is None:
        return scene_sheet_name(item, count, number)
    return (
        f"media/sheet-at{at}-{item}-window{request.window}-"
        f"max{request.limit}-{number}.jpg"
    )


class _Writer:
    """Writes the frames and the sheets of one video item into the cache.

    Attributes:
        media (Media): The media of the post.
        video (VideoCutter): The video cutter.
        item (Item): The video item.
        path (str): The absolute path of the video file.
        code (str): The shortcode.
    """

    def __init__(self, media: Media, video: VideoCutter, item: Item, path: str):
        """Keep the media, the cutter, the item and the path of its video.

        Args:
            media: The media of the post.
            video: The video cutter.
            item: The video item.
            path: The absolute path of the video file.
        """
        self.media, self.video, self.item, self.path = media, video, item, path
        self.code = media.post.shortcode

    def _file(self, name: str, moments: list[Moment], size: int) -> FrameFile:
        path = self.media.cache.file_path(self.code, name)
        return FrameFile(path, covers(moments), size)

    def frame(self, moment: Moment) -> FrameFile:
        """Cut one frame into the cache, when it is not there.

        Args:
            moment: The moment.

        Returns:
            The file of the frame.

        Raises:
            CutError: The frame cannot be cut.
            OSError: The cache cannot be written.
        """
        name = frame_name(self.item.n, moment)
        size = self.media.cache.size(self.code, name)
        if not size:
            data = self.video.frame(self.path, moment.time)
            self.media.cache.write(self.code, name, data)
            size = len(data)
        return self._file(name, [moment], size)

    def sheet(self, name: str, moments: list[Moment], cell: int) -> FrameFile:
        """Write one contact sheet from the frames.

        The sheet is made again on each call, so that it always shows the
        moments of this call. The frames come from the cache.

        Args:
            name: The cache name of the sheet.
            moments: The moments on the sheet.
            cell: The height of each frame on the sheet.

        Returns:
            The file of the sheet.

        Raises:
            CutError: A frame or the sheet cannot be made.
            OSError: The cache cannot be written.
        """
        images = [self.frame(moment).path for moment in moments]
        layout = SheetLayout(min(len(moments), COLUMNS), CELL_WIDTH, cell, False)
        labels = [clock(moment.time) for moment in moments]
        data = self.media.ports.cutter.sheet(images, labels, layout)
        self.media.cache.write(self.code, name, data)
        return self._file(name, moments, len(data))


def _files(
    writer: _Writer, scan: VideoScan, request: Request, chosen: list[list[Moment]]
) -> list[FrameFile]:
    if not request.sheet:
        return [writer.frame(moment) for moments in chosen for moment in moments]
    cell = cell_height(scan.width, scan.height)
    files = []
    times: list[int | None] = list(request.at) or [None]
    for at, moments in zip(times, chosen, strict=True):
        for number, group in enumerate(groups(moments), start=1):
            name = sheet_name(writer.item.n, request, at, len(moments), number)
            files.append(writer.sheet(name, group, cell))
    return files


def make_frames(shortcode: str, request: Request, ports: FramesPorts) -> Frames:
    """Write the frames of one video item as contact sheets or full-size files.

    Without ``--at``, ``frame_count`` gives the number of scene frames from
    the duration of the post data, or of the video file when the post data
    has none, and ``--max``.

    Args:
        shortcode: The shortcode.
        request: The validated flags.
        ports: The ports.

    Returns:
        The files and the moments, and whether the transcript of the item
        has a segment. An empty result has no files: the post has no video,
        the item is an image, or the video has no frames.

    Raises:
        OutOfRange: The post has no item ``--item``.
        AfterEnd: An ``--at`` time is at or after the end of the video.
        Failure: The post or the video cannot be got, or a file cannot be
            made.
        OSError: The cache cannot be read or written.
    """
    media = open_media(shortcode, ports.media)
    item = _video_item(media.post, request.item)
    if item is None or not item.video:
        return Frames(media.post, item)
    video = media.video(item)
    try:
        scan = ports.video.scan(video.path, THRESHOLD)
        length = media.post.duration or scan.duration
        chosen = _selection(scan, request, length)
        if not any(chosen):
            return Frames(media.post, item, scan, downloaded=video.downloaded)
        writer = _Writer(media, ports.video, item, video.path)
        files = _files(writer, scan, request, chosen)
    except CutError as exc:
        raise Failure(CUT_MESSAGE, (EXAMINE_HINT,)) from exc
    spoken, transcribed = _spoken(media, item)
    moments = tuple(
        (moment, _text(spoken, moment.time)) for group in chosen for moment in group
    )
    return Frames(
        media.post,
        item,
        scan,
        moments,
        tuple(files),
        video.downloaded,
        transcribed,
        tuple(len(group) for group in chosen),
        len(distinct_changes(scan.changes)),
        length=length,
        spoken=bool(spoken),
    )
