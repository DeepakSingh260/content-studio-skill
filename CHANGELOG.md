# Changelog

## 0.1.0

First public version.

- Brief-first workflow: goal (story, clips, pack, explainer), context, audience, platforms and speed, saved as `brief.json`.
- `discover` searches YouTube by views within a time window, running the queries in parallel. `add` registers Instagram, TikTok or any other link yt-dlp can open.
- Whisper transcripts for videos without captions (all Instagram and TikTok videos).
- Story videos: several speakers, bridge cards, a "we agree" close and a sources card, joined with crossfades.
- Cuts snap to real pauses in the audio, with short audio fades.
- `--jobs` for parallel downloads, transcripts and renders; a config file for agent count and models (scout, writer, checker).
- Bundled agents: `transcript-scout`, `quote-checker`, `copywriter`.
- Card text wraps and credit lines shrink to fit; sources download at up to 720p.
- Font and path discovery works on macOS, Linux and Windows.
