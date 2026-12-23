"""Version answer for the fast path; it imports only the standard library.

The one source of the version is ``version`` in ``pyproject.toml``. The
installed package metadata carries it.
"""

from importlib.metadata import version

FLAGS = ("--version", "-v", "-V")


def answer(args: list[str]) -> bool:
    """Print the bare version when the arguments are one version flag.

    Args:
        args: CLI arguments without the executable name.

    Returns:
        True when the version was printed.
    """
    if len(args) != 1 or args[0] not in FLAGS:
        return False
    print(version("instagram-axi"))
    return True
