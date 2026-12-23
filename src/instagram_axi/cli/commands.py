"""The declared interface and the help reference of each command.

Each command adds an entry to ``COMMANDS``. The entry gives the usage, the
description, the flags, the operands and 2 or 3 examples with invented data.
``cache clear``, ``setup hooks`` and ``setup login`` are commands of two words.
A flag row ``--name <value>`` declares a flag that
takes a value, and an operand that ends with ``...`` takes one or more values.
A hint shows only when its command is in ``COMMANDS`` (``shown``). The commands
that operate are ``post``, ``cache``, ``cache clear``, ``doctor``, ``text``,
``find``, ``profile``, ``slides``, ``transcribe``, ``frames``,
``setup hooks`` and ``setup login``. ``LOGIN_FLAG`` is the cookie mode flag of
each command that reads a post.
"""

import dataclasses

from instagram_axi.domain.hints import HELP_HINT, POST_HINT, Hint, visible

DESCRIPTION = "Let an agent read an Instagram post in small steps"
# The flag of the cookie mode for one command. Each command that reads a post
# declares it (docs/reference/commands.md, "Cookie mode").
LOGIN_FLAG = (
    "--cookies-from-browser <browser>",
    (
        "for a post that needs a login, use the login of this browser[:profile]; "
        "only on the request of the account owner (default: the setting of setup login)"
    ),
)


@dataclasses.dataclass(frozen=True)
class Command:
    """The declared interface and the help reference of one command.

    Attributes:
        usage (str): Synopsis with value placeholders.
        description (str): What the command does, in one sentence.
        flags (tuple[tuple[str, str], ...]): (flag, meaning and default) rows
            for the switches of this command, ``--help`` excluded.
        examples (tuple[str, ...]): Two or three runnable commands.
        operands (tuple[str, ...]): The placeholders of the arguments that
            are not flags, for example ``<post>``. An optional placeholder has
            brackets, for example ``[<post>]``.
    """

    usage: str
    description: str
    flags: tuple[tuple[str, str], ...]
    examples: tuple[str, ...]
    operands: tuple[str, ...] = ()

    @property
    def flag_names(self) -> list[str]:
        """Every flag that this command accepts, ``--help`` included.

        Returns:
            Flag names, without value placeholders.
        """
        return [row[0].split(" ")[0] for row in self.flags] + ["--help"]


