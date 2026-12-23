"""The ``ProfilePage`` port on the profile embed page, without a cookie.

The request is ``https://www.instagram.com/<handle>/embed/`` with the iframe
headers of the post embed page (``adapters.embed.fetch``). The data is the JSON
string after ``"contextJSON":``, decoded two times, at ``context``
(docs/explanation/access-path.md, "Embed page").

HTTP 404 or the error page means that no account has the handle. HTTP 429 is
the rate limit. A request without a response is a network failure. Each other
status, and a page without profile data, is a failure without a known cause.
"""

import json

from instagram_axi.adapters.embed import CONTEXT, ERROR_PAGE, OK, fetch
from instagram_axi.ports import DownloadError

NOT_FOUND = 404
TOO_MANY_REQUESTS = 429


def parse_profile(status: int, body: str) -> dict | None:
    """Give the ``context`` object of one profile embed page.

    Args:
        status: The HTTP status.
        body: The HTML of the page.

    Returns:
        The ``context`` object, or None when no account has the handle.

    Raises:
        DownloadError: HTTP 429, another status that is not 200, or a page
            without profile data.
    """
    if status == TOO_MANY_REQUESTS:
        raise DownloadError("HTTP Error 429: Too Many Requests")
    if status == NOT_FOUND or (status == OK and ERROR_PAGE in body):
        return None
    if status != OK:
        raise DownloadError(f"HTTP Error {status}")
    match = CONTEXT.search(body)
    try:
        data = json.loads(json.loads(match.group(1))) if match else None
    except ValueError:
        data = None
    context = data.get("context") if isinstance(data, dict) else None
    if not isinstance(context, dict) or not context.get("username"):
        raise DownloadError("the profile page gave no data")
    return context


class UrllibProfile:
    """The ``ProfilePage`` port on ``urllib``, without cookies."""

    def context(self, handle: str) -> dict | None:
        """Get the profile embed page of one account.

        Args:
            handle: A validated handle.

        Returns:
            The ``context`` object, or None when no account has the handle.

        Raises:
            DownloadError: The request failed, HTTP 429, or the page gave no
                profile data.
        """
        try:
            status, body = fetch(f"https://www.instagram.com/{handle}/embed/")
        except OSError as exc:
            raise DownloadError(f"network failure: {exc}") from exc
        return parse_profile(status, body)
