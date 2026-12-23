"""Use cases over the ports, one module for each command.

A use case receives its ports as arguments and returns domain values. It does
not print, and it does not import an adapter. ``post`` gets a post once and
keeps it in the cache; the later commands read the cached post through it.

Attributes:
    __all__ (list[str]): The names that the CLI and the tests use.
"""

from instagram_axi.application.post import PostPorts, cached_posts, load_post

__all__ = ["PostPorts", "cached_posts", "load_post"]