# Keyed by command name; "" is the home view. Each command change adds its entry.
COMMANDS: dict[str, Command] = {
    "": Command(
        "instagram-axi [--help] [--version]",
        DESCRIPTION,
        (("--version", "print only the version (also -v and -V)"),),
        ("instagram-axi", "instagram-axi --version"),
    ),
    "post": Command(
        "instagram-axi post <post>",
        "Show the type, the items, the caption, the creator and the signal list "
        "of one post (a post URL or a shortcode)",
        (LOGIN_FLAG,),
        (
            "instagram-axi post FX_Post_001",
            "instagram-axi post https://www.instagram.com/p/FX_Post_017/",
        ),
        ("<post>",),
    ),
    "cache": Command(
        "instagram-axi cache",
        "Show the cache directory, the number of posts and profiles, and the size "
        "in bytes, with the size of the media apart",
        (),
        ("instagram-axi cache", "instagram-axi cache clear"),
    ),
    "cache clear": Command(
        "instagram-axi cache clear [<post>]",
        "Remove all posts and profiles from the cache, or one post (a post URL or "
        "a shortcode), and report the bytes removed",
        (),
        ("instagram-axi cache clear", "instagram-axi cache clear FX_Post_001"),
        ("[<post>]",),
    ),
    "doctor": Command(
        "instagram-axi doctor",
        "Report the external programs, the access state without a login, the "
        "cookie mode and the cache directory",
        (),
        ("instagram-axi doctor", "instagram-axi doctor --help"),
    ),
    "text": Command(
        "instagram-axi text <post> [--full]",
        "Show the complete caption, the hashtags, the mentions and the loaded "
        "comments of one post",
        (
            ("--full", "show the complete text of each comment (default: 200 chars)"),
            LOGIN_FLAG,
        ),
        ("instagram-axi text FX_Post_001", "instagram-axi text FX_Post_001 --full"),
        ("<post>",),
    ),
    "find": Command(
        "instagram-axi find <post> <term>... [--limit <n>]",
        "Find terms in the caption, the loaded comments and the transcript in the "
        "cache; the search ignores case and agrees with a part of a word",
        (
            ("--limit <n>", "show a maximum of n hits for each term, 1 to 1000 (10)"),
            LOGIN_FLAG,
        ),
        (
            "instagram-axi find FX_Post_001 lantern",
            'instagram-axi find FX_Post_001 "new species" wings',
            "instagram-axi find FX_Post_017 carousel --limit 30",
        ),
        ("<post>", "<term>..."),
    ),
    "profile": Command(
        "instagram-axi profile <handle>",
        "Show the name, the verified state, the counts and the 6 recent posts "
        "of one account (a handle or a profile URL)",
        (),
        (
            "instagram-axi profile fx_map",
            "instagram-axi profile https://www.instagram.com/fx_map/",
        ),
        ("<handle>",),
    ),
    "slides": Command(
        "instagram-axi slides <post> [--item <n>]",
        "Write the images of a post as a contact sheet with slide numbers, or "
        "one slide at full size, and print the path and the byte size of each file",
        (
            ("--item <n>", "write item n at full size (default: the contact sheet)"),
            LOGIN_FLAG,
        ),
        (
            "instagram-axi slides FX_Post_017",
            "instagram-axi slides FX_Post_017 --item 3",
        ),
        ("<post>",),
    ),
    "transcribe": Command(
        "instagram-axi transcribe <post> [--item <n>] [--language <code>] [--full]",
        "Make a transcript of a video on this machine, keep it in the cache so "
        "that find searches it, and print the segments with their times",
        (
            ("--item <n>", "transcribe video item n (default: the first with audio)"),
            ("--language <code>", "the language of the speech (default: detected)"),
            ("--full", "show the complete transcript (default: 6000 chars)"),
            LOGIN_FLAG,
        ),
        (
            "instagram-axi transcribe FX_Post_001",
            "instagram-axi transcribe FX_Post_001 --language en",
            "instagram-axi transcribe FX_Post_017 --item 3",
        ),
        ("<post>",),
    ),
    "frames": Command(
        "instagram-axi frames <post> [--item <n>] [--max <n>] [--at <time>]... "
        "[--window <seconds>] [--no-sheet]",
        "Write frames of a video, at the scene changes or near one time, as a "
        "contact sheet with the time of each frame, and print the path and the "
        "byte size of each file",
        (
            ("--item <n>", "select video item n of a carousel (default: the first)"),
            ("--max <n>", "write a maximum of n frames, 1 to 100 (12)"),
            ("--at <time>", "write the frames near this time; more than once"),
            ("--window <seconds>", "seconds before and after each --at, 1 to 10 (3)"),
            ("--no-sheet", "write each frame at full size (default: contact sheets)"),
            LOGIN_FLAG,
        ),
        (
            "instagram-axi frames FX_Post_001",
            "instagram-axi frames FX_Post_001 --at 0:12",
            "instagram-axi frames FX_Post_017 --item 3 --max 6",
        ),
        ("<post>",),
    ),
    "setup hooks": Command(
        "instagram-axi setup hooks [--uninstall]",
        "Install, repair or remove the session hook for Claude Code, Codex and "
        "OpenCode",
        (("--uninstall", "remove only the managed hook from each harness"),),
        (
            "instagram-axi setup hooks",
            "instagram-axi setup hooks --uninstall",
            "instagram-axi",
        ),
    ),
    "setup login": Command(
        "instagram-axi setup login [<browser>] [--off]",
        "Turn on the cookie mode with the login of one browser[:profile], or turn "
        "it off; only the account owner runs it, and Instagram can block the account",
        (("--off", "turn off the cookie mode; no command sends a cookie"),),
        (
            "instagram-axi setup login firefox",
            "instagram-axi setup login firefox:~/.mozilla/firefox/abcd1234.default-release",
            "instagram-axi setup login --off",
        ),
        ("[<browser>]",),
    ),
}
HOME_HINTS = (POST_HINT, HELP_HINT)


def names() -> list[str]:
    """Give the names of the commands that operate, the home view excluded.

    Returns:
        The command names, in the order of ``COMMANDS``.
    """
    return [name for name in COMMANDS if name]


def shown(hints: tuple[Hint | str, ...]) -> list[str]:
    """Keep the hints whose command operates.

    Args:
        hints: The hints, in output order.

    Returns:
        The text of each hint that shows.
    """
    return visible(hints, set(names()))
