# Transcription

This document records the decision on the local program that makes a transcript of an Instagram video.
The examples use invented names, shortcodes and speech. The measurements come from earlier runs.

## Decision

| Question | Decision |
|---|---|
| Shape | A separate program on PATH. `transcribe` runs it through an adapter. |
| Program | `whisper-ctranslate2` 0.5.9. It is a command-line client of `faster-whisper` 1.2.1. |
| Install | `uv tool install whisper-ctranslate2`. Tested on 2026-11-13: it installs `av` 18.1.0 and operates. |
| Model | `large-v3-turbo` |
| Device | CPU, `int8`. The command uses no GPU. |
| New repository | No. The packaged program is the separate tool. |
| Runtime dependency | None. The tool stays standard library only. |

`faster-whisper` needs 2.7 GB of Python packages, and the model needs 1.6 GB. This breaks the rule of no runtime dependencies.

## Reasons

- An Instagram video has no captions. A transcript always needs local transcription. Audio does not go to a hosted service.
- The test machine ran `faster-whisper` 1.2.1 with `large-v3-turbo`. `whisper-ctranslate2` uses this engine.
- Quality: 1.6 % different words from manual captions and 3.7 % from automatic captions. Both samples are 120 s of English.
- Speed on the CPU with `int8`: 13.1 s to 24.1 s for each minute of audio. A 1-minute Reel takes about 13 s to 24 s. A 15-minute video takes 3.3 min to 6.0 min (estimate).
- The program ran out of memory on the GPU. Thus the CPU is the default.
- The package `whisper-ctranslate2` declares `av` as `>=11,<19`. This excludes `av` 19.0.2, which failed in `faster-whisper` with `open() got an unexpected keyword argument 'metadata_errors'`.
- `uv tool install` installs the program without write access to `/usr`.
- A new repository has no demonstrated need. The program has a command line that takes an audio file and writes a transcript.

## Test environment

Checked on 2026-11-13, on the test machine.

| Program | State |
|---|---|
| `whisper-ctranslate2` 0.5.9 | From `uv tool install whisper-ctranslate2`. `whisper-ctranslate2 --version` gives `whisper-ctranslate2 0.5.9`. |
| Its packages | `faster-whisper` 1.2.1, `ctranslate2` 4.9.0, `av` 18.1.0, `onnxruntime` 1.31.1, `numpy` 2.5.4, `huggingface-hub` 2.4.0 |
| Model | `mobiuslabsgmbh/faster-whisper-large-v3-turbo` in `~/.cache/huggingface/hub`, 1.6 GB |
| `ffmpeg` 9.0.2 | Converts the audio to WAV |
| `yt-dlp` 2026.10.26 | On PATH |

The install did not fail. `av` 18.1.0 is in the range `>=11,<19`, and it reads the WAV file. No change to the install command was necessary.
`whisper-cpp` stays the alternative if `whisper-ctranslate2` fails on the CPU. It was not measured here.

## Live run

Run on 2026-11-13 on the test machine: CPU, `int8`, no GPU.

| Run | Audio | Result | Time |
|---|---|---|---|
| First run, 5 s of silence | Synthetic | The model download of 1.6 GB, then `{"text": "", "segments": [], "language": "en"}` | 22.8 s with the download. Peak memory 2.0 GB. |
| `transcribe FX_Post_003` | Reel of 1:30, English speech with music | 17 segments, 1018 chars | 20 s for `ffmpeg` and the program. 33.0 s for the complete command, with the post data, the pause of 4 s and the video download of 19.1 MB. |
| The program again on the same audio | The same | 17 segments | 20.9 s |
| `transcribe FX_Post_001` | Reel of 0:35, music, no speech | 1 segment, `I`, 0:00 to 0:02 | 12 s. 24.6 s for the complete command. |
| A second `transcribe FX_Post_003` | | `from the cache` | 0.07 s |

- Speed: about 13 s to 14 s for each minute of speech. This agrees with the `faster-whisper` value of 13.1 s to 24.1 s for each minute.
- A Reel of 35 s takes 12 s. The model load is a part of each run, so a short video costs more for each minute.
- The model download on first use took less than 23 s on the test network. It occurs one time. The model stays in `~/.cache/huggingface/hub`.

### The JSON output

The program writes `<dir>/<audio>.json`. The shape agrees with the assumption. It has more keys:

```json
{"text": " Our harbor wakes up. ...",
 "segments": [{"id": 1, "seek": 0, "start": 1.42, "end": 4.02,
               "text": " Our harbor wakes up. A bell starts to ring.",
               "tokens": [50365, 100], "avg_logprob": -0.23,
               "compression_ratio": 1.77, "no_speech_prob": 1.1e-10,
               "words": null, "temperature": 0.0}],
 "language": "en"}
```

