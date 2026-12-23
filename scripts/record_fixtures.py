"""Record private samples outside the repository. Never commit recordings.

Run: ``python3 scripts/record_fixtures.py --post SHORTCODE``. The script contacts Instagram.
It needs ``yt-dlp`` (with ``curl_cffi``) and ``uvx`` on PATH (see
docs/explanation/access-path.md). By default it uses no cookies.

``--cookies-from-browser BROWSER`` gives the cookies of BROWSER to the three
downloaders and writes ``*.cookies.json`` files in a new private
directory. The owner selects the account. The embed page and oEmbed requests never
get cookies.

The script makes one request at a time and waits ``PAUSE`` seconds before each
request to Instagram. It trims each recording, replaces each media URL with a
placeholder (a CDN URL names the CDN site near the host and contains signed
tokens), and removes request IDs and the fields about the viewer account.
"""

from __future__ import annotations

import argparse
import datetime
import html
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PAUSE = 4.0
YT_DLP = ["yt-dlp", "--ignore-config", "--no-progress"]
GALLERY_DL = ["uvx", "gallery-dl==1.32.19", "--config-ignore"]
INSTALOADER = ["uvx", "instaloader==4.16"]
# A generic browser identity. It contains no detail of the person who runs it.
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/140.0 Safari/537.36"
)

MEDIA_HOST = re.compile(
    r"https?://[^\s\"'<>]*(?:cdninstagram\.com|fbcdn\.net)[^\s\"'<>]*"
)
REQUEST_ID = re.compile(r"([?&](?:amp;)?ig_rid=)[^&\"'\s]+")
FORBIDDEN = re.compile(
    r"cdninstagram\.com|fbcdn\.net|sessionid|csrftoken|ds_user_id|ig_rid=(?!removed)"
)
# Keys that describe the viewer account or the request, not the post.
DROP_KEYS = {
    "request_id",
    "logging_info_token",
    "organic_tracking_token",
    "saved_collection_ids",
    "top_likers",
    "facepile_top_likers",
    "social_context",
    "video_dash_manifest",
    "lynx_url",
    "display_resources",
    "thumbnail_resources",
    "fragments",
    "manifest_url",
    "http_headers",
    "requested_downloads",
    "requested_formats",
    "requested_subtitles",
    "_version",
    "epoch",
}


def scrub(value: Any) -> Any:
    """Replace media URLs, remove request IDs and drop viewer and request keys."""
    if isinstance(value, dict):
        return {
            k: scrub(v)
            for k, v in value.items()
            if k not in DROP_KEYS and "viewer" not in k and "has_liked" not in k
        }
    if isinstance(value, list):
        return [scrub(v) for v in value]
    if isinstance(value, str):
        value = MEDIA_HOST.sub("https://media.invalid/removed", value)
        return REQUEST_ID.sub(r"\g<1>removed", value)
    return value


