"""Implementations of the ports, and the TOON output boundary.

Attributes:
    toon: The only module that writes command output to stdout.
    programs: The ``Programs`` port with ``subprocess``.
    downloader: The ``Downloader`` port on the downloader program.
    embed: The ``EmbedPage`` port on a direct request without cookies.
    cache: The ``Cache`` port below the XDG cache directory.
    clock: The ``Clock`` port on the time of the host.
"""
