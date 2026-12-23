"""The ``--help`` reference and the report of incorrect usage.

A usage error shows its own hints, for example ``profile`` for a profile URL
given as ``<post>``, before the help line.
"""

from instagram_axi.adapters.toon import field, lines, table, values
from instagram_axi.cli.arguments import Usage
from instagram_axi.cli.commands import COMMANDS, names, shown

USAGE_EXIT = 2


def _help_line(name: str) -> str:
    return f"instagram-axi {name} --help".replace("  ", " ")


def report_usage(exc: Usage) -> int:
    """Report incorrect usage with the usage line and the valid flags.

    An unknown command lists the commands instead. The hints of the error
    come before the help line, when their command operates.

    Args:
        exc: The usage error.

    Returns:
        2.
    """
    field("error", str(exc))
    if exc.command is None:
        values("commands", names())
        lines("help", [f"Run `{_help_line('')}` to see the flags and the examples"])
        return USAGE_EXIT
    command = COMMANDS[exc.command]
    field("usage", command.usage)
    values("flags", command.flag_names)
    hints = shown(exc.hints)
    lines("help", [*hints, f"Run `{_help_line(exc.command)}` for the examples"])
    return USAGE_EXIT


def show_help(name: str) -> None:
    """Show the description, the usage, the flags and the examples of a command.

    The home view also lists the commands.

    Args:
        name: A key of ``COMMANDS``.
    """
    command = COMMANDS[name]
    field("description", command.description)
    field("usage", command.usage)
    table(
        "flags",
        ("flag", "detail"),
        [*command.flags, ("--help", "show this reference (also -h)")],
    )
    if not name:
        values("commands", names())
    lines("examples", command.examples)
