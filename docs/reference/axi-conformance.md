# AXI conformance

This document shows how `instagram-axi` obeys each principle of the AXI standard, for each command.
The standard is in [axi-standard/SKILL.md](axi-standard/SKILL.md). The command contract is in [commands.md](commands.md).

## States

| State | Meaning |
|---|---|
| operates | The skeleton or a command has the behavior now, and a test proves it. |
| n/a | The principle does not apply to this command. The table gives the reason. |

## Matrix

The columns are the principles of the standard. "Skeleton" is the home view, `--help`, `--version`, and the rejection of unknown flags and commands.

| Command | 1 TOON | 2 Schemas | 3 Truncation | 4 Aggregates | 5 Empty states | 6 Errors | 7 Ambient context | 8 Content first | 9 Disclosure | 10 Help |
|---|---|---|---|---|---|---|---|---|---|---|
| Skeleton | operates | operates | n/a | n/a | operates | operates | operates | operates | operates | operates |
| Home view, cache list | operates | operates | n/a | operates | operates | n/a | operates | operates | operates | operates |
| `post` | operates | operates | operates | operates | operates | operates | n/a | n/a | operates | operates |
| `text` | operates | operates | operates | operates | operates | operates | n/a | n/a | operates | operates |
| `find` | operates | operates | operates | operates | operates | operates | n/a | n/a | operates | operates |
| `slides` | operates | operates | n/a | operates | operates | operates | n/a | n/a | operates | operates |
| `frames` | operates | operates | operates | operates | operates | operates | n/a | n/a | operates | operates |
| `transcribe` | operates | operates | operates | operates | operates | operates | n/a | n/a | operates | operates |
| `profile` | operates | operates | operates | operates | operates | operates | n/a | n/a | operates | operates |
| `doctor` | operates | operates | n/a | operates | operates | operates | n/a | n/a | operates | operates |
| `cache` | operates | operates | n/a | operates | operates | operates | n/a | n/a | operates | operates |
| `cache clear` | operates | operates | n/a | operates | operates | operates | n/a | n/a | n/a | operates |
| `setup hooks` | operates | operates | n/a | n/a | n/a | operates | operates | n/a | operates | operates |
| `setup login` | operates | operates | n/a | n/a | n/a | operates | n/a | n/a | operates | operates |

## Principles

### 1. Token-efficient output

- **Skeleton, operates.** All output is TOON on stdout, errors included. One encoder, `adapters/toon.py`, writes it. Tests decode all output with the strict test-only decoder `tests/toon_decoder.py`.
- **`post`, `text`, `find`, `profile`, `doctor`, `transcribe`, `slides`, `frames`, `setup hooks`, `setup login`, the home view, `cache` and `cache clear`, operate.** They write only through `adapters/toon.py`. The tests decode their output with the strict decoder. `doctor`, `transcribe` and `slides` write a progress line on stderr. `slides` writes it only before an image request, with the planned pause of 4 s as the reason and the planned time.

### 2. Minimal default schemas

- **Skeleton, operates.** The help table has 2 fields, `{flag,detail}`.
- **`post`, `text`, `find` and the home view, operate.** `items`, `loaded`, `hits` and `posts` have 3 fields.
- **`profile`, operates.** `posts` has 4 fields.
- **`cache`, `cache clear`, operate.** They have no list. Each value is one field.
The table gives the fields of each list.

| Command | List | Fields |
|---|---|---|
| Home view | `posts` | `{shortcode,type,creator}` |
| `post`, `slides` | `items` | `{n,type,size}` |
| `text` | `loaded` | `{author,likes,text}` |
| `find` | `hits` | `{in,time,text}` |
| `slides`, `frames` | `files` | `{path,covers,bytes}` |
| `frames` | `moments` | `{time,reason,text}` |
| `transcribe` | `segments` | `{start,end,text}` |
| `profile` | `posts` | `{shortcode,type,posted,likes}` |
| `doctor` | `programs` | `{program,purpose,version,minimum,state}` |

`doctor` has 5 fields, because the user must see the version and the minimum version together. See the note on `--fields` below. `doctor` operates with this schema.

### 3. Content truncation

