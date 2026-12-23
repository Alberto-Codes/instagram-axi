r"""TOON rendering for the CLI's fixed scalar, object, array and flat-table schemas.

An object of scalar fields prints as one indented block (``section``).
Primitive arrays print inline (``values``) or, for whole commands, in list form
(``lines``). Only the escapes TOON defines are written (``\\ \" \n \r \t``);
other control characters become U+FFFD, and booleans print as ``true``/``false``.
"""

import re
from collections.abc import Sequence

ESCAPES = {"\\": r"\\", '"': r"\"", "\n": r"\n", "\r": r"\r", "\t": r"\t"}
REPLACEMENT = "\ufffd"
FIRST_PRINTABLE = 0x20
DELETE = 0x7F
SURROGATES = range(0xD800, 0xDFFF + 1)


def _control(char: str) -> bool:
    return ord(char) < FIRST_PRINTABLE or ord(char) == DELETE


def scalar(value: str | int) -> str:
    """Encode one string, integer or boolean according to TOON quoting rules.

    A string with a character in ``SURROGATES`` is not valid output.

    Args:
        value: Output scalar; numeric-looking strings retain their string type.

    Returns:
        A single safely escaped TOON cell.

    Raises:
        ValueError: A string contains a Unicode surrogate.
    """
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if any(ord(c) in SURROGATES for c in value):
        raise ValueError("output contains invalid Unicode")
    quoted = (
        not value
        or value.strip(" \t") != value
        or value in {"true", "false", "null"}
        or re.fullmatch(
            r"[+-]?[0-9]+(?:\.[0-9]+)?(?:e[+-]?[0-9]+)?", value, re.IGNORECASE
        )
        or any(c in ':"\\[]{},' or _control(c) for c in value)
        or value.startswith(("-", "#"))
    )
    if quoted:
        cells = (ESCAPES.get(c, REPLACEMENT if _control(c) else c) for c in value)
        return '"' + "".join(cells) + '"'
    return value


def field(key: str, value: str | int) -> None:
    """Print one field using a fixed application-owned key.

    Args:
        key: Static TOON identifier.
        value: Scalar field value.
    """
    print(f"{key}: {scalar(value)}")


def section(key: str, pairs: Sequence[tuple[str, str | int]]) -> None:
    """Print one object of scalar fields, each field on an indented line.

    Args:
        key: Static object identifier.
        pairs: (static field key, scalar value) pairs, in output order.
    """
    print(f"{key}:")
    for name, value in pairs:
        print(f"  {name}: {scalar(value)}")


def table(
    key: str, columns: tuple[str, ...], rows: Sequence[Sequence[str | int]]
) -> None:
    """Print a fixed uniform table or the canonical empty-array form.

    Args:
        key: Static array identifier.
        columns: Static schema column names.
        rows: Uniform string or integer cells matching the schema.
    """
    if not rows:
        print(f"{key}[0]:")
        return
    print(f"{key}[{len(rows)}]{{{','.join(columns)}}}:")
    for row in rows:
        print("  " + ",".join(scalar(cell) for cell in row))


def values(key: str, items: Sequence[str]) -> None:
    """Print a primitive string array inline, or the canonical empty form.

    Args:
        key: Static array identifier.
        items: String values.
    """
    print(
        f"{key}[{len(items)}]:" + (" " if items else "") + ",".join(map(scalar, items))
    )


def lines(key: str, items: Sequence[str]) -> None:
    """Print a primitive string array in list form, one ``- item`` per line.

    Used for ``help`` and ``examples``, whose items are whole commands.

    Args:
        key: Static array identifier.
        items: String values.
    """
    print(f"{key}[{len(items)}]:")
    for item in items:
        print("  - " + scalar(item))
