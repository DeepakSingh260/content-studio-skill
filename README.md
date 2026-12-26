# Content Studio

A Claude Code plugin that turns what people are already saying on video into content you can post:

- **Story videos:** several creators making the same point, woven into one vertical video with an opening card, bridge questions, a "we agree" close and a sources card.
- **Clips:** one credited moment per video, 9:16, with a headline, word-by-word captions and a credit end card.
- **Post packs:** Instagram Reels (cover, grid preview, caption, alt text, posting plan) and LinkedIn posts (video, text-only or image card, first comment, plan).

You tell Claude what you want and why. Claude writes a brief, searches YouTube for the most-viewed videos on the topic, adds the Instagram or TikTok links you give it, reads the transcripts with parallel agents, picks and checks the moments, and renders the videos. **Nothing is posted for you.** You review everything and post it yourself.

![Six frames from a story video made by Content Studio: open card, a credited speaker with captions, a bridge question, the next speaker, the "we agree" card and the sources card](docs/images/story-frames.png)

*Frames from a real 27-second story render. The two speakers are demo voices made with text-to-speech for this README, so no one else's footage is shown here. With real sources, each speaker's video sits in the middle band.*

## How a run goes

```mermaid
flowchart LR
    A["<b>Brief</b><br/>goal, context,<br/>audience, speed"] --> B["<b>Discover</b><br/>YouTube by views<br/>+ reel links you add"]
    B --> C["<b>Transcripts</b><br/>captions, or<br/>whisper"]
    C --> D["<b>Pick</b><br/>scout agents in<br/>parallel, cheap model"]
    D --> E["<b>Verify</b><br/>main model checks<br/>every quote"]
    E --> F["<b>Render</b><br/>smooth cuts,<br/>captions, credits"]
    F --> G["<b>Package</b><br/>Instagram and<br/>LinkedIn packs"]
```

You start with one sentence, for example *"Make two reels about how teams lose knowledge when senior techs retire. Educational, for apprentices on Instagram. Fast mode."* Claude asks what's missing, writes `brief.json` with 5-10 search phrases, and runs the scripts below. You can also run every step yourself:

