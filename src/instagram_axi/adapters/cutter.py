"""The ``FrameCutter`` port with ``ffmpeg``, run through the ``Programs`` port.

One run reads each image, fits it in its cell with its aspect ratio on a
black ground, writes its label in a strip above or below the image, so that
the label hides no part of the image, and puts the cells in a grid in one
JPEG file. The file goes to a temporary directory, and the caller keeps
the content in the cache. The label needs the ``drawtext`` filter and a font.
On Windows, the filter gets a font file (``label_font``).
``frames`` uses the same ``sheet`` with the strip below the image.
"""

import os
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path, PureWindowsPath

from instagram_axi.ports import CutError, Programs, SheetLayout

PROGRAM = "ffmpeg"
TIMEOUT = 120
QUALITY = "3"  # The JPEG scale of the encoder: 2 is best, 31 is worst.
PADDING = 2
MARGIN = 6
STRIP_COLOR = "0x202020"
WINDOWS_FONT = "Fonts/arial.ttf"


def label_font(platform: str = sys.platform) -> str:
    """Give the ``fontfile`` option of the ``drawtext`` filter.

    The Windows builds of ``ffmpeg`` have no fontconfig configuration, and
    the filter stops the program when it looks for a font by name. There,
    the filter gets the path of a font file of Windows.

    Args:
        platform: The platform name, as in ``sys.platform``.

    Returns:
        ``fontfile='<path>':`` with the ``:`` of the drive escaped on
        Windows, or an empty text on the other platforms.
    """
    if platform != "win32":
        return ""
    root = PureWindowsPath(os.environ.get("WINDIR", r"C:\Windows"))
    path = (root / WINDOWS_FONT).as_posix().replace(":", r"\:")
    return f"fontfile='{path}':"


LABEL = (
    "drawtext=" + label_font() + "text='{text}':fontsize={size}:fontcolor=white:"
    "x={margin}:y={y}"
)


def strip_height(layout: SheetLayout) -> int:
    """Give the height of the label strip of each cell.

    Args:
        layout: The grid.

    Returns:
        The strip height in pixels, an even number.
    """
    return max(layout.height // 10, 20) // 2 * 2


def _label(text: str, layout: SheetLayout) -> str:
    """Write the ``drawtext`` filter of one label, inside its strip.

    Args:
        text: The label, for example ``3`` or ``0:12``.
        layout: The grid.

    Returns:
        The filter, with ``:`` and ``'`` escaped in the text.
    """
    safe = text.replace("\\", "").replace("'", "").replace(":", r"\:")
    strip = strip_height(layout)
    size = strip * 3 // 4
    top = 0 if layout.label_top else layout.height
    return LABEL.format(text=safe, size=size, margin=MARGIN, y=f"{top}+({strip}-th)/2")


def graph(labels: Sequence[str], layout: SheetLayout) -> str:
    """Write the filter graph: fit each image, add its label strip, tile the grid.

    The label is in a strip above or below the image, so that it hides no
    part of the image.

    Args:
        labels: The label of each image; input ``n`` is image ``n``.
        layout: The grid.

    Returns:
        The ``-filter_complex`` value, with the output ``[out]``.
    """
    width, height = layout.width, layout.height
    strip = strip_height(layout)
    image_y = strip if layout.label_top else 0
    parts = []
    for n, text in enumerate(labels):
        parts.append(
            f"[{n}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,"
            f"pad={width}:{height + strip}:0:{image_y}:color={STRIP_COLOR},setsar=1,"
            f"format=yuvj420p,{_label(text, layout)}[t{n}]"
        )
    count = len(labels)
    rows = -(-count // layout.columns)
    inputs = "".join(f"[t{n}]" for n in range(count))
    parts.append(
        f"{inputs}concat=n={count}:v=1:a=0,"
        f"tile={layout.columns}x{rows}:padding={PADDING}[out]"
    )
    return ";".join(parts)


class FfmpegCutter:
    """The ``FrameCutter`` port on this host.

    Attributes:
        programs (Programs): The port that runs the program.
    """

    def __init__(self, programs: Programs) -> None:
        """Keep the port that runs the program.

        Args:
            programs: The external programs.
        """
        self.programs = programs

    def sheet(
        self, images: Sequence[str], labels: Sequence[str], layout: SheetLayout
    ) -> bytes:
        """Put the images in a grid, in order, each with its label.

        Args:
            images: The absolute paths of the images, in order.
            labels: The label of each image.
            layout: The grid.

        Returns:
            The JPEG contact sheet.

        Raises:
            CutError: The program is absent, or it did not make the image.
        """
        argv = [PROGRAM, "-nostdin", "-hide_banner", "-v", "error"]
        for image in images:
            argv += ["-i", image]
        with tempfile.TemporaryDirectory(prefix="instagram-axi-") as folder:
            target = Path(folder) / "sheet.jpg"
            run = self.programs.run(
                [
                    *argv,
                    *("-filter_complex", graph(labels, layout), "-map", "[out]"),
                    *("-frames:v", "1", "-q:v", QUALITY, "-y", str(target)),
                ],
                TIMEOUT,
            )
            if run is None:
                raise CutError("the frame cutter is absent")
            if run.code == 0 and not run.timed_out and target.exists():
                return target.read_bytes()
        raise CutError("the frame cutter did not make the image")
