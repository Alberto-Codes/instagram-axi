"""The validation of a command line into an ``Invocation``, before any work.

A command name can have two words, for example ``cache clear``. An unknown
flag is rejected by name. A command declares its operands, and an optional operand has
brackets, for example ``[<post>]``. ``<post>`` is read
into a shortcode and ``<handle>`` into a handle here, so that an invalid value
is a usage error before any request. A profile URL given as ``<post>`` gets
the ``profile`` hint. A shortcode can start with ``-`` (``domain.shortcode.dash_shortcode``).
An operand that ends with ``...`` takes one or more values. A flag declared as
``--name <value>`` takes a value, as ``--name 5`` or ``--name=5``; its reader
validates the value before any work, for example ``--limit``, ``--item`` and
``--language``. A flag with a value can occur more than once, for example
``--at`` of ``frames``; ``Invocation.repeated`` keeps each value in order.
``<browser>`` of ``setup login`` and ``--cookies-from-browser`` are read with
``domain.login.browser_selection``.
"""

import dataclasses
from collections.abc import Callable

from instagram_axi._version import FLAGS as VERSION_FLAGS
from instagram_axi.cli.commands import COMMANDS, Command
from instagram_axi.domain.frames import at_time, max_frames, window
from instagram_axi.domain.handle import handle
from instagram_axi.domain.hints import Hint, profile_hint
from instagram_axi.domain.login import browser_selection
from instagram_axi.domain.search import limit, term
from instagram_axi.domain.shortcode import InvalidPost, dash_shortcode, shortcode
from instagram_axi.domain.slides import item_number
from instagram_axi.domain.transcript import language

HELP_FLAGS = ("--help", "-h")
# The reader of each operand placeholder. It raises a ValueError.
OPERANDS: dict[str, Callable[[str], str]] = {
    "<post>": shortcode,
    "<term>...": term,
    "<handle>": handle,
    "<browser>": browser_selection,
}
# The message for an absent operand, when it is not "missing argument <slot>".
MISSING = {"<term>...": "find needs a term after <post>"}
# The reader of each flag value. It raises a ValueError with the message.
VALUES: dict[str, Callable[[str], object]] = {
    "--limit": limit,
    "--item": item_number,
    "--language": language,
    "--max": max_frames,
    "--at": at_time,
    "--window": window,
    "--cookies-from-browser": browser_selection,
}


class Usage(ValueError):
    """Incorrect usage, reported with exit code 2.

    Attributes:
        command (str | None): The command that the error belongs to, or None
            for an unknown command.
        hints (tuple[Hint, ...]): Hints before the help line, for example
            the ``profile`` hint for a profile URL given as ``<post>``.
    """

    def __init__(
        self, message: str, command: str | None, hints: tuple[Hint, ...] = ()
    ) -> None:
        """Record the problem and the command it belongs to.

        Args:
            message: What is incorrect.
            command: Name of the command, or None for an unknown command.
            hints: Hints before the help line.
        """
        super().__init__(message)
        self.command = command
        self.hints = hints


@dataclasses.dataclass(frozen=True)
class Invocation:
    """One validated command line.

    Attributes:
        name (str): A key of ``COMMANDS``.
        flags (frozenset[str]): The switches that were given.
        wants_help (bool): Whether ``--help`` was given.
        arguments (tuple[str, ...]): The read operands, for example the
            shortcode of ``<post>``.
        options (dict[str, str]): The validated value of each flag with a
            value that was given, for example ``{"--limit": "5"}``. The last
            value counts when a flag occurs more than once.
        repeated (dict[str, tuple[str, ...]]): Each value of each flag with a
            value, in order, for a flag that can occur more than once, for
            example ``--at``.
    """

    name: str
    flags: frozenset[str] = frozenset()
    wants_help: bool = False
    arguments: tuple[str, ...] = ()
    options: dict[str, str] = dataclasses.field(default_factory=dict)
    repeated: dict[str, tuple[str, ...]] = dataclasses.field(default_factory=dict)


def _name(rest: list[str]) -> str:
    """Remove the command name, of one or two words, from the arguments.

    Args:
        rest: CLI arguments; the name words are removed in place.

    Returns:
        The command name, or "" for the home view.

    Raises:
        Usage: An unknown command.
    """
    if not rest or rest[0].startswith("-"):
        return ""
    name = rest.pop(0)
    if rest and f"{name} {rest[0]}" in COMMANDS:
        name = f"{name} {rest.pop(0)}"
    if name not in COMMANDS:
        raise Usage(f"unknown command {name[:40]!r}", None)
    return name


