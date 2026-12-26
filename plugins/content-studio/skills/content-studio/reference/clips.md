# Clips and story videos

Turns videos people are watching into 9:16 excerpts. Each finished clip has, top to bottom: a `Source: …` credit, a headline saying what the clip claims, the video over a blurred copy of itself, and word-by-word captions. A single clip ends with a 2.5 s card naming the original video, the channel and the link; a story ends with a sources card. `final/CREDITS.md` and `stories/<name>/CREDITS.md` hold ready-to-paste credits.

## Commands

| Step | Command |
|---|---|
| Find | `clips.py --work W discover --brief W/brief.json` or `--query "..." --query "..."` (`--window hour/today/week/month/year/any`, `--per-query 15`, `--min-seconds 90`, `--append`) |
| Add links | `clips.py --work W add URL …` (Instagram reel, TikTok, YouTube video or playlist; `--limit` items per playlist/profile, `--note` why) |
| Transcripts | `clips.py --work W transcripts ID …` (`--lang`, `--no-whisper`) |
| Cut points | `clips.py --work W times SPEC.json` |
| Clips | `clips.py --work W render SPEC.json [--only 01,03]` |
| Story | `clips.py --work W story STORY.json` |

`trending.tsv` columns: views, seconds, channel, title, id, query, platform, url. `sources.json` remembers where every id came from (YouTube ids stay as they are; other sites get a prefix such as `in-…` for Instagram, `ti-…` for TikTok).

**Speed.** `--jobs N` runs searches, transcript fetches, downloads and excerpt renders in parallel. Measured on one machine: a 4-query search took 5.7 s with 1 job and 1.4 s with 4. Rendering gains little, because ffmpeg already uses every core; most of the time saved comes from the network steps and from running scout agents in parallel.

**Smooth cuts (automatic).** Caption word timings are estimates, often 0.2-0.5 s off, so `render` and `story` move every cut into a real pause in the audio (silence detection, falling back from -38 to -22 dB for speech over music), fade the audio in and out (0.12 s / 0.3 s) and crossfade (0.4 s) between pieces. Set `"smooth": false` on a clip to keep its exact `start`/`end`. To check a cut, compare the loudness of the first and last 0.18 s with mid-speech; pauses read about 20 dB quieter.

**Picture and text.** Sources download at up to 720p (360p looks soft on a 1080x1920 reel; an existing 360p file is reused, so move it aside to upgrade). Credit lines shrink to fit the frame and card text wraps, so long credits and closing lines stay on screen. Set `"layout"` on a clip to `fill` (crop to the speaker's face) when the source is a single talking head and `blur` (default) shows too much empty frame.

## Spec format

```json
{
 "batch": "March 2027",
 "fixes": {"VIDEO_ID": [["misheard", "correct"], ["mill right", "millwright"]]},
 "clips": [
  {"n": "01", "id": "VIDEO_ID", "name": "short-slug",
   "start_phrase": "first words of the clip", "end_phrase": "last words of the thought", "near": 140,
   "credit": "Channel name (Speaker name, role)",
   "headline": "What the speaker claims, in 10 words or fewer"}
 ]
}
```

- `fixes` may be single words or multi-word runs, matched across caption words ignoring case and punctuation. Fix misheard words; never change what someone actually said (stutters stay).
- `times` fills in `start` and `end`. `near` is a rough second count from the transcript, used to find the right occurrence. You can give `start`/`end` directly and skip `times`.

## Story videos

One vertical video that weaves excerpts from different creators into a single argument. Use it when several speakers make the same point: the audience sees that the idea is widely held, then hears that we agree.

```json
{
 "name": "know-how-leaves",
 "clips": "clips-mar-2027.json",
 "brand_line": "TRADES EXPLAINED · YOUR BRAND",
 "bg": "0x0D2137",
 "accent": "0x00B8A9",
 "open": {"text": "When experienced people leave, what they know leaves too.", "sub": "Here's what people across the trades are saying.", "sec": 3.4},
 "segments": [
  {"clip": "01", "label": "Every shop has a Bob"},
  {"clip": "02", "label": "Some companies had to bring their seniors back"},
  {"bridge": "So capture it while they're still here.", "sec": 2.4},
  {"clip": "03", "label": "Film your best tech, step by step"}
 ],
 "close": {"text": "We agree.", "sub": "What it means, in 2-3 short lines.\n\nAt most one line on how the brand follows the same idea.", "sec": 5.5},
 "sources_sec": 4.0
}
```

- `clips` is the clip spec (path relative to the story file); segments reuse its clips by `n`, with optional `start`/`end` overrides.
- `label` replaces the clip's headline for that segment: write labels as steps of one argument.
- `bridge` cards (2-3 s, silent) carry the narrative: a question or a turn, never a fact the speakers didn't say.
- Length: 60-90 s (3 speakers) for LinkedIn; up to ~2.5 min is fine for Instagram. The script warns past 90 s.
- Look at `stories/<name>/check-*.jpg`, build a contact sheet of the segments, and watch it with sound before posting.

## What to pick

- Moments that stand alone, 10-45 s, cut on finished sentences, true to the speaker. Headlines at most about 10 words, never a promise.
- People you can see and name. Skip faceless or AI-narrated channels and audio-only podcasts whose hosts you can't confirm are real.
- Vendor webinars and sponsored shows are usable when the clipped line is the human point; say in the post notes that the source is sponsored.
- Avoid competitors' channels, fear-led or unverified claims, and anything that teaches harm.
- Check every speaker name against the on-screen caption or the video description: auto-captions garble names.

## Setup

- `yt-dlp` (with `[default]` extras) and a JavaScript runtime (`deno` or `node`); without one, YouTube returns HTTP 403.
- `ffmpeg`/`ffprobe` with drawtext, and Pillow (`pip install pillow`).
- Optional, for Instagram/TikTok and videos without captions: whisper.cpp (`whisper-cli`) plus a model (`python3 ../../youtube-clipper/scripts/transcribe.py --download-model small.en`, about 470 MB).
- Don't use yt-dlp's `--download-sections`: it hangs on YouTube's streams. The scripts download whole videos and cut locally.
- `clips.py doctor` checks all of this and prints the fix for anything missing.
