# AXI standard (pinned copy)

This directory contains a copy of the AXI standard. The copy has no changes.

| Item | Value |
|---|---|
| Source | <https://github.com/kunchenguid/axi/blob/main/.agents/skills/axi/SKILL.md> |
| Revision | `b7dbc1324ce637f08835ce5c45783a24287511f2` (2026-08-19) |
| Copied | 2026-11-12 |
| Author | Kun Chen |
| License | MIT. See [LICENSE](LICENSE). |
| Website | <https://axi.md> |

## Files

- [SKILL.md](SKILL.md): the complete text of the ten principles.
- [LICENSE](LICENSE): the license of the source repository.

## Rules

- Do not edit `SKILL.md`. It is the text of its author and does not follow the writing rules of this repository.
- Write `../axi-conformance.md` when the command contract exists. It records how this tool obeys the standard.

## Update the copy

1. Get the new file and the revision:

   ```bash
   gh api repos/kunchenguid/axi/contents/.agents/skills/axi/SKILL.md --jq .content | base64 -d > SKILL.md
   gh api "repos/kunchenguid/axi/commits?path=.agents/skills/axi/SKILL.md&per_page=1" --jq '.[0].sha'
   ```

2. Put the new revision and date in the table above.
3. Read the changes with `git diff SKILL.md`.
4. Update `../axi-conformance.md`, if it exists, for each principle that changed.