- `text` of each segment starts with a space. `transcribe` removes it.
- `start` and `end` are seconds, as numbers.
- No speech gives `"segments": []`. The language is detected also without speech.
- The Whisper fixtures use constructed segments and scores. They include speech and false detections in music.

### Facts found in the live run

- **The voice activity filter is necessary.** Without `--vad_filter True`, the music-only Reel `FX_Post_001` gave `Thank you for listening.` two times. With the filter, it gave 1 segment, `I`. Thus a music-only Reel can give a short false segment. The no-speech rule removes it. See [No speech](#no-speech).
- **The program contacts the Hugging Face Hub at each run.** It examines the model files, and it writes a warning about requests without a token on stderr. The request contains the model name, not the audio. The audio stays on your machine. `--local_files_only True` stops the request, but then the first run cannot download the model. `transcribe` does not set it.
- **The program writes the transcript on stdout also.** `transcribe` does not read stdout. It reads only the JSON file.
- **`--language` takes a code from a fixed list.** A different code fails before the run, with the message of the argument parser.
- **`--version` operates.** `whisper-ctranslate2 --version` gives `whisper-ctranslate2 0.5.9`. `doctor` reads the version from the package data instead. See [Version and model in doctor](#version-and-model-in-doctor). No minimum version is necessary.
- **The live video download operated the first time.** `Media.video` wrote `media/video-1.mp4` (VP9 video and AAC audio).

## No speech

For sound without speech, the program can write a short known phrase. The clip `FX_Post_056` (0:06, music, no speech) gave 1 segment, `You`, also with `--vad_filter True`.

### Decision

A segment is false when both conditions are true:

1. Its text is a known false phrase. The comparison uses lower case, and ignores punctuation and extra spaces. The phrases: `you`, `i`, `bye`, `thank you`, `thanks`, `thank you very much`, `thank you so much`, `thanks for watching`, `thank you for watching`, `thanks for listening`, `thank you for listening`.
2. Its `avg_logprob` is below -0.5.

`transcribe` leaves out each false segment before it writes the cache. When no segment stays, the result is `0 segments in item 1 (no speech found in the audio)`. The cache keeps this result, so a second call runs no program. `domain/speech.py` has the rule.

### Measured values

Run on 2026-11-13 on the test machine: `whisper-ctranslate2` 0.5.9, `large-v3-turbo`, CPU, `int8`, `--vad_filter True`, on the audio of the videos in the cache. No Instagram request.

| Post | Audio | Segments | `avg_logprob` | `no_speech_prob`, highest | `compression_ratio` |
|---|---|---|---|---|---|
| `FX_Post_056` | Clip of 0:06, music, no speech | 1, `You`, 0:00 to 0:02 | -0.867 | 1.0e-10 | 0.27 |
| `FX_Post_001` | Reel of 0:35, music, no speech | 1, `I`, 0:00 to 0:02 | -1.051 (temperature 1.0) | 1.4e-10 | 0.11 |
| `FX_Post_026` | Reel of 0:53, speech | 18 | -0.211 to -0.110 | 2.0e-12 | 0.96 to 1.71 |
| `FX_Post_003` | Reel of 1:30, speech with music | 17 | -0.234 to -0.140 | 1.1e-10 | 1.42 to 1.77 |
| `FX_Post_019` | Reel, speech | 8 | -0.158 | 1.2e-12 | 1.41 |
| `FX_Post_002` | Reel, speech | 12 | -0.048 to -0.028 | 9.0e-12 | 1.77 to 1.93 |
| `FX_Post_055` | Reel, speech | 13 | -0.214 to -0.089 | 2.1e-12 | 1.07 to 1.53 |

- The lowest `avg_logprob` of speech is -0.234. The highest `avg_logprob` of a false segment is -0.867. The limit -0.5 has a margin on the two sides.
- `no_speech_prob` is near 0 for all segments, also for the false ones. The program gives `avg_logprob` and `no_speech_prob` for each 30 s window, so all segments of one window have the same values.
- The Whisper fixtures use constructed segments and scores. They include speech and false detections in music.

### How comparable tools settle it

- **`openai-whisper` and `faster-whisper`.** They skip a 30 s window when `no_speech_prob` is above `no_speech_threshold` (0.6) and `avg_logprob` is below `log_prob_threshold` (-1.0). The program applies this rule already. It does not stop the false segments above, because their `no_speech_prob` is 1e-10. Thus this rule alone is not sufficient.
- **The voice activity filter (Silero VAD).** `--vad_filter True` is set already. It removes long silence, but it kept 2 s of music in the two clips.
- **`hallucination_silence_threshold` of `faster-whisper`.** It needs `word_timestamps`, and it skips silence before a doubtful word. A clip without speech has no true word after the silence. `whisper-ctranslate2` writes `"words": null` without `--word_timestamps True`.
- **Lists of known false phrases.** Barański et al., "Investigation of Whisper ASR Hallucinations Induced by Non-Speech Audio" (ICASSP 2025, arXiv:2501.11378), fed non-speech sound to Whisper. The most frequent outputs were `thank you`, `thanks for watching` and `thank you for watching`. They remove the known phrases after the transcription ("bag of hallucinations").

### Reasons

- The phrase list alone can remove a true `Thank you.`. The `avg_logprob` limit alone can remove a true but unclear word. The two conditions together remove only a known phrase that the model is not sure of.
- A short true utterance that is not in the list, for example `Yes.`, always stays.
- The rule uses fields that the program gives already. It needs no new program option, no second run and no new dependency.
- The rule applies to each segment. A false phrase at the end of a Reel with speech also goes. A Reel with speech keeps its true segments (`FX_Post_026` keeps 18).

### Cache format

A transcript must have `"version": 2`. This version applies the no-speech rule before it saves the text. If the version differs or is absent, `transcribe` makes the transcript again. Other commands treat it as absent.

## Version and model in doctor

### Version

Decision: `doctor` reads the version from the package data of the environment of the program. It finds `whisper-ctranslate2` on `PATH`, resolves the link, and goes from `<prefix>/bin/` to `<prefix>/lib/python*/site-packages/`. There it reads the line `Version:` of `whisper_ctranslate2-<version>.dist-info/METADATA`. It runs no program and makes no network request. `adapters/installation.py` has the rule.

Reasons:

- The package data is the source that the installers read. `uv tool list` reads the `dist-info` directories of the tool environment. `pipx list` and `importlib.metadata` read the same `METADATA` file.
- One rule covers `uv tool`, `pipx`, a virtual environment and `pip install --user`. Each puts the program in `<prefix>/bin/` and the package in `<prefix>/lib/python*/site-packages/`.
- The package data gives the version of each release, also a release without `--version`. A start of the program loads `ctranslate2`: 1 s of CPU time for `--help` or `--version` on the test machine.

The methods that were not chosen:

- **`whisper-ctranslate2 --version`.** It operates on 0.5.9, but it starts the program.
- **`uv tool list` and `pipx list`.** Each operates only for its own installer, and it starts a program.
- **`importlib.metadata` with the interpreter of the program.** It starts a Python process. The interpreter comes from the first line of the program file, which a binary launcher does not have.

A program without package data in its environment, for example a system package, gives the version `-` and the state `present`.

### Model

Decision: `doctor` reports `present` when the local model cache has the model file, and `absent` otherwise. It makes no network request. An absent model is not a problem: `problems` does not change. The first `transcribe` downloads the model, and `doctor` gives the size of that download.

- The model cache is the hub cache of `huggingface_hub`. `whisper-ctranslate2` gets the model through `faster-whisper`, which calls `huggingface_hub.snapshot_download`. `transcribe` does not set `--model_dir`, so the default cache applies.
- The directory follows `huggingface_hub/constants.py` (version 2.4.0): `HF_HUB_CACHE`, then `HUGGINGFACE_HUB_CACHE`, then `$HF_HOME/hub`. `HF_HOME` is `$XDG_CACHE_HOME/huggingface`, or `~/.cache/huggingface`.
- `large-v3-turbo` is the repository `mobiuslabsgmbh/faster-whisper-large-v3-turbo` (`faster_whisper/utils.py`, `_MODELS`). The model is present when one directory `models--mobiuslabsgmbh--faster-whisper-large-v3-turbo/snapshots/<revision>/` has `model.bin` and the file exists. The file is a link to `blobs/`. A download in progress has no link yet, and a broken link is absent.
- The size `1.6 GB` is a constant in `domain/transcript.py`. It is the sum of the files that `faster-whisper` downloads, at revision `0a363e9` on the test machine: 1,621,665,983 bytes. `model.bin` is 1,617,884,929 bytes of it. A new revision of the model can change the size.

## Names and an initial prompt

The program can write a name incorrectly that the caption has. The caption of `FX_Post_055` says `Luma`, and the transcript says `Loom`. Thus `find FX_Post_055 luma` finds no transcript time. The transcript of `FX_Post_002` has no capital letters and no punctuation.
The test checks whether a prompt from the caption, hashtags and creator name corrects names or adds words.

### Decision

`transcribe` gives the program no prompt. The argv has no `--initial_prompt` and no `--hotwords`, also for a post with a caption. The cache file thus needs no record of a prompt, and `VERSION` stays 2.
The skill tells the agent that a transcribed name can be incorrect: use the spelling of the caption, and when `find` gives 0 hits in the transcript, try how the name sounds.

### Measured values

Run on 2026-11-13 on the test machine: `whisper-ctranslate2` 0.5.9, `large-v3-turbo`, CPU, `int8`, with the arguments of the adapter, on the audio of the videos in the cache. No Instagram request. Each run took 18 s to 33 s.

The prompt shapes:

- **None.** The arguments of the adapter.
- **A, sentence.** `--initial_prompt` with the caption as text, then the creator name. Neither caption has hashtags. 94 tokens or less, below the limit of 223.
- **B, word list.** `--initial_prompt` with the words of the caption that have a capital letter, the hashtags and the creator name, separated by commas. For `FX_Post_055`: `Maps, Luma, 14B, 9B, Bloomfield, Demo Studio`. For `FX_Post_002`: the creator name only.
- **B as hotwords.** `--hotwords` with the list of B.

| Reel | Prompt | Segments | Longest segment | `Luma` (3 spoken) | `param` | Sentences | Words not in the speech |
|---|---|---|---|---|---|---|---|
| `FX_Post_055`, Reel of 1:12, speech | None | 13 | 6 s | 0 (3 times `Loom`) | No, `PRAM` | Yes | None |
| `FX_Post_055` | A, sentence | 4 | 25 s | 3 | No, `PRAM` | Yes | `14B` and `9B` for the spoken `14 billion` and `9 billion`, copied from the caption. `in` before `PRAM`. |
| `FX_Post_055` | B, word list | 4 | 25 s | 3 | No, `PRAM` | Yes | None. `backend` became `back-end`. |
| `FX_Post_055` | B as hotwords | 4 | 25 s | 3 | No, `PRAM` | Yes | The same as B |
| `FX_Post_002`, Reel of 0:45, speech | None | 12 | 4 s | Not in the speech | Not in the speech | No: 0 capital letters, 0 sentence ends | None |
| `FX_Post_002` | A, sentence | 9 | 9 s | | | Yes: 9 sentence ends, few commas | `You` at 0:17, with a duration of 0 s. The prompt contains `you`. |
| `FX_Post_002` | B, word list | 2 | 29 s | | | Yes: 11 sentence ends, commas | `You` at 0:17. `in the town square` became `on the Town Square`. |
| `FX_Post_002` | B as hotwords | 2 | 29 s | | | Yes | The same as B |

How the words were examined:

- The transcripts were compared word by word with the run without a prompt. Each difference was examined.
- `14 billion` and `9 billion`: a run without a prompt and with `--word_timestamps True` gave `billion` with a probability of 0.996 and 0.998. The speech thus says `billion`. Prompt B also contains `14B` and `9B`, and kept `billion`.
- `You` at 0:17 of `FX_Post_002`: the run without a prompt gave `a gift for you see our patterns`, each word with a duration. The run with prompt A and `--word_timestamps True` gave `you. You see`, and the second `You` starts and ends at 17.78 s. It has no sound.
- The speaker says `Luma` at 0:13, 0:18 and 0:28.
- `PRAM`: no prompt contains `param`, so no prompt corrected it.

### Reasons

- **Each prompt shape added a word that is not in the speech.** Shape A copied `14B` and `9B` from the caption, and both shapes added `You` to `FX_Post_002`. A false word in a transcript is worse than an incorrect name, because the agent quotes the transcript as what the speaker said.
- **Each prompt made the segments long.** The longest segment grew from 6 s to 25 s, and from 4 s to 29 s. `find` and `frames` give the start of a segment. With a prompt, the hit of `Luma` at 0:28 is in a segment that starts at 0:20. Thus the agent can go to the moment less exactly.
- **The prompt did correct `Luma` and gave sentences.** These were the two aims. The cost above is larger, and the skill gives a workaround for names that costs nothing: the caption gives the spelling, and `find` with the sound of the name gives the time.
- **No prompt corrected `param`.** A prompt corrects only a word that the caption has.

### How comparable tools use a prompt

- **The OpenAI Whisper prompting guide** (developers.openai.com/cookbook/examples/whisper_prompting_guide). The model reads the prompt as the earlier transcript. It follows the style of the prompt, for example capital letters and punctuation, and a glossary can correct "uncommon proper nouns such as names of products, companies, or people". Only the last 224 tokens count. The guide says that these techniques "are not especially reliable".
- **`faster-whisper` 1.2.1** (`get_prompt` in `transcribe.py`). `initial_prompt` is the earlier text of the first 30 s window. `hotwords` goes to the same place in each window. Both are cut to the last `max_length // 2 - 1` tokens, 223. Thus `--hotwords` and `--initial_prompt` gave the same transcript here.

## What was not measured

- The quality of `whisper-ctranslate2` against manual captions. The live run has no reference text. A reading of the 17 segments of `FX_Post_003` found no error.
- The speed on the GPU.
- Languages other than English, and the `--language` option on a real Reel.
- `av` 16 and 17. The live run used `av` 18.1.0.
- A video of more than 1:30.
