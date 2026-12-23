"""Console entry point; a version probe does not load the commands.

The CLI module loads in ``main`` only after the version check.

On Windows, the default text encoding is a legacy code page, which cannot
write most of the text of a video or a post. ``main`` then starts the tool
again in the UTF-8 mode of Python, so that the output, the files and the
text of the external programs are all UTF-8, as on Linux and macOS.
"""

import os
import subprocess
import sys

from instagram_axi._version import answer

UTF8_START = "from instagram_axi.entry import main; raise SystemExit(main())"


def main() -> int:
    """Answer a bare version flag, or else load and run the CLI.

    The CLI module loads only after the version check, so that a version
    probe does not import the commands. On Windows, without the UTF-8 mode
    of Python, the tool starts again in that mode and gives its exit code.

    Returns:
        The process exit code.
    """
    args = sys.argv[1:]
    if answer(args):
        return 0
    if sys.platform == "win32" and not sys.flags.utf8_mode:
        environ = dict(os.environ, PYTHONUTF8="1")
        command = [sys.executable, "-c", UTF8_START, *args]
        return subprocess.call(command, env=environ)
    from instagram_axi.cli import run

    return run(args)
