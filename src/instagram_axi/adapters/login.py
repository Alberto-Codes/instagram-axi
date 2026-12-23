"""The ``LoginSetting`` and ``LoginLedger`` ports on two small JSON files.

The setting is ``$XDG_CONFIG_HOME/instagram-axi/config.json``, or
``~/.config/instagram-axi/config.json``. It keeps only the browser selection
of the cookie mode, under ``cookies_from_browser``, never a cookie. Only
``setup login`` writes it.

The record of the cookie requests is ``$XDG_STATE_HOME/instagram-axi/login.json``,
or ``~/.local/state/instagram-axi/login.json``. It is state, not a setting
and not a cache: ``cache clear`` and a removed cache directory do not end a
running refusal time (docs/explanation/access-path.md, "Cookie mode").

Each file is replaced atomically and gets mode 600.
"""

import json
import os
import uuid
from pathlib import Path

from instagram_axi.domain.login import LoginState, state_data, state_from

NAME = "instagram-axi"
KEY = "cookies_from_browser"


class InvalidSetting(ValueError):
    """The setting file of the cookie mode is not a valid setting."""


def _base(environ: dict[str, str], variable: str, fallback: Path) -> Path:
    value = environ.get(variable, "")
    return Path(value) if value and Path(value).is_absolute() else fallback


def setting_path(environ: dict[str, str], home: Path) -> Path:
    """Find the setting file of the cookie mode.

    Args:
        environ: The environment variables.
        home: The home directory.

    Returns:
        ``config.json`` below ``$XDG_CONFIG_HOME/instagram-axi`` when the
        variable is an absolute path, or else below ``~/.config/instagram-axi``.
    """
    return _base(environ, "XDG_CONFIG_HOME", home / ".config") / NAME / "config.json"


def ledger_path(environ: dict[str, str], home: Path) -> Path:
    """Find the record file of the cookie requests.

    Args:
        environ: The environment variables.
        home: The home directory.

    Returns:
        ``login.json`` below ``$XDG_STATE_HOME/instagram-axi`` when the
        variable is an absolute path, or else below
        ``~/.local/state/instagram-axi``.
    """
    base = _base(environ, "XDG_STATE_HOME", home / ".local" / "state")
    return base / NAME / "login.json"


def _replace(path: Path, text: str) -> None:
    """Replace one file atomically with mode 600, and make its directory.

    Args:
        path: The file.
        text: The new content.

    Raises:
        OSError: The file cannot be written.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        descriptor = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(partial, path)
    finally:
        partial.unlink(missing_ok=True)


def _read(path: Path) -> object | None:
    """Read and decode one JSON file.

    Args:
        path: The file.

    Returns:
        The decoded value, or None when the file does not exist.

    Raises:
        ValueError: The file is not valid JSON.
        OSError: The file cannot be read.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    return json.loads(text)


class FileSetting:
    """The ``LoginSetting`` port on the setting file.

    Attributes:
        path (Path): The setting file.
    """

    def __init__(self, path: Path) -> None:
        """Keep the path. The file is made on the first write.

        Args:
            path: The setting file.
        """
        self.path = path

    @property
    def location(self) -> str:
        """The setting file, for display.

        Returns:
            The absolute path.
        """
        return str(self.path)

    def _settings(self) -> dict:
        data = _read(self.path)
        if data is None:
            return {}
        if not isinstance(data, dict):
            raise InvalidSetting("the setting file is not a JSON object")
        return data

    def read(self) -> str | None:
        """Read the browser selection.

        Returns:
            The selection, or None when the file or the key is absent.

        Raises:
            ValueError: The file is not a JSON object, or the value is not text.
            OSError: The file cannot be read.
        """
        value = self._settings().get(KEY)
        if value is not None and not isinstance(value, str):
            raise InvalidSetting(f"{KEY} is not text")
        return value or None

    def write(self, browser: str | None) -> None:
        """Replace the browser selection, or remove it.

        The other keys stay. An invalid file is replaced. A file without keys
        is deleted.

        Args:
            browser: The selection, or None to turn off the mode.

        Raises:
            OSError: The file cannot be written.
        """
        try:
            settings = self._settings()
        except ValueError:
            settings = {}
        settings.pop(KEY, None)
        if browser:
            settings[KEY] = browser
        if settings:
            _replace(self.path, json.dumps(settings, indent=2) + "\n")
        else:
            self.path.unlink(missing_ok=True)


class FileLedger:
    """The ``LoginLedger`` port on the record file.

    Attributes:
        path (Path): The record file.
    """

    def __init__(self, path: Path) -> None:
        """Keep the path. The file is made on the first save.

        Args:
            path: The record file.
        """
        self.path = path

    @property
    def location(self) -> str:
        """The record file, for display.

        Returns:
            The absolute path.
        """
        return str(self.path)

    def load(self) -> LoginState:
        """Read the record.

        Returns:
            The record; an empty record when the file does not exist.

        Raises:
            ValueError: The file is not a valid record.
            OSError: The file cannot be read.
        """
        data = _read(self.path)
        return LoginState() if data is None else state_from(data)

    def save(self, state: LoginState) -> None:
        """Replace the record.

        Args:
            state: The new record.

        Raises:
            OSError: The file cannot be written.
        """
        _replace(self.path, json.dumps(state_data(state)) + "\n")
