# Development

This document gives the toolchain, the gates, the architecture and the rules for each command change.

## Toolchain

The project uses Python 3.12 and `uv`. `uv.lock` locks all tools.
The runtime code uses only the standard library. Do not add a runtime dependency without a demonstrated need.
The version has one source: `version` in `pyproject.toml`.

The development group contains `ruff`, `ty`, `pytest`, `pytest-cov`, `docvet`, `import-linter`, `yamllint` and `pre-commit`.

## The relation to youtube-axi

Decision: copy the layout of `youtube-axi`, and share no code with it.

The two tools have the same toolchain, the same gates, the same layers and the same output rules. This repository has a copy of each file that it needs, for example `scripts/check_loc.py` and `adapters/toon.py`. No package, submodule or link connects the two repositories.

A shared library adds a release step and a version constraint to each change. The two tools change at different times, so a copy costs less.

## Gates

CI runs `scripts/check` on each pull request.

| Command | Checks |
|---|---|
| `scripts/check fast` | `uv lock --check`, `uv sync --locked`, `scripts/generate-skill --check`, `ruff check`, `ruff format --check`, `scripts/check_loc.py src`, `ty check`, `docvet check --all`, `lint-imports`, `yamllint` |
| `scripts/check` | The fast checks, `pytest` with branch coverage (minimum 90 %), and `uv build --no-sources` |

Install the hooks once in each clone or worktree:

```bash
uv run --locked pre-commit install --hook-type pre-commit --hook-type pre-push
```

The pre-commit hook runs `scripts/check fast`. The pre-push hook runs `scripts/check`.
Run `scripts/check` before you open a pull request.

### Rules and limits

The `ruff` rules are the rules of `youtube-axi`. The line length is 88. The maximum complexity of a function is 12, and a function has a maximum of 7 arguments. The docstrings use the Google convention.

`scripts/check_loc.py` counts the code lines below `src`. It does not count comments and docstrings.

- A module has a maximum of 300 code lines. A module of 301 code lines fails.
- A function has a maximum of 50 code lines in its body. A function of 51 code lines fails. A nested function counts in its parent function and also alone.

When a module or a function is too large, decompose it. Do not change a limit to make a file pass.

Never silence a gate. Fix the cause. Do not add a `per-file-ignores` entry, `# noqa` or `# type: ignore` without a stated reason. Do not use `--no-verify`, and do not make the scope of a gate smaller. Each entry in `per-file-ignores` must have a comment that gives its reason. Add an entry only when this repository needs it. The `per-file-ignores` in `pyproject.toml` are these:

| Files | Rules | Reason |
|---|---|---|
| `tests/**/*.py` | `S101`, `D100` to `D104`, `PLR2004` | Tests use `assert` and literal values, and test functions do not need docstrings. |
| `tests/test_cli.py`, `tests/test_hooks.py`, `tests/test_install.py`, `tests/test_skill.py` | `S603` | The test runs a program with a list of arguments and no shell: the console script, Python, `scripts/install`, `scripts/generate-skill` or the hook command. |
| `src/instagram_axi/entry.py` | `PLC0415` | The lazy import keeps the `--version` fast path. |
| `src/instagram_axi/adapters/programs.py` | `S603` | The adapter runs a program that it finds on PATH, with a list of arguments and no shell. |
| `src/instagram_axi/adapters/embed.py` | `S310` | The URL is a fixed `https` URL with a validated shortcode. The rule cannot see the scheme. |
| `src/instagram_axi/adapters/media.py` | `S310` | The adapter gets an image from the URL in the post data. It refuses a URL that is not `https` before the call. The rule cannot see the check. The shared `fetch` of `adapters/embed.py` does not fit: it sends the headers of an embed page and decodes the answer as text. |
| `scripts/record_fixtures.py` | `S603`, `S310` | The script runs the probe programs with a list of arguments and no shell. It checks the URL scheme before the call. |

## Architecture

The package uses a hexagonal architecture. Each layer imports only the layers below it.

| Layer | Content |
|---|---|
| `skill` | The generator of `skills/instagram-axi/SKILL.md`. It reads the guidance of `cli`. Nothing imports it. |
| `cli` | The composition root. It validates the arguments, connects the adapters to the ports, and renders the output. |
| `adapters` | The implementations of the ports, and `adapters/toon.py`, the only TOON encoder. |
| `application` | The use cases. A use case receives its ports as arguments and does not print. |
| `ports` | The protocols for the external programs, the network and the cache. |
| `domain` | Rules without input or output, for example `Failure`, the error with exit code 1. |