![Terminal session: discover lists the most-viewed videos for the brief's queries, transcripts runs whisper, times finds the cut points, story renders the video](docs/images/terminal-run.png)

*A real run. Discovery returns some off-topic videos too (car repair, data centres). Claude, or you, shortlists from that list before anything is transcribed.*

## Install

Content Studio needs Claude Code, Python 3.9+ and a few tools (see Requirements).

**As a plugin (recommended).** In a terminal:

```bash
claude plugin marketplace add DeepakSingh260/content-studio-skill
claude plugin install content-studio@content-studio
```

Or inside Claude Code: `/plugin marketplace add DeepakSingh260/content-studio-skill`, then `/plugin install content-studio@content-studio`. To update later: `claude plugin marketplace update content-studio`.

**As plain skills.** Clone https://github.com/DeepakSingh260/content-studio-skill and copy `plugins/content-studio/skills/content-studio` and `plugins/content-studio/skills/youtube-clipper` into `~/.claude/skills/` (or a project's `.claude/skills/`). Everything works the same except the bundled agent definitions; Claude then uses general-purpose agents with the same instructions.

Then, in Claude Code, ask for what you want ("make a story reel about…", "find trending videos about … and clip them"). On the first run Claude runs `clips.py doctor`, which lists anything missing and how to install it.

![clips.py doctor output: every required tool marked ok, plus fonts, the render engine, whisper and the config in use](docs/images/doctor.png)

## Requirements

| Tool | Why | Install |
|---|---|---|
| `yt-dlp` | search and download | `pipx install "yt-dlp[default]"` or `brew install yt-dlp` |
| `deno` or `node` | YouTube downloads need a JavaScript runtime | `brew install deno` |
| `ffmpeg` + `ffprobe` | cutting, captions, crossfades | `brew install ffmpeg` / `apt install ffmpeg` |
| Pillow | captions and cards | `pip install pillow` |
| whisper.cpp + a model *(optional)* | transcripts for Instagram, TikTok and videos without captions | `brew install whisper-cpp`, then `python3 plugins/content-studio/skills/youtube-clipper/scripts/transcribe.py --download-model small.en` (~470 MB) |
| OpenCV *(optional)* | face tracking for the `fill` layout | `pip install opencv-python` |

Tested on macOS. Fonts are found automatically on macOS, most Linux distributions and Windows. Set `CONTENT_STUDIO_FONT_BOLD` / `CONTENT_STUDIO_FONT` / `CAPTION_FONT` to any `.ttf` to override.

## Speed and cost: agents and models

Moment-picking is the token-heavy part, so it's split across **scout agents** that run in parallel on a cheaper model. The main model only decides and checks. Pick a speed in the brief, or set it in a config file:

```bash
python3 plugins/content-studio/skills/content-studio/scripts/clips.py config --init   # writes ./content-studio.json
```

```json
{
  "work_root": "~/Documents/Content Studio",
  "jobs": 4,
  "agents": {"max_parallel": 3, "scout_model": "haiku", "writer_model": "sonnet", "checker_model": "haiku"},
  "discover": {"window": "month", "per_query": 15, "min_seconds": 90, "platforms": ["youtube"]},
  "cookies_from_browser": ""
}
```

| Speed | Scouts in parallel | Scout | Writer | Checker | Script jobs |
|---|---|---|---|---|---|
| fast | 6 | haiku | sonnet | haiku | 6 |
| balanced (default) | 3 | haiku | sonnet | haiku | 4 |
| best | 3 | sonnet | your model | sonnet | 4 |

- `max_parallel`: how many agents read transcripts at once. Raise it for big batches.
- `*_model`: `haiku`, `sonnet`, `opus`, `inherit` (your session's model) or a full model ID. The skill passes it on every agent call, so it overrides the defaults in `plugins/content-studio/agents/*.md`.
- `jobs`: how many searches, downloads, transcript fetches and renders the scripts run at once. On one test machine a 4-query search took 5.7 s with 1 job and 1.4 s with 4. Rendering gains little, because ffmpeg already uses every core.

The config is read from `--config FILE`, then `./content-studio.json`, then `~/.config/content-studio/config.json`.

## Sources: YouTube, Instagram, TikTok

- **YouTube:** searched automatically (`discover`), sorted by views within a time window (`hour`, `today`, `week`, `month`, `year`, `any`). Shorts are dropped by default (`--min-seconds`).
- **Instagram (experimental):** there is no public search, and web search rarely indexes single reels. Give Claude reel links, or set `"cookies_from_browser": "chrome"` so yt-dlp can list a creator's reels with *your* logged-in session (`add https://www.instagram.com/<creator>/reels/`). Without a login, profile pages fail. Single reel links sometimes open without one.
- **TikTok and anything else yt-dlp opens:** `clips.py add URL`.

Instagram and TikTok have no downloadable captions, so `transcripts` runs whisper on them.

## The scripts on their own

Everything Claude does can be run by hand. One folder per batch:

```bash
S=plugins/content-studio/skills/content-studio/scripts
python3 $S/clips.py --work ~/clips/demo discover --query "skilled trades shortage" --window year
python3 $S/clips.py --work ~/clips/demo add https://www.tiktok.com/@creator/video/123
python3 $S/clips.py --work ~/clips/demo transcripts VIDEO_ID
python3 $S/clips.py --work ~/clips/demo times my-clips.json
python3 $S/clips.py --work ~/clips/demo --jobs 6 story my-story.json
python3 $S/instagram.py my-instagram-pack.json
```

Example specs and packs are in `plugins/content-studio/skills/content-studio/examples/`. The formats are documented in `reference/`.

## Using other people's videos

This tool cuts excerpts from other people's videos. It credits every one on screen, in the caption and with a link, and its default stance is commentary ("people are saying this, here's what they said, we agree"), not advertising. That doesn't make every use fair. **Ask creators for permission**, especially independent ones; follow each platform's terms; and drop a clip if a platform or a creator objects. Downloading may be against a platform's terms of service. You are responsible for what you post.

## Repository layout

```
.claude-plugin/marketplace.json          this repo as a plugin marketplace
plugins/content-studio/
  .claude-plugin/plugin.json             the plugin
  agents/                                transcript-scout, quote-checker, copywriter (default models in frontmatter)
  skills/content-studio/                 the workflow: SKILL.md, reference/, scripts/, brands/, examples/
  skills/youtube-clipper/                the render engine (cuts, captions, layouts) and a one-video clipper with a preview page
tests/                                   unit tests for the pure functions (no network, no ffmpeg)
```

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md). Good first areas: more platforms in `add`, better Instagram discovery, Linux/Windows testing, new card layouts, and eval cases for the skill.

## License

MIT. See [LICENSE](LICENSE). The bundled fonts in `skills/youtube-clipper/scripts/assets/` are subsets of Geist and Bricolage Grotesque, both under the SIL Open Font License.
