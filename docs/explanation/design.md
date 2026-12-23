# Design

[commands.md](../reference/commands.md) specifies the contract of each command.

The tool uses the [design of `youtube-axi`](https://github.com/Alberto-Codes/youtube-axi/blob/main/docs/explanation/design.md). It gives the agent a signal list, hints and images as files.

## Post types

| Type | Content | Data that comes with it |
|---|---|---|
| Image post | One image | Caption with hashtags and mentions, counts, time, creator, comments |
| Carousel | 2 or more items, images and videos together | The same data, plus the list of items |
| Reel | One short video | Caption, counts, comments, audio credit |
| Feed video | One video | The same data as a Reel |
| Story | Images or videos that stay for 24 hours | Needs a login. No caption. |
| Highlight | Stories that the creator keeps | Needs a login |
| Profile | The creator page | Biography, links, list of posts |

Location, tagged users, alternative text and collaborators exist for some posts.
Without a login, `instaloader` returns tagged users. No probed post had a location or alternative text.
See [access-path.md](access-path.md).

## What Instagram does not have

A probe of one video post returned no captions, no chapters, and no replay data.
Instagram has no storyboard.
Thus the tool must make its own data for a video:

- **Transcript.** Get the audio and transcribe it on the local machine.
- **Frames.** Cut frames from the video file. Use scene changes first, then equal intervals. Cut one frame for each 1.5 seconds of the video, a maximum of 12, so that a short video does not show one shot many times. The number uses only the duration, so `post` can give it before the video download. [commands.md](../reference/commands.md#number-of-frames) gives the measurement.

A carousel has no such problem. Each slide is an image, and the slide order is the structure.

## Access paths

[access-path.md](access-path.md) gives the measurements. Only `yt-dlp` uses browser cookies.

| Path | Without a login (measured 2026-11-12) | With browser cookies | Risk | Note |
|---|---|---|---|---|
| `yt-dlp` | Each post type operates with `--ignore-no-formats-error`, also 3 of 3 Reels. Gives 11 or 12 comments. The profile extractor is broken. | Operates: one post with a limited audience | Low to medium | Selected. Also gets the media files. Needs `curl_cffi`. The [cookie mode](access-path.md#cookie-mode) uses it after a login refusal or an answer without data. |
| Embed page (`/embed/captioned/`) | Operates with iframe fetch headers. Gives views, duration, audio credit, verified. Profile: counts and 6 recent posts. | Not used | Low | Selected for the fields that `yt-dlp` does not give |
| Official oEmbed endpoint | Operates without a token, but gives only an HTML blockquote | Not applicable | Lowest | Not used |
| `gallery-dl` | Stopped at the login page for each post. Profile failed. | Not measured | Medium | Documents stories, highlights and profiles |
| `instaloader` | Posts operate. Comments need a login. A profile without `--no-posts` reads all posts. | Not measured | Higher | Gives tagged users, sponsors, biography and links |
| Private mobile API libraries | No | Yes | Highest | Not used |
| Browser with a profile that has a login | Not applicable | Yes | Medium | Sees all that the user sees |

The tool reads one post at a time.

1. Try the access without a login.
2. If Instagram requires a login or gives no data, check the cookie setting.
3. If the account owner enables cookie mode, try once with cookies. Otherwise report the cause.

## Signal list for one post

The first call reports these signals. An absent signal has an explicit zero and a cause.

| Signal | Example |
|---|---|
| Type and items | `carousel, 7 items (5 images, 2 videos)` |
| Caption | `1240 chars, 12 hashtags, 3 mentions` |
| Counts | `228090 likes, 641 comments, 2136457 views` |
| Comments | `8 of 96 loaded` |
| Audio | `original audio by fx_map, 0:35` |
| Transcript | `not made (Instagram gives no captions for a video)` |
| Access | `no login` or `login in use` |
| Creator | Name, handle, and if the account is verified |

## Commands

| Command | Purpose |
|---|---|
| `instagram-axi post <post>` | Show the type, the caption, the creator and the signal list |
| `instagram-axi text <post>` | Show the complete caption and the comments |
| `instagram-axi find <post> <term>...` | Find terms in the caption, the comments and the transcript |
| `instagram-axi slides <post>` | Write the images of a carousel and print their paths |
| `instagram-axi frames <post>` | Write frames of a video and print their paths |
| `instagram-axi transcribe <post>` | Make a transcript of a video on the local machine |
| `instagram-axi profile <handle>` | Show the name, the counts and the recent posts. Without a login, the biography and the links are absent. |
| `instagram-axi doctor` | Report the state of the external programs and the access |

See the [command list](../reference/commands.md#command-list) for the cache and setup commands.

Typical sequences:

- "What does this post say?" needs `post` only.
- "What is on slide 4?" needs `post`, then `slides --item 4`.
- "What does she say in this Reel?" needs `post`, then `transcribe`.
- "Show me the product at the end of the Reel" needs `post`, then `frames --at <time>`.

## Risk

The terms of Instagram prohibit automated access without permission.
Instagram sometimes limits or locks an account that a tool uses.

The tool must obey these rules:

- Make one request at a time. Do not get data for many posts in one command.
- Keep each result in a cache. Do not ask for the same post again.
- Do not use cookies unless the account owner selects that mode.
- Do not write to Instagram.

Use a secondary account to protect your main account.

## Answered questions

- **Does a Reel always need a login?** No. Three of three Reels operated without a login on `yt-dlp`, the embed page and `instaloader`. The earlier failure did not occur again. See [access-path.md](access-path.md).
- **Does the official oEmbed endpoint operate without a token?** Yes, but it gives only an HTML blockquote with no caption and no creator.
- **Which program makes a transcript?** A separate program on PATH, `whisper-ctranslate2` with the model `large-v3-turbo`. See [transcription.md](transcription.md).
- **Which mode reads a post that needs a login, and with which account?** The cookie mode with `yt-dlp`, and the account in the browser profile that the account owner selects. See [access-path.md](access-path.md#cookie-mode).
- **Does the tool read stories or highlights?** No. Each path needs a login. See [stories-highlights.md](stories-highlights.md).
- **Does the tool share code with `youtube-axi`?** No. The repository copies the layout and shares no code. See [development.md](development.md#the-relation-to-youtube-axi).
- **Does a profile command create a risk of bulk reads?** Yes, with `instaloader` without `--no-posts`. Thus `profile` uses the profile embed page, makes one request, and shows a maximum of 6 posts. See [access-path.md](access-path.md#profile).
