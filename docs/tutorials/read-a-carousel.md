# Read your first carousel

In this tutorial you read one Instagram carousel in small steps.
The example uses an invented carousel about a paper model. Replace `FX_Post_017` with a carousel you can read.
The command `instagram-axi` must be on your path.

The output of each command is [TOON](https://toonformat.dev/). A line that shows `...` is shortened here. Your output is complete.
The paths show `~` for your home directory.

**Risk.** The tool sends no cookies and reads one post at a time. It reads the cache first, so a second run of a command sends no request.

## 1. Check the installation

The tool needs the programs `yt-dlp` and `ffmpeg`. A transcript of a Reel also needs `whisper-ctranslate2`.

Run this command:

```bash
instagram-axi doctor
```

```
doctor: examining the programs, Instagram and the cache
programs[4]{program,purpose,version,minimum,state}:
  yt-dlp,downloader,2026.10.26,2026.10.26,correct
  curl_cffi,browser impersonation,0.17.0,0.17.0,correct
  ffmpeg,frame cutter,9.0.2,9.0.2,correct
  whisper-ctranslate2,transcription program,0.5.9,none,present
model:
  name: large-v3-turbo
  state: present
reachability: correct
cookie_mode: off
cache:
  directory: ~/.cache/instagram-axi
  state: writable
help[2]:
  - Run `instagram-axi post <post>` to see the type and the signals of a post
  - Run `instagram-axi --help` to see the commands
problems: 0
```

Each program has the state `correct` or `present`, and the last line is `problems: 0`.
On a new machine, the `model` state can be `absent`. This is not a problem: the first `transcribe` downloads the model, and `download` gives the size.
When `problems` is not 0, `doctor` gives one command for each problem. Run the commands and run `doctor` again.

## 2. Orient

Run this command:

```bash
instagram-axi post FX_Post_017
```

```
post:
  shortcode: FX_Post_017
  type: carousel
  posted: 2026-10-09
  caption: "Build a paper carousel with seven panels. Cut the base and the roof from blue card. Paint the roof before you fold the tabs. Leave the windows open. Add a stripe along the rim. 🎠\n\nSlide a wooden pin through both circles. A small bead will keep each part in place. Use a ruler to mark seven equal spaces for your paper birds. Make each bird a different color.\n\nFold two wings for each bird and attach a loop of cotton thread. Tie each loop to a hole in your roof. Turn your model slowly and adjust ..."
  caption_size: 782 chars and 500 shown
signals:
  items: "carousel, 7 items (4 images, 3 videos)"
  caption: "782 chars, 0 hashtags, 0 mentions"
  counts: "29156 likes, 1285 comments, no views (Instagram gives views only for a Reel)"
  comments: 12 of 1285 loaded
  audio: none (the 3 video items have no audio stream)
  transcript: none (the 3 video items have no audio stream)
  access: no login
  creator: "Craft Lab’s Team (@fx_craft), verified"
items[7]{n,type,size}:
  1,image,1440x1800
  2,image,1170x1463
  3,video,1080x1350
  4,video,1080x1350
  5,image,1170x1463
  6,video,1080x1350
  7,image,1170x1463
help[4]:
  - Run `instagram-axi text FX_Post_017` to read the complete caption and the 12 loaded comments
  - Run `instagram-axi find FX_Post_017 <term>` to find a word in the caption and the comments
  - Run `instagram-axi profile fx_craft` to see the creator and the recent posts
  - "If you can read images, run `instagram-axi slides FX_Post_017` to see 7 slides on 1 contact sheet, about 310000 bytes, in about 25 s"
```

The post is a carousel with 7 items: 4 images and 3 videos. The caption has 782 characters, and the output shows 500.
The `signals` list shows that the 3 videos have no audio, so the post has no transcript.
Only 12 of the 1285 comments are loaded, because the tool reads without a login.
The `help` list shows the commands that you can run next. The first command reads the complete caption.

## 3. Read the text

Run the first hint:

```bash
instagram-axi text FX_Post_017
```

```
caption: "Build a paper carousel with seven panels. Cut the base and the roof from blue card. Paint the roof before you fold the tabs. Leave the windows open. Add a stripe along the rim. 🎠\n\nSlide a wooden pin through both circles. A small bead will keep each part in place. Use a ruler to mark seven equal spaces for your paper birds. Make each bird a different color.\n\nFold two wings for each bird and attach a loop of cotton thread. Tie each loop to a hole in your roof. Turn your model slowly and adjust each string until all seven birds hang at different heights.\n\nNow shine a small lamp through each window. Watch seven shadows turn around your room. Try a warm bulb for sunset or a blue bulb for moonlight. Share a photo of your finished model with a friend. Build again. Enjoy folding!"
caption_size: 782 chars
hashtags[0]:
mentions[0]:
comments: 12 of 1285 total (a sample without a login)
loaded[12]{author,likes,text}:
  @fx_guest_061,0,🪁🌺
  @fx_guest_080,0,🪁🌰
  @fx_guest_010,0,🪁🍃
  @fx_guest_101,0,🪁🍄
  @fx_guest_108,0,I like panel 87!
  ...
help[1]:
  - Run `instagram-axi find FX_Post_017 <term>` to find a word in the caption and the comments
```

The caption is now complete: 782 characters. The `loaded` table shows the comments that the tool has.
The only `help` line is `find`. This post has no transcript, so `text` has no other text to read.
The hint to the slides is in the output of `post`.

## 4. Look at the slides

Look at the images to see how to make the model. Run the last hint of `post`:

```bash
instagram-axi slides FX_Post_017
```

```
slides: 7 on 1 contact sheet (4 images and the covers of 3 videos)
files[1]{path,covers,bytes}:
  ~/.cache/instagram-axi/FX_Post_017/media/sheet-slides-1.jpg,1-7,185195
items[7]{n,type,size}:
  1,image,1440x1800
  2,image,1170x1463
  3,video,1080x1350
  4,video,1080x1350
  5,image,1170x1463
  6,video,1080x1350
  7,image,1170x1463
downloaded: 0
help[3]:
  - Run `instagram-axi slides FX_Post_017 --item 1` to see slide 1 at full size
  - "If you can read images, run `instagram-axi frames FX_Post_017 --item 3` to see frames of video item 3"
  - Run `instagram-axi cache` to see the size of the files in the cache
```

The command writes 1 file. Open the `path` with the image reader of your harness. In Claude Code, use the file read tool.
The contact sheet shows the slides 1 to 7 with their numbers. A video appears as its cover image.
The line `downloaded: 0` shows that the images came from the cache, and the tool sent no request.
Your first run downloads the images, and the line then gives a larger number.

## 5. Look at one slide

Slide 3 is a video. Look at its cover at full size:

```bash
instagram-axi slides FX_Post_017 --item 3
```

```
slides: "item 3 of 7 at full size (the cover of a video, 864x1080)"
files[1]{path,covers,bytes}:
  ~/.cache/instagram-axi/FX_Post_017/media/cover-3.jpg,3,105687
downloaded: 0
help[2]:
  - "If you can read images, run `instagram-axi frames FX_Post_017 --item 3` to see frames of video item 3"
  - Run `instagram-axi slides FX_Post_017 --item 4` to see slide 4 at full size
```

Open the new `path`. The file is one image of 105687 bytes.
The first `help` line gives the frames of the video. The second `help` line gives the next slide.
Run the `--item` command for any slide from 1 to 7.

## 6. Continue

You completed five steps: check, orient, read, look and zoom.
Use these guides for the next tasks:

- [Find what is said in a Reel](../how-to/find-what-is-said-in-a-reel.md)
- [Look at one moment of a Reel](../how-to/look-at-one-moment-of-a-reel.md)

For the exact output and the flags of each command, see the [command reference](../reference/commands.md).
For the reasons for the steps, see the [design](../explanation/design.md).
