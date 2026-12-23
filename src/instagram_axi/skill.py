"""Generate the distributable skill from the guidance that the CLI prints.

All post and account examples use invented data.
The generated part comes from ``cli``: the description and the hints of the
home view, and the usage, the flags and the examples that ``--help`` prints
for each command in ``cli.COMMANDS``. Thus the skill cannot drift from the
CLI, and a command that the CLI registers appears in the command
list when the skill is generated again. The judgment
that the hints cannot carry is hand-written in ``JUDGMENT``: one section for
each concern, so that a later command replaces or adds one section. The
``RISK`` section gives the risk rules of docs/explanation/design.md, and
``IMAGES`` gives ``slides`` (with the cost and the time of its hint, and no
time from the cache) and
``frames``, only for a model that can read images; it says that a short
video gives fewer frames, the accuracy of the byte estimate and the
``downloaded`` line of a video from the cache. ``OUTPUT`` tells the agent that the login state,
also for a post with a limited audience, is a definite answer, and what the
stops of the cookie mode mean, and how to say the removed answer without and
with cookies. ``RISK`` tells that only the account owner turns on the
cookie mode, and that the tool applies it by itself. ``COST`` tells
that a no-speech transcript is a definite answer, and that a row of comments
with equal text is a count, not a meaning. ``QUESTIONS`` tells that a
transcribed name can be incorrect, and how to find it with the spelling of
the caption or its sound (docs/explanation/transcription.md). The skill has
no live state, for example
the cached posts.
``scripts/generate-skill`` writes ``skills/instagram-axi/SKILL.md``, and its
``--check`` mode fails when the committed file is stale.
"""

from instagram_axi import cli
from instagram_axi.cli.commands import names, shown