`entry.py` is the console entry point. It answers `-v`, `-V` and `--version` before it imports `cli`.

External programs and the network are reachable only through adapters.
`import-linter` enforces two contracts:

- A `layers` contract keeps the order `skill`, `cli`, `adapters`, `application`, `ports`, `domain`.
- A `forbidden` contract keeps input and output modules, for example `os`, `pathlib`, `subprocess` and `urllib`, out of `domain`.

The packages `cli`, `application` and `domain` have one module for each command or concern, for example `cli/home.py` and `domain/failures.py`.

The modules that the commands use:

| Module | Use |
|---|---|
| `application/post.py` | `load_post` gets a post once and reads it from the cache after that. `text`, `find`, `slides`, `frames` and `transcribe` call it. |
| `application/profile.py` | `load_profile` gets a profile once, in `<cache>/@<handle>/`, and reads it from the cache after that. |
| `ports.py` | `Programs`, `Downloader`, `EmbedPage`, `ProfilePage`, `Cache`, `Clock`, `MediaSource`, `FrameCutter`, `Transcriber`, `VideoCutter`, `ConfigFiles`, `LoginSetting` and `LoginLedger`. |
| `adapters/programs.py` | `LocalPrograms` runs a program on PATH. The downloader and `doctor` use it. |
| `adapters/cache.py` | `FileCache`: one directory for each post, below `cache_root`. |
| `application/media.py` | `open_media` loads the post. `Media.still(item)` gets the image or the cover of an item, and `Media.video(item)` gets the video of an item, into `media/` in the cache. Cache first, one request at a time, with the pause. `slides`, `frames` and `transcribe` use it. |
| `adapters/cutter.py` | `FfmpegCutter.sheet(images, labels, layout)` puts images in a grid with the frame cutter. Each label is in a strip above or below its image, so that it hides no part of the image. `slides` and `frames` use it. |
| `adapters/frames.py` | `FfmpegFrames`: `scan(video, threshold)` reads a video one time and gives its duration, its size and its scene changes; `frame(video, seconds)` cuts one frame. `frames` uses it. |
| `adapters/media.py` | `DownloadedMedia`: an image with a direct request, a video with the downloader. |
| `application/hooks.py`, `application/unhooks.py` | `install_hooks` and `remove_hooks`, the use cases of `setup hooks`. `adapters/hooks.py` gives `HomeFiles`, the `ConfigFiles` port below the home directory. Only `setup hooks` uses them. |
| `domain/login.py`, `application/login.py` | The rules of the cookie mode: the browser selection, the maximum for each day, the stops and the refusal time. `with_login` makes one request with cookies. `adapters/login.py` gives `FileSetting` (the setting of `setup login`) and `FileLedger` (the record of the cookie requests). |
| `domain/hints.py` | The hint registry. Each hint names its command. `cli/commands.shown` keeps the hints of the commands that operate. |
| `domain/failures.py` | `downloader_failure`, the one table of downloader messages. |
| `domain/post.py` | The post model: the type, the items, the counts and the creator. |
| `application/cache.py` | `size` measures the cache: posts, profiles, `bytes` and `media_bytes`. `domain/cache.py` tells media from text. `doctor` can call it. |

Tests use the fakes in `tests/fakes.py`. They answer the real downloader adapter with the constructed fixtures.

## Output

- All command output goes to stdout as TOON. Errors also go to stdout.
- Progress and diagnostics go to stderr.
- Exit code 0 is success. Exit code 1 is a `Failure`. Exit code 2 is incorrect usage.
- An unknown flag is a usage error. The error lists the valid flags of the command.
- Tests decode all output with the test-only decoder in `tests/toon_decoder.py`.

## Rules for each command change

1. Write the contract of the command in `docs/reference/commands.md` before you change behavior.
2. A hint names only a command that operates. The change that adds a command adds its hints to the earlier commands.
3. Tests do not contact the network.
4. Update the README command table and the state table in `docs/README.md`.
5. Run `uv run scripts/generate-skill` and commit `skills/instagram-axi/SKILL.md`. Change the judgment sections in `skill.py` when the command changes how an agent works.

Each command adds an entry to `COMMANDS` in `cli/commands.py`. The entry gives the usage, the description, the flags and 2 or 3 examples.
