"""IO-free rules shared by every command.

import-linter forbids input and output modules here. Each module holds the
rules of one command or concern: ``failures`` (the error with exit code 1 and
the downloader table), ``hints`` (the hint registry), ``shortcode`` (the
``<post>`` argument), ``caption`` (the cut and the counts), ``embed`` (the
embed fields of the cache), ``post`` (the post model) and ``signals`` (the
signal list of ``post``). This package gives the names that the other layers
use.

Attributes:
    __all__ (list[str]): The names that the other layers and the tests use.
"""

from instagram_axi.domain.failures import Failure
from instagram_axi.domain.hints import Hint
from instagram_axi.domain.post import Item, Post

__all__ = ["Failure", "Hint", "Item", "Post"]