TRIGGER = (
    "Read an Instagram post or Reel in small text steps (type, caption, "
    "comments, word search, a local transcript of the speech, the creator "
    "profile), and look at the slides of a carousel and the frames of a "
    "video, with the instagram-axi "
    "CLI. Use it when the user gives an Instagram link (instagram.com/p/, "
    "/reel/ or a profile URL) or a shortcode, or asks about an Instagram post, "
    "for example to say what a post says, what is on a slide, what is said in "
    "a Reel, or who made it."
)
INSTALL = "uv tool install instagram-axi"
START = f"""## Before you start

This skill uses `instagram-axi` on `PATH`. If the command is not found, do not
download or install anything yourself. Give the user this one install command
from the README:

```bash
{INSTALL}
```

Then `instagram-axi doctor` reports each external program it needs and one
install command for each problem.
"""
TEXT_FIRST = """## Start with `post`, then text first

Work in small steps. Each step is cheap; start at the step that fits the
question, and skip the others.

1. Orient: `instagram-axi post <post>`. It gives the type (image, carousel or
   reel), the caption (cut at 500 characters), the date, the items and the
   signal list: the counts, the loaded comments, the audio, the transcript
   and the creator. "What does this post say?" often stops here.
2. Read: `instagram-axi text <post>` gives the complete caption, the hashtags,
   the mentions and the loaded comments.
3. Zoom: `instagram-axi find <post> <term>...` finds words in the caption, the
   loaded comments and a transcript in the cache. Use it for "does the post
   mention X?".

Pass the URL or the shortcode that the user gives as `<post>`. The `help`
lines of each output are possible next commands with the shortcode filled
in. They are options, not a fixed order.
"""
QUESTIONS = """## Pick the command for the question

- "What is on slide N?": run `instagram-axi slides <post>` first. It writes
  one contact sheet with a number on each slide. Look at the sheet, then run
  `instagram-axi slides <post> --item N` to see slide N at full size.
- "What is said in this Reel?": run `instagram-axi transcribe <post>`, then
  `instagram-axi find <post> <term>` to find a word in the transcript. A
  carousel needs `--item <n>` for its video item. The `audio` signal of
  `post` tells whether the video has speech to transcribe.
- Transcribed names can be incorrect, for example `Loom` for `Luma`. Use the
  spelling of the caption. When `find` gives 0 hits in the transcript for a
  name, try how the name sounds, for example `instagram-axi find <post> loom`.
- "Show me a moment of the Reel": only if you can read images, run
  `instagram-axi frames <post>` first. It writes a contact sheet of the scene
  changes, each frame with its time; a short video gives fewer frames. Then run
  `instagram-axi frames <post> --at <time>` for the frames near that time.
  `find` and `transcribe` give the time of a word.
- "Who made it?": run `instagram-axi profile <handle>` with the creator handle
  from `post`. It gives the name, the verified state, the counts and the 6
  recent posts.
- After a failure, run `instagram-axi doctor`. It reports the external
  programs, the access state without a login and the cache directory.
"""
STOP = """## Stop when the answer is sufficient

- You do the reasoning. The tool only reports facts: you write the summary,
  read the images, and pick the words to find.
- Stop at the first output that answers the question. Do not run every hint.
- Quote the caption, a comment or a transcript time (for example `0:42`) for
  the claims in your answer, so that the user can check them.
"""
RISK = """## Risk rules

The terms of Instagram prohibit automated access without permission. Obey
these rules:

- Read one post at a time. Do not run commands for many posts in parallel,
  and do not loop over posts.
- Do not make bulk reads. Do not read each recent post of a profile, unless
  the user asks about those posts.
- By default the tool sends no cookies and uses no login. Do not give it
  cookies, and do not log in to Instagram for it.
- The cookie mode exists only when the account owner turned it on with
  `instagram-axi setup login`. Then the tool applies it by itself, only for a
  post that gives `this post needs a login` or no data without cookies.
  `post` then shows `access: login in use`. Never run `setup login` and never give
  `--cookies-from-browser`, unless the account owner tells you to do it in this
  session. The mode uses the selected account, and Instagram can block it.
- Never write to Instagram. Do not like, follow, comment or send a message.
- The cache is used first. The first call for a post contacts Instagram;
  later calls for the same post use the cache and make no request. Do not
  clear the cache to get fresh data unless the user asks.
"""
COST = """## Know the cost before you ask for more

- Each output gives its size first: `caption_size: <n> chars and <m> shown`,
  `comments: <n> of <total> loaded`, `size: <n> chars and <m> shown` for a
  transcript, and the byte size of each image file.
- Only the loaded comments are available, often 10 to 15 of many. The tool
  cannot get more comments.
- Comments with equal text show as one row with a count: `repeated` in
  `text`, `<n> comments` in `find`, and `all with the text '<text>'` in the
  `comments` signal. The count is a count of equal text, not a meaning.
- The defaults are limits: 200 characters for each comment, 6000 characters
  of a transcript, and 10 hits for each term. `--full` and a larger `--limit`
  remove a limit. Use them only when the question needs everything.
- `transcribe` runs a program on this machine, about 13 seconds for each
  minute of audio. A second call reads the transcript from the cache.
  `0 segments (no speech found in the audio)` means that the video has no
  speech; do not run it again.
"""
IMAGES = """## Images

- Answer from the text first. Most questions need no image.
- If you can read images, run the `slides` hint of `post`. It gives the slide
  count, the byte size and the planned time before you run it. It gives no
  time when the images are in the cache. If you cannot
  read images, ignore the hint and tell the user that the answer needs the
  image.
- On the first call, a carousel takes about 4 s for each slide, because of a
  planned pause between requests. Set the command timeout from the time in
  the hint. A second call reads the files from the cache.
- `slides` prints the absolute path of each file. Open each path with the
  image reader of your harness, for example the file read tool.
- A video item shows as its cover on the contact sheet. For the video
  itself, run the `frames` hint: a contact sheet of the scene changes first,
  then `--at <time>` for the frames near one moment. The `moments` table gives
  the time and the transcript text of each frame. `--no-sheet` writes each
  frame at full size; use it only to read small text.
- `frames` downloads the video one time; the `downloaded` line gives the
  bytes. Later calls, and a call after `transcribe`, use the video in the
  cache: `downloaded: 0 (the video is in the cache)`.
- The byte size of an image hint is an estimate with `about`: the real size
  is from 0.25 to 1.25 times the estimate. After the command, `post` gives
  the real size.
"""
OUTPUT = """## Output and errors

- Output is TOON on stdout. Errors also go to stdout, with `help` lines.
- Exit code 0 is success; an empty result, for example no transcript for a
  video without audio, is a definite answer. Exit code 1 means the command
  cannot complete: follow its `help`, often `instagram-axi doctor`. Exit code
  2 is incorrect usage: the error gives the usage and the valid flags.
- `this post needs a login` is a definite answer, also for a post with a
  limited audience. Tell the user that the account owner can turn on the cookie mode;
  do not turn it on, do not run `doctor` and do not try a different method.
  With the cookie mode on, the note of the error says until when the mode
  refuses cookie requests; do not run the command again before that time.
- The stops of the cookie mode are definite answers, with no second try:
  `Instagram asked the login of the browser for a check` (a challenge or a
  checkpoint), `the login of the selected browser gave no access to this
  post` (an expired login, or an account that cannot see the post),
  `Instagram limits the requests of the login` (a rate limit) and `cannot
  read the cookies of the selected browser`. Tell the user the error and its
  help line; only the account owner can act on them.
- An error with an `access` line tells whether a cookie was sent. Say each
  state as the error says it:
  - `Instagram gave no data for this post without a login`: tell the user
    that the tool could not read the post without a login, and that it
    cannot tell if the post was removed or needs a login. Never say that the
    post was deleted. Only the account owner can turn on the cookie mode, which
    decides it.
  - `this post does not exist or was removed` with `access: "a cookie was
    sent; ..."`: the answer with the login of the account owner is the same. You can
    say that the post is gone. Do not run a command for it again.
- Use these commands. Do not call `yt-dlp` or fetch Instagram pages yourself.
"""
SANDBOX = """## In a sandbox

- The tool needs network access to Instagram for a post that is not in the
  cache, and a writable cache directory. A sandbox can block both.
- When a command gives `cannot reach Instagram` or `cannot write the cache
  directory <directory>`, run `instagram-axi doctor`. Then tell the user what
  to permit: network access, writes to the cache directory, or
  `XDG_CACHE_HOME=<writable directory>` for each command.
"""
# One section for each concern.
JUDGMENT = (START, TEXT_FIRST, QUESTIONS, STOP, RISK, COST, IMAGES, OUTPUT, SANDBOX)


