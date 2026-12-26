---
name: content-studio
description: Turn what people are already saying on YouTube, Instagram and TikTok into credited clips, story videos (several voices, one idea) and ready-to-post Instagram Reels and LinkedIn posts. Starts from a short brief (goal, context, audience, platforms, speed), finds trending videos on the topic, picks moments from transcripts with parallel agents on cheaper models, and renders 9:16 videos with captions, covers and a posting plan. Use when the user asks for reels, clips, a story video, social content, a content pack, LinkedIn or Instagram posts, or "find what's trending about X and clip it".
---

# Content Studio

**brief → discover → transcripts → pick (agents) → verify → render → package.** Claude decides what to say and which moments to use; the scripts search, download, transcribe, cut, caption and check. **Nothing is ever posted or uploaded: the user posts by hand.**

Scripts: `${CLAUDE_SKILL_DIR}/scripts/` (run with `python3`). Every `clips.py` command takes `--work DIR` (one folder per batch, outside any repo), `--jobs N` and `--config FILE`.

```
S="${CLAUDE_SKILL_DIR}/scripts"
python3 "$S/clips.py" doctor                      # first run: tools, fonts, whisper, config
```

## 1. The brief (always first)

Ask with one AskUserQuestion call, skipping anything the user already said:

1. **Goal**: Story video (several voices making one point) / Clips (one moment per video) / Marketing pack (Instagram + LinkedIn posts from clips) / Explainer (teach one idea with credited voices). Several may apply.
2. **Context**: what is this about, what do you believe, what should the viewer take away? (free text; usually comes via "Other" or the user's message)
3. **Audience and platform**: who watches, where it will be posted.
4. **Speed**: Fast & cheap / Balanced (Recommended) / Best quality. See section 4.

Then write `<work>/brief.json` (format: `reference/brief.md`): the goal, context, audience, output platforms, 5-10 **search phrases you derive from the context** (how people would title videos about it, not marketing words), source platforms, time window and speed. Show the user the queries in one line and go on.

## 2. Load the brand

Read the first that exists: `CONTENT.md` at the repo root, then `${CLAUDE_SKILL_DIR}/brands/<name>.md`. If none, copy `brands/TEMPLATE.md` to the repo's `CONTENT.md`, fill what you can from the repo and ask only for what's missing. The brand's rules override the defaults here.

## 3. Find, read, pick, verify, render

| Step | Command / action |
|---|---|
| Discover (YouTube) | `clips.py --work W discover --brief W/brief.json` (most viewed in the window, Shorts dropped; `--window week`, `--append` to add more queries) |
| Add Instagram / TikTok / any link | `clips.py --work W add URL [URL…]` (reels, a playlist; Instagram profiles need `cookies_from_browser` in the config). Ask the user for links or creators they follow; see `reference/brief.md` → Instagram. |
| Shortlist | Read `W/trending.tsv`; drop noise, competitors' channels, faceless/AI-narrated channels. Pick 6-15 likely videos. |
| Transcripts | `clips.py --work W transcripts ID …` (YouTube captions; whisper for videos without, which includes every Instagram/TikTok video) |
| Pick moments | **Scout agents in parallel** (section 4), 1-3 transcripts each, return verbatim start/end phrases, speaker, summary. |
| Verify | Check every quote and name yourself against `W/transcripts/ID.txt` and the video title/description; look at a frame of each source. |
| Spec + times | Write the clip spec, run `clips.py times SPEC` (it fails loudly if a phrase isn't in the transcript). |
| Render | Clips: `clips.py render SPEC`. Story: `clips.py story STORY` (`reference/clips.md`). |
| Check | hstack frames from every output and look at them; fix overflow, wrong names, bad captions; re-render. |
| Package | Instagram: `instagram.py PACK` (`reference/instagram.md`). LinkedIn: `linkedin.py PACK` (`reference/linkedin.md`). Fix every `PROBLEM` line. |

Files: specs and packs (the words) go in the repo (e.g. `content/`); media stays in the work folder (`source/`, `transcripts/`, `final/`, `stories/`, `instagram/`, `linkedin/`). Copy the shapes in `examples/`.

## 4. Agents, models and speed

Read the config (`clips.py config` prints it; `config --init` writes `content-studio.json`). Its `agents` block, overridden by the brief's `speed`:

| Speed | scouts in parallel | scout model | writer model | checker model | `--jobs` |
|---|---|---|---|---|---|
| fast | 6 | haiku | sonnet | haiku | 6 |
| balanced (default) | 3 | haiku | sonnet | haiku | 4 |
| best | 3 | sonnet | inherit | sonnet | 4 |

- **Scouts** read transcripts and return candidate moments. Spawn them in one message, up to `max_parallel`. With the plugin installed use `subagent_type: "content-studio:transcript-scout"`; otherwise a general-purpose agent with the same instructions (copy them from `agents/transcript-scout.md`). Always pass `model: <scout_model>`; it overrides the agent file.
- **Writer** (`content-studio:copywriter`, `writer_model`) drafts captions and posts from verified moments and the brand file, when a pack has many posts. For a few posts, write them yourself.
- **Checker** (`content-studio:quote-checker`, `checker_model`) re-checks quotes, names and timestamps in bulk. It doesn't replace your own final look at what goes on screen.
- Cheaper models find moments; the main model decides. Never publish a scout's quote without checking it in the transcript.

## Stance: educate, credit, agree

Reaction content is commentary, not advertising: *people are saying X → here is what they said, in their words, credited → we agree, and what it means for you.* The brand may say once, at the end, that its own work follows the same idea; never a pitch, offer or feature list. Prefer a story video when several voices agree.

## Rules for every path

- **Credit every clip:** on screen (top line, end or sources card), in the caption, with a link. These are other people's videos: use them as commentary with credit, or with the creator's permission (always ask independent creators). Clips inside clips and big broadcasters are the weakest.
- **Real voices:** skip faceless, synthetic-sounding or AI-narrated sources for "people are saying" segments.
- **Ask before downloading or exporting video** if the user hasn't asked for videos in this request.
- **Music** is never baked in. **No fear, no hype, no invented numbers;** attribute every stat to its speaker.
- **Never sell to young audiences;** no comment-to-DM funnels or collecting their details. **Never name prospects or customers.**
- **Commit only when the user asks.**
