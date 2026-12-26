# The brief

Every run starts here. The brief says what to make and why; the search phrases come from it, and `discover --brief` reads it. Save it as `<work>/brief.json`.

```json
{
 "goal": ["story", "pack"],
 "context": "Experienced technicians are retiring and what they know leaves with them. We believe the fix is to capture it in the work itself, job by job. Viewers should leave with one thing to do this week.",
 "audience": "Maintenance techs, millwrights and apprentices in Canada, about 18-30",
 "platforms_out": ["instagram"],
 "count": 2,
 "sources": ["youtube", "instagram"],
 "queries": ["skilled trades knowledge transfer", "retiring workers knowledge loss", "tribal knowledge maintenance",
             "senior technician mentor apprentice", "remote expert technician", "maintenance records save money"],
 "window": "year",
 "speed": "balanced",
 "discover": {"per_query": 12, "min_seconds": 90},
 "notes": "Avoid competitors' channels. Prefer people on camera."
}
```

| Field | Meaning |
|---|---|
| `goal` | `story` (several voices, one idea), `clips` (one moment each), `pack` (Instagram/LinkedIn posts from clips), `explainer` (teach one idea with credited voices). |
| `context` | The user's words: the topic, what they believe, what the viewer should take away. Everything else is chosen to serve this. |
| `audience`, `platforms_out` | Who watches and where it goes. Decides length (LinkedIn: ≤90 s; Instagram: up to ~2.5 min for a story), tone and calls to action. |
| `count` | How many finished videos or posts. |
| `sources` | Where to look: `youtube`, `instagram`, `tiktok`, `links` (the user's own list). |
| `queries` | 5-10 phrases **you derive from the context**: how creators would title a video about it, from several angles (the problem, the cost, the people, the fix). Not slogans. |
| `window` | `hour`, `today`, `week`, `month`, `year`, `any`. "Trending" usually means `month`; evergreen topics need `year`. If a month window returns noise, widen it. |
| `speed` | `fast`, `balanced`, `best`: sets agent count and models (SKILL.md, section 4). |

## Goal recipes

- **Story:** 3-5 speakers who agree, 10-35 s each, ordered as an argument (the problem → why it matters → what people do about it). Open card states the shared idea, bridges ask the next question, close card says "we agree" and one thing to do.
- **Clips:** one strong, self-contained moment per video, 15-60 s, with a headline true to the speaker.
- **Pack:** clips first, then `instagram.py` / `linkedin.py`. Mix in a text-only or image-card post now and then (no footage rights needed).
- **Explainer:** one idea, taught in plain words, with 1-3 short credited voices as proof.

## Instagram and TikTok

There is no public search for Instagram, and web search rarely indexes single reels, so discovery there needs the user:

1. **Links:** ask the user for reels or creators they follow; `clips.py add URL …` registers them (views and duration when the site gives them).
2. **A creator's recent reels:** set `"cookies_from_browser": "chrome"` (or `firefox`, `safari`, `edge`) in the config so yt-dlp uses the user's own logged-in browser session, then `add https://www.instagram.com/<creator>/reels/ --limit 12`. This reads the user's cookies locally; say so and ask before turning it on.
3. TikTok links usually open without a login.

Instagram and TikTok videos have no downloadable captions: `transcripts` runs whisper on them automatically (needs whisper.cpp and a model; `clips.py doctor` checks). Short reels are often music over text; skip ones with no speech.