- **n/a for the skeleton, `slides`, `doctor`, `cache` and `cache clear`.** Their output has no long text field.
- **`post`, operates.** It cuts the caption at 500 characters between two words, and gives `caption_size` with `<total> chars and 500 shown`. It gives the `text` hint.
- **`text`, operates.** It shows the complete caption. It cuts each comment at 200 characters, gives the total size, and gives the `--full` hint only when it cuts a comment. `comments` gives `12 of 641 total`. Comments with equal text are one row of `repeated` with their count, for example `12,Ribbons`.
- **`find`, operates.** It shows 10 hits for each term, gives the true total and `(<shown> of <total> shown)`, and the `--limit` hint. A hit is one caption sentence, one comment, one group of comments with equal text (`12 comments`) or one transcript segment with a match. `matches` also gives the occurrences when they are more than the hits. Each hit shows a maximum of 50 characters on each side of the first match.
- **`frames`, operates.** It writes one frame for each 1.5 seconds of the video, a maximum of 12 by default, and gives the count of all changes in the `frames` line, for example `12 of 20 changes above 0.3`. A short video gives fewer frames, and the line gives the cause, for example `the video is 0:06`. The `--max` hint shows only when a larger `--max` writes more scene changes. It cuts the text of each moment at 120 characters.
- **`transcribe`, operates.** It shows whole segments to a maximum of 6000 characters, gives `size` with the total, and the `--full` hint only when it cuts.
- **`profile`, operates.** It shows 6 recent posts and gives `recent: 6 of <total> posts (6 is the limit)`. The limit is hard. See the note on profile limits below.

### 4. Pre-computed aggregates

- **`post`, operates.** One call gives all signals. They include the item counts by type, the caption size, and the hashtag and mention counts.
  They also include the exact counts, the loaded comments of the total (with the one text when all loaded comments have equal text), the audio, the transcript, the access state and the creator. The image hint gives the slide or frame count, the file count and an estimated byte size, from the post data only, with a stated accuracy (0.25 to 1.25 times the estimate). After `slides` or `frames`, it gives the real size of the sheets in the cache. The `slides` hint of a carousel also gives the planned time, but not when each image of the hint is in the cache. The frame count comes from the duration of the post data with the rule of `frames`, so the hint and the command agree.
- **`text`, `find`, operate.** `text` gives the loaded comments of `comment_count`, and the characters of the comments when it cuts one. `find` gives the matches for each term and the places that it searched.
- **`transcribe`, operates.** It gives the segments, the characters, the item and the time of the run, or `from the cache`. `post` gives the segments and the characters of a cached transcript.
- **`slides`, operates.** It gives the byte size of each file, the `covers` of each file and the `downloaded` total. The sheet line gives the image and cover counts.
- **`frames`, operates.** It gives the byte size of each file, the `covers` of each file and the `downloaded` total. A video from the cache gives `downloaded: 0 (the video is in the cache)`. The `frames` line gives the scene and gap counts, or the frame count for each `--at` time. `source` gives the size and the duration of the video.
- **`profile`, operates.** It gives the follower and post counts, and the number of posts shown.
- **`doctor`, operates.** It gives `problems: <n>` as the last line. `problems` is the number of actions.
- **`cache`, `cache clear`, operate.** `cache` gives the post count, the profile count, `bytes` and `media_bytes`. `cache clear` gives the counts and `bytes` of the removed entries.
- **The home view, operates.** It gives `cached`, the total number of posts in the cache.

### 5. Definitive empty states