def write_json(path: Path, data: Any) -> None:
    """Write JSON with a stable layout."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def run(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    """Wait the pause, then run one program and return the completed process."""
    time.sleep(PAUSE)
    print("+", " ".join(args), file=sys.stderr)
    return subprocess.run(
        args, capture_output=True, text=True, check=False, cwd=cwd, timeout=300
    )


def fetch(url: str, headers: dict[str, str]) -> tuple[int, str, str]:
    """Wait the pause, get an https URL without cookies, and return status, URL, body."""
    if urllib.parse.urlsplit(url).scheme != "https":
        raise ValueError(f"not an https URL: {url[:60]!r}")
    time.sleep(PAUSE)
    print("+ GET", url, file=sys.stderr)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **headers})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.url, response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        return error.code, error.url, error.read().decode("utf-8", "replace")


def program_record(
    result: subprocess.CompletedProcess[str], args: list[str], note: dict[str, Any]
) -> dict[str, Any]:
    """Return the command, the exit code and the trimmed stderr of one program run."""
    stderr = "\n".join(
        line for line in result.stderr.splitlines() if not line.startswith("Installed ")
    )
    return {
        "_fixture": note,
        "command": args,
        "exit_code": result.returncode,
        "stderr": scrub(stderr),
    }


def trim_yt_dlp(info: dict[str, Any]) -> dict[str, Any]:
    """Keep the post fields of the downloader output and short format entries."""

    def item(entry: dict[str, Any]) -> dict[str, Any]:
        out = {k: v for k, v in entry.items() if k not in ("thumbnails", "formats")}
        out["formats"] = [
            {
                k: f.get(k)
                for k in ("format_id", "ext", "vcodec", "acodec", "width", "height")
            }
            for f in entry.get("formats") or []
        ]
        out["thumbnail_count"] = len(entry.get("thumbnails") or [])
        out["comments"] = [
            {k: v for k, v in c.items() if k != "author_id"}
            for c in entry.get("comments") or []
        ]
        return out

    out = item(info)
    if info.get("entries") is not None:
        out["entries"] = [item(e) if e else None for e in info["entries"]]
    return scrub(out)


def trim_instaloader(node: dict[str, Any]) -> dict[str, Any]:
    """Keep the post or profile fields of an instaloader JSON node."""
    if "biography" in node:
        keep = (
            "username",
            "full_name",
            "is_verified",
            "is_private",
            "biography",
            "bio_links",
            "external_url",
            "category_name",
            "edge_followed_by",
            "edge_follow",
            "all_media_count",
            "has_any_clips",
            "pronouns",
        )
        return scrub({k: node.get(k) for k in keep})
    keep = (
        "__typename",
        "shortcode",
        "product_type",
        "taken_at_timestamp",
        "edge_media_to_caption",
        "comment_count",
        "like_count",
        "view_count",
        "video_view_count",
        "video_play_count",
        "video_duration",
        "has_audio",
        "accessibility_caption",
        "location",
        "usertags",
        "coauthor_producers",
        "sponsor_tags",
        "is_paid_partnership",
        "carousel_media_count",
        "comments_disabled",
        "like_and_view_counts_disabled",
    )
    out = {k: node.get(k) for k in keep}
    user = node.get("user") or node.get("owner") or {}
    out["user"] = {
        k: user.get(k) for k in ("username", "full_name", "is_verified", "id")
    }
    clips = node.get("clips_metadata") or {}
    sound = clips.get("original_sound_info") or {}
    out["clips_audio"] = {
        "audio_type": clips.get("audio_type"),
        "music_info": clips.get("music_info"),
        "original_audio_title": sound.get("original_audio_title"),
        "artist": (sound.get("ig_artist") or {}).get("username"),
    }
    out["items"] = [
        {
            k: e["node"].get(k)
            for k in (
                "__typename",
                "shortcode",
                "is_video",
                "accessibility_caption",
                "dimensions",
            )
        }
        for e in (node.get("edge_sidecar_to_children") or {}).get("edges") or []
    ]
    return scrub(out)


def embed_record(url: str, note: dict[str, Any]) -> dict[str, Any]:
    """Get an embed page without cookies and keep its data and visible text."""
    status, final, body = fetch(
        url,
        {
            "Accept": "text/html",
            "Accept-Language": "en-US,en;q=0.9",
            "Sec-Fetch-Dest": "iframe",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "cross-site",
        },
    )
    return parse_embed(url, status, final, body, note)


def parse_embed(
    url: str, status: int, final: str, body: str, note: dict[str, Any]
) -> dict[str, Any]:
    """Keep the data and the visible text of an embed page."""
    page = re.search(r'"pageID":"([^"]*)"', body)
    context = re.search(r'"contextJSON":("(?:[^"\\]|\\.)*")', body)

    def text(css: str, end: str = r"</(?:div|a|span)>") -> str | None:
        match = re.search(rf'class="{css}"[^>]*>(.*?){end}', body, re.DOTALL)
        if not match:
            return None
        return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", match.group(1))).split())

    return scrub(
        {
            "_fixture": note,
            "url": url,
            "status": status,
            "final_url": final,
            "page_id": page.group(1) if page else None,
            "context": json.loads(json.loads(context.group(1))) if context else None,
            "visible": {
                "username": text("UsernameText"),
                "verified_badge": "Verified" in body,
                "social_proof": text("SocialProof"),
                "caption": text("Caption", r'<div class="CaptionComments"'),
                "comments_link": text("CaptionCommentsExpand"),
            },
        }
    )


def oembed_records(url: str, note: dict[str, Any]) -> dict[str, Any]:
    """Get both oEmbed endpoints without a token or cookies."""
    out: dict[str, Any] = {"_fixture": note}
    for name, endpoint in (
        ("graph_v23_no_token", "https://graph.facebook.com/v23.0/instagram_oembed"),
        ("www_api_v1", "https://www.instagram.com/api/v1/oembed/"),
    ):
        status, _, body = fetch(
            f"{endpoint}?url={urllib.parse.quote(url, safe='')}", {}
        )
        try:
            data: Any = json.loads(body)
        except json.JSONDecodeError:
            data = body[:500]
        if isinstance(data, dict) and "html" in data:
            data["html"] = f"<{len(data['html'])} characters of blockquote HTML>"
        out[name] = {"endpoint": endpoint, "status": status, "response": data}
    return scrub(out)


def run_instaloader(
    target: str, extra: list[str], cookie_args: list[str]
) -> tuple[list[str], subprocess.CompletedProcess[str], dict[str, Any] | None]:
    """Run instaloader in a temporary directory and return its JSON node."""
    with tempfile.TemporaryDirectory() as tmp:
        args = [
            *INSTALOADER,
            "--no-pictures",
            "--no-videos",
            "--no-video-thumbnails",
            "--no-compress-json",
            "--quiet",
            "--dirname-pattern",
            str(Path(tmp) / "{target}"),
            *extra,
            *cookie_args,
            "--",
            target,
        ]
        result = run(args, cwd=Path(tmp))
        files = sorted(Path(tmp).rglob("*.json"))
        node = (
            json.loads(files[0].read_text(encoding="utf-8"))["node"] if files else None
        )
    shown = [a if not a.startswith(tmp) else "<tmp>/{target}" for a in args]
    return shown, result, node


def record_post(
    out: Path, code: str, note: dict[str, Any], cookies: str | None
) -> None:
    """Record each path for one post."""
    url = f"https://www.instagram.com/p/{code}/"
    suffix = ".cookies.json" if cookies else ".json"
    note = {**note, "role": "post", "cookies": bool(cookies)}

    args = [*YT_DLP, "-J", "--skip-download", "--ignore-no-formats-error"]
    args += ["--cookies-from-browser", cookies] if cookies else []
    args += ["--", url]
    result = run(args)
    record = program_record(result, args, note)
    if result.stdout.strip():
        record["data"] = trim_yt_dlp(json.loads(result.stdout))
    write_json(out / f"yt-dlp{suffix}", record)

    args = [*GALLERY_DL, "-j", "--range", "1-3"]
    args += ["--cookies-from-browser", cookies] if cookies else []
    args += [url]
    result = run(args)
    record = program_record(result, args, note)
    record["data"] = scrub(json.loads(result.stdout or "null"))
    write_json(out / f"gallery-dl{suffix}", record)

    cookie_args = ["--load-cookies", cookies] if cookies else []
    args, result, node = run_instaloader(f"-{code}", [], cookie_args)
    record = program_record(result, args, note)
    record["data"] = trim_instaloader(node) if node else None
    write_json(out / f"instaloader{suffix}", record)

    if not cookies:
        write_json(out / "embed.json", embed_record(f"{url}embed/captioned/", note))
        write_json(out / "oembed.json", oembed_records(url, note))


def record_profile(
    out: Path, handle: str, note: dict[str, Any], cookies: str | None
) -> None:
    """Record each path for the profile. Get no list of posts beyond 6."""
    url = f"https://www.instagram.com/{handle}/"
    suffix = ".cookies.json" if cookies else ".json"
    note = {**note, "role": f"public profile ({handle})", "cookies": bool(cookies)}

    args = [*YT_DLP, "-J", "--flat-playlist", "--playlist-items", "1:6"]
    args += ["--cookies-from-browser", cookies] if cookies else []
    args += ["--", url]
    result = run(args)
    record = program_record(result, args, note)
    if result.stdout.strip():
        record["data"] = scrub(json.loads(result.stdout))
    write_json(out / f"yt-dlp{suffix}", record)

    args = [*GALLERY_DL, "-j"]
    args += ["--cookies-from-browser", cookies] if cookies else []
    args += [f"{url}info"]
    result = run(args)
    record = program_record(result, args, note)
    record["data"] = scrub(json.loads(result.stdout or "null"))
    write_json(out / f"gallery-dl{suffix}", record)

    # --no-posts is necessary. Without it, instaloader reads every post of the
    # profile; --count does not apply to a profile.
    cookie_args = ["--load-cookies", cookies] if cookies else []
    args, result, node = run_instaloader(
        handle, ["--no-posts", "--no-profile-pic"], cookie_args
    )
    record = program_record(result, args, note)
    record["data"] = trim_instaloader(node) if node else None
    write_json(out / f"instaloader{suffix}", record)

    if not cookies:
        write_json(out / "embed.json", embed_record(f"{url}embed/", note))


def main() -> None:
    """Record one sample and check that no media URL or cookie name remains."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--cookies-from-browser",
        metavar="BROWSER",
        help="give the cookies of BROWSER (for example firefox) to the downloaders",
    )
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--post", metavar="SHORTCODE")
    target.add_argument("--profile", metavar="HANDLE")
    args = parser.parse_args()
    if args.post is not None and not re.fullmatch(r"[A-Za-z0-9_-]{11}", args.post):
        parser.error("expected an 11-character shortcode")
    if args.profile is not None and not re.fullmatch(
        r"[a-zA-Z0-9_][a-zA-Z0-9_.]{0,29}", args.profile
    ):
        parser.error("invalid profile handle")
    temp = Path(tempfile.gettempdir()).resolve()
    if temp.is_relative_to(ROOT):
        parser.error("select a temporary directory outside the repository")
    out = Path(tempfile.mkdtemp(prefix="instagram-probe-", dir=temp))
    print(f"Private recordings in {out}", file=sys.stderr)
    versions = {
        "yt_dlp": subprocess.run(
            [*YT_DLP, "--version"], capture_output=True, text=True, check=True
        ).stdout.strip(),
        "gallery_dl": GALLERY_DL[1].split("==")[1],
        "instaloader": INSTALOADER[1].split("==")[1],
    }
    note = {"recorded": datetime.date.today().isoformat(), **versions}
    if args.post:
        record_post(out, args.post, note, args.cookies_from_browser)
    else:
        record_profile(out, args.profile, note, args.cookies_from_browser)
    for path in out.rglob("*.json"):
        if FORBIDDEN.search(path.read_text(encoding="utf-8")):
            sys.exit(
                f"{path} still contains a media URL, a request ID or a cookie name"
            )


if __name__ == "__main__":
    main()
