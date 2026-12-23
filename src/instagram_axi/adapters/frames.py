"""The ``VideoCutter`` port with ``ffmpeg``, run through the ``Programs`` port.

``scan`` reads the video once. It scales each frame down to ``SCAN_WIDTH``
pixels, which makes the pass fast, and the ``select`` filter gives the scene
score of each frame. The ``metadata`` filter writes the time and the score
of each frame with a score of the threshold or more to the log. The log also
gives the duration and the size of the video.

``frame`` cuts one frame at the size of the video with an input seek. The
file goes to a temporary directory, and the caller keeps the content in the
cache.
"""

import re
import tempfile
from pathlib import Path

from instagram_axi.ports import CutError, Programs, VideoScan

PROGRAM = "ffmpeg"
SCAN_TIMEOUT = 300
FRAME_TIMEOUT = 60
SCAN_WIDTH = 320
QUALITY = "3"  # The JPEG scale of the encoder: 2 is best, 31 is worst.
DURATION = re.compile(r"Duration: (\d+):(\d{2}):(\d{2}(?:\.\d+)?)")
SIZE = re.compile(r"Stream #\S+.*?: Video: .*?(\d{2,5})x(\d{2,5})")
TIME = re.compile(r"pts_time:(\d+(?:\.\d+)?)")
SCORE = re.compile(r"lavfi\.scene_score=(\d+(?:\.\d+)?)")
SECONDS_PER_MINUTE = 60


def parse_scan(log: str) -> VideoScan | None:
    """Read the duration, the size and the scene changes from the log.

    Args:
        log: The standard error of the scan run.

    Returns:
        The scan, or None when the log gives no duration.
    """
    found = DURATION.search(log)
    if found is None:
        return None
    hours, minutes, seconds = found.groups()
    duration = (int(hours) * 60 + int(minutes)) * SECONDS_PER_MINUTE + float(seconds)
    size = SIZE.search(log)
    width, height = (int(size[1]), int(size[2])) if size else (0, 0)
    changes, time = [], None
    for line in log.splitlines():
        if (moment := TIME.search(line)) is not None:
            time = float(moment[1])
        elif (score := SCORE.search(line)) is not None and time is not None:
            changes.append((time, float(score[1])))
            time = None
    return VideoScan(duration, width, height, tuple(changes))


class FfmpegFrames:
    """The ``VideoCutter`` port on this host.

    Attributes:
        programs (Programs): The port that runs the program.
    """

    def __init__(self, programs: Programs) -> None:
        """Keep the port that runs the program.

        Args:
            programs: The external programs.
        """
        self.programs = programs

    def scan(self, video: str, threshold: float) -> VideoScan:
        """Read the video once and give its duration, its size and its changes.

        Args:
            video: The absolute path of the video file.
            threshold: The minimum scene score of a change, from 0 to 1.

        Returns:
            The scan.

        Raises:
            CutError: The program is absent, or it cannot read the video.
        """
        chain = (
            f"scale={SCAN_WIDTH}:-2,select='gte(scene\\,{threshold})',metadata=print"
        )
        run = self.programs.run(
            [
                *(PROGRAM, "-nostdin", "-hide_banner", "-i", video),
                *("-an", "-sn", "-dn", "-vf", chain, "-f", "null", "-"),
            ],
            SCAN_TIMEOUT,
        )
        if run is None:
            raise CutError("the frame cutter is absent")
        scan = parse_scan(run.stderr) if run.code == 0 and not run.timed_out else None
        if scan is None:
            raise CutError("the frame cutter cannot read the video")
        return scan

    def frame(self, video: str, seconds: float) -> bytes:
        """Cut the frame at one time, at the size of the video.

        Args:
            video: The absolute path of the video file.
            seconds: The time in the video.

        Returns:
            The JPEG frame.

        Raises:
            CutError: The program is absent, or it did not make the image.
        """
        with tempfile.TemporaryDirectory(prefix="instagram-axi-") as folder:
            target = Path(folder) / "frame.jpg"
            run = self.programs.run(
                [
                    *(PROGRAM, "-nostdin", "-hide_banner", "-v", "error"),
                    *("-ss", f"{seconds:.3f}", "-i", video, "-an"),
                    *("-frames:v", "1", "-q:v", QUALITY, "-update", "1"),
                    *("-y", str(target)),
                ],
                FRAME_TIMEOUT,
            )
            if run is None:
                raise CutError("the frame cutter is absent")
            if run.code == 0 and not run.timed_out and target.exists():
                return target.read_bytes()
        raise CutError("the frame cutter did not make the image")