- **Skeleton, operates.** The home view lists all 12 commands.
- **`post`, `text`, `find` and the home view, operate.** `post` gives an explicit zero and a cause for each absent signal. `text` gives `comments: 0 of 0 total (the post has no comments)` and `loaded[0]:`. `find` gives `matches: 0 for 'squid' in the caption and 12 comments (no transcript)` and `hits[0]:`. The home view gives `cached: 0` and `posts[0]:`.
- **`slides`, operates.** A post without an image gives `slides: 0 (Instagram gave no image for this post)` with exit code 0 and the `post` hint.
- **`transcribe`, operates.** No speech gives `transcript: 0 segments in item 1 (no speech found in the audio)`, also when the program gives only a known false phrase such as `You`. A carousel without an audio stream gives `0 segments (the 3 video items have no audio stream)`. An image item, a post without a video and a video file without an audio stream also have a cause. Each has exit code 0.
- **`frames`, operates.** A post without a video gives `frames: 0 (the post has no video)` with exit code 0 and the `slides` hint. An image item gives `frames: 0 (item 1 is an image)`, and a video without frames gives `frames: 0 (the video has no frames to cut)`.
- **`profile`, operates.** It gives `biography` and `links` as `none (a login is necessary)`. A private account gives `recent: 0 (the account is private)` and `posts[0]:` with exit code 0. The private fixture is constructed, not a recorded run.
- **`cache`, `cache clear`, operate.** An empty or absent cache gives `posts: 0` and `bytes: 0`. `cache clear` gives `cleared: 0 bytes` and a cause.
- **Empty results.** Each has exit code 0 and a cause.

| Command | Example |
|---|---|
| Home view | `cached: 0` and `posts[0]:` |
| `post` | `comments: 0 of 0 loaded (the post has no comments)`, `audio: none (the 3 video items have no audio stream)` |
| `text` | `comments: 0 of 0 total (the post has no comments)` and `loaded[0]:` |
| `find` | `matches: 0 for 'squid' in the caption and 12 comments (no transcript)` |
| `slides` | `slides: 0 (Instagram gave no image for this post)` |
| `frames` | `frames: 0 (the post has no video)` |
| `transcribe` | `transcript: 0 segments in item 1 (no speech found in the audio)`, `0 segments (the 3 video items have no audio stream)` |
| `profile` | `biography: none (a login is necessary)`, `recent: 0 (the account is private)` |
| `doctor` | `problems: 0`, operates |
| `cache` | `posts: 0` and `bytes: 0` |
| `cache clear` | `cleared: 0 bytes (the cache is already empty)` |

### 6. Structured errors and exit codes

