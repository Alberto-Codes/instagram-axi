# Documentation

This directory follows [Diátaxis](https://diataxis.fr/).
Each document has one of four purposes. Put a new document in the directory that agrees with its purpose.

| Directory | Purpose | The reader wants to | State |
|---|---|---|---|
| `tutorials/` | Learning | Do a first task with help | Contains one tutorial: read a carousel. |
| `how-to/` | Tasks | Complete a known task | Contains two guides for a Reel: find what is said, and look at one moment. Contains a guide to turn the cookie mode on or off. |
| `reference/` | Facts | Find an exact fact | Contains the AXI standard, the command contract, the signals and the AXI conformance. `post`, `text`, `find`, `slides`, `frames`, `transcribe`, `profile`, `doctor`, `cache`, `cache clear`, `setup hooks`, `setup login` with the cookie mode, and the home view with the cache list operate. The generated skill is in `skills/instagram-axi/SKILL.md`. |
| `explanation/` | Understanding | Know why | Contains the design, the development rules, and the decisions on the access path, on transcription, and on stories and highlights. |

## Documents

- [tutorials/read-a-carousel.md](tutorials/read-a-carousel.md): read a carousel with `post`, `text` and `slides`.
- [how-to/find-what-is-said-in-a-reel.md](how-to/find-what-is-said-in-a-reel.md): get the transcript of a Reel and find a word in it.
- [how-to/look-at-one-moment-of-a-reel.md](how-to/look-at-one-moment-of-a-reel.md): see the frames of a Reel, and the frames near one time.
- [how-to/turn-the-cookie-mode-on-or-off.md](how-to/turn-the-cookie-mode-on-or-off.md): let the tool read a post that needs a login with the login of a browser, and the risk.
- [explanation/design.md](explanation/design.md): post types, access paths, signals, risk, and design decisions.
- [explanation/development.md](explanation/development.md): the toolchain, the gates, the architecture and the rules for each command change.
- [explanation/transcription.md](explanation/transcription.md): the local transcription program, the reasons, and the contract for `transcribe`.
- [explanation/access-path.md](explanation/access-path.md): the probes of each access path without a login, the selected path, the cookie mode with its limits, and the fixtures.
- [explanation/stories-highlights.md](explanation/stories-highlights.md): the decision to keep stories and highlights out of the first version.
- [reference/commands.md](reference/commands.md): the contract of each command: synopsis, flags, output, empty states, errors and exit codes.
- [reference/signals.md](reference/signals.md): each signal of `post`, its source, and its value when it is absent.
- [reference/axi-conformance.md](reference/axi-conformance.md): each principle of the AXI standard for each command.
- [reference/axi-standard/](reference/axi-standard/README.md): the AXI standard, copied from the source and pinned to one revision.

## Writing rules

The documents use the rules of ASD-STE100 Simplified Technical English.

- Write short sentences. Use a maximum of 20 words for an instruction and 25 words for a description.
- Use the active voice and the simple present tense.
- Give one instruction in each sentence.
- Use one word for one thing.
- Do not write a tutorial or a guide for a command that does not operate.

The copy of the AXI standard is the text of its author. It does not follow these rules, and you must not edit it.

## Terms

| Term | Meaning |
|---|---|
| Agent | The model that runs commands for a user |
| Harness | An agent harness runs the agent. Examples are Claude Code, Codex and Cursor. |
| Account owner | The person who controls the Instagram account in the selected browser profile |
| Post | One Instagram entry with one or more items |
| Item | One image or one video in a post |
| Carousel | A post with more than one item |
| Reel | A short vertical video post |
| Signal | A type of data that a post has or does not have, for example comments |
| Hint | A command that the output suggests as a possible next step |
