# instagram-axi

`instagram-axi` is an [AXI](https://github.com/kunchenguid/axi) command-line tool.
It lets an agent read an Instagram post: the caption, the comments, the images, and the frames of a video.

AXI is a standard for command-line tools that agents use.
The output is [TOON](https://toonformat.dev/), a compact text format.

**Version 0.1.0**

Run `instagram-axi` without a command to see the commands and the posts in the cache.

| Command | What it gives |
|---|---|
| `post` | The items, caption, creator and signals of one post |
| `text` | The complete caption, hashtags, mentions and loaded comments |
| `find` | Matches in the caption, comments and cached transcript |
| `slides` | A contact sheet of the slides or one full-size image |
| `frames` | A contact sheet of video frames at scene changes or near a time |
| `transcribe` | A transcript of a video made on your machine |
| `profile` | The name, verified state, counts and up to 6 recent posts |
| `doctor` | The state of the external programs, access without a login, cookie mode and cache |
| `cache` | The cache directory, counts and size |
| `cache clear` | Removal of one post or all entries from the cache |
| `setup hooks` | A session hook for Claude Code, Codex and OpenCode |
| `setup login` | A setting to turn cookie mode on or off |

**Start with [the tutorial](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/tutorials/read-a-carousel.md).**

## The idea

The tool applies the design of `youtube-axi` to Instagram.
It gives an agent a sequence of small steps:

1. **Orient.** Get the post type, the caption, the creator, and a list of the signals that this post has.
2. **Read.** Get the caption, the comments, and for a video the transcript.
3. **Zoom.** Find words in the text.
4. **Look.** Get image files: the slides of a carousel, or frames of a video.
5. **Stop.** Stop when the question of the user has an answer.

Instagram is different from YouTube in three ways:

- One post can contain many items, and the items can be images and videos together.
- A video has no captions, no chapters, and no storyboard.
- Access without a login is limited, and access with a login has a risk for the account.

## Install

### From PyPI

```bash
uv tool install instagram-axi
```

The tool needs Python 3.12 or later. [uv](https://docs.astral.sh/uv/) can supply Python.
You can also use `pipx install instagram-axi`. Use the same installer for each change.

| Installer | Upgrade | Uninstall |
|---|---|---|
| `uv` | `uv tool upgrade instagram-axi` | `uv tool uninstall instagram-axi` |
| `pipx` | `pipx upgrade instagram-axi` | `pipx uninstall instagram-axi` |

### From a checkout

The installer needs `git`, `uv` and Python 3.10 or later as `python3`.
`uv` supplies Python 3.14 for the tool.

```bash
git clone https://github.com/Alberto-Codes/instagram-axi.git
cd instagram-axi
scripts/install
```

`scripts/install` builds a wheel and installs it in its own `uv` tool environment.
It writes the launcher `~/.local/bin/instagram-axi`. Put `~/.local/bin` on `PATH`.
It links the skill directory `skills/instagram-axi` of the clone into `~/.claude/skills` when `~/.claude` exists, and into `~/.agents/skills` when `~/.agents` exists.
It replaces only a symbolic link. It does not change the harness settings.

- A second run of the same revision does nothing. It reports `already installed (no-op)`.
- After `git pull`, run `scripts/install` again to update.
- `scripts/install --uninstall` removes the tool and the skill links.
- `scripts/install --prefix <absolute path>` installs the tool below a different directory.

### External programs

Run `instagram-axi doctor` to check the programs on `PATH`.
One install command gives you both `yt-dlp` and its library `curl_cffi`.

| Program or library | Minimum version | Use | Install |
|---|---|---|---|
| `yt-dlp` | 2026.10.26 | Post data and videos | `uv tool install --upgrade "yt-dlp[default,curl-cffi]"` |
| `curl_cffi` | 0.17.0 | Browser impersonation in `yt-dlp` | Use the same command as for `yt-dlp` |
| `ffmpeg` | 9.0.2 | Images, frames and audio | `brew install ffmpeg` or use the package manager of your operating system |
| `whisper-ctranslate2` | None set | Only for `transcribe` | `uv tool install whisper-ctranslate2` |

### Operating systems

The [access tests](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/explanation/access-path.md) ran on Linux.
The CLI handles UTF-8 output and frame labels on Windows. See the [Windows tests](https://github.com/Alberto-Codes/instagram-axi/blob/main/tests/test_windows.py).

## Use with an agent

Use one of two paths. You need only one.

1. **Skill (recommended).** After a PyPI install, download [SKILL.md](https://github.com/Alberto-Codes/instagram-axi/blob/main/skills/instagram-axi/SKILL.md) into a directory named `instagram-axi`. Copy or link that directory to `~/.claude/skills/instagram-axi` or `~/.agents/skills/instagram-axi`. From a checkout, `scripts/install` links the skill for you. The agent loads the skill only when you give it an Instagram link or ask about a post. Thus the skill costs no tokens in other sessions.
2. **Session hook.** Run `instagram-axi setup hooks` once. Each new session of Claude Code, Codex and OpenCode then runs `instagram-axi`, the home view. Run `instagram-axi setup hooks --uninstall` to remove the hook. See [the command reference](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/reference/commands.md#setup-hooks).

The skill and the hook both need `instagram-axi` on `PATH`.
`scripts/generate-skill` writes the skill from the guidance that the CLI prints. Do not edit `SKILL.md` by hand.

## Documentation

The documentation follows [Diátaxis](https://diataxis.fr/) and is written in the style of ASD-STE100 Simplified Technical English.
Start at [docs/README.md](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/README.md).

| Document | Content |
|---|---|
| [docs/tutorials/read-a-carousel.md](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/tutorials/read-a-carousel.md) | Tutorial: read a carousel with `post`, `text` and `slides` |
| [docs/how-to/find-what-is-said-in-a-reel.md](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/how-to/find-what-is-said-in-a-reel.md) | Guide: get the transcript of a Reel and find a word |
| [docs/how-to/look-at-one-moment-of-a-reel.md](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/how-to/look-at-one-moment-of-a-reel.md) | Guide: see the frames of a Reel and the frames near one time |
| [docs/explanation/design.md](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/explanation/design.md) | Post types, access paths, signals, risk, and design decisions |
| [docs/explanation/development.md](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/explanation/development.md) | The toolchain, the gates, the architecture and the rules for each command change |
| [AGENTS.md](https://github.com/Alberto-Codes/instagram-axi/blob/main/AGENTS.md) | The instructions for an agent that changes the code |
| [docs/explanation/access-path.md](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/explanation/access-path.md) | The access path decision without a login, and the fixtures |
| [docs/explanation/transcription.md](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/explanation/transcription.md) | The decision on the local transcription program |
| [docs/explanation/stories-highlights.md](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/explanation/stories-highlights.md) | The decision to keep stories and highlights out of the first version |
| [docs/reference/commands.md](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/reference/commands.md) | The contract of each command: output, empty states, errors and exit codes |
| [docs/reference/signals.md](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/reference/signals.md) | The signals of a post and the source of each signal |
| [docs/reference/axi-conformance.md](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/reference/axi-conformance.md) | How each command obeys the AXI standard |
| [docs/reference/axi-standard/](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/reference/axi-standard/SKILL.md) | A pinned copy of the AXI standard |

## What the tool contacts

`instagram-axi` is not affiliated with Instagram or Meta, and they do not endorse it. The project uses no Instagram logo.

- **Data.** The tool reads the caption, available comments, slides, videos and profile data.
  It extracts frames and makes a transcript on your machine.
  It keeps the data, media files, contact sheets and transcript in the local cache.
- **Requests.** The tool reads embed pages from `www.instagram.com`. It gets images from the media servers that Instagram specifies.
  `yt-dlp` gets post data from Instagram and videos from its media servers.
  These servers include `cdninstagram.com` and `fbcdn.net`.
  The tool contacts no other server to read posts or profiles. It sends no data to the author.
  For local transcription, `whisper-ctranslate2` contacts Hugging Face to check or download the model. The audio stays on your machine.
- **No sign-in by default.** The tool uses no account and no browser cookies by default.
- **Cookie mode.** This mode is off by default. Only the account owner should [turn it on](https://github.com/Alberto-Codes/instagram-axi/blob/main/docs/how-to/turn-the-cookie-mode-on-or-off.md).
  If Instagram asks for a login or gives no post data, the tool waits 4 seconds.
  Then `yt-dlp` tries once with the Instagram cookies from the selected browser profile.
  For a post read with a login, `yt-dlp` also uses cookies to refresh the post data or download the video.
  The tool permits up to 20 requests with cookies in 24 hours. It counts each call to `yt-dlp` with cookies as one request.
  After a challenge, a checkpoint, a login refusal with cookies or a rate limit with cookies, it stops cookie requests for 24 hours.

  The terms of Instagram prohibit automated access without permission, with or without a login.
  Instagram can limit, check or permanently disable an account that a third-party tool uses.
  Use a secondary account. Keep your main account out of cookie mode.
  No evidence shows that 20 requests in 24 hours is safe.
- **Cache.** The default directory is `~/.cache/instagram-axi`.
  If `$XDG_CACHE_HOME` is an absolute path, the tool uses `$XDG_CACHE_HOME/instagram-axi`.
  Run `instagram-axi cache clear` to remove all entries. This does not reset the cookie limits.
- **Limits.** A change to Instagram can stop a command until a new release of `yt-dlp` fixes it.
  The tool cannot read stories, highlights, profile biographies or profile links. It can read only the comments that Instagram returns.
- **Your responsibility.** You are responsible for your use of the tool and the content.
  Follow the [Instagram Terms of Use](https://help.instagram.com/581066165581870) and the copyright law that applies to you.

## Licence

MIT. Refer to [LICENSE](https://github.com/Alberto-Codes/instagram-axi/blob/main/LICENSE).
