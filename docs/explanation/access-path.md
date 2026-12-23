# Access path

This document records how `instagram-axi` gets data from Instagram, and why.
The measurements are from 2026-11-12, on one Linux host, without a login and without cookies.

The [cookie mode](#cookie-mode) section describes a separate probe with cookies.

The names and shortcodes are examples. The cookie fixture also uses invented counts, time and duration.

## Result

Without a login, `yt-dlp` gets each post type: the image post, the carousel with images and videos, and the three Reels.
It gets the caption, the creator, the like and comment counts, 11 or 12 comments, and the media files.
The embed page gives the fields that `yt-dlp` does not give: the view count and the duration of a Reel, the audio credit, and the verified badge.

A Reel does not need a login. Three of three Reels operated without a login on three paths.
An exception is a post with a limited audience, for example by age or by region. `yt-dlp` gave `This content isn't available to everyone: It can't be seen by certain audiences.` for the Reel `FX_Post_023`, and a browser asked for a login. The tool reports this as the login state `this post needs a login`.

No path gave a profile with all three parts (biography, links, recent posts) without a login and without a risk of bulk reads.

No HTTP 429, no "wait a few minutes" text and no lock occurred.

## Decision

| Need | Selected path | Fallback |
|---|---|---|
| Post: caption, creator, counts, comments, items | `yt-dlp` with `--ignore-no-formats-error` | The embed page (no comments) |
| Post: media files (images and videos) | `yt-dlp` | The `display_url` and `video_url` values of the embed page |
| Reel: view count, duration, audio credit | The embed page | None measured. `instaloader` gives the audio credit only. |
| Creator: verified badge | The embed page | `instaloader` (`user.is_verified`) |
| Profile: name, verified, counts, 6 recent posts | The profile embed page | None measured without a login |
| Profile: biography and links | Not in the first version without a login | `instaloader --no-posts` gives them. See [Profile](#profile). |

Reasons:

- `yt-dlp` is the only path that gave comment text without a login.
- `yt-dlp` gets the media files, and `youtube-axi` already depends on it. Thus the tool adds no new program.
- The embed page needs only the Python standard library. It gives the view count, the duration and the audio credit that `yt-dlp` does not give.
- `gallery-dl` stopped at the login page for each post. `instaloader` has a higher risk and refused comments.
- The official oEmbed endpoint without a token gives no data. See [oEmbed](#oembed).

The first request for post data uses no cookies. See [Cookie mode](#cookie-mode) for the conditions that permit a request with cookies.

## Programs

| Program | Purpose | Tested version | Minimum version | Source of the minimum |
|---|---|---|---|---|
| `yt-dlp` | Post data and media files | 2026.10.26 | 2026.10.26 | No earlier version was tested. Instagram changes often break earlier releases. |
| `curl_cffi` | Browser impersonation for `yt-dlp` | 0.17.0 | 0.17.0 | No earlier version was tested. The source of `yt-dlp` sends the logged-out GraphQL request only when impersonation is available (`_can_impersonate`). |
| Python | The embed page request | 3.15.0 | Not set | The request uses only `urllib`, `json`, `re` and `html`. |
| `ffmpeg` | Merge of video and audio by `yt-dlp` | 9.0.2 | 9.0.2 | No earlier version was tested. |

The Homebrew formula of `yt-dlp` contains `curl_cffi`. `yt-dlp -v` prints it on the line `Optional libraries`.
`gallery-dl` 1.32.19 and `instaloader` 4.16 ran with `uvx`. The first version does not use them.

Names and shortcodes in the probe reports are invented. Only the measurements come from live runs.

## Results without a login

Each cell gives the result for one path and one post type. "Yes" means exit code 0 and data.

| Path | Image post | Carousel, images and video | Reel (3 of 3) | Profile |
|---|---|---|---|---|
| `yt-dlp` | Yes, with `--ignore-no-formats-error`. Without it: `There is no video in this post`. | Yes, 7 of 7 items with `--ignore-no-formats-error`. Without it: `No video formats found!` for each image, exit code 1. | Yes | No: `Unable to extract data`. The extractor is marked broken. |
| `gallery-dl` | No: `HTTP redirect to login page` | No: `HTTP redirect to login page` | No: `HTTP redirect to login page` | No: `Requested user could not be found` |
| `instaloader` | Yes. Comments: `Login required to access comments of a post.` | Yes. Comments refused. | Yes. Comments refused. | Yes, but it reads all posts. See [Profile](#profile). |
| Official oEmbed, no token | Only an HTML blockquote | Only an HTML blockquote | Only an HTML blockquote | Not tested |
| `www.instagram.com/api/v1/oembed/` | Caption, handle, thumbnail | Caption, handle, thumbnail | Caption, handle, thumbnail | Not tested |
| Post or profile page, standard library | No data: HTTP 200 with the error page | No data | Not tested | No data |
| Embed page, standard library, iframe headers | Caption, handle, verified, likes, comment count (HTML only) | Item list and the data of each item | Views, duration, audio credit, counts | Name, verified, counts, 6 recent posts |

"The error page" means HTTP 200 with `"pageID":"httpErrorPage"` and no post data.
The embed page without the `Sec-Fetch-*` headers also gave the error page.

### Fields for each path

The fields come from the probes of the six posts. "absent" means that the post has the data, but the path did not give it. "null" means that the key is present with no value.

| Field | `yt-dlp` | Embed page | `instaloader` | `api/v1/oembed` |
|---|---|---|---|---|
| Caption | `description` | `edge_media_to_caption`, or the HTML caption | `edge_media_to_caption` | `title` |
| Creator handle and name | `channel`, `uploader` | `owner.username`, the HTML | `user.username`, `user.full_name` | `author_name` |
| Verified | absent | `owner.is_verified`, the HTML badge | `user.is_verified` | absent |
| Like count | `like_count` | `edge_liked_by.count` | `like_count` | absent |
| Comment count | `comment_count` | `edge_media_to_comment.count` | `comment_count` | absent |
| Comment text | 11 or 12 comments | absent | Refused | absent |
| View count of a Reel | null | `video_view_count` (2136457, 348824, 264701) | null | absent |
| Duration of a video | null | `video_duration` (34.794 s, 90.09 s, 21.098 s) | null | absent |
| Audio credit | absent | `clips_music_attribution_info` | `clips_metadata.original_sound_info` | absent |
| Tagged users | absent | absent | `usertags` (2 users on `FX_Post_022`) | absent |
| Sponsor | absent | absent | `sponsor_tags`, `is_paid_partnership` | absent |
| Location | absent | null | null | absent |
| Alternative text | absent | null; the HTML has only `Instagram post shared by @<handle>` | null | absent |
| Items of a carousel | `entries`, with the image URL in `thumbnails` | `edge_sidecar_to_children` with `is_video` | `edge_sidecar_to_children` with `__typename` | absent |

No probed post had a location. The tool cannot yet tell an absent location from a withheld location.
`accessibility_caption` was null on all 16 items of the six posts, on each path. Alternative text is thus not measured.

### Media files

Each type was downloaded once with `yt-dlp`. The files stayed outside the repository.

| Type | Post | File |
|---|---|---|
| Image | `FX_Post_020` | JPEG, 1439 x 960, 157150 bytes, from the `thumbnail` URL |
| Carousel video item | `FX_Post_015` (item 3 of `FX_Post_017`) | MP4, VP9, 1080 x 1350, 37.0 s, no audio stream |
| Reel | `FX_Post_001` | MP4, VP9 and AAC, 1080 x 1920, 34.8 s, 11064974 bytes |

The video items of the carousel have no audio stream. Their formats have `acodec` `none`.

### oEmbed

The official endpoint `https://graph.facebook.com/v23.0/instagram_oembed?url=<post URL>` operates without a token.
It gives HTTP 200, but only the keys `version`, `provider_name`, `provider_url`, `type`, `width` and `html`.
The `html` is a blockquote with the post URL and the text "View this post on Instagram". It has no caption, no creator and no thumbnail.

The endpoint `https://www.instagram.com/api/v1/oembed/?url=<post URL>` also operates without a token.
It gives the caption in `title`, the handle in `author_name`, `author_id`, `media_id` and a thumbnail URL. It is not documented by Meta.

### Profile

The example for the profile probe uses `fx_map`.

- `yt-dlp`: the profile extractor is marked broken (`_WORKING = False`). It failed with `Unable to extract data`.
- `gallery-dl` (`/fx_map/info`): it got the profile page, but did not find its GraphQL query (`KeyError: 'PolarisProfilePageContentQuery'`). It reported `Requested user could not be found`.
- `instaloader`: it gave the biography, 2 links, the counts and the verified state. Then it read the posts of the profile.
  `--count 3` did not stop it, because `--count` applies only to hashtags, locations, the feed and saved posts.
  The probe was stopped by hand after 61 posts. That is a bulk read. Use `--no-posts`.
  The probe with `--no-posts --no-profile-pic` gave the same profile data and read no posts.
- The profile embed page `https://www.instagram.com/fx_map/embed/` gave the name, the verified state, the follower count, the post count and 6 recent posts with type, caption and counts. It gave no biography and no links.

### Stories and highlights

These were not probed. The facts come from the documentation and the source of each program.

| Path | Stories and highlights |
|---|---|
| `yt-dlp` | The extractor `instagram:story` reads `/stories/<user>/` and `/stories/highlights/<id>/`. It calls `raise_login_required` without a login. |
| `gallery-dl` | It has `InstagramStoriesExtractor` and `InstagramHighlightsExtractor` (`/<user>/highlights/`). |
| `instaloader` | `--stories` and `--highlights`. The help text says "Requires login." for both. |

## Commands

All `yt-dlp` commands use `--ignore-config`, so that a configuration file of the user cannot change the output.

### Post data

```bash
yt-dlp --ignore-config --no-progress -J --skip-download --ignore-no-formats-error -- <post URL>
```

`--ignore-no-formats-error` is necessary. Without it, an image post fails, and a carousel fails with exit code 1 and gives `null` for each image item.

### Media files

```bash
yt-dlp --ignore-config --no-progress -f "bv*+ba/b" -o "%(id)s.%(ext)s" -- <Reel URL>
yt-dlp --ignore-config --no-progress --ignore-no-formats-error --playlist-items <n> \
  -f "bv*+ba/b" -o "%(id)s.%(ext)s" -- <carousel URL>
```

Get an image from the `thumbnail` URL of the item with a direct HTTP request.

### Embed page

```text
GET https://www.instagram.com/p/<shortcode>/embed/captioned/
User-Agent: <a browser identity>
Accept: text/html
Sec-Fetch-Dest: iframe
Sec-Fetch-Mode: navigate
Sec-Fetch-Site: cross-site
```

The data is the JSON string after `"contextJSON":`. Decode it two times. The post is at `gql_data.shortcode_media`.
For the image post, `contextJSON` was `null`. The data was only in the HTML: the classes `UsernameText`, `SocialProof`, `Caption` and `CaptionCommentsExpand`.

A profile uses `https://www.instagram.com/<handle>/embed/`. The data is at `context`, and the posts are at `context.graphql_media`.

### Probes of the other paths

```bash
uvx gallery-dl==1.32.19 --config-ignore -j <post URL>
uvx gallery-dl==1.32.19 --config-ignore -j https://www.instagram.com/<handle>/info
uvx instaloader==4.16 --no-pictures --no-videos --no-video-thumbnails --no-compress-json \
  --quiet --dirname-pattern <dir>/{target} -- -<shortcode>
uvx instaloader==4.16 --no-pictures --no-videos --no-video-thumbnails --no-compress-json \
  --quiet --no-posts --no-profile-pic --dirname-pattern <dir>/{target} -- <handle>
```

The probes also ran `gallery-dl -o api=graphql` on the image post. It gave the same refusal.

## Selected posts

| Shortcode | Type | Account | Represents |
|---|---|---|---|
| `FX_Post_020` | Image post | `fx_map` | One image |
| `FX_Post_017` | Carousel | `fx_craft` | 7 items: 4 images and 3 videos |
| `FX_Post_009` | Carousel | `fx_sky` | 5 images only |
| `FX_Post_001` | Reel | `fx_map` | Original audio |
| `FX_Post_003` | Reel | `fx_map` | Paid partnership with a sponsor tag |
| `FX_Post_022` | Reel | `fx_track` | 2 tagged users |

The profile is `fx_map`. That is 7 posts and profiles in total.
`FX_Post_009` was selected as an image post, but it is a carousel of images. It stays as a fixture of a carousel without video.

## Risk rules

The rules of the design stay. These rules come from the probes:

- Make one request at a time, with a pause between requests. The probes used 3 to 5 seconds. The pause applies also before each image request. See [Pauses](#pauses).
- Do not run `instaloader` on a profile without `--no-posts`. `--count` does not limit a profile.
- Do not use `gallery-dl` without a login. It stops at the login page.
- Do not send cookies to the embed page or to oEmbed. They operate without cookies.
- Do not show media URLs, and do not put them in fixtures. A CDN URL names the CDN site near the host and contains signed tokens.
- Do not keep `ig_rid` or `request_id` values. They identify the request.

## Pauses

In the test of `slides`, 9 slides took 32.8 s, and 15 slides took 57.3 s.
The cause is the planned pause of 4 seconds before each request after the first request of the command. `application/media.py` applies it also before each image request.
`slides` makes no downloader process for an image. It gets each image with one direct `urllib` request to the Instagram CDN.
After `post`, the post data is in the cache, so the first image does not wait. Thus 9 slides wait 8 times (32 s), and 15 slides wait 14 times (56 s).

Decision (2026-11-13): the pause stays, also before each image request, because it is a planned risk rule ([Risk rules](#risk-rules), and commands.md, "Risk rules").
The output states the time and the reason:

- The `slides` hint of `post` gives the planned time, for example `in about 25 s` for 7 slides.
- Before the first image request, `slides` writes one line on stderr with the reason and the same time, for example `slides: getting 9 images, one at a time with a planned pause of 4 s between requests; about 33 s`.
- `duration` in `domain/slides.py` gives both: 4 s for each image request after the first request of the command, and `SECONDS_PER_SLIDE` (0.1 s) of transfer for each image, rounded up to a whole second.

| Post | Slides | Measured time | Time in the hint and the first line |
|---|---|---|---|
| `FX_Post_054` | 9 | 32.8 s (3.6 s for each slide) | about 33 s |
| `FX_Post_053` | 15 | 57.3 s (3.8 s for each slide) | about 58 s |

### What the pause costs

On 2026-11-13, two runs measured a variant of `slides` without the pause before an image request. Each run had the post data in the cache and no media in the cache (the state after `post`). No request was refused. The data is two runs only.

| Post | Slides | With the pause | Without the pause |
|---|---|---|---|
| `FX_Post_054` | 9 | 32.8 s | 1.0 s (0.11 s for each slide) |
| `FX_Post_053` | 15 | 57.3 s | 1.5 s (0.10 s for each slide) |

An image request goes to the CDN (`cdninstagram.com`, `fbcdn.net`) with the signed `thumbnail` URL from the post data. It sends no cookie and calls no Instagram API. A browser gets the images of a carousel without a pause. `gallery-dl` applies its Instagram pause (`sleep-request`, 6 to 12 seconds) only to the requests of the data extraction, and its pause before each file download (`sleep`) is 0 by default (gallery-dl `docs/configuration.rst`).

## Request rules

- **Counts are exact.** The like and comment counts are integers, not rounded text. The embed HTML shows the likes as text, for example `272,607 likes`.
- **Comments are a sample.** `yt-dlp` gave 11 or 12 comments for each post, not all. `comment_count` is the total.
- **Image items have no formats.** In `yt-dlp` output, an image has `formats: []` and the image URLs in `thumbnails`. `title` is `Video by <handle>` also for an image.
- **Carousel entries repeat the post fields.** Each entry has the caption, the counts and the same comments.
- **Duration and views.** Only the embed page gives them for a Reel.
- **A carousel can have silent videos.** The video items of `FX_Post_017` have no audio stream. A transcript of such an item is not possible.

## Cookie mode

[commands.md](../reference/commands.md#cookie-mode) gives the contract.

The account owner selects a browser profile with an active login. Only `yt-dlp` uses cookies.
If Instagram requires a login or gives no data, the tool tries once with cookies. It does not get more comments or profile fields.

### Probe

The probe used Firefox and `yt-dlp` 2026.10.26. The example uses the values of the constructed fixture.

```bash
yt-dlp --ignore-config --no-progress -J --skip-download --ignore-no-formats-error \
  --cookies-from-browser "firefox:<profile path>" -- https://www.instagram.com/p/FX_Post_023/
```

| Item | Result |
|---|---|
| Post | `FX_Post_023`, a video of 0:14. Without cookies it gives the audience refusal (`refusals/audience.json`). |
| Exit code | 0 |
| Post data | The caption, the creator, `timestamp` (1704067200), 248 likes, 37 comments, 13 formats and `duration` (14.25 s) |
| Comments | No `comments` key. The post data with a login gave no comment text. |
| Cookie text | None in the JSON output |

The constructed cookie fixture models this response. It contains no viewer data.

The post data with a login differs from the post data without a login in two fields:

- `duration` has a value. Without a login it is null. Thus `post` uses it when the embed page gives no duration.
- `comments` is absent. Thus `comments` is `0 of 37 loaded (Instagram gave no comment text)`.

On the path with a login, the source of `yt-dlp` (`extractor/instagram.py`, `_real_extract`) calls `/api/v1/media/<id>/info/`. When the cookies give no login, it writes the warning `The provided Instagram account cookies are no longer valid` and tries without a login. Then the post gives the audience refusal again. The adapter reads the warning and names the failure `login expired`.

With this response, `post` reports `login in use`. The cache keeps `info.json` and `access.json` without cookie names. The request counts once against the daily limit.

### The removed answer

The source of `yt-dlp` 2026.10.26 (`extractor/instagram.py`, `InstagramIE._real_extract`) gives these facts about the three answers. No probe saw them; the fixtures in `tests/fixtures/refusals/` are constructed from this text.

| Answer | Source text | What `yt-dlp` says about a login | Fixture |
|---|---|---|---|
| Empty media response | `Instagram sent an empty media response. Check if this post is accessible in your browser without being logged-in. If it is not, then use --cookies, --cookies-from-browser, ...`. It comes when the logged-out GraphQL request and the post page give no media and the ruling request gives no reason. | The post can need a login: the message tells the user to give cookies. | `removed.json` |
| HTTP 404 | `Unable to download webpage: HTTP Error 404: Not Found`, from the fatal request of the post page `/p/<shortcode>` (`common.py`, `_request_webpage`; `networking/exceptions.py`, `HTTPError`). With cookies, the media info request `/api/v1/media/<id>/info/` gives `Video info extraction failed: HTTP Error 404: Not Found`. | Nothing. The message has no login hint. | `not_found.json`, `not_found_cookies.json` |
| `not available` | The title and the description of the ruling request `get_ruling_for_content`, raised as `ExtractorError(error, expected=True)`. The source does not contain the words: they are the text of Instagram. | Nothing, except for `Restricted Video`, which gets `raise_login_required`. | `unavailable.json` (the text is an assumed example) |

Thus without a login, the tool cannot tell a removed post from a post that Instagram shows only to a viewer with a login. With a login, the source first calls the media info request. A removed post then gives HTTP 404, and an expired login gives the warning `The provided Instagram account cookies are no longer valid` and the logged-out path again.

The tool applies these rules.

1. With the cookie mode on, a removed answer without cookies leads to one post data request with cookies, through the same rules as the login state: the pause, the count in the record before the request, the refusal time and the maximum for each day. Reason: that one request is the only request that can tell a removed post from a hidden post.
2. Without that request (the mode is off, a refusal time runs, or the maximum is reached), the error is `Instagram gave no data for this post without a login`, with the note `the post was removed, or it needs a login`. Reason: an agent repeats the error to the user; a message that says "removed" made an agent tell the user that the post was deleted, and that can be false.
3. When the request with cookies also gives a removed answer, the error is `this post does not exist or was removed`, with a note that names the two answers, and no `doctor` hint. Reason: two viewers, one with a login, got no post. It is not a stop and starts no refusal time: Instagram did not refuse the login. A login refusal with cookies, also the warning `cookies are no longer valid` before an empty media response, stays a stop (`EXPIRED`).
4. Each of these errors, the login state and the stops have one `access` line: whether a cookie was sent, and the state of the mode. This tells the agent if the tool used the mode.
5. The cause of the downloader (`an empty media response`, `HTTP 404`, `the answer 'not available'`) goes in the note, without the message of the downloader. Reason: the rule of [commands.md](../reference/commands.md#common-errors) that an error does not show the output of an external program.
6. `doctor` gets no request with cookies. Reason: agents run `doctor` freely, a cookie request there spends the daily maximum of the account for a diagnosis, and the command that gave the removed answer now makes the one deciding request for that post itself. The `doctor` hint of the error that is not definite says what `doctor` can show: whether Instagram refuses all posts from the host without a login. Its reachability check classifies the removed answer for its public post as `login is necessary`, as before.
7. The cache keeps no removed answer, definite or not. Reason: the record already limits a loop to 20 requests with cookies in 24 hours, and the definite error tells the agent not to run a command for the post again. A remembered answer would add a new cache file, an expiry and a rule for `cache clear`, for a case that the skill and the hint already stop.

### Browser profile

The Flatpak build of Firefox keeps profiles below `~/.var/app/org.mozilla.firefox/.mozilla/firefox/`.

The source of `yt-dlp` 2026.10.26 (`cookies.py`, `_firefox_browser_dirs` and `_extract_firefox_cookies`) gives these facts:

- `firefox` without a profile searches `~/.config/mozilla/firefox`, `~/.mozilla/firefox`, `~/.var/app/org.mozilla.firefox/config/mozilla/firefox`, `~/.var/app/org.mozilla.firefox/.mozilla/firefox` and `~/snap/firefox/common/.mozilla/firefox`. Thus plain `firefox` finds a Flatpak profile.
- Without a profile, it uses the newest `cookies.sqlite` of all profiles (`_newest`). That can be a different profile from the profile with the login.
- A profile that is a path is used as it is. A profile name is joined to each directory above.

Decision: the user gives the path of the profile directory, for example `firefox:~/.var/app/org.mozilla.firefox/.mozilla/firefox/<name>.default-release`. Plain `firefox` is permitted for a browser with one profile.

### Limits

| Limit | Value | Reason |
|---|---|---|
| Cookie requests in 24 hours | 20 | The use is one post now and then. A post costs 1 or 2 cookie requests (the post data, and the video for `transcribe` or `frames`). 20 permits about 10 posts in a day, and it stops a loop early. |
| Refusal time after a stop | 24 hours | A challenge or a checkpoint shows that Instagram suspects the activity of the account. More automated requests from the same account in that time add risk, and no source gives a safe shorter time. The limit assumes occasional use. |
| Pause before the cookie request | 4 seconds | The planned pause of [Pauses](#pauses). |

The sources:

- `instaloader` (docs `troubleshooting.html`, version 4.16): it counts its requests and waits after HTTP 429 "as soon as the temporary ban is assumed to be expired". It handles the checkpoint challenge "issued when Instagram suspects authentication activity on your account" by sending the user to a browser. It does not give a time.
- `gallery-dl` (`docs/configuration.rst`): its Instagram pause between data requests (`sleep-request`) is 6 to 12 seconds. It gives no time after a challenge.
- `yt-dlp`: its Instagram extractor has no pause and no limit. It tells the user to use cookies after the rate limit of the posts without a login.
- The tool already tells the user to wait one hour after a rate limit without a login. With a login, the account is at risk, so the time is longer.

### Stops

A rate limit, a challenge or a checkpoint, and a login refusal with cookies stop the command with no second try, and start the refusal time.
The tool keeps the refusal time in `$XDG_STATE_HOME/instagram-axi/login.json`. It is state: a configuration file is for the settings of the user, and the files of a cache can be removed at any time. Thus `cache clear` cannot erase a running refusal time.
`failed to load cookies` is not a stop, because no request went to Instagram. It counts as a try.

### Risk rules with cookies

- Send cookies only to the one post data request after a login refusal or a removed answer, and to refresh the data or download the video of a post that needs a login.
- Do not send cookies to the embed page, to the CDN, to `profile` or for the reachability check of `doctor`. The ports of those requests take no browser selection.
- Do not keep a cookie in the cache, in the record, in a log or in a fixture. Only `yt-dlp` reads the cookie database.
- Do not start the mode from an environment variable. Only `setup login` and `--cookies-from-browser` select a browser.
- Do not use `gallery-dl`, `instaloader` or a private mobile API library with cookies.

## Fixtures

Commit only constructed fixtures. Never copy recordings, cache entries or transcripts into this tree.

For a private probe, use a shortcode or a profile that you can read.

```bash
python3 scripts/record_fixtures.py --post SHORTCODE
python3 scripts/record_fixtures.py --profile HANDLE
```

The script needs `yt-dlp` and `uvx` on PATH. It waits 4 seconds before each request.
It writes to a new private temporary directory outside this tree and prints the path on stderr.
The files can contain personal data after the script removes media URLs and request identifiers.
Delete the directory after inspection.

| Path | Content |
|---|---|
| `tests/fixtures/<shortcode>/yt-dlp.json` | The command, the exit code, stderr and the trimmed output |
| `tests/fixtures/<shortcode>/gallery-dl.json` | The same for `gallery-dl` (a refusal) |
| `tests/fixtures/<shortcode>/instaloader.json` | The same for `instaloader` |
| `tests/fixtures/<shortcode>/embed.json` | The embed page: status, `contextJSON` and the visible text |
| `tests/fixtures/<shortcode>/oembed.json` | Both oEmbed endpoints |
| `tests/fixtures/fx_map/` | The same files for the profile |
| `tests/fixtures/refusals/<case>.json` | The exit code and stderr of `yt-dlp` for one refusal. All refusals are constructed. |
| `tests/fixtures/cache/<shortcode>/` | Text files of the cache of one post: `info.json` without the media URLs and the formats without their URLs, `embed.json` and `transcript-<n>.json`. Constructed by hand |

## Commands and tests

- The command contract and `doctor` use `yt-dlp` with `curl_cffi`, and the embed page.
- `post` uses `yt-dlp` with `--ignore-no-formats-error` and adds the embed fields.
- `profile` uses the profile embed page. It reports the biography and the links as absent without a login.
- The command tests use the fixtures under `tests/fixtures/`.
