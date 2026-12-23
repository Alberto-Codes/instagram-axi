# Stories and highlights

## Decision

Stories and highlights are not in the first version.
No command reads a story or a highlight. A story URL or a highlight URL is a usage error with exit code 2. See [commands.md](../reference/commands.md#conventions).

## Reasons

- **Each path needs a login.** The `yt-dlp` extractor `instagram:story` calls `raise_login_required` without a login. The help text of `instaloader` says "Requires login." for `--stories` and `--highlights`. `gallery-dl` stopped at the login page for each post without a login. See [access-path.md](access-path.md#stories-and-highlights).
- **The facts come from documentation only.** The probes did not read stories or highlights. No measurement exists without a login or with cookies.
- **A story needs a login.** The [cookie mode](access-path.md#cookie-mode) limits requests for posts. It has no rules for stories.
- **A story lasts 24 hours.** A cache entry and a fixture of a story become false after one day. The first version has no rule for this.

## What a later version needs

A later version can add stories and highlights when these conditions are true:

1. A probe with the selected account measures one path for one story and one highlight. The probe records the fields and the risk.
2. The risk rules of [access-path.md](access-path.md#risk-rules) get rules for stories. A command reads one story at a time, and never all stories of an account.

## What this decision does not change

- The command contract does not specify stories, highlights or bulk profile reads.
- `profile` does not read stories or highlights. The profile embed page gives `has_public_story`. The tool does not report it.
