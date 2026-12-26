# Content Studio plugin

Turns what people are saying on YouTube, Instagram and TikTok into credited clips, story videos and ready-to-post Instagram and LinkedIn packs. Start by asking Claude for what you want, for example "make a story reel about why apprentices quit, for Instagram". Claude writes a brief, finds the most-viewed videos on the topic, picks and checks moments with parallel scout agents on a cheaper model, and renders 9:16 videos with smooth cuts, captions and credits. Nothing is posted for you.

- Skills: `content-studio` (the workflow) and `youtube-clipper` (the render engine, plus a one-video clipper with a preview page).
- Agents: `transcript-scout`, `quote-checker`, `copywriter`. Default models are set in each file and can be overridden in `content-studio.json`.
- Setup: run `python3 skills/content-studio/scripts/clips.py doctor` to see what to install (yt-dlp, ffmpeg, a JavaScript runtime, Pillow; whisper.cpp for Instagram and TikTok).

Full guide, configuration and contribution notes: the repository README.
