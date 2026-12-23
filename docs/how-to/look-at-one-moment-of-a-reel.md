# Look at one moment of a Reel

Use this guide to see the frames of a Reel, and then the frames near one time.
Use a Reel that you can read. The examples use the invented Reel `FX_Post_003` by @fx_map. It is 1:30 long.
Do this only when the question is about the screen and you can read images.

**You need first:** the programs `yt-dlp` and `ffmpeg`. Run `instagram-axi doctor` to check them.
**Risk:** the tool sends no cookies, reads one post at a time, and reads the cache first. The first `frames` run downloads the video.

## Steps

1. Orient. Run `post` and read the `items` signal and the last `help` line.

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

   The Reel is one video of 1:30. The last `help` line gives the command that shows its frames.

2. See the frames at the scene changes. Run `frames`.

   ```bash
   instagram-axi frames FX_Post_003
   ```

   ```
   frames: 12 from scenes (12 of 39 changes above 0.3)
   source: "video 1080x1920, 1:30"
   files[1]{path,covers,bytes}:
     ~/.cache/instagram-axi/FX_Post_003/media/sheet-frames-1-count12-1.jpg,"0:04.2-1:19.6",283984
   moments[12]{time,reason,text}:
     "0:04.2",scene,Our harbor wakes up. A bell starts to ring.
     "0:13.1",scene,each with a little flag and a lamp to guide it back to port.
     "0:24.4",scene,"With a steady hand, we steer between two rocks."
     ...
     "0:58.1",scene,"A gull lands on deck, and a second gull waits on shore."
     "1:01.1",scene,"A gull lands on deck, and a second gull waits on shore."
     "1:12.2",scene,"By dusk, all our boats are back in port."
     "1:17.3",scene,"By dusk, all our boats are back in port."
     "1:19.6",scene,"By dusk, all our boats are back in port."
   downloaded: 0 (the video is in the cache)
   help[3]:
     - Run `instagram-axi frames FX_Post_003 --max 39` to see all 39 scene changes
     - "If you can read images, run `instagram-axi frames FX_Post_003 --at 0:04` to see 7 frames near 0:04 on 1 contact sheet, about 320000 bytes"
     - Run `instagram-axi cache` to see the size of the files in the cache
   ```

   Open the `path` with the image reader of the harness. In Claude Code, use the file read tool.
   The sheet shows 12 of the 39 scene changes, each with its time. The `text` column gives the speech at that time.
   The line `downloaded: 0 (the video is in the cache)` shows that the command made no download.

3. See the frames near one time. Run `frames` with `--at` and a time from the `moments` table.

   ```bash
   instagram-axi frames FX_Post_003 --at 0:55
   ```

   ```
   frames: "7 at 0:55 (3 s before and after each time)"
   source: "video 1080x1920, 1:30"
   files[1]{path,covers,bytes}:
     ~/.cache/instagram-axi/FX_Post_003/media/sheet-at55-1-window3-max12-1.jpg,"0:52-0:58",215015
   moments[7]{time,reason,text}:
     "0:52",at,All our flags are up.
     "0:53",at,"As we leave the dock, a bird flies past."
     "0:54",at,"As we leave the dock, a bird flies past."
     "0:55",at,"As we leave the dock, a bird flies past."
     "0:56",at,"A gull lands on deck, and a second gull waits on shore."
     "0:57",at,"A gull lands on deck, and a second gull waits on shore."
     "0:58",at,"A gull lands on deck, and a second gull waits on shore."
   downloaded: 0 (the video is in the cache)
   help[2]:
     - "Run `instagram-axi frames FX_Post_003 --at 0:55 --no-sheet` to see the 7 frames at full size"
     - Run `instagram-axi cache` to see the size of the files in the cache
   ```

   Open the new `path`. The sheet has one frame for each second from 0:52 to 0:58, because the screen and the speech do not change at the same moment.
   To see each frame at full size, run the first `help` command.
   To find the time of a word, see [Find what is said in a Reel](find-what-is-said-in-a-reel.md).

For the flags of `frames`, see the [command reference](../reference/commands.md).