def _switch(name: str, item: str) -> str:
    """Validate one argument as a switch of the command.

    Args:
        name: The command name.
        item: The argument, which is not a help flag.

    Returns:
        The switch.

    Raises:
        Usage: A version flag with other arguments, a value for a switch, an
            unknown flag, or an unexpected argument.
    """
    key = item.partition("=")[0]
    switches = COMMANDS[name].flag_names[:-1]
    if key in VERSION_FLAGS:
        raise Usage(f"{key} must be used alone", name)
    if key in HELP_FLAGS or key in switches:
        if item in switches:
            return item
        raise Usage(f"{key} takes no value", name)
    if item.startswith("-"):
        label = f"instagram-axi {name}".strip()
        raise Usage(f"unknown flag {key[:40]} for `{label}`", name)
    raise Usage(f"unexpected argument {item[:40]!r}", name)


def _operands(name: str, command: Command, given: list[str]) -> tuple[str, ...]:
    """Read the operands of the command, each with the reader of its placeholder.

    An optional operand (in brackets) can be absent.
    A last placeholder that ends with ``...`` takes the remaining operands.

    Args:
        name: The command name.
        command: The declared interface of the command.
        given: The operands, in order.

    Returns:
        The read operands.

    Raises:
        Usage: An absent operand, an extra operand, or an invalid value; the
            message of an absent operand comes from ``MISSING`` when it is there.
            A profile URL given as ``<post>`` carries the ``profile`` hint.
    """
    slots = list(command.operands)
    if slots and slots[-1].endswith("...") and len(given) > len(slots):
        slots += [slots[-1]] * (len(given) - len(slots))
    required = [slot for slot in slots if not slot.startswith("[")]
    if len(given) > len(slots):
        raise Usage(f"unexpected argument {given[len(slots)][:40]!r}", name)
    if len(given) < len(required):
        slot = required[len(given)]
        raise Usage(MISSING.get(slot, f"missing argument {slot}"), name)
    try:
        return tuple(
            OPERANDS[slot.strip("[]")](value)
            for slot, value in zip(slots, given, strict=False)
        )
    except ValueError as exc:
        profile = exc.profile if isinstance(exc, InvalidPost) else ""
        hints = (profile_hint(profile),) if profile else ()
        raise Usage(str(exc), name, hints) from exc


def _value(name: str, rest: list[str], index: int) -> tuple[str, str, int]:
    """Read the value of a flag that takes a value.

    Args:
        name: The command name.
        rest: The arguments after the command name.
        index: The position of the flag in ``rest``.

    Returns:
        The flag, its validated value, and the position after the value.

    Raises:
        Usage: The value is absent or not valid.
    """
    key, equals, value = rest[index].partition("=")
    if not equals:
        following = rest[index + 1] if index + 1 < len(rest) else ""
        given = not following.startswith("-") or following.lstrip("-").isdigit()
        value = following if given else ""
        index += 1 if given else 0
    try:
        VALUES[key](value)
    except ValueError as exc:
        raise Usage(str(exc), name) from exc
    return key, value, index + 1


def parse(args: list[str]) -> Invocation:
    """Find the command and validate every argument before any work.

    Args:
        args: CLI arguments without the executable name.

    Returns:
        The validated invocation, with the value of each flag that takes a
        value in ``options``, and all values in order in ``repeated``. With
        ``--help`` the operands are not read.

    Raises:
        Usage: An unknown command, an unknown flag, an unexpected or absent
            argument, an invalid post or term, a value for a switch, an absent
            or invalid flag value, or a version flag with other arguments.
    """
    rest = list(args)
    name = _name(rest)
    command = COMMANDS[name]
    takes_value = {row[0].split(" ")[0] for row in command.flags if " " in row[0]}
    flags, given, options, repeated, index = set(), [], {}, {}, 0
    while index < len(rest):
        item = rest[index]
        index += 1
        if item in HELP_FLAGS:
            continue
        if command.operands and (not item.startswith("-") or dash_shortcode(item)):
            given.append(item)
        elif item.partition("=")[0] in takes_value:
            key, value, index = _value(name, rest, index - 1)
            options[key] = value
            repeated[key] = (*repeated.get(key, ()), value)
        else:
            flags.add(_switch(name, item))
    if any(item in HELP_FLAGS for item in rest):
        return Invocation(name, frozenset(flags), True)
    arguments = _operands(name, command, given)
    return Invocation(name, frozenset(flags), False, arguments, options, repeated)
