"""The ``EmbedPage`` port on a direct request with the standard library.

The request is the one that docs/explanation/access-path.md records: the
``/embed/captioned/`` page with the iframe fetch headers and a generic browser
identity. It sends no cookie. Without the ``Sec-Fetch-*`` headers, Instagram
gives the error page.

The post data is the JSON string after ``"contextJSON":``, decoded two times,
at ``gql_data.shortcode_media``. For an image post ``contextJSON`` is
``null``; then only the verified badge in the HTML is kept.
HTTP 429 (``TOO_MANY_REQUESTS``) raises ``DownloadError``, because the tool
stops at a rate limit. Each other failure gives None, and ``post`` continues
without the embed fields. ``fetch`` is the one request; the profile adapter
uses it too.
"""

import json
import re
import urllib.error
import urllib.request

from instagram_axi.domain.embed import summary
from instagram_axi.ports import DownloadError

TIMEOUT = 30
OK = 200
TOO_MANY_REQUESTS = 429
# A generic browser identity. It contains no detail of the person who runs it.
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/140.0 Safari/537.36"
)
HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html",
    "Accept-Language": "en-US,en;q=0.9",
    "Sec-Fetch-Dest": "iframe",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "cross-site",
}
CONTEXT = re.compile(r'"contextJSON":("(?:[^"\\]|\\.)*")')
ERROR_PAGE = '"pageID":"httpErrorPage"'
POST_HTML = 'class="UsernameText"'


def fetch(url: str) -> tuple[int, str]:
    """Get one embed page with the iframe headers and without a cookie.

    ``profile`` uses this request too, for ``/<handle>/embed/``.

    Args:
        url: A fixed ``https`` URL of an embed page.

    Returns:
        The HTTP status and the HTML. An HTTP error gives its status and an
        empty body.

    Raises:
        OSError: The request did not get a response, for example without a
            network.
    """
    request = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""


def _media(body: str) -> dict | None:
    """Decode the post object of ``contextJSON``.

    Args:
        body: The HTML of the embed page.

    Returns:
        The post object, or None when the page has none.
    """
    match = CONTEXT.search(body)
    if match is None:
        return None
    try:
        context = json.loads(json.loads(match.group(1)))
    except ValueError:
        return None
    gql = context.get("gql_data") if isinstance(context, dict) else None
    media = gql.get("shortcode_media") if isinstance(gql, dict) else None
    return media if isinstance(media, dict) else None


def parse_page(status: int, body: str) -> dict | None:
    """Keep the fields of one embed page that the signals use.

    Args:
        status: The HTTP status.
        body: The HTML of the page.

    Returns:
        The fields of ``domain.embed.summary``, or None when the page gave
        no data.

    Raises:
        DownloadError: HTTP 429.
    """
    if status == TOO_MANY_REQUESTS:
        raise DownloadError("HTTP Error 429: Too Many Requests")
    if status != OK or ERROR_PAGE in body:
        return None
    badge = "Verified" in body if POST_HTML in body else None
    return summary(_media(body), badge)


class UrllibEmbed:
    """The ``EmbedPage`` port on ``urllib``, without cookies."""

    def fields(self, shortcode: str) -> dict | None:
        """Get the embed page of one post and keep the fields of the signals.

        The request is ``fetch``. A request without a response gives None.

        Args:
            shortcode: The shortcode of the post.

        Returns:
            The fields, or None when the request failed or the page gave no
            data.

        Raises:
            DownloadError: HTTP 429.
        """
        try:
            status, body = fetch(
                f"https://www.instagram.com/p/{shortcode}/embed/captioned/"
            )
        except OSError:
            return None
        return parse_page(status, body)
