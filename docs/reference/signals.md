# Signals

This document lists the signals that `post` reports, the source of each signal, and the explicit zero when the signal is absent.
`post` operates. [commands.md](commands.md#post) gives the output.
The sources come from the access decision in [access-path.md](../explanation/access-path.md). The first version uses only two sources without a login:

| Source | Request | Gives |
|---|---|---|
| Downloader | `yt-dlp` with `--ignore-no-formats-error`, `--skip-download` and impersonation by `curl_cffi` | Caption, creator handle and name, like and comment counts, 11 or 12 comments, items, formats, date |
| Embed page | `/p/<shortcode>/embed/captioned/` with iframe fetch headers, standard library only | View count and duration of a Reel, audio credit, verified state, item list with `is_video` and sizes |

The tool does not use `gallery-dl` or `instaloader` at runtime.

## Signal list

The `post` command reports each signal. An absent signal has an explicit zero and a cause.
The signals are in this order in the output.

| Signal | Source | Present | Absent |
|---|---|---|---|
| `items` | Downloader: `entries` and `formats`. Embed page: `edge_sidecar_to_children`, `is_video`, `dimensions` | `"carousel, 7 items (4 images, 3 videos)"`, `"1 video, 1080x1920, 0:35"` or `1 image` | Never absent. A post has a minimum of 1 item. |
| `caption` | Downloader: `description`. Fallback: the embed caption | `"257 chars, 1 hashtag, 2 mentions"` | `0 chars (the post has no caption)` |
| `counts` | Downloader: `like_count`, `comment_count`. Embed page: `video_view_count` | `"228090 likes, 641 comments, 2136457 views"` | See [Counts](#counts) |
| `comments` | Downloader: `comments`, and `comment_count` as the total | `12 of 641 loaded`, or `"12 of 365 loaded, all with the text 'Ribbons'"` | `0 of 0 loaded (the post has no comments)` or `0 of 641 loaded (Instagram gave no comment text)` |
| `audio` | Embed page: `clips_music_attribution_info`. Downloader: the `acodec` of each format | `"original audio by fx_map, 0:35"`, `"<song> by <artist>, 0:35"` or, for a carousel, `audio stream in <n> of <m> video items` | `none (an image has no audio)`, `none (the post has no video)` for a carousel of images, `none (the video has no audio stream)` or `none (the 3 video items have no audio stream)` |
| `transcript` | The cache: `transcript-<n>.json` from `transcribe` | `"9 segments, 512 chars"` | See [Transcript](#transcript) |
| `access` | The request that got the post data | `no login` | Not a signal value. See [Access](#access). |
| `creator` | Downloader: `uploader`, `channel`. Embed page: `owner.is_verified` or the HTML badge | `"Map Society (@fx_map), verified"` | `"Map Society (@fx_map), verified state unknown"` |

The type and the date are fields of the `post` view, not signal rows. The type comes from the embed `__typename` and `product_type`: `GraphSidecar` is a carousel, `clips` is a Reel, `GraphImage` is an image.

### Items

- The downloader gives each item of a carousel in `entries`. An image item has `formats: []`. A video item has formats.
- The embed page gives the size of each item. The downloader gives the size of a video item. The downloader gives no size for an image.
- The duration of a Reel comes from the embed `video_duration`, rounded to whole seconds. The downloader without a login gives `duration: null`. Without the embed fields, the duration of a single video comes from the downloader `duration`: the post data with a login gives it (14.25 s for `FX_Post_023`).
- No source gave the duration of a video item of a carousel. `post` shows `size` only. `frames` gives the duration after the download.
- Each entry of the downloader repeats the caption, the counts and the comments of the post. The tool reads them once.

### Caption

- The size is the number of characters of the caption.
- A hashtag starts with `#`. A mention starts with `@`. The counts do not include duplicates.
- The caption is the same in the downloader and in the embed page. When the downloader gives no caption, the tool uses the embed caption.

### Counts

The counts are exact integers. The tool does not use the rounded text of the embed HTML, for example `272,607 likes`.

| Count | Source | Absent |
|---|---|---|
| Likes | Downloader `like_count`, else the embed `edge_liked_by.count` | `likes hidden by the creator` |
| Comments | Downloader `comment_count`, else the embed `edge_media_to_comment.count` | `0 comments` |
| Views | Embed `video_view_count`, for a Reel only | `no views (Instagram gives views only for a Reel)` |

The downloader gives `view_count: null` for a Reel. When the embed request fails, the view count is `views unknown (the embed page gave no data)`.

### Comments

- Comments are a sample. Without a login, the downloader gives 11 or 12 comments for each post, not all.
- `comment_count` is the total. The total includes comments that the tool did not load.
- Each comment has the author, the like count and the text.
- The tool does not request more comments. `text` shows the loaded comments.
- When 2 or more comments load and all have equal text, the signal adds `, all with the text '<text>'`. The text is the text of the first comment, cut at 200 characters. The rule of equal text is in [commands.md, Equal text](commands.md#equal-text). The tool does not interpret the comments. It only counts equal text.

### Audio

- A Reel has an audio credit in the embed page: the artist, the song, and whether the audio is original. Original audio gives `original audio by <artist>`.
- A video item of a carousel can have no audio stream. Its formats have `acodec: none`. The three video items of `FX_Post_017` have no audio stream.
- The tool reads the audio state from the formats. It does not download the video to find it.
- When the embed page gives no credit, a video with an audio stream gives `audio stream, no credit`. When the embed request fails, it gives `audio stream, credit unknown (the embed page gave no data)`.
- A carousel gives no credit. When a video item has an audio stream, the value is `audio stream in <n> of <m> video items`.
- A Reel without the embed duration gives `items: "1 video, 1080x1920, duration unknown (the embed page gave no data)"`.

### Transcript

Instagram gives no captions for a video. A transcript always comes from `transcribe` on this machine.

| State | Value |
|---|---|
| Not made yet, and a video item has an audio stream | `not made (Instagram gives no captions for a video)` |
| Made | `<n> segments, <size> chars` |
| Made, and no speech found | `0 segments (no speech found in the audio)` |
| No video item has an audio stream | `none (the 3 video items have no audio stream)` |
| No video | `none (the post has no video)` |

`post` reads the transcript only from the cache. It runs no transcription.
`transcribe` writes the transcript. `post` adds the segments and the characters of all transcripts of the post. A transcript of 4 segments gives `4 segments, 200 chars`.
The transcript is not made from the caption. A name in the transcript can have a different spelling from the caption (see [transcription.md](../explanation/transcription.md#names-and-an-initial-prompt)).

### Access

`access` gives the access state of the request that got the post data.

| Value | Meaning |
|---|---|
| `no login` | The tool got the post data without a cookie. |
| `login in use` | The tool got the post data with the cookies of the selected browser (the [cookie mode](commands.md#cookie-mode)), after a login refusal. `access.json` in the cache records it. |

A public post has `no login` also when the cookie mode is on, because the first request has no cookie.

When Instagram refuses a post without a login and the cookie mode is off, `post` cannot complete. The state "a login is necessary" is then the error `this post needs a login`, with exit code 1. A post with a limited audience (for example by age or by region) is in this state. The error gives no `doctor` hint: it is a definite answer, and no command reads the post without a login. Its first hint names the cookie mode and the account risk. See [commands.md](commands.md#common-errors).

An error of the login state, of the removed answer and of a stop of the cookie mode has an `access` line too. It tells whether a cookie was sent, and the state of the cookie mode, for example `access: no cookie sent; the cookie mode is off`. [commands.md](commands.md#common-errors) gives each value.

The removed answer without a login (an empty media response, HTTP 404 or `not available`) is not a definite answer. Its error is `Instagram gave no data for this post without a login`. Only when the request with cookies gives the same answer is the error `this post does not exist or was removed`. See [commands.md](commands.md#the-removed-answer).

The post data with a login of `FX_Post_023` had no `comments` key. The `comments` signal is then `0 of 37 loaded (Instagram gave no comment text)`.

### Creator

- The name comes from the downloader `uploader`. The handle comes from `channel`.
- The verified state comes from the embed page: `owner.is_verified`, or the badge in the HTML of an image post. The downloader does not give it.
- Without the embed fields, the value is `verified state unknown`. Without a name, the value starts with `@<handle>`.
- `profile` gives more data about the creator. See [Profile signals](#profile-signals).

## Not reported

The tool does not report these data. No source without a login gave them in the probes of [access-path.md](../explanation/access-path.md#fields-for-each-path).

| Data | Reason |
|---|---|
| Location | No probed post had a location. The tool cannot tell an absent location from a withheld location. |
| Alternative text | `accessibility_caption` was null on all 16 items, on each path. |
| Tagged users | Only `instaloader` gave them. The tool does not run `instaloader`. |
| Sponsor and paid partnership | Only `instaloader` gave them. |
| All comments | No path without a login gave more than 12 comments. |

The cookie mode does not get more comments, tagged users or a location: it makes one post data request, and the probe of `FX_Post_023` gave no comment text.

## Profile signals

`profile` reports these fields. The source is the profile embed page `/<handle>/embed/`, at `context`.

| Field | Source | Absent |
|---|---|---|
| Name | `full_name` | `unknown` |
| Handle | `username` | Never absent |
| Verified | `is_verified` | `false` |
| Followers | `followers_count` | `unknown` |
| Posts | `posts_count` | `unknown` |
| Recent posts | `graphql_media`, a maximum of 6. `likes` is `hidden` when `like_and_view_counts_disabled` is true | `recent: 0 (the account is private)` or `recent: 0 of 0 posts (the account has no posts)` |
| Biography | Not given without a login | `none (a login is necessary)` |
| Links | Not given without a login | `none (a login is necessary)` |

No path gave the biography and the links without a login and without a bulk read. `instaloader --no-posts` gives them, but the tool does not run it.

## Image signals

`slides` and `frames` use the items and the formats. They do not add a signal row.

| Command | Data | Source |
|---|---|---|
| `slides` | The image of each item, the cover of each video item | The image URL in the downloader `thumbnails`, else the embed `display_url` |
| `frames` | The video file | The downloader, format `bv*+ba/b`, or `--playlist-items <n>` for a carousel item |
| `frames` | Scene changes | The scene score of the frame cutter on the video file |
| `transcribe` | The audio | The video file in the cache, through a temporary WAV file |

The output never contains a media URL.
