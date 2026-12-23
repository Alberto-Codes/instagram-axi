# Find what is said in a Reel

Use this guide to get the speech of a Reel as text, and to find the time of a word.
Use a Reel that you can read. The examples use the invented Reel `FX_Post_003` by @fx_map. It is 1:30 long.

**You need first:** the programs `yt-dlp` and `ffmpeg`, and `whisper-ctranslate2` for the transcript. Run `instagram-axi doctor` to check them.
**Risk:** the tool sends no cookies, reads one post at a time, and reads the cache first. A transcript stays on your machine.

## Steps

1. Orient. Run `post` and read the `transcript` signal.

   ```bash
   instagram-axi post FX_Post_003
   ```

   ```
   post:
     shortcode: FX_Post_003
     type: reel
     posted: 2026-10-01
     caption: "Made with @fx_clock. A small crew takes a paper boat across a model lake. Every wave starts with a single turn of a wheel. ⛵\n\nFor #PaperHarbor we built a town of tiny shops and trees. At dawn we light each window by hand. Our boats carry folded letters from one end of town to the other.\n\nWatch a sailor guide a boat under a low bridge. Look for a red flag at the top of each tower. A bell rings when the boat comes home. We used a second camera to show how a paddle moves under water.\n\nSee ..."
     caption_size: 552 chars and 500 shown
   signals:
     items: "1 video, 1080x1920, 1:30"
     caption: "552 chars, 3 hashtags, 4 mentions"
     counts: "38673 likes, 216 comments, 348824 views"
     comments: 12 of 216 loaded
     audio: "original audio by fx_map, 1:30"
     transcript: "17 segments, 1018 chars"
     access: no login
     creator: "Map Society (@fx_map), verified"
   help[4]:
     - Run `instagram-axi text FX_Post_003` to read the complete caption and the 12 loaded comments
     - "Run `instagram-axi find FX_Post_003 <term>` to find a word in the caption, the comments and the transcript"
     - Run `instagram-axi profile fx_map` to see the creator and the recent posts
     - "If you can read images, run `instagram-axi frames FX_Post_003` to see 12 frames on 1 contact sheet, about 550000 bytes"
   ```

   The Reel has audio, and its transcript has 17 segments. In this example, the transcript is already in the cache.
   Without a transcript, the `transcript` signal shows that no transcript exists yet. Then the next step makes it.

2. Get the transcript. Run `transcribe`.

   ```bash
   instagram-axi transcribe FX_Post_003
   ```

   ```
   transcript: "17 segments in item 1, from the cache"
   size: 1018 chars
   segments[17]{start,end,text}:
     "0:01","0:04",Our harbor wakes up. A bell starts to ring.
     "0:04","0:09","Small boats move past a row of blue houses and under a wooden bridge,"
     "0:10","0:13",each with a little flag and a lamp to guide it back to port.
     "0:14","0:16",Our teams are rowing as one.
     "0:18","0:23","With a steady hand, we steer between two rocks."
     ...
     "1:11","1:18","By dusk, all our boats are back in port."
     "1:20","1:24","When we turn off the lights, one lamp stays on."
   help[2]:
     - "Run `instagram-axi find FX_Post_003 <term>` to find a word in the caption, the comments and the transcript"
     - "If you can read images, run `instagram-axi frames FX_Post_003 --at 0:01` to see the frames near 0:01"
   ```

   The title `from the cache` shows that the tool made no new transcript. On a first run, the tool runs `whisper-ctranslate2` on your machine, and this takes some time.
   Each segment has a start time, an end time and the text.

3. Find a word. Run `find` with the word.

   ```bash
   instagram-axi find FX_Post_003 gull
   ```

   ```
   matches: 1 for 'gull' (2 occurrences)
   searched: "the caption, 12 comments and the transcript of item 1"
   hits[1]{in,time,text}:
     transcript,"0:55","A gull lands on deck, and a second gull waits on shore."
   help[1]:
     - "If you can read images, run `instagram-axi frames FX_Post_003 --at 0:55` to see the frames near 0:55"
   ```

   Each row gives the place of the hit, the time and the text. Here the row is in the transcript, at 0:55.
   The segment says `gull` two times, so `matches` gives `2 occurrences` for the one row.
   The `help` line gives the command that shows the screen at this time. See [Look at one moment of a Reel](look-at-one-moment-of-a-reel.md).

## Handle zero hits

A word that the Reel does not say gives no hit.

```bash
instagram-axi find FX_Post_003 whale
```

```
matches: "0 for 'whale' in the caption, 12 comments and the transcript of item 1"
hits[0]:
help[1]:
  - Run `instagram-axi text FX_Post_003` to read the caption and the comments
```

Try a different spelling or a shorter part of the word. A transcript can write a name incorrectly.
For the flags of `find` and `transcribe`, see the [command reference](../reference/commands.md).
