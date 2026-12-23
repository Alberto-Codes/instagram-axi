# Agent instructions

Read README.md, docs/README.md, docs/explanation/design.md, docs/reference/commands.md and docs/explanation/development.md before you change code.

- Implement one usable outcome at a time with the simplest correct solution.
- Follow AXI at the output boundary. Write TOON on stdout, errors included. Write progress on stderr.
- Use exit code 0 for success, 1 when a command cannot complete, and 2 for incorrect usage.
- Reject an unknown flag, and list the valid flags.
- Keep the hexagonal layers. Reach external programs and the network only through adapters.
- Do not add a runtime dependency without a demonstrated need.
- Copy the layout of `youtube-axi` when it helps. Do not share code with it.
- Write the documents in Simplified Technical English. See docs/README.md.

## Gates

CI runs `scripts/check` on each pull request.

- Install the hooks: `uv run --locked pre-commit install --hook-type pre-commit --hook-type pre-push`.
- The pre-commit hook runs `scripts/check fast`. The pre-push hook runs `scripts/check`.
- Run `scripts/check` before you deliver. It must exit 0.
- A module has a maximum of 300 code lines. A function has a maximum of 50 code lines. `scripts/check_loc.py` counts the code lines below `src` and does not count comments and docstrings. A module of 301 code lines or a function of 51 code lines fails. Decompose the code when it is too large.
- Never silence a gate. Fix the cause. Do not add a `per-file-ignores` entry, `# noqa` or `# type: ignore` without a stated reason. Do not use `--no-verify`, do not change a limit to make a file pass, and do not make the scope of a gate smaller.
- Each `per-file-ignores` entry in `pyproject.toml` has a comment that gives its reason. The entries are: `tests/**` (`S101`, `D100` to `D104`, `PLR2004`); `tests/test_cli.py`, `tests/test_hooks.py`, `tests/test_install.py` and `tests/test_skill.py` (`S603`, a program with a list of arguments); `src/instagram_axi/entry.py` (`PLC0415`, the `--version` fast path); `src/instagram_axi/adapters/programs.py` (`S603`, a program on PATH with a list of arguments); `src/instagram_axi/adapters/embed.py` (`S310`, a fixed `https` URL); `src/instagram_axi/adapters/media.py` (`S310`, the scheme is checked before the call); `scripts/record_fixtures.py` (`S603`, `S310`, the scheme is checked before the call). The table in `docs/explanation/development.md` gives the reasons.

## Rules for each command change

1. Write the contract of the command in `docs/reference/commands.md` before you change behavior.
2. A hint names only a command that operates. The change that adds a command adds its hints to the earlier commands.
3. Tests do not contact the network.
4. Update the README command table and the state table in `docs/README.md`.
5. Run `uv run scripts/generate-skill` and commit `skills/instagram-axi/SKILL.md`. Change the judgment sections in `skill.py` when the command changes how an agent works.