- **Skeleton, operates.** Errors are TOON on stdout. Exit codes are 0, 1 and 2. An unknown flag is rejected by name with exit code 2, before any work. The error gives the usage and lists the valid flags. An unknown command lists the commands. A version flag with other arguments is a usage error. `domain.Failure` is the one error with exit code 1. No command asks a question.
- **`post`, operates.** The table of [commands.md](commands.md#downloader-failures) translates each failure of the downloader and the embed page into an error about the post. A refusal gives the note that no cookies were sent, the `setup login` hint with the account risk, and the hint that no command reads the post without a login. With the cookie mode on, a stop (a challenge, a login refusal with cookies or a rate limit) is a definite error with one hint and the end of the refusal time, and no second try. See [commands.md](commands.md#limits-and-stops). A removed answer without a login is not a definite answer: `Instagram gave no data for this post without a login`, with the cause in the note. With the cookie mode on, one request with cookies decides it; the same answer with cookies is the definite `this post does not exist or was removed`, with no `doctor` hint. These errors and the login state have an `access` line that tells whether a cookie was sent. A network failure gives the sandbox hint. Each other error gives the `doctor` hint, because `doctor` operates. An invalid `<post>` is a usage error before any request.
- **`text`, `find`, operate.** They use the same table through `load_post`. An absent term, an empty term and an invalid `--limit` are usage errors before any request. A transcript file that the command cannot read is a cache error.
- **`profile`, operates.** An unknown handle gives `no account has the handle '<handle>'` with exit code 1 and the `doctor` hint. A rate limit and a network failure use the common messages. Each other failure is `cannot get the data of this profile`. An invalid `<handle>` is a usage error before any request.
- **`slides`, operates.** An item out of range is a usage error with exit code 2, with the usage, the flags and the sheet hint. An invalid `--item` is a usage error before any request. A media failure uses the downloader table with the `doctor` hint, and an absent frame cutter gives `cannot make the image files` with the `doctor` hint to examine the external programs.
- **`frames`, operates.** An invalid `--item`, `--max`, `--at` or `--window`, and `--window` without `--at`, are usage errors before any request. An item out of range and an `--at` at or after the end of the video are usage errors with exit code 2. A failed video download uses the downloader table with the `doctor` hint. An absent frame cutter gives `cannot make the image files` with the `doctor` hint.
- **`transcribe`, operates.** An absent `whisper-ctranslate2` or `ffmpeg` gives `<program> is not on PATH` with the install hint and the `doctor` hint, exit code 1. A failed program gives `the transcription failed: <cause>`, one line of a maximum of 200 characters, with no retry. An item out of range and an invalid `--item` or `--language` value are usage errors with exit code 2.
- **`cache`, `cache clear`, operate.** A second call of `cache clear` is a no-op with exit code 0. A cache that cannot be read or removed is an error with exit code 1. An invalid `<post>` is a usage error before the command removes a file.
- **`setup login`, operates.** No browser and no `--off`, or both, an unknown browser, a container and a profile path that is not a directory are usage errors with exit code 2. A setting file that cannot be written is an error with exit code 1. A repeated `--off` is a no-op with exit code 0.
- **`doctor`, operates.** It has exit code 0 for each completed examination. "A login is necessary", a rate limit and a network failure are states, not failures. Each problem has one action. An argument is a usage error with exit code 2.

### 7. Ambient context

- **Skeleton, operates.** No ordinary command installs a hook. `scripts/install` does not change the harness settings. A test runs the ordinary commands below a temporary home directory and finds no harness file.
- **`setup hooks`, operates.** Only `setup hooks` installs a session hook, for Claude Code, Codex and OpenCode. A repeated setup changes nothing, and a moved binary gets a repaired path. The hook uses the name on `PATH` only when it finds this binary. The setup writes only for a harness whose configuration directory exists, and keeps the mode of each file. It changes only the hook whose command is exactly `instagram-axi` or a path to it. The setup does not write through a symbolic link. `setup hooks --uninstall` removes only that hook. The tests run it only below a temporary home directory. See [commands.md](commands.md#setup-hooks).
- **The home view, operates.** The hook runs the home view. It makes no request to Instagram.
- **The skill, operates.** The skill `skills/instagram-axi/SKILL.md` is the recommended integration. `scripts/generate-skill` writes it from the home view and the `--help` of each command in `COMMANDS`, and adds the judgment that the hints cannot carry, the risk rules included. `scripts/check fast` fails when the committed skill is stale. `scripts/install` links the skill into `~/.claude/skills` and `~/.agents/skills` when the harness exists.
- **n/a for the other commands.** They are not session integrations.

### 8. Content first

- **Skeleton, operates.** `instagram-axi` without arguments shows the tool path, the description and the commands that operate, not a manual.
- **The home view, operates.** It adds the 10 newest posts in the cache.
- **n/a for the other commands.** Each command shows its content directly.

### 9. Contextual disclosure

- **Skeleton, operates.** A hint names only a command that operates. The usage error names `<command> --help` for the examples.
- **`cache`, operates.** It gives the `cache clear` hint only when the cache has an entry.
- **`post` and the home view, operate.** Each hint carries the name of its command (`domain/hints.py`). The CLI shows a hint only when its command is in `COMMANDS`. The home view gives the `post` hint. `post` gives the `text`, `find`, `transcribe` and `profile` hints, and last the `slides` hint for a carousel or an image post, or the `frames` hint for a Reel or a video. The `transcribe` hint shows only for a video item with an audio stream and without a transcript in the cache. A profile URL given as `<post>` gives the `profile` hint in the usage error.
- **`slides`, operates.** It gives the `--item` hint for the next item and the `cache` hint. It gives the `frames --item <n>` hint for a video item of a carousel, and the `frames` hint for a Reel.
- **`frames`, operates.** Without `--at`, it gives the `--max` hint only when it cuts the scene changes, then the `--at` hint for the first moment with the frame count and the estimated bytes. With `--at`, it gives the `--no-sheet` hint. It gives the `transcribe` hint only for a video with an audio stream and no transcript in the cache. Last, it gives the `cache` hint.
- **`text`, `find`, operate.** `text` gives the `--full` hint only when it cuts a comment, then the `find` hint. `find` gives the `--limit` hint only for a cut table, the `text` hint for zero matches, the `transcribe` hint only for a video with an audio stream and no transcript, and last the `frames --at` hint for the first transcript hit.
- **`transcribe`, operates.** It gives the `--full` hint only when it cuts, then the `find` hint, and last the `frames --at` hint for the first segment. An empty state gives `frames` for a video item or `slides` for an image.
- **`profile`, operates.** It gives `post` for the newest recent post. It gives no hint for more posts.
- **n/a for `cache clear`.** The output fully answers the request.

### 10. Consistent help

- **Skeleton, operates.** The home view shows `bin` with the home directory as `~`, and a description. `--help` shows the description, the usage, the flags with their meaning and 2 or 3 examples. `-v`, `-V` and `--version` print only the version. `entry.py` answers them before it imports the commands.
- **`post`, `text`, `find`, operate.** `post --help` and `text --help` give the usage, the flags and 2 examples. `find --help` gives 3 examples.
- **`cache`, `cache clear`, operate.** Each `--help` gives the usage, the flags and 2 examples.
- **`slides`, `frames`, operate.** `slides --help` gives 2 examples, and `frames --help` gives 3 examples.
- **`doctor`, operates.** `doctor --help` gives the usage and 2 examples. Without a problem, `doctor` gives the `post` and `--help` hints. With a problem, it gives the hint to run `doctor` again after each action.
- **`transcribe`, operates.** `transcribe --help` gives the usage, the 3 flags and 3 examples.
- **Commands.** Each command adds an entry to `COMMANDS` in `cli/commands.py`, with its usage, its flags and 2 or 3 examples. `<command> --help` shows only that command.

## Notes

**Principle 2, no `--fields` flag.** The standard suggests a `--fields` flag. This tool does not offer it, as in `youtube-axi`.
Each list has a fixed schema, and the agent needs all fields to select the next step.
The long fields, the caption and the comment text, are in `text`, with `--full`.
A `--fields` flag adds a parser and a schema for each list, without a demonstrated need.

**Principle 3, profile limits.** The standard suggests an escape hatch for each truncated list.
`profile` has no escape hatch, because more posts need a bulk read, and the risk rules forbid it.
The output states the limit, so the agent knows that the list is not complete.

**Principle 6, dependency names.** The standard says that an error must not show the name of a dependency.
`doctor` is the first exception. The user must know which program to install or update.
The install errors of `transcribe` are the second exception: `whisper-ctranslate2 is not on PATH` and `ffmpeg is not on PATH`, with the install command. [transcription.md](../explanation/transcription.md#what-transcribe-13-must-implement) gives this text.
A failed transcription gives one line of the program message as the cause, a maximum of 200 characters. It does not give the complete program output.
All other errors refer the agent to `instagram-axi doctor`.

**Principle 7, hook or skill.** The standard recommends the hook first and the skill second.
An Instagram tool has no state that belongs to a working directory. The skill loads only when the user gives an Instagram link. Thus the skill costs no tokens in other sessions.
Thus this tool recommends the skill first and the hook second. The standard gives the opposite order.
The standard suggests a session-end hook. A post tool has no session state to capture, so `setup hooks` installs no session-end hook.
The standard tells a tool to set `[features] hooks = true` in the Codex `config.toml`. Codex enables hooks by default, so `setup hooks` does not change that file.

**Principle 7, skill commands.** The standard tells a skill to give commands that operate without a global install, for example `npx -y mytool`.
The skill uses `instagram-axi` on `PATH`. For an absent binary, it gives `uv tool install instagram-axi` and tells the agent not to install it alone.

**Principle 9, the condition for images.** A hint that starts with "If you can read images" is not in the standard.
It is necessary because the tool cannot detect the abilities of the model.

**Principle 9, the cookie mode hint.** A hint names only a command that operates.
The cookie mode operates, so the refusal `this post needs a login` gives the `setup login` hint first, with the account risk in one line. The hint says that only the account owner turns on the mode: an agent must not turn it on. Then it gives the hint `No command of instagram-axi reads this post without a login`. That hint names no command, so it always shows. It gives no `doctor` hint: the login state is a definite answer, and `doctor` cannot change it.
