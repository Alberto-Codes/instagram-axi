# Commands

This document specifies the contract of `instagram-axi`.
The [command list](#command-list) gives the purpose of each command.
Change this document before you change the behavior.

The contract uses the access decision in [access-path.md](../explanation/access-path.md) and the transcription decision in [transcription.md](../explanation/transcription.md).
[signals.md](signals.md) gives the source of each signal. [axi-conformance.md](axi-conformance.md) gives the AXI rules for each command.

The contract does not specify stories, highlights or bulk profile reads. See [stories-highlights.md](../explanation/stories-highlights.md).

## Conventions

- `<post>` is a post URL or a shortcode. These URL forms are valid:
  - `https://www.instagram.com/p/<shortcode>/`
  - `https://www.instagram.com/reel/<shortcode>/` and `/reels/<shortcode>/`
  - `https://www.instagram.com/tv/<shortcode>/`
  - The hosts `instagram.com`, `www.instagram.com` and `m.instagram.com`, with or without `https://`, with or without the last `/`, and with parameters, for example `?img_index=3` or `?igsh=...`
  - A URL with a handle before `/p/` or `/reel/`, for example `https://www.instagram.com/fx_map/p/FX_Post_020/`
- A shortcode has letters, digits, `_` and `-`. It can start with `-`. The command reads it as `<post>`, not as a flag, when it has 10 or more characters and does not start with `--`. A shorter value that starts with `-` is a flag.
- `<handle>` is an account name, with or without `@`, or a profile URL `https://www.instagram.com/<handle>/`. A handle has 1 to 30 letters, digits, `_` or `.`. The command uses the handle in lower case. A post URL, a story URL or a different value given as `<handle>` is a usage error with exit code 2.
- These values are usage errors with exit code 2:
  - A story URL (`/stories/<handle>/...`) or a highlight URL (`/stories/highlights/<id>/`). The message is `stories and highlights are not in the first version`.
  - A profile URL given as `<post>`. The hint names `profile`, for example `Run \`instagram-axi profile fx_map\` to see the creator and the recent posts`.
  - A URL of a different site, or a value that is not a shortcode.
  - An absent `<post>` (`missing argument <post>`), or a second `<post>` (`unexpected argument`).
- `<n>` is the number of an item in a post. The first item is 1.
- `<time>` is seconds (`12`) or a clock value (`0:12`, `1:04`).
- The commands use the shortcode in each hint, for example `instagram-axi text FX_Post_001`.
- The values in the examples show the format. They come from the fixtures of [access-path.md](../explanation/access-path.md#selected-posts) where possible. Byte sizes of image files and run times are not measured output.

The examples use invented posts and accounts. Use your own values for live requests.

| Shortcode | Type | Creator | Used in |
|---|---|---|---|
| `FX_Post_001` | Reel, original audio (music, no speech), 0:35 | `fx_map` | `post`, `text`, `find`, `frames`, `transcribe` hints |
| `FX_Post_017` | Carousel, 7 items: 4 images and 3 silent videos | `fx_craft` | `post`, `slides`, `transcribe` empty state |
| `FX_Post_003` | Reel with speech, 1:30 | `fx_map` | `transcribe` |
| `FX_Post_020` | Image post | `fx_map` | `post`, `slides` |
| `FX_Post_026` | Reel with speech, 0:53 | | `find` with more than one match in a text |
| `fx_map` | Profile | | `profile` |

## Global rules

### Output

- Output is [TOON](https://toonformat.dev/) on stdout. Errors also go to stdout, in TOON.
- One encoder, `adapters/toon.py`, writes all output.
- A list of hints is a TOON list: each hint is on its own line after `- `.
- Progress and diagnostics go to stderr. An agent does not read stderr.
- No command asks a question. Each operation completes with flags and arguments only.
- The output never contains a media URL, a cookie, an `ig_rid` value or a `request_id` value. A media URL names a CDN site near the host and contains signed tokens.

### Hints

- A hint shows only when the command that it names operates. A hint that names no command, for example the sandbox hint, always shows.
- If a hint names a command, that command operates.
- When no hint shows, the output has no `help` list.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | Success. An empty result is a success. A no-op is a success. |
| 1 | The command cannot complete, for example the post needs a login, the post was removed, or the network fails. |
| 2 | Incorrect usage: an unknown flag, an absent argument, an invalid value, or an item number out of range. |

### Flags

- Each command accepts `--help` and `-h`. `--help` always passes.
- Each command declares its flags. The command validates all arguments before any request.
- An unknown flag is an error with exit code 2. The error names the flag and lists the valid flags of the command.
- A flag that takes no value, given with a value (`--full=yes`), is a usage error.
- `-v`, `-V` and `--version` alone print the version. A version flag with other arguments is a usage error.

### Truncation

A command cuts long content and gives the total size. The hint gives the flag or the command that shows all of it.

| Command | Content | Default | Total | Escape hatch |
|---|---|---|---|---|
| `post` | Caption | 500 characters | `caption_size` | `text` |
| `text` | Text of each comment | 200 characters | `size` | `text --full` |
| `find` | Hits for each term | 10 | `matches` | `find --limit <n>` |
| `transcribe` | Transcript text | 6000 characters | `size` | `transcribe --full` |
| `profile` | Recent posts | 6 | `recent` | None. 6 is a hard limit. |
| `frames` | Scene changes | 12 | The `frames` line | `frames --max <n>` |

A cut text ends with ` ...`. The cut occurs between two words.
A hint for the escape hatch shows only when the command cuts the content.

### Cache first

- Each command reads the cache before it makes a request. A second call for the same post makes no request.
- The cache is `$XDG_CACHE_HOME/instagram-axi/`. Without `XDG_CACHE_HOME`, it is `~/.cache/instagram-axi/`.
- The cache has no expiry. Run `instagram-axi cache clear <post>` to get new data.
- See [Cache](#cache-files) for the files.

### One request at a time

- A command makes one request to Instagram at a time. It does not make two requests in parallel.
- A command waits 4 seconds between two requests to `instagram.com`. The probes of [access-path.md](../explanation/access-path.md#risk-rules) used 3 to 5 seconds.
- A command gets the data of one post or one profile. No command gets the data of many posts.
- No command writes to Instagram. No command likes, follows, comments or sends a message.
- Without the [cookie mode](#cookie-mode), no command sends a cookie. In cookie mode, the tool tries once with cookies after a login refusal or an answer without data. For a post read with a login, it also uses cookies to refresh the post data or download the video. See [Requests with cookies](#requests-with-cookies).

## Command list

| Command | Purpose | Step |
|---|---|---|
| `instagram-axi` | Show the tool path, the description, the commands and the posts in the cache | |
| `instagram-axi post <post>` | Show the type, the items, the caption, the creator and the signal list | Orient |
| `instagram-axi text <post>` | Show the complete caption, the hashtags, the mentions and the loaded comments | Read |
| `instagram-axi find <post> <term>...` | Find terms in the caption, the comments and the transcript | Zoom |
| `instagram-axi slides <post>` | Write the images of a post as a contact sheet or one full-size file | Look |
| `instagram-axi frames <post>` | Write frames of a video as a contact sheet | Look |
| `instagram-axi transcribe <post>` | Make a transcript of a video on this machine | Read |
| `instagram-axi profile <handle>` | Show the creator name, the counts and the 6 recent posts | Orient |
| `instagram-axi doctor` | Report the external programs, the access state and the cache | |
| `instagram-axi cache` | Show the cache directory, the posts and the size. `cache clear` removes entries. | |
| `instagram-axi setup hooks` | Install, repair or remove the session hook | |
| `instagram-axi setup login` | Turn on or turn off the cookie mode; only the account owner runs it | |
| `instagram-axi --help` | Show the flags, the commands and examples | |
| `instagram-axi --version` | Print the version. `-v` and `-V` are the same. | |

## Home view

`instagram-axi` without arguments shows the tool path, with the home directory as `~`, and the description.
It lists the commands that operate. The hints name only commands that operate.
The session hook runs this view. Thus the view is small, and it always has exit code 0.

The view also shows the 10 newest posts in the cache. `cached` gives the total number of posts in the cache.
A cache entry that the view cannot read does not show. A cache directory that the view cannot read shows as an empty cache.
`creator` is the handle of the creator. The newest post is the post with the newest file in its cache directory.

Example with two posts in the cache

```
bin: ~/.local/bin/instagram-axi
description: Let an agent read an Instagram post in small steps
commands[12]: post,cache,cache clear,doctor,text,find,profile,slides,transcribe,frames,setup hooks,setup login
cached: 2
posts[2]{shortcode,type,creator}:
  FX_Post_001,reel,fx_map
  FX_Post_017,carousel,fx_craft
help[2]:
  - Run `instagram-axi post <post>` to see the type and the signals of a post
  - Run `instagram-axi --help` to see the flags and the examples
```

An empty cache gives `cached: 0` and `posts[0]:`. The home view has no error state.

## Help

`--help` shows the reference of one command: the description, the usage, the flags and 2 or 3 examples.
`instagram-axi --help` also lists the commands that operate. `instagram-axi <command> --help` shows only that command.

```
description: Let an agent read an Instagram post in small steps
usage: "instagram-axi [--help] [--version]"
flags[2]{flag,detail}:
  "--version",print only the version (also -v and -V)
  "--help",show this reference (also -h)
commands[12]: post,cache,cache clear,doctor,text,find,profile,slides,transcribe,frames,setup hooks,setup login
examples[2]:
  - instagram-axi
  - instagram-axi --version
```

The home view lists the commands in `COMMANDS` in `cli/commands.py`.

## Version

`-v`, `-V` and `--version` print only the version on one line, with exit code 0.
The version check occurs before the commands load.

```
0.1.0
```

## Unknown flags and commands

An unknown flag is an error with exit code 2. The error gives the usage and lists the valid flags of the command.

```
error: unknown flag --bogus for `instagram-axi`
usage: "instagram-axi [--help] [--version]"
flags[2]: "--version","--help"
help[1]:
  - Run `instagram-axi --help` for the examples
```

The same rule applies to each command. For example, `post` with `--ful`:

```
error: unknown flag --ful for `instagram-axi post`
usage: "instagram-axi post <post>"
flags[1]: "--help"
help[1]:
  - Run `instagram-axi post --help` for the examples
```

An unknown command is an error with exit code 2. The error lists the commands that operate.

```
error: unknown command 'posts'
commands[12]: post,cache,cache clear,doctor,text,find,profile,slides,transcribe,frames,setup hooks,setup login
help[1]:
  - Run `instagram-axi --help` to see the flags and the examples
```

## `post`

Shows the type, the items, the caption, the creator and the signal list of one post.
It is the first call for each post. It does not download media.

```
instagram-axi post <post>
```

The command has no flag except `--help` and `--cookies-from-browser` of the [cookie mode](#cookie-mode). The `text` command shows the complete caption.

See [Hints](#hints). The `text` hint names "the complete caption" only when `post` cuts the caption. A post without loaded comments gives `to read the caption`.

A Reel:

```
post:
  shortcode: FX_Post_001
  type: reel
  posted: 2026-06-13
  caption: "Along a quiet bend in our model river, we found a new species of lantern with a silver frame and two glass wings as two lanterns float past a painted bridge at dusk. One lamp casts a golden trail over deep water. 🏮\n\n#RiverLantern is on @fx_reef and @fx_bay."
  caption_size: 257 chars
signals:
  items: "1 video, 1080x1920, 0:35"
  caption: "257 chars, 1 hashtag, 2 mentions"
  counts: "228090 likes, 641 comments, 2136457 views"
  comments: 12 of 641 loaded
  audio: "original audio by fx_map, 0:35"
  transcript: not made (Instagram gives no captions for a video)
  access: no login
  creator: "Map Society (@fx_map), verified"
help[5]:
  - Run `instagram-axi text FX_Post_001` to read the caption and the 12 loaded comments
  - Run `instagram-axi find FX_Post_001 <term>` to find a word in the caption and the comments
  - Run `instagram-axi transcribe FX_Post_001` to make a transcript of the 0:35 video on this machine
  - Run `instagram-axi profile fx_map` to see the creator and the recent posts
  - "If you can read images, run `instagram-axi frames FX_Post_001` to see 12 frames on 1 contact sheet, about 550000 bytes"
```

A carousel. The caption has more than 500 characters, so the command cuts it:

```
post:
  shortcode: FX_Post_017
  type: carousel
  posted: 2026-10-09
  caption: "Build a paper carousel with seven panels. Cut the base and the roof from blue card. Paint the roof before you fold the tabs. Leave the windows open. Add a stripe along the rim. 🎠\n\nSlide a wooden pin through both circles. A small bead will keep each part in place. Use a ruler to mark seven equal spaces for your paper birds. Make each bird a different color.\n\nFold two wings for each bird and attach a loop of cotton thread. Tie each loop to a hole in your roof. Turn your model slowly and adjust ..."
  caption_size: 782 chars and 500 shown
signals:
  items: "carousel, 7 items (4 images, 3 videos)"
  caption: "782 chars, 0 hashtags, 0 mentions"
  counts: "29156 likes, 1285 comments, no views (Instagram gives views only for a Reel)"
  comments: 12 of 1285 loaded
  audio: none (the 3 video items have no audio stream)
  transcript: none (the 3 video items have no audio stream)
  access: no login
  creator: "Craft Lab’s Team (@fx_craft), verified"
items[7]{n,type,size}:
  1,image,1440x1800
  2,image,1170x1463
  3,video,1080x1350
  4,video,1080x1350
  5,image,1170x1463
  6,video,1080x1350
  7,image,1170x1463
help[4]:
  - Run `instagram-axi text FX_Post_017` to read the complete caption and the 12 loaded comments
  - Run `instagram-axi find FX_Post_017 <term>` to find a word in the caption and the comments
  - Run `instagram-axi profile fx_craft` to see the creator and the recent posts
  - "If you can read images, run `instagram-axi slides FX_Post_017` to see 7 slides on 1 contact sheet, about 310000 bytes, in about 25 s"
```

An image post gives this image hint: "If you can read images, run `instagram-axi slides FX_Post_020` to see the image at full size". It gives no byte estimate, because the size of one image changes much.

An image post gives `items: 1 image`, `audio: none (an image has no audio)` and `transcript: none (the post has no video)`. It has no `items` table.

A carousel with images only, for example `FX_Post_009`, gives `items: "carousel, 5 items (5 images, 0 videos)"`, `audio: none (the post has no video)` and `transcript: none (the post has no video)`.

### Fields

- `type` is one of `image`, `carousel`, `reel` and `video`. A video that is not a Reel is `video`. Without the embed fields, the type comes from the post data: a playlist is a carousel, a post without formats is an image, and a video is a Reel when its URL has `/reel/`.
- `posted` is the date of the post in UTC.
- `caption` is a maximum of 500 characters. A cut caption ends with ` ...`. `caption_size` then gives `<total> chars and 500 shown`.
- The `items` table shows only for a carousel. `size` is the width and the height in pixels. `size` is `unknown` when no source gives it. The size of a video item comes from the post data. The size of an image item comes from the embed page. The two sources give different sizes for a video item (`FX_Post_017`: 1080x1350 and 864x1080).
- The post data of an image post gives no size. Thus `items` gives `1 image` only. `slides` gives the size of the file.
- `post` gives no `transcribe` hint when no video item has an audio stream, or when each video item with an audio stream has a transcript in the cache. For a carousel, the hint names `--item <n>` of the first video item without a transcript.
- With a transcript in the cache, the `find` hint names the transcript, and the `transcript` signal gives the segments (see [signals.md](signals.md#transcript)).
- The image hint is the last hint. For a carousel or an image post it names `slides`. For a Reel or a video it names `frames`. The byte size is an estimate with `about`. After the command, the hint gives the real size of the sheets in the cache, without `about`, and the `slides` hint gives no planned time. See [Image cost](#image-cost).
- The `frames` hint gives the number of frames that `frames` writes: one frame for each 1.5 seconds of the duration, a maximum of 12 (see [Number of frames](#number-of-frames)). A post without a duration in its data gives `up to 12 frames`.
- [signals.md](signals.md) gives each signal, its source and its absent value.

### Empty states

`post` has no empty result. Each signal has a value. An absent signal has an explicit zero and a cause, for example `comments: 0 of 0 loaded (the post has no comments)`.

### Errors

A refusal by Instagram gives this output with exit code 1:

```
error: this post needs a login
note: without the cookie mode, instagram-axi sends no cookies
access: no cookie sent; the cookie mode is off
help[2]:
  - "Only the account owner can turn on the cookie mode: `instagram-axi setup login <browser>[:<profile>]`, or `--cookies-from-browser <browser>[:<profile>]` for one command; it uses the login of that browser, and Instagram can block the account"
  - No command of instagram-axi reads this post without a login
```

A post with a limited audience, for example by age or by region, gives the same error with this note:

```
note: "Instagram limits the audience of this post, for example by age or by region; without the cookie mode, instagram-axi sends no cookies"
```

The refusal gives no `doctor` hint. It is a definite answer, and no command reads the post without a login.
The first hint names the [cookie mode](#cookie-mode) and the account risk in one line. With the mode on, the command reads the post with cookies in place of this error.

Instagram can give no data for a post without a login: an empty media response, HTTP 404 or `not available`. That is not a definite answer: the post was removed, or it needs a login. With the cookie mode off, the output is:

```
error: Instagram gave no data for this post without a login
note: "Instagram gave an empty media response without a login; the post was removed, or it needs a login"
access: no cookie sent; the cookie mode is off
help[2]:
  - "Only the account owner can turn on the cookie mode: `instagram-axi setup login <browser>[:<profile>]`, or `--cookies-from-browser <browser>[:<profile>]` for one command; it uses the login of that browser, and Instagram can block the account"
  - Run `instagram-axi doctor` to see if Instagram refuses all posts from this host without a login
```

With the cookie mode on, the command makes one request with cookies. When that request also gives no post, the answer is definite:

```
error: this post does not exist or was removed
note: "without a login: an empty media response; with the login of the selected browser: HTTP 404; the two answers agree"
access: "a cookie was sent; the cookie mode is on, and the login also gave no post"
help[1]:
  - "Do not run a command for this post again: the login of the browser also gave no post"
```

See [The removed answer](#the-removed-answer) and [Errors](#common-errors) for each case.

### Cache files

`post` gets the post data once and keeps it in `<cache>/<shortcode>/`.

| File | Content | Source |
|---|---|---|
| `info.json` | Post data, items and the loaded comments, as the downloader gives them. It contains media URLs. | `yt-dlp` with `--ignore-no-formats-error` |
| `access.json` | `{"login": true}`: the post data was got with a login (the [cookie mode](#cookie-mode)). It contains no cookie. Absent for a post without a login. | `post` |
| `embed.json` | Type, view count, duration, audio credit, verified state, counts, caption, and the video state and size of each item. It contains no URL. | The embed page |
| `transcript-<n>.json` | The segments of item `<n>`: a JSON object `{"version": 2, "language": <code or null>, "segments": [{"start": <seconds>, "end": <seconds>, "text": <text>}]}`. `language` is the value of `--language`, or null. If the version differs or is absent, `transcribe` makes the transcript again. | `transcribe` |
| `media/` | Images, videos, contact sheets and frames. The contact sheets are also the record of the real size: the image hint of `post` reads their sizes (see [Image cost](#image-cost)). The name of a scene sheet has its frame count, so the hint reads the size for that count only. | `slides`, `frames`, `transcribe` |

- `post` makes two requests: the post data, then the embed page, with a pause of 4 seconds.
- Before the post data request, `post` runs `yt-dlp --version`. A version older than 2026.10.26 is an error, and `post` makes no request.
- When the embed request fails, `post` still succeeds. The signals from the embed page are then `unknown (the embed page gave no data)`. The cache keeps no `embed.json`, so the next call tries again. That call requests only the embed page, without a pause.
- An HTTP 429 from the embed page is not a failed request. It is the rate-limit error, with exit code 1, because the tool stops at a rate limit. `info.json` stays in the cache.
- A refusal writes no file to the cache.
- An `info.json` or an `embed.json` that is not a JSON object is not in the cache. The command gets it again.
- The output never shows a value of `info.json` that is a URL.
- `text`, `find`, `slides`, `frames` and `transcribe` read the cached post. Without a cached post, they first do the work of `post`.
- A media URL in `info.json` expires. When a media request is refused, the command gets the post data again one time and replaces `info.json`.
- The media requests also go one at a time, with a pause of 4 seconds before each request after the first request of the command.
- `application/media.py` gets each media file into the cache, cache first. `slides` uses it for the images and the covers. `frames` and `transcribe` use it for the videos. A video goes directly into the cache and stays only there.

## `text`

Shows the complete caption, the hashtags, the mentions and the loaded comments of one post.

```
instagram-axi text <post> [--full]
```

| Flag | Default | Meaning |
|---|---|---|
| `--full` | off | Show the complete text of each comment |

```
caption: "Along a quiet bend in our model river, we found a new species of lantern with a silver frame and two glass wings as two lanterns float past a painted bridge at dusk. One lamp casts a golden trail over deep water. 🏮\n\n#RiverLantern is on @fx_reef and @fx_bay."
caption_size: 257 chars
hashtags[1]: "#RiverLantern"
mentions[2]: @fx_reef,@fx_bay
comments: 12 of 641 total (a sample without a login)
loaded[12]{author,likes,text}:
  @fx_guest_092,0,🪁🌵
  @fx_guest_116,0,Brilliant!
  @fx_guest_038,0,彩り 82 🎨
  @fx_guest_009,0,I like panel 52!
  ...
help[1]:
  - Run `instagram-axi find FX_Post_001 <term>` to find a word in the caption and the comments
```

- `text` shows the complete caption. It does not cut the caption.
- `hashtags` and `mentions` are in the order of the caption, without duplicates. A hashtag starts with `#` and a mention starts with `@`.
- `comments` gives the number of loaded comments and the `comment_count` total. The total includes the comments that the command did not load. The cause `(a sample without a login)` shows only when the command loaded fewer comments than the total. For a post read with a login, the cause is `(a sample)`. The post data with a login of `FX_Post_023` had no comment text: `0 of 37 total (Instagram gave no comment text)`. When it loaded all comments, the line is, for example, `5 of 5 total`.
- Each comment shows a maximum of 200 characters. The command collapses each sequence of white space into one space.
- When the command cuts a comment, the output adds `size: <n> chars in comments, <m> shown` after the `comments` line, and the `--full` hint before the `find` hint: ``Run `instagram-axi text FX_Post_001 --full` to see the complete text of each comment``.
- The `find` hint names the transcript when a transcript is in the cache.
- Comments with equal text (see [Equal text](#equal-text)) are one row of the `repeated` table, before the `loaded` table. `comments` is the number of comments of the row. `text` is the text of the first of these comments, with the same cut. The `loaded` table keeps the other comments, in load order. Without 2 comments of equal text, the output has no `repeated` table.
- `size` counts the text of each loaded comment, and the text of each row that shows. Thus a group adds its text one time to the shown characters.

A carousel with 12 loaded comments of one word (`FX_Post_054`) gives:

```
comments: 12 of 365 total (a sample without a login)
repeated[1]{comments,text}:
  12,Ribbons
loaded[0]:
help[1]:
  - Run `instagram-axi find FX_Post_054 <term>` to find a word in the caption and the comments
```

### Equal text

Two comments have equal text when their texts are equal after these steps. `domain/comments.py` (`same_key`) applies them.

1. Collapse each sequence of white space into one space, and remove the spaces at the start and the end.
2. Ignore case (Unicode case folding).
3. Remove each character at the end that is punctuation (Unicode category `P`), a symbol (`S`, which includes the emoji and the skin tones), a space (`Z`), a format character (`Cf`, which includes the emoji joiner), an enclosing mark (`Me`, the keycap) or a variation selector.
4. When step 3 removes all characters, the text of step 2 stays. Thus `👏` and `🔥` are different texts.

For example, `Ribbons`, `RIBBONS`, `Ribbons 🙏` and `ribbons!` are equal. `!ribbons` and `rib bons` are different from them.
The tool does not interpret a comment. It only counts comments with equal text.

Decision: a separate `repeated` table, not a `count` column in `loaded`. A row of `loaded` has one author and one like count. A group has many authors and no one like count. Thus a separate table keeps each column at one meaning, and the rows of `loaded` do not change. `youtube-axi comments` also adds a column (`times`) only when each row has a value for it.

The command does not load more comments. Without a login, Instagram gives 11 or 12 comments for each post.

### Empty states

A post without comments gives this output with exit code 0:

```
caption: ...
caption_size: 257 chars
hashtags[1]: "#RiverLantern"
mentions[2]: @fx_reef,@fx_bay
comments: 0 of 0 total (the post has no comments)
loaded[0]:
```

- A total above 0 without comment text gives `comments: 0 of 641 total (Instagram gave no comment text)`.
- A post without a caption gives `caption: none (the post has no caption)`, `caption_size: 0 chars`, `hashtags[0]:` and `mentions[0]:`.

### Errors

`text` gets the post data when it is not in the cache. It uses the [Errors](#common-errors) table. For example:

```
error: this post needs a login
note: without the cookie mode, instagram-axi sends no cookies
access: no cookie sent; the cookie mode is off
help[1]:
  - No command of instagram-axi reads this post without a login
```

## `find`

Finds each term in the caption, the loaded comments and the transcript in the cache. The search ignores case.
A term agrees with a part of a word, for example `lantern` agrees with `lanterns`.
Put a term of more than one word in quotes, for example `"new species"`.

```
instagram-axi find <post> <term>... [--limit <n>]
```

| Flag | Default | Meaning |
|---|---|---|
| `--limit <n>` | 10 | Show a maximum of `n` hits for each term, from 1 to 1000 |

```
matches: 2 for 'lantern' (3 occurrences)
searched: the caption and 12 comments (no transcript)
hits[2]{in,time,text}:
  caption,"-","in our model river, we found a new species of lantern with a silver frame and two glass wings as two"
  caption,"-","#RiverLantern is on @fx_reef and @fx_bay."
help[1]:
  - Run `instagram-axi transcribe FX_Post_001` to make a transcript, so that find also searches what is said
```

After `transcribe`, the transcript hits come after the caption and comment hits:

```
matches: 3 for 'lantern' (4 occurrences)
searched: the caption, 12 comments and the transcript of item 1
hits[3]{in,time,text}:
  caption,"-","in our model river, we found a new species of lantern with a silver frame and two glass wings as two"
  ...
  transcript,"0:07",a lantern drifts past a bridge
help[1]:
  - "If you can read images, run `instagram-axi frames FX_Post_001 --at 0:07` to see 7 frames near 0:07 on 1 contact sheet, about 320000 bytes"
```

- `in` is `caption`, `comment @<author>`, `<n> comments` or `transcript`. For a carousel, the transcript is `transcript <n>`.
- Comments with equal text (see [Equal text](#equal-text)) are one text, as in the `repeated` table of `text`. Their hit has `in` as `<n> comments`, for example `12 comments`, and the text of the first of these comments. Each comment of the group counts its occurrences. Thus `find FX_Post_054 ribbons` gives `2 for 'ribbons' (13 occurrences)`: 1 in the caption and 12 in the comments.
- `time` is the start of the transcript segment. A hit in the caption or a comment has the time `-`.
- Each caption sentence, each comment or group of comments with equal text, and each transcript segment with a match is one hit, also when it has more than one match. The caption hits come first, then the comment hits, then the transcript hits in time order.
- A caption sentence ends at a line break, and at `.`, `!` or `?` before a space. The hashtags after a sentence are part of that sentence. Thus `Send “WEAVE” for a skill card. #weaver #loom` is one sentence, and `weave` gives it one time.
- `text` is a maximum of 50 characters before the first match and 50 characters after it. A cut occurs between two words. Each sequence of white space, also a line break in a comment, is one space.
- `matches` gives the true number of hits of each term. When a term occurs more often than it has hits, `matches` also gives the occurrences: `6 for 'skill' (7 occurrences)`.
- `--limit` counts hits, not occurrences. A cut table adds `<shown> of <total> shown` in the parentheses and the `--limit` hint, for example `4 for 'the' (6 occurrences, 2 of 4 shown)` and ``Run `instagram-axi find FX_Post_017 the --limit 4` to see all 4 hits``.
- Decision: one hit for each text, with the occurrences in `matches`, as `youtube-axi find` does. A repeated row costs tokens and uses the limit, and it gives no new place or time.
- With more than one term, the table of term `n` is `hits_<n>`, in the order of the terms. `matches` then gives each term, for example `matches: 1 for 'new species', 0 for 'squid'`.
- `searched` names the places. A post without a caption gives, for example, `12 comments (no caption, no transcript)`. Transcripts of more than one item give `the transcripts of items 3 and 4`.
- The last hint gives the frame count, the byte size and the time of the first transcript hit. For a carousel it includes `--item <n>`.
- A video post with an audio stream and without a transcript in the cache gives the `transcribe` hint. A post without an audio stream does not.
- `find` reads `transcript-<n>.json` of each video item from the cache (see [Cache files](#cache-files)). A segment without a number `start` or a string `text` is not searched. A file that is not a JSON object, or a file without `"version": 2`, is not a transcript.

### Empty states

An empty result is definite. It names the places that the command examined. Exit code 0.
When no term agrees, the `matches` line names the places, and the output has no `searched` line. With two terms: `matches: "0 for 'squid', 0 for 'eel' in the caption and 12 comments (no transcript)"`, `hits_1[0]:` and `hits_2[0]:`.

```
matches: 0 for 'squid' in the caption and 12 comments (no transcript)
hits[0]:
help[2]:
  - Run `instagram-axi text FX_Post_001` to read the caption and the comments
  - Run `instagram-axi transcribe FX_Post_001` to make a transcript, so that find also searches what is said
```

### Usage errors

| Problem | Message |
|---|---|
| No term | `find needs a term after <post>` |
| An empty term, or a term of only spaces | `a term cannot be empty` |
| An invalid or absent `--limit` value. `--limit 5` and `--limit=5` are both valid. | `--limit needs a whole number from 1 to 1000` |

```
error: find needs a term after <post>
usage: "instagram-axi find <post> <term>... [--limit <n>]"
flags[2]: "--limit","--help"
help[1]:
  - Run `instagram-axi find --help` for the examples
```

`find` gets the post data when it is not in the cache. It uses the [Errors](#common-errors) table.

## `slides`

Writes the images of a post to the cache and prints the path and the byte size of each file.
By default, it writes one contact sheet with a number on each slide. `--item <n>` writes one slide at full size.
The command does not describe the images.

```
instagram-axi slides <post> [--item <n>]
```

| Flag | Default | Meaning |
|---|---|---|
| `--item <n>` | none | Write item `n` at full size |

A carousel:

```
slides: 7 on 1 contact sheet (4 images and the covers of 3 videos)
files[1]{path,covers,bytes}:
  /home/user/.cache/instagram-axi/FX_Post_017/media/sheet-slides-1.jpg,1-7,185195
items[7]{n,type,size}:
  1,image,1440x1800
  2,image,1170x1463
  3,video,1080x1350
  4,video,1080x1350
  5,image,1170x1463
  6,video,1080x1350
  7,image,1170x1463
downloaded: 779453
help[3]:
  - Run `instagram-axi slides FX_Post_017 --item 1` to see slide 1 at full size
  - "If you can read images, run `instagram-axi frames FX_Post_017 --item 3` to see frames of video item 3"
  - Run `instagram-axi cache` to see the size of the files in the cache
```

One slide at full size:

```
slides: "item 1 of 7 at full size (image, 1440x1800)"
files[1]{path,covers,bytes}:
  /home/user/.cache/instagram-axi/FX_Post_017/media/slide-1.jpg,1,76602
downloaded: 0
help[1]:
  - Run `instagram-axi slides FX_Post_017 --item 2` to see slide 2 at full size
```

A video item gives its cover image and the `frames` hint:

```
slides: "item 3 of 7 at full size (the cover of a video, 864x1080)"
files[1]{path,covers,bytes}:
  /home/user/.cache/instagram-axi/FX_Post_017/media/cover-3.jpg,3,105687
downloaded: 0
help[2]:
  - "If you can read images, run `instagram-axi frames FX_Post_017 --item 3` to see frames of video item 3"
  - Run `instagram-axi slides FX_Post_017 --item 4` to see slide 4 at full size
```

- A post with one item (an image post, a Reel or a video) gives that item at full size. It writes no contact sheet. The line is, for example, `item 1 of 1 at full size (image, 1439x960)`.
- The size in the line is the size of the file. The cover of a video is smaller than the video: the cover of item 3 is 864x1080, and the video is 1080x1350. The `items` table gives the size of the item.
- A contact sheet has a maximum of 20 slides, in rows of a maximum of 4 slides, in item order. Each slide has its item number in a dark strip of 40 pixels above the image. The strip is outside the image, so the number hides no part of the slide.
- Each slide on a sheet fits in an image area of 320 x 400 pixels with its aspect ratio, on a black ground. 4:5 is the tallest aspect ratio of an Instagram feed post. A post with more than 20 items gives more than one sheet.
- When the post data gives no image for some items, the sheet does not show them. The line names them, for example `6 on 1 contact sheet (3 images and the covers of 3 videos); Instagram gave no image for item 2`.
- `covers` is the item number, or the first and the last item number on a sheet.
- `downloaded` is the number of bytes that the command got in this call. A file from the cache costs 0 bytes.
- The paths are absolute, because a harness opens the file with its own image reader.
- The next-slide hint names the next item. The last item has no next-slide hint.
- When a file with the same name exists, the command uses it again. A second call for the same post makes no request.
- The images come from the `thumbnail` URL of each item in `info.json`, with a direct request and no cookie. The command never shows the URL.
- Before the first image request, the command writes one progress line on stderr with the reason and the planned time, for example `slides: getting 7 images, one at a time with a planned pause of 4 s between requests; about 25 s`. The result goes to stdout. When all images are in the cache, the command writes no progress line.
- The image requests go one at a time, with the planned pause of 4 seconds before each request after the first request of the command. After `post`, a carousel takes about 4 s for each slide on the first call. [access-path.md](../explanation/access-path.md#pauses) gives the cause and the decision.

### Empty states

A post where Instagram gives no image gives this output with exit code 0. It writes no file. With `--item <n>`, a carousel item without an image gives `slides: 0 (Instagram gave no image for item <n>)`.

```
slides: 0 (Instagram gave no image for this post)
help[1]:
  - Run `instagram-axi post FX_Post_017` to see the signals of the post
```

### Usage errors

An item number out of range is a usage error with exit code 2. The command knows the range from the cached post data.

```
error: "--item 9 is out of range; the post has 7 items"
usage: "instagram-axi slides <post> [--item <n>]"
flags[2]: "--item","--help"
help[2]:
  - Run `instagram-axi slides FX_Post_017` to see all 7 slides on 1 contact sheet
  - Run `instagram-axi slides --help` for the examples
```

`--item` that is not a whole number from 1, or `--item` without a value, gives `--item needs a whole number from 1`. The command finds this error before any request.
For a post with one item, the out-of-range hint is "Run `instagram-axi slides <post>` to see all 1 slide".

### Errors

The frame cutter makes the contact sheet. When it is absent or fails, the error is `cannot make the image files` with exit code 1:

```
error: cannot make the image files
help[1]:
  - Run `instagram-axi doctor` to examine the external programs
```

A media request that fails uses the [Errors](#common-errors) table. A failed image request gives `cannot get the images of this post`.

## `frames`

Downloads the video to the cache, cuts frames, and writes them as a contact sheet.
It prints the path and the byte size of each file, and the time of each frame.
The command does not describe the images. It keeps the video only in the cache.

```
instagram-axi frames <post> [--item <n>] [--max <n>] [--at <time>]... [--window <seconds>] [--no-sheet]
```

| Flag | Default | Meaning |
|---|---|---|
| `--item <n>` | the first video item | Select the video item of a carousel |
| `--max <n>` | 12 | Set the maximum number of frames, from 1 to 100 |
| `--at <time>` | none | Write the frames near this time. The flag can occur more than once. |
| `--window <seconds>` | 3 | Set the seconds before and after each `--at` time, from 1 to 10 |
| `--no-sheet` | off | Write one full-size file for each frame |

Without `--at`, the command selects the moments in three steps:

1. **Number.** One frame for each 1.5 seconds of the duration, rounded down, a minimum of 1 and a maximum of `--max`. See [Number of frames](#number-of-frames).
2. **Scene changes.** The frame cutter reads the video one time and gives a scene score for each frame. Each frame with a score of 0.3 or more is a change. A change less than 1 second from a change with a larger score is the same change. The largest score comes first. The command keeps the changes with the largest scores, a maximum of the number.
3. **Equal intervals.** The other frames fill the gaps. A gap is between two changes, or between a change and the start or the end of the video.
   Each gap frame goes to the gap with the longest parts after the division. At the same length, the earlier gap comes first. The gap frames divide each gap into equal parts.

The frame cutter reads the scores of a video at 320 pixels wide. On `FX_Post_001`, the scores at the size of the video differ by a maximum of 0.02.
`youtube-axi` has no scene selection, so this command does not copy one. It copies the layout of the `--at` strip and of the contact sheet.

The measurement of the score limit on `FX_Post_001` (0:35, 1080x1920) on 2026-11-13:

| Time | Score | Result |
|---|---|---|
| 0:02.4, 0:06.6, 0:08.9, 0:11.5, 0:14.6, 0:16.9, 0:21.8, 0:27.4 | 0.35 to 0.62 | Each is a cut to a different shot. |
| 0:30.8 | 0.68 | The cut to the yellow logo animation at the end. |
| 0:30.9, 0:31.0, 0:31.1 | 0.21 to 0.49 | Frames of the same logo animation. The 1-second rule removes them. |

No other frame of the video has a score of 0.1 or more. Thus the limit of 0.3 keeps each cut, and a lower limit adds only frames of the logo animation. The cut at 0:02.4 (0.35) is the nearest to the limit.

```
frames: 12 from scenes (9 changes above 0.3 and 3 to fill gaps)
source: "video 1080x1920, 0:35"
files[1]{path,covers,bytes}:
  /home/user/.cache/instagram-axi/FX_Post_001/media/sheet-frames-1-count12-1.jpg,"0:02.4-0:30.8",448799
moments[12]{time,reason,text}:
  "0:02.4",scene,"-"
  "0:04.5",gap,"-"
  "0:06.6",scene,"-"
  ...
downloaded: 11064974
help[3]:
  - "If you can read images, run `instagram-axi frames FX_Post_001 --at 0:02` to see 6 frames near 0:02 on 1 contact sheet, about 280000 bytes"
  - Run `instagram-axi transcribe FX_Post_001` to make a transcript, so that each moment shows what is said
  - Run `instagram-axi cache` to see the size of the files in the cache
```

- `source` gives the size and the duration of the video, from the video file.
- `reason` is `scene`, `gap` or `at`.
- `time` has tenths of a second when the moment is not on a whole second, for example `0:02.4`. `--at` takes whole seconds only.
- `text` is the transcript text at that time: the last segment with text that starts at or before the time, a maximum of 120 characters. The command reads `transcript-<n>.json` with the same reader as `find`. Without a transcript in the cache, `text` is `-`. When the transcript of the item has 0 segments (no speech found in the audio), the `moments` table has no `text` column: `moments[12]{time,reason}:`.
- When the video has more changes than the number, the line is, for example, `12 from scenes (12 of 20 changes above 0.3)`. The line writes `1 change` and `N changes`.
- When the video is too short for `--max` frames, the line gives the duration as the cause, for example `4 from scenes (0 changes above 0.3 and 4 to fill gaps; the video is 0:06)`.
- When a larger `--max` writes more scene changes, the first hint is, for example, "Run `instagram-axi frames <post> --max 20` to see all 20 scene changes". The `--max` value of the hint is a maximum of the number for 100 frames, so the hint does not show when the duration limits the number.
- A contact sheet has a maximum of 20 frames, in rows of a maximum of 4 frames, in time order. Each frame has its time in a dark strip below the image. The strip is outside the image, so the time hides no part of the frame.
- The frames on a sheet are 320 pixels wide, with the aspect ratio of the video. `--no-sheet` writes each frame at the size of the video.
- The cache keeps each frame as `media/frame-<item>-<milliseconds>.jpg`. A second call uses the video and the frames in the cache, and makes no request. The command makes the sheet again on each call, so that the sheet always shows the moments of the call.
- The sheet names are `media/sheet-frames-<item>-count<frames>-<sheet>.jpg`, and with `--at`, `media/sheet-at<seconds>-<item>-window<seconds>-max<n>-<sheet>.jpg`. `<frames>` is the number of scene frames, from [Number of frames](#number-of-frames). The scene moments depend only on this number, so two `--max` values that give the same number write the same sheet.
- `downloaded` is the number of bytes of the video download in this call. A video from the cache costs 0 bytes, and the line names the cause: `downloaded: 0 (the video is in the cache)`. For example, the first `frames` call after `transcribe` gives this line, because `transcribe` got the video.
- For a carousel without `--item`, the `frames` line names the item, for example `12 from scenes in item 3 (...)`. For a carousel, the hints give `--item`.
- The `transcribe` hint shows only when the video has an audio stream and no transcript is in the cache.

### Number of frames

Decision: one frame for each 1.5 seconds of the video (`SPACING` in `domain/frames.py`), a maximum of `--max`.
`--max` stays a maximum: a short video gives fewer frames, and a larger `--max` gives no more frames to it.

The number uses only the duration and `--max`. The scene changes are not known before the frame cutter reads the video. Thus `post` and `transcribe` give the same number in their `frames` hint, before the first run. The command and the hints use one function, `frame_count` in `domain/frames.py`.
The duration comes from the post data, the value of the `audio` signal of `post`. A video item of a carousel has no duration in the post data. Then the command uses the duration of the video file, and the hint gives no number.
With fewer frames than the number, the longest gap is a minimum of 1.5 seconds. Thus the gap frames always fill the number.
When the video has more changes than the number, the command keeps the changes with the largest scores. A video with a change each 1.5 seconds or less is a fast cut sequence. Its frames then show different shots.

How comparable tools set a minimum time:

| Tool | Rule |
|---|---|
| `youtube-axi` | The number of frames is a maximum of the number of storyboard frames, 1 for each 1 to 10 seconds. A short video gives fewer frames. |
| PySceneDetect | `min-scene-len`, default 0.6 s: no new cut before this time after a cut. |
| This command | A change less than 1 second from a change with a larger score is the same change. |

A time of 0.6 or 1 second separates two cuts. It is too short for two gap frames of one shot. Thus the gap frames need a longer time.

The test used the videos below on 2026-11-13. The difference is the median mean absolute difference of the grey pixels of two frames at that distance, at 36x64 pixels:

| Post | Length | Changes | 0.5 s | 1 s | 1.5 s | 2 s | 3 s | Fixed count | Count from duration |
|---|---|---|---|---|---|---|---|---|---|
| `FX_Post_056` | 0:06 | 0 | 24.6 | 34.7 | 41.3 | 48.4 | 53.2 | 12 | 4 |
| `FX_Post_019` | 0:14 | 2 | 40.6 | 47.2 | 49.0 | 50.2 | 51.5 | 12 | 9 |
| `FX_Post_002` | 0:45 | 1 | 4.3 | 6.7 | 7.9 | 8.4 | 15.6 | 12 | 12 |
| `FX_Post_055` | 1:12 | 2 | 2.9 | 5.5 | 6.8 | 7.7 | 9.7 | 12 | 12 |
| `FX_Post_026` | 0:53 | 8 | 3.8 | 6.2 | 8.4 | 12.7 | 24.6 | 12 | 12 |

- In the two short videos the camera moves. At 0.4 s apart, the 12-frame sheet of `FX_Post_056` showed one pose in two or three frames in sequence. At 1.5 s, the difference is 78 % of the difference at 3 s; at 0.5 s it is 46 %.
- The three longer videos show one speaker. Their frames change slowly up to 2 s and more after 3 s. These videos are longer than 12 x 1.5 = 18 s, so they keep 12 frames. Their frames are 2.6 to 5.7 s apart.
- The transcript segments of `FX_Post_019` are 1.2 s long (the median). With 12 frames, 5 frames in sequence repeated the transcript text of the frame before; with 9 frames, 3 do.
- A time of 2 s gives 3 frames for 0:06 and 6 frames for 0:14. A time of 1 s gives 6 and 13. 1.5 s gives 4 and 9: each frame shows a different pose, and the sheet keeps the most frames.

### Frames near one time

`--at <time>` writes the frames from `<time>` minus the window to `<time>` plus the window, one frame each second.
The default window of 3 seconds gives 7 frames. Each `--at` time gives its own sheet, in the order of the flags.

```
frames: "7 at 0:12 (3 s before and after each time)"
source: "video 1080x1920, 0:35"
files[1]{path,covers,bytes}:
  /home/user/.cache/instagram-axi/FX_Post_001/media/sheet-at12-1-window3-max12-1.jpg,"0:09-0:15",294492
moments[7]{time,reason,text}:
  "0:09",at,"-"
  ...
downloaded: 0
help[2]:
  - Run `instagram-axi frames FX_Post_001 --at 0:12 --no-sheet` to see the 7 frames at full size
  - Run `instagram-axi cache` to see the size of the files in the cache
```

- With more than one `--at`, the line is, for example, `3 at 0:01 and 3 at 0:04 (1 s before and after each time)`.
- A window that starts before `0:00` or ends at or after the end of the video has only the frames in the video.
- `--max` limits the frames of each `--at` time. The command keeps the frames nearest to `<time>`. At the same distance, the earlier frame comes first.
- The measurement of the window on `FX_Post_001` on 2026-11-13: `--at 0:12` with the default window of 3 seconds gives one sheet of 7 frames. The sheet shows the caption text as it comes into view (0:09 to 0:10), the cut at 0:11.5, a still shot (0:12 to 0:14) and the cut at 0:14.6. The shots of this Reel are 2 to 5 seconds long, so a window of 3 seconds shows one or two shots on each side of the time. The default stays at 3 seconds.

### Empty states

Each empty state has exit code 0 and writes no file.

| State | `frames` line | Hint |
|---|---|---|
| A post without a video | `0 (the post has no video)` | `slides` |
| `--item` of an image | `0 (item 1 is an image)` | `slides --item 1` |
| A video where the frame cutter finds no frame | `0 (the video has no frames to cut)` | `post` |

```
frames: 0 (the post has no video)
help[1]:
  - "If you can read images, run `instagram-axi slides FX_Post_020` to see the image"
```

For a carousel with images only, the hint says `to see the slides`.

### Usage errors

| Problem | Message |
|---|---|
| An item out of range | `--item 9 is out of range; the post has 7 items` |
| An invalid `--item` | `--item needs a whole number from 1` |
| An invalid `--max` | `--max needs a whole number from 1 to 100` |
| An invalid `--at` | `invalid --at '4.5': use seconds or m:ss` |
| An `--at` at or after the end of the video | `--at 0:40 is not before the end of the video (0:35)` |
| `--window` without `--at` | `--window needs --at` |
| An invalid `--window` | `--window needs a whole number from 1 to 10` |

The command finds each error before any request, with two exceptions. An item out of range needs the post data. An `--at` after the end needs the duration of the video, so the command first gets the video into the cache.

### Errors

```
error: cannot make the image files
help[1]:
  - Run `instagram-axi doctor` to examine the external programs
```

- An absent or failed frame cutter gives `cannot make the image files` with exit code 1.
- A failed video download uses the [Errors](#common-errors) table, for example `cannot get the video of this post`.

### Image cost

`post` and `find` give the image hint without a download. The hint gives the frame or slide count, the file count and an estimated byte size, with `about`. The frame count of the `frames` hint comes from [Number of frames](#number-of-frames).

| Image | Estimate | Source |
|---|---|---|
| One frame on a contact sheet | 1 byte for each 4 pixels of its cell (`PIXELS_PER_BYTE` in `domain/frames.py`). The cell is 320 pixels wide, with the aspect ratio of the video: 320 x 568 for 9:16, thus 45440 bytes. | The size of the video item in the post data. A size that is not known gives 9:16. The `--at` hint of `frames` uses the size of the video file. |
| One slide on a contact sheet | 44000 bytes (`BYTES_PER_SLIDE` in `domain/slides.py`). The cell is always 320 x 400. | The number of items. |

The estimate is rounded up to a multiple of 10000.

**Accuracy.** The real size of a sheet is from 0.25 to 1.25 times the estimate, thus from -75 % to +25 %. The estimate is near the upper end of the measured sizes, because an estimate that is too low costs the agent more than it planned. The content of the pictures decides most of the size, and the post data does not give it. Thus the range is wide, and the hint says `about`.
`youtube-axi` uses the same method: a constant for each pixel, near the upper end of its measurements, and a stated tolerance (0.4 to 1.25 times the estimate).
`test_cost.py` tests the range on the measured sheets of the table below.

**Real size.** After `slides` or `frames`, the contact sheets are in the cache. The sheet files are the record of the real size. Then the image hint of `post` gives the sum of their sizes, without `about`, for example `on 1 contact sheet, 309126 bytes`. The sheets of the hint are `media/sheet-slides-<n>.jpg` for `slides`, and `media/sheet-frames-1-count<frames>-<n>.jpg` for `frames` (the sheets of the command without flags, with the frame count of the hint). `slides` uses its sheets in the cache again. `frames` makes its sheet again from the frames in the cache, with the same bytes. When a sheet of the hint is not in the cache, the hint gives the estimate. `cache clear` removes the record with the sheets. A separate record file would only repeat the size of a file that is in the cache.

**Sheet names.** The name of a scene sheet includes the frame count. The hint gives an estimate until the sheet is in the cache. If a change to the frame rule selects different moments for the same count, change the name too. This keeps the hint from using the size of a different sheet.

### Measured sheet sizes

The measurements are from 2026-11-13, offline, with the cached media of 9 Reels and 3 carousels. No request was made (`downloaded: 0` in each run).

The test uses each command in the hint without flags.

| Command | Count | Video | Estimate | Result | Result / estimate |
|---|---|---|---|---|---|
| `frames FX_Post_026` | 12 | 1080x1920 | 550000 | 247435 | 0.45 |
| `frames FX_Post_056` | 4 | 1080x1920 | 190000 | 64031 | 0.34 |
| `frames FX_Post_002` | 12 | 1440x2560 | 550000 | 273447 | 0.50 |
| `frames FX_Post_055` | 12 | 1080x1920 | 550000 | 398878 | 0.73 |
| `frames FX_Post_019` | 9 | 1080x1920 | 410000 | 333281 | 0.81 |
| `slides FX_Post_054` | 9 | - | 400000 | 309126 | 0.77 |
| `slides FX_Post_053` | 15 | - | 660000 | 620389 | 0.94 |

The earlier estimate (39000 bytes for each frame, 27000 bytes for each slide) gave 470000 for each Reel of 12 frames, and was 19 % and 34 % too low for the two carousels.

- Frames: 58 different sheets of 9 Reels (`FX_Post_026`, `FX_Post_056`, `FX_Post_002`, `FX_Post_055`, `FX_Post_019`, `FX_Post_003`, `FX_Post_018`, `FX_Post_021`, `FX_Post_001`): `--max` 1, 4, 8, 12 and 20, and `--at` 0:03 and 0:12. All videos are 9:16. For the 49 sheets of 2 frames or more, a sheet costs from 13000 to 57000 bytes for each frame. For these 49 sheets of 2 frames or more, the real size is from 0.29 to 1.24 times the estimate, and the median is 0.66.
- The largest ratio is 1.24: the `--at` sheets of `FX_Post_021`, a 720x1280 video, cost 53500 and 56800 bytes for each frame.
- A sheet of 1 frame can be smaller than 0.25 times the estimate (0.16 for a dark frame of `FX_Post_002`). The command writes 1 frame only for a video shorter than 3 s, and a size below the range costs the agent nothing.
- Slides: 3 carousels. `FX_Post_017` (7 slides) is 185195 bytes, 0.60 times the estimate of 310000. For each slide, a sheet costs from 26500 to 41400 bytes.
- The bit rate of the video does not predict the size of the sheet: `FX_Post_021` has the lowest bit rate of the 9 Reels and the largest sheets. Thus the estimate uses only the cell size.

The `slides` hint of a carousel also gives the planned time, for example `in about 25 s` for 7 slides. The progress line of `slides` gives the same time.
The time counts only the images that `slides` gets: the images of each sheet that is not in the cache, and of these only the images that are not in the cache. `sheet_images` in `application/cost.py` gives this number to the hint and to `slides`. When each image of the hint is in the cache, for example after `slides`, the hint gives no time, and `slides` writes no progress line: `to see 7 slides on 1 contact sheet, 185195 bytes`. `duration` in `domain/slides.py` gives both: 4 s (`PAUSE`) for each image request after the first request of the command, and 0.1 s (`SECONDS_PER_SLIDE`) of transfer for each image, rounded up to a whole second, with a minimum of 1 s. The hint counts no pause before the first image, because after `post` the post data is in the cache. It agrees with the measurements of [access-path.md](../explanation/access-path.md#pauses): 9 slides took 32.8 s (about 33 s), and 15 slides took 57.3 s (about 58 s).
A frame of a 9:16 video costs more than a 4:5 slide, because its cell is 320 x 568 pixels.

## `transcribe`

Makes a transcript of a video on this machine. It runs the transcription program of [transcription.md](../explanation/transcription.md).
It downloads the video to the cache, makes a temporary audio file, and keeps only the segments in the cache.
It never sends audio to a network service.

```
instagram-axi transcribe <post> [--item <n>] [--language <code>] [--full]
```

| Flag | Default | Meaning |
|---|---|---|
| `--item <n>` | the first video item with an audio stream | Select the video item of a carousel |
| `--language <code>` | detected | Give the language of the speech, for example `en` |
| `--full` | off | Show the complete transcript |

An invented example based on a run on 2026-11-13 (`FX_Post_003`, a Reel of 1:30), cut to 4 of 17 segments:

```
transcript: "17 segments in item 1, made on this machine in 20 s"
size: 1018 chars
segments[17]{start,end,text}:
  "0:01","0:04",Our harbor wakes up. A bell starts to ring.
  "0:04","0:09","Small boats move past a row of blue houses and under a wooden bridge,"
  "0:10","0:13",each with a little flag and a lamp to guide it back to port.
  "0:14","0:16",Our teams are rowing as one.
  ...
help[2]:
  - "Run `instagram-axi find FX_Post_003 <term>` to find a word in the caption, the comments and the transcript"
  - "If you can read images, run `instagram-axi frames FX_Post_003 --at 0:01` to see the frames near 0:01"
```

- The transcript line gives the number of segments, the item, and the time of the audio extraction and the program. The time does not include the video download.
- A second call reads the cache. It gives `17 segments in item 1, from the cache`, and runs no program.
- `size` gives the total size: the characters of all segments. Without `--full`, the command shows whole segments to a maximum of 6000 characters. It then gives `<total> chars and <shown> shown` and the `--full` hint first.
- The cache keeps `start`, `end` and `text` of each segment in `transcript-<n>.json`. `find` searches it. The program gives each `text` with a space at the start. The command removes the spaces at the ends, and leaves out a segment without text and a false segment of sound without speech (see [No speech](#no-speech)).
- The cache file keeps `language`, the value of `--language` or null. A call with a different `--language` value makes the transcript again and replaces the file. Thus the cache keeps one transcript for each item, and `find` searches that transcript.
- The command deletes the audio file and the output file of the program after the run, also after a failure.
- The `frames` hint names the start of the first segment, and `--item <n>` for a carousel.
- The `frames` hint of an empty state for a single video gives the number of frames and the byte size, as the hint of `post` does. See [Number of frames](#number-of-frames).
- Speed: the live run took 20 s for 1:30 of audio, about 13 s for each minute, on the CPU. See [transcription.md](../explanation/transcription.md#live-run). One progress line goes to stderr.
- The command gives the program no prompt, also for a post with a caption. A prompt made from the caption corrected names, but it added words that are not in the speech. Thus a transcribed name can be incorrect, for example `Loom` for `Luma`, and a transcript can have no punctuation. See [transcription.md](../explanation/transcription.md#names-and-an-initial-prompt).

### Empty states

Each empty state has exit code 0. Only the no-speech state keeps a file in the cache. The other states have no `size` and no `segments` table.

| State | `transcript` line | Hint |
|---|---|---|
| No speech found | `0 segments in item 1 (no speech found in the audio)` | `frames` |
| A carousel where no video item has an audio stream | `0 segments (the 3 video items have no audio stream)` | `frames --item 3` |
| A single video without an audio stream | `0 segments (the video has no audio stream)` | `frames` |
| `--item` of a carousel video without an audio stream | `0 segments (item 3 has no audio stream)` | `frames --item 3` |
| `--item` of an image | `0 segments (item 1 is an image)` | `slides --item 1` |
| A post without a video | `0 segments (the post has no video)` | `slides` |

- The post data gives the audio state of each video item. When it gives no audio stream, the command downloads nothing.
- When the post data gives an audio stream and the video file has none, `ffmpeg` finds no audio stream. The command gives the same empty state after the download, and keeps no transcript.
- The voice activity filter can keep a short noise as speech. See [No speech](#no-speech).

### No speech

For sound without speech, the program can write a short known phrase, for example `You` or `I`. The command leaves out such a false segment. When no segment stays, the result is the no-speech state.

- A segment is false when both conditions are true: its text is a known false phrase, and its `avg_logprob` is below -0.5. [transcription.md](../explanation/transcription.md#no-speech) gives the phrases, the measured values and the reason.
- A short true utterance that is not a known phrase, for example `Yes.`, always stays. A known phrase that the model is sure of, for example a clear `Thank you.`, also stays.
- The clip `FX_Post_056` (0:06, music, no speech) gives `You` without the no-speech rule. With the rule it gives `transcript: 0 segments in item 1 (no speech found in the audio)`.
- The cache keeps the no-speech result, so a second call runs no program. `find` then searches no transcript text of the item, and `frames` shows no `text` column for the item. `post` gives `transcript: 0 segments (no speech found in the audio)`.

The video items of `FX_Post_017` have no audio stream. The post data shows it, so the command downloads nothing:

```
transcript: 0 segments (the 3 video items have no audio stream)
help[1]:
  - "If you can read images, run `instagram-axi frames FX_Post_017 --item 3` to see frames of video item 3"
```

### Usage errors

| Problem | Message |
|---|---|
| An item out of range | `--item 9 is out of range; the post has 7 items` |
| An invalid or absent `--item` value | `--item needs a whole number from 1` |
| An invalid or absent `--language` value | `--language needs a language code of 2 or 3 letters, for example en` |

The command accepts `--language EN` and uses `en`. A code of 2 or 3 letters that the program does not know is a failed program (see below).

### Errors

An absent transcription program gives this output with exit code 1:

```
error: whisper-ctranslate2 is not on PATH
help[2]:
  - "Install it: `uv tool install whisper-ctranslate2`"
  - Run `instagram-axi doctor` to examine the external programs
```

- An absent `ffmpeg` gives `error: ffmpeg is not on PATH` and the hint `Install ffmpeg: brew install ffmpeg. Without Homebrew, use the package manager of the operating system.`, then the `doctor` hint.
- The command downloads the video before it runs the programs. Thus an absent program gives the error after the download, and the video stays in the cache.
- A failed program gives `error: the transcription failed: <cause>` with exit code 1 and the `doctor` hint. The cause is the last line of the program message, a maximum of 200 characters, for example `RuntimeError: CUDA out of memory`. The command does not retry.
- A program that stops after 3600 s gives the cause `the program did not finish in 3600 s`. A program that writes no JSON object gives `the program wrote no JSON transcript`.
- A failed video download uses the [Errors](#common-errors) table.

## `profile`

Shows the name, the handle, the verified state, the counts and the 6 recent posts of one account.
Without a login, Instagram gives no biography and no links. The command reports them as absent signals.
The command does not read stories or highlights. It does not page through a profile.

```
instagram-axi profile <handle>
```

The command has no flag except `--help`.

```
profile:
  handle: fx_map
  name: Map Society
  verified: true
  followers: 268149093
  posts: 32163
  biography: none (a login is necessary)
  links: none (a login is necessary)
recent: 6 of 32163 posts (6 is the limit)
posts[6]{shortcode,type,posted,likes}:
  FX_Post_063,carousel,2026-11-13,3937
  FX_Post_057,video,2026-11-12,4091
  FX_Post_037,video,2026-11-12,22820
  FX_Post_036,video,2026-11-11,hidden
  FX_Post_024,video,2026-11-11,19279
  FX_Post_025,image,2026-11-11,15795
help[1]:
  - Run `instagram-axi post FX_Post_063` to see the type and the signals of the newest post
```

- The command makes one request, for the profile page that Instagram embeds.
- `recent` gives the number of posts shown and the post count. 6 is a hard limit. The output gives no hint for more posts.
- `type` is `image`, `carousel` or `video`. The profile data does not mark a Reel.
- `posted` is the date of the post in UTC.
- `likes` is `hidden` when the creator hides the like count (`like_and_view_counts_disabled`). The page then gives 0. `likes` is `unknown` when the page gives no count.
- The `post` hint names the newest recent post by its time. The page can show a pinned post first.
- `name`, `followers` and `posts` are `unknown` when the page does not give them.
- The cache keeps the profile in `<cache>/@<handle>/profile.json`. A second call makes no request. The file contains no URL. The home view does not count a profile as a post.
- An unknown handle and a failed request write no file.
- The command never runs `instaloader`.

### Empty states

A private account gives this output with exit code 0:

```
profile:
  handle: <handle>
  ...
recent: 0 (the account is private)
posts[0]:
```

An account without posts gives `recent: 0 of 0 posts (the account has no posts)` and `posts[0]:`.
No recorded run shows a private account or an unknown handle. The fixtures in `tests/fixtures/profiles/` are constructed with the same structure as the `fx_map` fixture. They are not constructed runs.
The command reports a private account when the page gives `is_private: true`, or when it gives a post count above 0 and no recent posts. A live private account can correct this rule.

### Errors

An unknown handle gives this output with exit code 1:

```
error: no account has the handle 'fx_map_not_real'
help[1]:
  - Run `instagram-axi doctor` if you think that this result is incorrect
```

HTTP 404 or the error page of Instagram gives this error. A failed request writes no file to the cache.

The other failures use these messages, with exit code 1 and the `doctor` hint:

| Case | Message |
|---|---|
| HTTP 429 | `Instagram limits the requests from this host; wait one hour` |
| No response, for example no network | `cannot reach Instagram`, with the sandbox hint first |
| A different HTTP status, or a page without profile data, for example the login page | `cannot get the data of this profile` |

## `doctor`

Reports the external programs, the transcription model, one request to Instagram, the cookie mode and the cache directory.
This is the one command that names the external programs and their versions. The errors of other commands refer to `doctor`.
`doctor` does not install or update a program. It does not read cookies, and it does not contact Instagram with a login.

```
instagram-axi doctor
```

The command compares the version of each program with the minimum version in [access-path.md](../explanation/access-path.md#programs).

| Program | Purpose | Minimum version | Source of the version |
|---|---|---|---|
| `yt-dlp` | downloader | 2026.10.26 | `yt-dlp --version` |
| `curl_cffi` | browser impersonation | 0.17.0 | The line `Optional libraries` of `yt-dlp --ignore-config -v` |
| `ffmpeg` | frame cutter | 9.0.2 | `ffmpeg -version` |
| `whisper-ctranslate2` | transcription program | none | The line `Version:` of the package data (`*.dist-info/METADATA`) in the environment of the program |

The state of a program is one of these values:

| State | Meaning |
|---|---|
| `correct` | The program is present, and its version is the minimum version or newer. |
| `present` | The program is present, and it has no minimum version. |
| `absent` | The program is not on `PATH`, or it cannot start. |
| `too old` | The version is older than the minimum version. |
| `unknown version` | The program is present, but its output gives no version. |

`doctor` runs no program for `whisper-ctranslate2`. It finds the program on `PATH`, resolves the link, and reads the package data in `<prefix>/lib/python*/site-packages/`. This rule covers `uv tool`, `pipx`, a virtual environment and `pip install --user`. A program without package data, for example a system package, gives the version `-` and the state `present`. [transcription.md](../explanation/transcription.md#version-and-model-in-doctor) gives the decision.

`model` reports the model `large-v3-turbo` of `transcribe` in the local model cache, without a network request:

| Field | Value |
|---|---|
| `name` | `large-v3-turbo` |
| `state` | `present` when the hub cache of Hugging Face has the model file, else `absent` |
| `download` | Only for `absent`: `1.6 GB at the first transcribe`. The first `transcribe` downloads the model. |

- The hub cache is `$HF_HUB_CACHE`, else `$HUGGINGFACE_HUB_CACHE`, else `$HF_HOME/hub`. `HF_HOME` is `$XDG_CACHE_HOME/huggingface`, or `~/.cache/huggingface`. These are the rules of `huggingface_hub`.
- An absent model is not a problem. It gives no action, and `problems` does not change.
- The size is a constant: the files of the model at revision `0a363e9`, measured on 2026-11-13. A new revision can change it.

The reachability check sends one metadata request without a login for the example shortcode `FX_Post_001`. The value of `reachability` is one of these values:

| Value | Meaning |
|---|---|
| `correct` | The downloader got the data of the post. |
| `login is necessary` | Instagram refused the request without a login. This is an access state, not a failure of the tool. |
| `rate limit` | Instagram limits the requests of this host. |
| `network failure` | The request failed, or it did not complete in 120 s. A message that the [table](#downloader-failures) does not know is also a network failure. |
| `not checked` | The downloader is absent, too old, or gives no version. The downloader is the problem. `doctor` makes no request. |

- The request is the post data request of `post`, through the same downloader adapter. It writes no file to the cache.
- The example shortcode can give no data. The check treats it as a public post. Thus `Instagram gave no data for this post without a login` and `this post is from a private account` from the [table](#downloader-failures) are also `login is necessary`. The source of the downloader gives an empty media response when Instagram gives no media and no reason.
- `rate limit` has the action `Instagram limits the requests from this host. Wait one hour before the next command.`

`cookie_mode` is `off` when the [cookie mode](#cookie-mode) is off. When it is on, `cookie_mode` has these fields:

| Field | Value |
|---|---|
| `state` | `on` |
| `browser` | The selection, from the setting file |
| `requests` | The cookie requests of the last 24 hours and the maximum, for example `3 of 20 in the last 24 hours` |
| `refusal` | `none`, or the end of the refusal time and its cause, for example `until 2026-11-14 19:25 UTC, after a rate limit` |

- `doctor` reads the setting file and the record file. It reads no cookie, and its reachability request has no cookie.
- `doctor` makes no request with cookies, also not for a removed answer. An agent runs `doctor` freely, and a cookie request there spends the daily maximum of the account for a diagnosis. The command that gave the removed answer makes the one deciding request for that post itself.
- A setting file that is not valid gives `cookie_mode` with `cause: the setting file is not valid: <cause>`, and one action. A record file that is not valid gives `refusal: unknown (the record file is not valid)`, and one action.
- A running refusal time is not a problem of the host. It gives no action.

```
cookie_mode:
  state: on
  browser: firefox
  requests: 1 of 20 in the last 24 hours
  refusal: none
```

The cache check makes the cache directory if it does not exist, writes one test file, and removes it. `cache.state` is `writable` or `not writable`.

Each problem has one action. `problems` is the number of actions, and it is the last line.
Each result has exit code 0, because the examination completed. Progress goes to stderr.

```
programs[4]{program,purpose,version,minimum,state}:
  yt-dlp,downloader,2026.10.26,2026.10.26,correct
  curl_cffi,browser impersonation,0.17.0,0.17.0,correct
  ffmpeg,frame cutter,9.0.2,9.0.2,correct
  whisper-ctranslate2,transcription program,0.5.9,none,present
model:
  name: large-v3-turbo
  state: present
reachability: correct
cookie_mode: off
cache:
  directory: ~/.cache/instagram-axi
  state: writable
help[2]:
  - Run `instagram-axi post <post>` to see the type and the signals of a post
  - Run `instagram-axi --help` to see the commands
problems: 0
```

An absent transcription program and a refusal by Instagram give this output with exit code 0:

```
programs[4]{program,purpose,version,minimum,state}:
  yt-dlp,downloader,2026.10.26,2026.10.26,correct
  curl_cffi,browser impersonation,0.17.0,0.17.0,correct
  ffmpeg,frame cutter,9.0.2,9.0.2,correct
  whisper-ctranslate2,transcription program,none,none,absent
model:
  name: large-v3-turbo
  state: absent
  download: 1.6 GB at the first transcribe
reachability: login is necessary
cookie_mode: off
cache:
  directory: ~/.cache/instagram-axi
  state: writable
actions[2]:
  - "Install the transcription program: `uv tool install whisper-ctranslate2`. Only transcribe needs it."
  - "Instagram refused a public post without a login. Wait one hour, or use a different network."
help[1]:
  - Run `instagram-axi doctor` again after each action
problems: 2
```

A sandbox without network access and with a read-only file system gives this output with exit code 0:

```
programs[4]{program,purpose,version,minimum,state}:
  yt-dlp,downloader,2026.10.26,2026.10.26,correct
  curl_cffi,browser impersonation,0.17.0,0.17.0,correct
  ffmpeg,frame cutter,9.0.2,9.0.2,correct
  whisper-ctranslate2,transcription program,0.5.9,none,present
model:
  name: large-v3-turbo
  state: present
reachability: network failure
cookie_mode: off
cache:
  directory: ~/.cache/instagram-axi
  state: not writable
actions[2]:
  - Examine the network connection of this host. A sandbox without network access is a possible cause. Permit network access for instagram-axi.
  - "Permit writes to the cache directory, or set `XDG_CACHE_HOME=<writable directory>` for each command."
help[1]:
  - Run `instagram-axi doctor` again after each action
problems: 2
```

- A program that is absent or too old has one action. The action gives the Homebrew command and an alternative for a host without Homebrew.
- `version` is `-` when the program or its package data gives no version, and `none` when the program is absent.
- An absent `curl_cffi` has the action to install the Homebrew formula of `yt-dlp`, which contains it. When `yt-dlp` is absent, `curl_cffi` is also absent, and each has one action.
- A program with the state `present` is not a problem.
- `yt-dlp -v` without a URL gives exit code 2. `doctor` reads the line `Optional libraries` from its stderr.

## `cache`

Shows the cache directory, the number of posts and profiles, and the size in bytes. `media_bytes` gives the size of the images and videos apart.
The command does not contact the network.

```
instagram-axi cache
instagram-axi cache clear [<post>]
```

```
cache: ~/.cache/instagram-axi
posts: 2
profiles: 1
bytes: 11402000
media_bytes: 11265000
help[1]:
  - Run `instagram-axi cache clear` to remove the cache, or `instagram-axi cache clear <post>` to remove one post
```

- A post directory has the shortcode as its name. A profile directory has `@` and the handle as its name, for example `@fx_map`. It is not a post.
- `bytes` includes `media_bytes`.
- `media_bytes` is the size of each file below `media/`, and of each file that is not JSON. The other files are text, for example `info.json`, `embed.json`, `transcript-<n>.json` and `profile.json`.
- Only the post and profile directories count. A different file or directory in the cache directory does not count. A symbolic link is not an entry, and the command does not follow it. A symbolic link below an entry does not count.
- The `cache clear` hint shows only when the cache has an entry.

### Empty states

An empty or absent cache gives this output with exit code 0:

```
cache: ~/.cache/instagram-axi
posts: 0
profiles: 0
bytes: 0
media_bytes: 0
```

### Errors

```
error: "cannot read the cache: permission denied"
help[1]:
  - Run `instagram-axi doctor` to examine the cache directory
```


## `cache clear`

Removes all entries, or the entries of one post with `<post>`. It reports what it removed.
The command removes only files below the cache directory. It does not contact the network.

- The command removes only the post and profile directories that `cache` counts. A different file or directory in the cache directory stays.
- The command does not follow a symbolic link. It removes a symbolic link below an entry as a link, and the target stays. A symbolic link in the cache directory is not an entry, and it stays.
- `<post>` removes only `<cache>/<shortcode>/`. The command does not remove a profile by name.

```
cleared: ~/.cache/instagram-axi
posts: 2
profiles: 1
bytes: 11402000
```

One post:

```
cleared: ~/.cache/instagram-axi/FX_Post_001
posts: 1
profiles: 0
bytes: 11160000
```

### Empty states

A second call is a no-op with exit code 0:

```
cleared: 0 bytes (the cache is already empty)
```

A post that is not in the cache gives `cleared: 0 bytes (FX_Post_001 is not in the cache)` with exit code 0.

### Errors

```
error: "cannot remove the cache: permission denied"
help[1]:
  - Run `instagram-axi doctor` to examine the cache directory
```

A cache that cannot be read also gives `cannot remove the cache: <cause>`.
When a directory cannot be removed, the files that were already removed stay removed. Run `instagram-axi cache` to see the cache that stays.

An invalid `<post>` is a usage error with exit code 2.

## `setup hooks`

Installs a session hook for Claude Code, Codex and OpenCode. Only this command installs a hook. No other command, `scripts/install` included, changes the harness settings.
```
instagram-axi setup hooks [--uninstall]
```

| Flag | Detail |
|---|---|
| `--uninstall` | Remove only the managed hook from each harness |

The hook runs `instagram-axi`, the [home view](#home-view). Each new session of the harness shows the tool path, the description, the commands, the newest posts in the cache and the hints. The hook makes no request to Instagram.
`setup hooks --uninstall` removes the hook. See [Removal](#removal).

| Harness | Configuration directory | File |
|---|---|---|
| Claude Code | `~/.claude` | `~/.claude/settings.json`, a `SessionStart` hook |
| Codex | `~/.codex` | `~/.codex/hooks.json`, a `SessionStart` hook |
| OpenCode | `~/.config/opencode` | `~/.config/opencode/plugins/axi-instagram-axi.js`, a plugin that adds the home view to the system context |

The hook command is `instagram-axi` when that name on `PATH` is the binary that runs the setup.
In other conditions, the hook command is the absolute path of the binary.

The managed hook is the hook whose command is exactly one word: `instagram-axi`, or a path that ends in `/instagram-axi`.
A different command is a hook of the user, also when it contains the text `instagram-axi`, for example `echo instagram-axi`.
The setup does not change a hook of the user.

- The setup writes a file only when the configuration directory of the harness exists. It does not make the configuration directory.
  For a harness without its directory, the status is `not installed`. This is not an error.
- A repeated setup with the same path changes no file. The status is `unchanged`.
- When the binary moves, the setup writes the new path into the hook. The status is `repaired`.
- The setup keeps all other settings and hooks.
- A file that the setup writes again keeps its mode. For example, a file with mode 600 keeps mode 600.
  A new file gets mode 600.
- The setup does not write through a symbolic link. A link shows that a different tool, for example a dotfiles repository, manages the file.
  The status is `symlink`. The link and the file that it points to do not change. `manual` gives the text to add by hand.
- A file that is not valid JSON has the status `invalid`. A plugin file that `instagram-axi` did not write has the status `foreign`. The setup does not change these files.
- When a file has the status `symlink`, `invalid` or `foreign`, the exit code is 1. The other files are written.

Codex enables hooks by default. The setup does not change `~/.codex/config.toml`.

When the setup cannot read or write a harness file, for example because `~/.claude` is a file, the error is `cannot write the harness files: <cause>` with exit code 1. The help line is `Add the manual text or correct the file, then run \`instagram-axi setup hooks\` again`.

```
command: instagram-axi
hooks[3]{harness,path,status}:
  claude,~/.claude/settings.json,installed
  codex,~/.codex/hooks.json,installed
  opencode,~/.config/opencode/plugins/axi-instagram-axi.js,not installed
note: a new session of each harness shows the output of the hook
help[1]:
  - Run `instagram-axi` to see the output of the hook
```

A symbolic link gives this output with exit code 1:

```
error: 1 of 3 files were not written
command: instagram-axi
hooks[3]{harness,path,status}:
  claude,~/.claude/settings.json,symlink
  codex,~/.codex/hooks.json,unchanged
  opencode,~/.config/opencode/plugins/axi-instagram-axi.js,unchanged
manual[1]{path,add}:
  ~/.claude/settings.json,"{\"hooks\": {\"SessionStart\": [{\"matcher\": \"\", \"hooks\": [{\"type\": \"command\", \"command\": \"instagram-axi\", \"timeout\": 10}]}]}}"
help[1]:
  - Add the manual text or correct the file, then run `instagram-axi setup hooks` again
```

### Removal

`setup hooks --uninstall` removes the managed hook from each harness. It does not change a hook of the user or a different setting.
The removal is a flag of `setup hooks`, because it acts on the same files and the same hook.

- In a settings file, the removal deletes each managed hook.
  It also deletes a `SessionStart` group, the `SessionStart` list and the `hooks` object when the removal makes them empty.
  Thus, when the setup was the only change, the settings are the same as before the setup.
  The file has the JSON format of the setup: an indent of 2 spaces.
- A settings file that has no other content after the removal is deleted, because the setup made it.
- The removal deletes the plugin file that `instagram-axi` wrote. It does not delete the `plugins` directory.
- A file without the managed hook has the status `absent`, and does not change. The status of a removed hook is `removed`.
- For a harness without its configuration directory, the status is `not installed`.
- The removal does not write through a symbolic link. The status is `symlink` only when the file has the managed hook.
  `manual` gives the text to remove by hand. For the plugin, `manual` is `the whole file`.
- `invalid` and `foreign` have the same meaning as for the setup. These files do not change.
- When a file has the status `symlink`, `invalid` or `foreign`, the exit code is 1. The other files change.

```
hooks[3]{harness,path,status}:
  claude,~/.claude/settings.json,removed
  codex,~/.codex/hooks.json,removed
  opencode,~/.config/opencode/plugins/axi-instagram-axi.js,not installed
help[1]:
  - Run `instagram-axi setup hooks` to install the hook again
```

A symbolic link gives this output with exit code 1:

```
error: 1 of 3 files were not changed
hooks[3]{harness,path,status}:
  claude,~/.claude/settings.json,symlink
  codex,~/.codex/hooks.json,removed
  opencode,~/.config/opencode/plugins/axi-instagram-axi.js,absent
manual[1]{path,remove}:
  ~/.claude/settings.json,"[{\"type\": \"command\", \"command\": \"instagram-axi\", \"timeout\": 10}]"
help[1]:
  - Remove the manual text or correct the file, then run `instagram-axi setup hooks --uninstall` again
```

## Common errors

```
error: cannot get the data of this post
help[1]:
  - Run `instagram-axi doctor` if you think that this result is incorrect
```

An error message gives the cause in terms of the post or the command.
It does not show the output of an external program, and it does not name an external program.
The exceptions are the install errors of `transcribe` and `doctor`. The user must know which program to install.

The login state, the removed answer and the stops of the cookie mode have an `access` line after the note. It tells whether a cookie was sent, and the state of the cookie mode at that moment:

| `access` | Meaning |
|---|---|
| `no cookie sent; the cookie mode is off` | The mode is off. No command sends a cookie. |
| `no cookie sent; the cookie mode is on, but refused the cookie request` | A refusal time runs, or the maximum for each day is reached. The note gives until when. |
| `a cookie was sent; the cookie mode is on` | The request with cookies stopped the mode. See [Limits and stops](#limits-and-stops). |
| `a cookie was sent; the cookie mode is on, and the login also gave no post` | The removed answer with cookies too. The answer is definite. |

The `access` line has the same shape in `post`, `text`, `find`, `slides`, `frames` and `transcribe`: these commands get the post data with the same use case.

A network failure has a first hint that tells what a sandbox must permit. The `doctor` hint is the second hint.

```
error: cannot reach Instagram
help[2]:
  - "If this session is in a sandbox, permit network access for `instagram-axi`; a sandbox without network access is a possible cause"
  - Run `instagram-axi doctor` if you think that this result is incorrect
```

### Downloader failures

All commands use one table to translate a failure of the downloader or of the embed request. Each failure has exit code 1. Each failure except the login state and the definite removed answer has the `doctor` hint.
The command uses the first row that agrees with the message. The downloader message is the last `ERROR:` line of its stderr.

| Case | Text in the message (any case) | Message |
|---|---|---|
| Rate limit | `HTTP Error 429`, `Too Many Requests`, `wait a few minutes`, `exceeded the rate-limit` | `Instagram limits the requests from this host; wait one hour` |
| Private account | `who follow this account` | `this post is from a private account` |
| Instagram limits the audience of the post | `available to everyone` | `this post needs a login` |
| Instagram asks for a login | `Restricted Video`, `login required`, `log in to`, `registered users` | `this post needs a login` |
| Removed, a nonexistent shortcode, or a post that needs a login | `empty media response`, `HTTP Error 404`, `not available` | `Instagram gave no data for this post without a login` |
| Network failure | `network failure`, `Unable to download`, `TransportError`, `Could not resolve host`, `name resolution`, `timed out` | `cannot reach Instagram` |
| The downloader cannot start | The program is not on PATH, or `--version` fails | `cannot start the post downloader` |
| The downloader is too old | `--version` gives a version older than 2026.10.26 | `the post downloader is older than version 2026.10.26` |
| The downloader cannot read the cookies of the selected browser | `failed to load cookies` | `cannot read the cookies of the selected browser` |
| A failed image download | An image request that is refused two times, or that gives no JPEG image | `cannot get the images of this post` |
| A failed video download | The downloader does not write the video | `cannot get the video of this post` |
| Other | | `cannot get the data of this post` |

- The login state gives `note: without the cookie mode, instagram-axi sends no cookies`. For the audience row, the note starts with `Instagram limits the audience of this post, for example by age or by region`.
- The login state gives two hints, not the `doctor` hint: first the `setup login` hint of the [cookie mode](#cookie-mode) with the account risk, then `No command of instagram-axi reads this post without a login`. It is a definite answer.
- With the cookie mode on, the login state leads to one request with cookies. [Limits and stops](#limits-and-stops) gives the errors of that request.
- The constructed audience fixture models an earlier run (`tests/fixtures/refusals/audience.json`, 2026-11-13): `This content isn't available to everyone: It can't be seen by certain audiences.` It contains `isn't available`, not `not available`, so the removed row does not agree with it.
- The rate-limit rows come first. The message of the login redirect, `The webpage request was redirected to the login page. You have exceeded the rate-limit for accessing posts anonymously`, also contains "login".
- The [probes](../explanation/access-path.md) found an audience refusal. The fixtures in `tests/fixtures/refusals/` contain the messages that the source of `yt-dlp` 2026.10.26 (`extractor/instagram.py`) gives for each case. They are not constructed runs, except `audience.json`.
- A removed post and a post that needs a login can both give `Instagram sent an empty media response`. The source gives this message when Instagram gives no media and no reason, and it tells the user to give cookies when the post is not visible without a login. Thus the removed row is not a definite answer. See [The removed answer](#the-removed-answer).
- The removed row gives a note with the cause: `an empty media response`, `HTTP 404` or `the answer 'not available'`. The note never contains the message of the downloader.

### Cache failures

When a command cannot write the cache, the error names the cache directory and the cause. The command does not write the cache to a different directory. The exit code is 1.
When a command cannot read a cache file, the error is `cannot read the cache: <cause>` with the `doctor` hint.

```
error: "cannot write the cache directory ~/.cache/instagram-axi: read-only file system"
help[2]:
  - "Run the command again with `XDG_CACHE_HOME=<writable directory>`, or permit writes to the cache directory"
  - Run `instagram-axi doctor` if you think that this result is incorrect
```

## Cookie mode

The account owner selects a browser profile with an active login. Cookie mode uses that login to read a post.
[access-path.md](../explanation/access-path.md#cookie-mode) gives the probe, the limits and their reasons.
[Turn the cookie mode on or off](../how-to/turn-the-cookie-mode-on-or-off.md) is the guide.

- Without the mode, no command sends a cookie. This is the default.
- The account owner turns on the mode one time with [`setup login`](#setup-login). After that, the tool uses the login by itself. An agent does not run `setup login`.
- `--cookies-from-browser <browser>[:<profile>]` gives the selection for one command. It replaces the setting for that command. The commands that read a post accept it: `post`, `text`, `find`, `slides`, `frames` and `transcribe`. The usage line does not show it, because only the account owner gives it. The flag table shows it.
- No environment variable starts the mode. The setting file holds the browser selection only, never a cookie.
- The tool never reads a cookie. It gives the selection to the downloader (`yt-dlp --cookies-from-browser`), and the downloader reads the cookies of the browser.

### The selection

`<browser>` is one of `brave`, `chrome`, `chromium`, `edge`, `firefox`, `opera`, `safari`, `vivaldi` and `whale`: the browsers of the downloader.
`<profile>` is a profile name or the path of the profile directory. The names agree with the option `--cookies-from-browser BROWSER[:PROFILE]` of `yt-dlp` and `gallery-dl`.

- Without a profile, `yt-dlp` 2026.10.26 searches all profiles of the browser and uses the cookie file that changed last. For Firefox on Linux, it searches `~/.config/mozilla/firefox`, `~/.mozilla/firefox`, the two Flatpak directories below `~/.var/app/org.mozilla.firefox/` and the Snap directory (`cookies.py`, `_firefox_browser_dirs`). Thus plain `firefox` also finds a Flatpak profile, but it can select a different profile.
- Give the path of the profile directory when the browser has more than one profile, for example `firefox:~/.var/app/org.mozilla.firefox/.mozilla/firefox/<name>.default-release`. A profile name, for example `firefox:<name>.default-release`, is also searched in each directory.
- `setup login` refuses a profile path that is not a directory. `--cookies-from-browser` does not examine the path; the downloader then gives `cannot read the cookies of the selected browser`.
- A keyring (`+`) and a container (`::`) are not supported.

### Requests with cookies

- Each command tries without cookies first. The tool sends cookies only for a post that gave `this post needs a login` or `Instagram gave no data for this post without a login` without cookies: the login row, the audience row and the removed row of the [table](#downloader-failures).
- After that answer, the command waits the planned pause of 4 seconds, then makes one post data request with cookies. It makes no second try.
- The embed page, the image requests to the CDN and `profile` never get a cookie. `doctor` makes no request with cookies.
- The cache keeps the post as each post. `access.json` records that a login was used. A later command reads the cache and makes no request.
- A video download runs the downloader on the post URL again. For a post with `access.json`, that one request gets the cookies, because the post needs the login. It does not try without cookies first: the cache already records the refusal. The new post data after a refused image request (see [Cache files](#cache-files)) follows the same rule.
- When the mode is off, a post with `access.json` gets no cookie. A video download then gives the login state.

| Command | Requests with cookies, post not in the cache | Post in the cache | Video in the cache |
|---|---|---|---|
| `post`, `text`, `find` | 1 | 0 | |
| `slides` | 1, and 1 more only after a refused image request | 0, or 1 after a refused image request | |
| `transcribe`, `frames` | 2: the post data and the video | 1: the video | 0 |
| Each command above, for a removed answer | 1: the deciding post data request. The command then stops with an error. | | |
| `profile`, `doctor`, `cache`, `setup` | 0 | 0 | |

A public post costs 0 requests with cookies. A post with a removed answer costs 1 for each command when the mode is on, because the cache keeps no error. See [The removed answer](#the-removed-answer).

### Limits and stops

| Rule | Value |
|---|---|
| Cookie requests in 24 hours | A maximum of 20. Each try counts, also a try that fails. |
| Refusal time after a stop | 24 hours. The tool sends no cookie in that time. |

A failed request with cookies stops the command with exit code 1, and the refusal time starts:

| Case | Text in the downloader message (any case) | Message |
|---|---|---|
| Rate limit | `HTTP Error 429`, `Too Many Requests`, `wait a few minutes`, `exceeded the rate-limit` | `Instagram limits the requests of the login` |
| Challenge or checkpoint | `challenge`, `checkpoint` | `Instagram asked the login of the browser for a check` |
| Login refusal with cookies | The warning `cookies are no longer valid`, or a login row of the [table](#downloader-failures) | `the login of the selected browser gave no access to this post` |

- Each stop has one hint: what the account owner does, and the end of the refusal time. A login refusal with cookies has the note `the session can be logged out or expired, or the account cannot see the post`.
- `failed to load cookies` (the downloader cannot read the cookies) is not a stop: no request went to Instagram. The message is `cannot read the cookies of the selected browser`, with the hint to correct the selection.
- A removed answer with cookies is the definite error `this post does not exist or was removed`. It is not a stop: it starts no refusal time. A login refusal with cookies, also the warning `cookies are no longer valid` before an empty media response, stays a stop.
- A different failure, for example a network failure, is the common error of the [table](#downloader-failures). It is not a stop.
- During a refusal time, and at the maximum, a post that needs a login gives `this post needs a login` with a note that says until when, and the hint `Run the command again after <time>`. A removed answer gives `Instagram gave no data for this post without a login`, with the same note after its cause, and the same hint before the `doctor` hint.

```
error: Instagram asked the login of the browser for a check
access: a cookie was sent; the cookie mode is on
help[1]:
  - Open Instagram in the selected browser and complete the check; the cookie mode refuses cookie requests until 2026-11-14 19:25 UTC
```

```
error: this post needs a login
note: "the cookie mode refuses cookie requests until 2026-11-14 19:25 UTC, after a challenge or a checkpoint"
access: "no cookie sent; the cookie mode is on, but refused the cookie request"
help[1]:
  - Run the command again after 2026-11-14 19:25 UTC
```

### The removed answer

Without a login, the removed row of the [table](#downloader-failures) is not a definite answer: the post was removed, or Instagram shows it only to a viewer with a login. [access-path.md](../explanation/access-path.md#the-removed-answer) gives the source text of each answer.

| Cookie mode | Request with cookies | Result |
|---|---|---|
| Off | None | `Instagram gave no data for this post without a login`, `access: no cookie sent; the cookie mode is off`, the `setup login` hint, then the `doctor` hint |
| On, refusal time or maximum | None | The same error, the note of the refusal, `access: "no cookie sent; the cookie mode is on, but refused the cookie request"`, the hint `Run the command again after <time>`, then the `doctor` hint |
| On | The post data | The post, with `access: login in use`. The cache keeps it with `access.json`. |
| On | The removed row again | `this post does not exist or was removed`, a note with the two answers, `access: "a cookie was sent; the cookie mode is on, and the login also gave no post"`, and one hint that names no command. No `doctor` hint: it is a definite answer. |
| On | A stop | The error of the stop. See [Limits and stops](#limits-and-stops). |

- The request with cookies is the request of `with_login`: the pause of 4 seconds, the count in the record before the request, the refusal time and the maximum for each day apply.
- A post that gave the login state without cookies and the removed row with cookies also gets the definite error. The note then starts with `without a login: a login refusal`.
- The `doctor` hint of the error that is not definite tells the agent to look for a refusal of all posts from the host. It is not the only next step: the cookie mode decides the answer, and only the account owner turns it on.
- The cache keeps no removed answer, definite or not. A second command for the same post makes the requests again. The record limits a loop: a maximum of 20 requests with cookies in 24 hours. The definite error tells the agent not to run a command for the post again.

### Files

| File | Content | Written by |
|---|---|---|
| `$XDG_CONFIG_HOME/instagram-axi/config.json`, else `~/.config/instagram-axi/config.json` | `{"cookies_from_browser": "<browser>[:<profile>]"}`, mode 600 | `setup login` only |
| `$XDG_STATE_HOME/instagram-axi/login.json`, else `~/.local/state/instagram-axi/login.json` | The time of each cookie request of the last 24 hours, the end of the refusal time and its cause | The commands that send cookies |
| `<cache>/<shortcode>/access.json` | `{"login": true}` | `post`, when it read the post with cookies |

- The record is state, not a cache. `cache clear` does not remove it, and a removed cache directory does not end a refusal time.
- A record file that is not valid stops each request with cookies: `cannot use the record of the cookie mode <file>: <cause>`. The tool sends no cookie without a valid record.
- A setting file that is not valid stops each command that reads a post: `cannot read the setting of the cookie mode <file>: <cause>`.
- The cache, the logs and the fixtures never keep a cookie.

## `setup login`

Turns on the cookie mode with the login of one browser, or turns it off. Only the account owner runs it. An agent does not run it.

```
instagram-axi setup login <browser>[:<profile>]
instagram-axi setup login --off
```

| Flag | Detail |
|---|---|
| `--off` | Turn off the cookie mode. No command sends a cookie. |

- The command writes the setting file. It does not read a cookie and makes no request.
- A repeated `setup login` replaces the selection. `--off` without a setting is a no-op and a success.
- No browser and no `--off`, or both, is a usage error. An unknown browser, an empty profile, a container and a profile path that is not a directory are usage errors.
- `setup login` does not end a refusal time.

```
cookie_mode: on
browser: "firefox:~/.var/app/org.mozilla.firefox/.mozilla/firefox/<name>.default-release"
setting: ~/.config/instagram-axi/config.json
limits: "cookies only for a post that needs a login; a maximum of 20 cookie requests in 24 hours; no cookie requests for 24 hours after a challenge, a login refusal with cookies or a rate limit"
note: the cookie mode uses the login of this browser for automated requests; Instagram can block the account
help[2]:
  - Run `instagram-axi doctor` to see the cookie mode
  - Run `instagram-axi setup login --off` to turn off the cookie mode
```

```
cookie_mode: off
setting: ~/.config/instagram-axi/config.json
help[1]:
  - Run `instagram-axi doctor` to see the cookie mode
```
