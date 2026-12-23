"""The ``Installation`` port on the file system: package data and model cache.

``doctor`` uses this module. It reads files only. It runs no program and makes
no network request. docs/explanation/transcription.md ("Version and model in
doctor") gives the decision.

The version comes from the ``METADATA`` file of the package. ``uv tool``,
``pipx``, a virtual environment and ``pip install --user`` put the program in
``<prefix>/bin/`` and the package in ``<prefix>/lib/python*/site-packages/``.
A program on PATH can be a link into ``<prefix>/bin/``, so the link is
resolved first.

The model cache is the Hugging Face hub cache. Its directory follows the
rules of ``huggingface_hub`` (``constants.py``): ``HF_HUB_CACHE``, then
``HUGGINGFACE_HUB_CACHE``, then ``$HF_HOME/hub``, where ``HF_HOME`` is
``$XDG_CACHE_HOME/huggingface`` or ``~/.cache/huggingface``.
"""

import os
import re
import shutil
from pathlib import Path

VERSION_HEADER = "Version:"
MODEL_FILE = "model.bin"


def _normal(name: str) -> str:
    # The name rule of the wheel format: runs of "-", "_", "." become "_".
    return re.sub(r"[-_.]+", "_", name).lower()


def _metadata_version(metadata: Path) -> str | None:
    # The header block ends at the first empty line.
    for line in metadata.read_text(errors="replace").splitlines():
        if not line:
            break
        if line.startswith(VERSION_HEADER):
            return line.removeprefix(VERSION_HEADER).strip()
    return None


def package_version(executable: Path, package: str) -> str:
    """Read the package version in the environment of a program.

    Args:
        executable: The program file, or a link to it.
        package: The Python package name.

    Returns:
        The version, or an empty text when the environment has no package
        data for the package.
    """
    prefix = executable.resolve().parent.parent
    wanted = _normal(package)
    for site in sorted(prefix.glob("lib/python*/site-packages")):
        for entry in sorted(site.iterdir()):
            name, _, rest = entry.name.partition("-")
            if _normal(name) != wanted or not rest.endswith(".dist-info"):
                continue
            metadata = entry / "METADATA"
            version = _metadata_version(metadata) if metadata.is_file() else None
            if version:
                return version
    return ""


def hub_cache(environ: dict[str, str], home: Path) -> Path:
    """Find the hub cache directory as ``huggingface_hub`` finds it.

    Args:
        environ: The environment variables.
        home: The home directory.

    Returns:
        The directory that keeps the ``models--<owner>--<name>`` directories.
    """
    xdg = environ.get("XDG_CACHE_HOME", str(home / ".cache"))
    hf_home = environ.get("HF_HOME", os.path.join(xdg, "huggingface"))
    legacy = environ.get("HUGGINGFACE_HUB_CACHE", os.path.join(hf_home, "hub"))
    found = environ.get("HF_HUB_CACHE", legacy)
    return Path(os.path.expandvars(found)).expanduser()


def model_present(cache: Path, repository: str) -> bool:
    """Tell whether the hub cache has the model file of one repository.

    The hub cache keeps ``models--<owner>--<name>/snapshots/<revision>/``.
    The model file there is a link to a complete file in ``blobs/``; a
    download in progress has no link yet.

    Args:
        cache: The hub cache directory.
        repository: The repository, ``<owner>/<name>``.

    Returns:
        True when one snapshot has a model file that exists.
    """
    folder = cache / ("models--" + repository.replace("/", "--")) / "snapshots"
    return any(path.exists() for path in folder.glob(f"*/{MODEL_FILE}"))


class LocalInstallation:
    """The ``Installation`` port on this host."""

    def program_version(self, program: str, package: str) -> str | None:
        """Find the version of the package that installed a program on PATH.

        Args:
            program: The program name.
            package: The Python package name.

        Returns:
            The version, an empty text without package data, or None when the
            program is not on PATH.
        """
        found = shutil.which(program)
        if found is None:
            return None
        try:
            return package_version(Path(found), package)
        except OSError:
            return ""

    def has_model(self, repository: str) -> bool:
        """Tell whether the local hub cache has the model file.

        Args:
            repository: The repository, ``<owner>/<name>``.

        Returns:
            True when a model file exists in the cache.
        """
        return model_present(hub_cache(dict(os.environ), Path.home()), repository)
