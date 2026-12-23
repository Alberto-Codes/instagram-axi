"""The ``profile`` view: the name, the counts and the recent posts of one account.

The biography and the links are absent signals: the profile embed page does
not give them without a login. ``recent`` states the hard limit of 6 posts.
The ``post`` hint names the newest recent post.
"""

from instagram_axi.adapters.toon import field, lines, section, table
from instagram_axi.application.profile import ProfilePorts, load_profile
from instagram_axi.cli.arguments import Invocation
from instagram_axi.cli.commands import shown
from instagram_axi.cli.common import cache_error
from instagram_axi.domain.hints import profile_hints
from instagram_axi.domain.profile import LOGIN_ABSENT


def _count(value: int | None) -> str | int:
    return "unknown" if value is None else value


def show(invocation: Invocation, ports: ProfilePorts) -> int:
    """Show the name, the counts and the recent posts of one account.

    Args:
        invocation: The validated command line; the argument is a handle.
        ports: The ports that get the profile and keep it.

    Returns:
        0.

    Raises:
        Failure: The profile cannot be got, or the cache cannot be written.
    """
    try:
        profile = load_profile(invocation.arguments[0], ports)
    except OSError as exc:
        raise cache_error(exc) from exc
    section(
        "profile",
        [
            ("handle", profile.handle),
            ("name", profile.name or "unknown"),
            ("verified", profile.verified),
            ("followers", _count(profile.followers)),
            ("posts", _count(profile.posts)),
            ("biography", LOGIN_ABSENT),
            ("links", LOGIN_ABSENT),
        ],
    )
    field("recent", profile.recent_text)
    rows = [
        (post.shortcode, post.kind, post.posted, post.likes_text)
        for post in profile.recent
    ]
    table("posts", ("shortcode", "type", "posted", "likes"), rows)
    hints = shown(tuple(profile_hints(profile.newest)))
    if hints:
        lines("help", hints)
    return 0
