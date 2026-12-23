"""Helpers that several command views share: paths and cache errors.

A cache write error names the directory and gives the ``XDG_CACHE_HOME`` hint
(docs/reference/commands.md, "Cache failures").
"""

from pathlib import Path

from instagram_axi.domain.failures import Failure
from instagram_axi.domain.hints import DOCTOR_HINT, WRITE_HINT


def display(path: Path) -> str:
    """Write a path with the home directory as ``~``.

    The home directory is also found through a symlinked home.

    Args:
        path: The path to show.

    Returns:
        ``~/<rest>`` below the home directory, or else the path.
    """
    for home, candidate in (
        (Path.home(), path),
        (Path.home().resolve(), path.resolve()),
    ):
        if candidate.is_relative_to(home):
            return "~/" + str(candidate.relative_to(home))
    return str(path)


def cache_error(exc: OSError) -> Failure:
    """Translate an error of the file system into an error about the cache.

    A write error of the cache adapter names the cache directory in
    ``filename``. Its first hint tells how to use a different directory. The
    cache is not moved without a request from the user.

    Args:
        exc: The error of the file system.

    Returns:
        The failure, with the ``doctor`` hint.
    """
    cause = (exc.strerror or "unknown error").lower()
    if not exc.filename:
        return Failure(f"cannot read the cache: {cause}", (DOCTOR_HINT,))
    where = display(Path(exc.filename))
    return Failure(
        f"cannot write the cache directory {where}: {cause}",
        (WRITE_HINT, DOCTOR_HINT),
    )
