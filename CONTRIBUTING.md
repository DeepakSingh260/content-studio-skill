# Contributing

Thanks for helping. Content Studio is two things: **instructions for Claude** (the `SKILL.md`, `reference/*.md` and `agents/*.md` files) and **plain Python scripts** that do the searching, cutting and checking. Both kinds of change are welcome.

## Set up

```bash
git clone https://github.com/DeepakSingh260/content-studio-skill.git
cd content-studio-skill
python3 -m pip install pillow pytest
python3 plugins/content-studio/skills/content-studio/scripts/clips.py doctor
```

Fork the repo on GitHub to send changes. To try your copy in Claude Code, add it as a local marketplace from the folder that contains it, then install the plugin:

```bash
claude plugin marketplace add ./content-studio-skill
claude plugin install content-studio@content-studio
```

## Before you open a pull request

- `python3 -m pytest tests` passes. Tests cover the pure functions and need no network, ffmpeg or downloads. Add a test when you change one of them.
- `claude plugin validate .` passes.
- If you changed rendering, render one real clip or story and look at frames from it (the skill's "Check" step). Say in the pull request what you rendered.
- If you changed `SKILL.md` or an agent, keep it short. Every line is read by the model on every run, so tokens cost users money.
- Never commit media, personal brand files, cookies or `content-studio.json`.

## Where things live

| You want to… | Edit |
|---|---|
| change the workflow Claude follows | `plugins/content-studio/skills/content-studio/SKILL.md` |
| change a spec format or add guidance | `skills/content-studio/reference/*.md` |
| add a command or a source platform | `skills/content-studio/scripts/clips.py` |
| change fonts, paths or config defaults | `skills/content-studio/scripts/env.py` |
| change how a clip is cut, captioned or laid out | `skills/youtube-clipper/scripts/render.py`, `captions.py` |
| change Instagram or LinkedIn packs | `skills/content-studio/scripts/instagram.py`, `linkedin.py`, `studio.py` |
| change an agent's job or default model | `plugins/content-studio/agents/*.md` |

## Principles

- **Claude decides, scripts do.** Scripts stay deterministic and testable. Judgement (which moment, what to say) belongs in the skill instructions.
- **Credit and consent come first.** Don't add features that hide sources, strip credits, post automatically or scrape private content.
- **Honest output.** No invented numbers or quotes. Anything that ends up on screen must trace back to a transcript.
- **Cheap by default.** Prefer a faster model or a script over a bigger model, when the result is just as good.

## Reporting a bug

Include the command you ran, the output of `clips.py doctor`, your OS, and the last lines of the error. Don't attach other people's videos. A public link and a timestamp are enough.
