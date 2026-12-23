"""The ``Cache`` port on the file system, below the XDG cache directory.

Each post has one directory, ``<cache>/<shortcode>/``, and each profile has
one directory, ``<cache>/@<handle>/``. docs/reference/commands.md
("Cache files") gives the files. ``text``, ``slides``, ``frames``,
``transcribe`` and ``cache`` read and write the same directories. ``doctor``
writes and removes one test file in the cache directory.
"""

import os
import shutil
import stat
import uuid
from pathlib import Path

from instagram_axi.domain.cache import is_entry
from instagram_axi.domain.shortcode import is_shortcode
from instagram_axi.ports import CacheEntry, StoredEntry

NAME = "instagram-axi"


def cache_root(environ: dict[str, str], home: Path) -> Path:
    """Find the cache directory of the tool.

    Args:
        environ: The environment variables.
        home: The home directory.

    Returns:
        ``$XDG_CACHE_HOME/instagram-axi`` when the variable is an absolute
        path, or else ``~/.cache/instagram-axi``.
    """
    base = environ.get("XDG_CACHE_HOME", "")
    if base and Path(base).is_absolute():
        return Path(base) / NAME
    return home / ".cache" / NAME


class FileCache:
    """The ``Cache`` port: one directory for each post and each profile.

    ``stored`` and ``remove`` act only on the real directories directly below
    the cache directory whose name is an entry name. They never follow a
    symbolic link.

    A write error carries the cache directory, so that the error can name it.
    ``writable`` writes and removes one test file for ``doctor``.
    ``file_path`` and ``size`` give a media file without reading it.

    Attributes:
        path (Path): The cache directory.
    """

    def __init__(self, path: Path) -> None:
        """Keep the cache directory. The directory is made on the first write.

        Args:
            path: The cache directory.
        """
        self.path = path

    @property
    def root(self) -> str:
        """The cache directory, for display.

        Returns:
            The absolute path of the cache directory.
        """
        return str(self.path)

    def read(self, shortcode: str, name: str) -> bytes | None:
        """Read one file of a post.

        Args:
            shortcode: The shortcode.
            name: The file name, for example ``info.json``.

        Returns:
            The content, or None when the file does not exist.

        Raises:
            OSError: The file cannot be read. It has no ``filename``, so that
                the error is not a write error.
        """
        try:
            return (self.path / shortcode / name).read_bytes()
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise OSError(exc.errno, exc.strerror) from exc

    def write(self, shortcode: str, name: str, data: bytes) -> None:
        """Replace one file of a post atomically.

        The partial file is next to the target, also below ``media/``.

        Args:
            shortcode: The shortcode.
            name: The file name, for example ``info.json`` or
                ``media/slide-1.jpg``.
            data: The new content.

        Raises:
            OSError: The file cannot be written. Its ``filename`` is the cache
                directory, so that the error can name the directory.
        """
        target = self.path / shortcode / name
        partial = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            partial.write_bytes(data)
            os.replace(partial, target)
        except OSError as exc:
            raise OSError(exc.errno, exc.strerror, str(self.path)) from exc
        finally:
            partial.unlink(missing_ok=True)

    def file_path(self, shortcode: str, name: str) -> str:
        """Give the absolute path of one file of a post. The file can be absent.

        Args:
            shortcode: The shortcode.
            name: The file name, for example ``media/slide-1.jpg``.

        Returns:
            The absolute path.
        """
        return str((self.path / shortcode / name).absolute())

    def size(self, shortcode: str, name: str) -> int | None:
        """Give the byte size of one file of a post, without reading it.

        Args:
            shortcode: The shortcode.
            name: The file name.

        Returns:
            The size, or None when the file does not exist.

        Raises:
            OSError: The file cannot be examined. It has no ``filename``.
        """
        try:
            return (self.path / shortcode / name).stat().st_size
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise OSError(exc.errno, exc.strerror) from exc

    def entries(self) -> list[CacheEntry]:
        """List the post directories in the cache.

        A directory whose name is not a shortcode, and a symbolic link, are
        not entries.

        Returns:
            One entry for each post directory, newest first.
        """
        if not self.path.is_dir():
            return []
        found = []
        for directory in self.path.iterdir():
            if (
                not directory.is_dir()
                or directory.is_symlink()
                or not is_shortcode(directory.name)
            ):
                continue
            stats = [item.stat() for item in directory.rglob("*") if item.is_file()]
            found.append(
                CacheEntry(
                    directory.name,
                    sum(s.st_size for s in stats),
                    max((s.st_mtime for s in stats), default=0.0),
                )
            )
        return sorted(found, key=lambda e: e.modified, reverse=True)

    def _directories(self, name: str | None) -> list[Path]:
        """Find the entry directories, without a symbolic link.

        Args:
            name: Only this directory, or None for all directories.

        Returns:
            The real directories directly below the cache directory whose
            name is a shortcode or ``@`` and a handle.

        Raises:
            OSError: The cache directory cannot be read.
        """
        if name is not None and not is_entry(name):
            return []
        try:
            children = (
                [self.path / name] if name is not None else list(self.path.iterdir())
            )
        except FileNotFoundError:
            return []
        found = []
        for child in children:
            try:
                mode = child.lstat().st_mode
            except FileNotFoundError:
                continue
            if stat.S_ISDIR(mode) and is_entry(child.name):
                found.append(child)
        return sorted(found)

    def stored(self, name: str | None = None) -> list[StoredEntry]:
        """List the post and profile directories with their regular files.

        The walk does not follow a symbolic link, and it does not count one.

        Args:
            name: Only this directory, or None for all directories.

        Returns:
            One entry for each directory.

        Raises:
            OSError: A directory or a file cannot be read. It has no
                ``filename``.
        """
        try:
            return [_stored(path) for path in self._directories(name)]
        except OSError as exc:
            raise OSError(exc.errno, exc.strerror) from exc

    def remove(self, name: str | None = None) -> None:
        """Remove post and profile directories, and nothing outside them.

        A symbolic link below an entry is removed as a link. Its target stays.

        Args:
            name: Only this directory, or None for all directories.

        Raises:
            OSError: A directory cannot be removed. It has no ``filename``.
        """
        try:
            for path in self._directories(name):
                shutil.rmtree(path)
        except OSError as exc:
            raise OSError(exc.errno, exc.strerror) from exc

    def writable(self) -> bool:
        """Make the cache directory, and write and remove one test file in it.

        A real write is the test, because a sandbox can refuse a write that
        the permission bits permit.

        Returns:
            True when the test file was written and removed.
        """
        probe = self.path / f".writable.{uuid.uuid4().hex}.tmp"
        try:
            self.path.mkdir(parents=True, exist_ok=True)
            probe.write_bytes(b"")
            probe.unlink()
        except OSError:
            return False
        return True


def _raise(exc: OSError) -> None:
    """Stop a walk at the first error, so that no directory is left out.

    Args:
        exc: The error of the walk.

    Raises:
        OSError: Always.
    """
    raise exc


def _stored(directory: Path) -> StoredEntry:
    """Collect the regular files of one entry directory.

    Args:
        directory: The entry directory.

    Returns:
        The entry, with each path relative to the directory.
    """
    files = []
    for top, _, names in os.walk(directory, onerror=_raise):
        for file_name in names:
            path = Path(top, file_name)
            info = path.lstat()
            if stat.S_ISREG(info.st_mode):
                files.append((path.relative_to(directory).as_posix(), info.st_size))
    return StoredEntry(directory.name, tuple(sorted(files)))