def _reference(name: str) -> str:
    """Render what ``instagram-axi <name> --help`` prints, as Markdown.

    Args:
        name: A key of ``cli.COMMANDS``.

    Returns:
        A section with the description, the usage, the flags and the examples.
    """
    command = cli.COMMANDS[name]
    flags = "".join(f"| `{flag}` | {detail} |\n" for flag, detail in command.flags)
    table = f"| Flag | Detail |\n|---|---|\n{flags}\n" if flags else ""
    examples = "\n".join(command.examples)
    return (
        f"### `instagram-axi {name}`\n\n{command.description}.\n\n"
        f"```\n{command.usage}\n```\n\n{table}"
        f"Examples:\n\n```bash\n{examples}\n```\n"
    )


def skill() -> str:
    """Generate the complete skill from the CLI guidance and ``JUDGMENT``.

    Returns:
        Markdown with the frontmatter, the hand-written judgment, the home
        view and the reference of each command that operates, without live
        state.
    """
    home = "\n".join(f"- {hint}" for hint in shown(cli.HOME_HINTS))
    commands = "\n".join(_reference(name) for name in names())
    return (
        f"---\nname: instagram-axi\ndescription: {TRIGGER}\n---\n\n"
        "<!-- Generated by scripts/generate-skill from instagram_axi.skill and "
        "instagram_axi.cli; edit the source, then regenerate. -->\n\n"
        f"# instagram-axi\n\n{cli.DESCRIPTION}.\n\n"
        + "\n".join(JUDGMENT)
        + "\n## Home view\n\n`instagram-axi` without arguments shows the tool "
        "path, the description, the commands and the newest posts in the cache. "
        f"Its hints:\n\n{home}\n\n## Commands\n\nEach command accepts `--help` "
        f"(also `-h`).\n\n{commands}"
    )
