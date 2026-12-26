#!/usr/bin/env python3
"""Build an Instagram post pack from finished clips.

  python3 instagram.py PACK.json [--only 01,03]

PACK.json lists, per post: the clip file, cover text and frame time, the caption, hashtags, alt text and a date.
Writes to PACK["out"]:
  NN-reel.mp4         the clip, copied unchanged
  NN-cover.jpg        1080x1920 reel cover (frame from the clip + cover text in the 4:5 safe area)
  NN-grid.jpg         1080x1350 crop of the cover, to check how it looks on the profile grid
  NN-caption.txt      caption ready to paste (body + credit + hashtags), with its length checked
  POSTING-PLAN.md     every post in order, with dates, alt text and the checks to do before posting
Writing the captions is Claude's job (see SKILL.md); this script only assembles and checks.
"""
import argparse, json, shutil
from pathlib import Path
from studio import sh, duration, load_spec, cover, grid_crop
CAPTION_LIMIT = 2200      # Instagram caption limit (characters)
FIRST_LINE = 125          # roughly what shows before "more" in the feed
MAX_TAGS = 5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pack"); ap.add_argument("--only")
    a = ap.parse_args()
    pack = json.loads(Path(a.pack).read_text())
    out = Path(pack["out"]).expanduser(); out.mkdir(parents=True, exist_ok=True)
    clips_dir = Path(pack["clips_dir"]).expanduser()
    starts = load_spec(a.pack, pack)  # cover frames come from the clean source video
    source_dir = pack.get("source_dir")
    only = set(a.only.split(",")) if a.only else None
    plan = [f"# Instagram plan: {pack['title']}\n", f"Audience: {pack['audience']}\n",
            "Before each post: watch the reel with sound, check the cover on the grid, paste the caption, add the alt text "
            "(Advanced settings → Accessibility), and tag the original creator where they have an Instagram account.\n"]
    problems = []
    for p in pack["posts"]:
        n = p["n"]
        src = clips_dir / p["clip"]
        if not src.exists():
            problems.append(f"{n}: clip not found: {src}"); continue
        caption = p["caption"].strip() + "\n\n" + p["credit"].strip() + "\n\n" + " ".join(p["hashtags"])
        if len(caption) > CAPTION_LIMIT:
            problems.append(f"{n}: caption is {len(caption)} characters (limit {CAPTION_LIMIT})")
        if len(p["hashtags"]) > MAX_TAGS:
            problems.append(f"{n}: {len(p['hashtags'])} hashtags (house rule: {MAX_TAGS} or fewer)")
        first = p["caption"].strip().splitlines()[0]
        if len(first) > FIRST_LINE:
            problems.append(f"{n}: first line is {len(first)} characters; only ~{FIRST_LINE} show before 'more'")
        dur = duration(src)
        if not only or n in only:
            shutil.copy2(src, out / f"{n}-reel.mp4")
            (out / f"{n}-caption.txt").write_text(caption)
            cv = cover(src, p.get("cover_at", 3), p["cover_text"], pack["brand_line"], out / f"{n}-cover.jpg", starts, source_dir)
            grid_crop(cv, out / f"{n}-grid.jpg")
        plan.append(f"## {n}. {p['date']} — {p['cover_text']}\n- Reel: `{n}-reel.mp4` ({dur:.0f}s). Cover: `{n}-cover.jpg`. Caption: `{n}-caption.txt` ({len(caption)} characters)\n"
                    f"- Lesson: {p['lesson']}\n- Music (add in the Instagram app, volume 5-10%): {p.get('music', 'Sound Collection, low under speech')}\n- Alt text: {p['alt']}\n" + (f"- Check first: {p['check']}\n" if p.get("check") else ""))
        print(f"OK {n} {dur:.0f}s caption={len(caption)}")
    (out / "POSTING-PLAN.md").write_text("\n".join(plan))
    for x in problems:
        print("PROBLEM", x)
    print(f"Pack -> {out}")


if __name__ == "__main__":
    main()
