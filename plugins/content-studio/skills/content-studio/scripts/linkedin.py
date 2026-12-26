#!/usr/bin/env python3
"""Build a LinkedIn post pack (B2B: founders, CTOs, team leads).

  python3 linkedin.py PACK.json [--only 01,03]

Each post is one of three kinds, decided by its fields:
  clip       -> video post: NN-video.mp4 (the finished clip, unchanged) + NN-thumbnail.jpg (upload as the custom thumbnail)
  card_text  -> image post: NN-card.jpg (1080x1350 text card)
  neither    -> text-only post
Every post also gets NN-post.txt (ready to paste) and, if given, NN-first-comment.txt (links go there, not in the post).
Writes LINKEDIN-PLAN.md with dates, kinds, checks and the credit line.
Writing the posts is Claude's job (see ../SKILL.md and ../reference/linkedin.md); this script only assembles and checks.
"""
import argparse, json, re, shutil
from pathlib import Path
from studio import duration, load_spec, cover, text_card

POST_LIMIT = 3000     # LinkedIn post limit (characters)
HOOK = 210            # roughly what shows before "...see more" on desktop; mobile shows less
MAX_TAGS = 3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pack"); ap.add_argument("--only")
    a = ap.parse_args()
    pack = json.loads(Path(a.pack).read_text())
    out = Path(pack["out"]).expanduser(); out.mkdir(parents=True, exist_ok=True)
    clips_dir = Path(pack.get("clips_dir", ".")).expanduser()
    starts = load_spec(a.pack, pack)
    only = set(a.only.split(",")) if a.only else None
    plan = [f"# LinkedIn plan: {pack['title']}\n", f"Audience: {pack['audience']}\n", f"Post as: {pack.get('author', 'the founder, personal profile')}\n",
            "Before each post: watch the video with sound, upload the thumbnail (video posts: Edit → thumbnail), paste the post, "
            "post the first comment straight after, and answer every comment in the first hour. No music on LinkedIn.\n"]
    problems = []
    for p in pack["posts"]:
        n = p["n"]
        tags = p.get("hashtags", [])
        body = p["post"].strip()
        credit = p.get("credit", "").strip()
        text = body + (f"\n\n{credit}" if credit else "") + (f"\n\n{' '.join(tags)}" if tags else "")
        hook = body.split("\n\n")[0]
        kind = "video" if p.get("clip") else "image" if p.get("card_text") else "text"
        if len(text) > POST_LIMIT:
            problems.append(f"{n}: post is {len(text)} characters (limit {POST_LIMIT})")
        if len(hook) > HOOK:
            problems.append(f"{n}: opening paragraph is {len(hook)} characters; only ~{HOOK} show before 'see more'")
        if len(tags) > MAX_TAGS:
            problems.append(f"{n}: {len(tags)} hashtags (house rule: {MAX_TAGS} or fewer)")
        if re.search(r"https?://|www\.", body):
            problems.append(f"{n}: link in the post body; move it to first_comment (links in the body cut reach)")
        if not body.rstrip().endswith("?") and not p.get("no_question"):
            problems.append(f"{n}: post doesn't end with a question (set no_question: true if that's deliberate)")
        if kind == "video" and not credit:
            problems.append(f"{n}: video post without a credit line")
        info = ""
        if kind == "video":
            src = clips_dir / p["clip"]
            if not src.exists():
                problems.append(f"{n}: clip not found: {src}"); continue
            dur = duration(src); info = f" ({dur:.0f}s)"
            if dur > 90:
                problems.append(f"{n}: video is {dur:.0f}s; LinkedIn feed video does best under ~90s")
        if not only or n in only:
            (out / f"{n}-post.txt").write_text(text)
            if p.get("first_comment"):
                (out / f"{n}-first-comment.txt").write_text(p["first_comment"].strip())
            if kind == "video":
                shutil.copy2(src, out / f"{n}-video.mp4")
                cover(src, p.get("cover_at", 3), p.get("cover_text", ""), pack["brand_line"], out / f"{n}-thumbnail.jpg", starts, pack.get("source_dir"))
            elif kind == "image":
                text_card(p["card_text"], pack["brand_line"], out / f"{n}-card.jpg")
        files = {"video": f"`{n}-video.mp4`{info} + thumbnail `{n}-thumbnail.jpg`", "image": f"image `{n}-card.jpg`", "text": "text only"}[kind]
        plan.append(f"## {n}. {p['date']} — {hook.splitlines()[0][:90]}\n- Kind: {kind}: {files}. Post: `{n}-post.txt` ({len(text)} characters)\n"
                    + (f"- First comment: `{n}-first-comment.txt`\n" if p.get("first_comment") else "")
                    + (f"- Angle: {p['angle']}\n" if p.get("angle") else "")
                    + (f"- Check first: {p['check']}\n" if p.get("check") else ""))
        print(f"OK {n} {kind}{info} post={len(text)} hook={len(hook)}")
    (out / "LINKEDIN-PLAN.md").write_text("\n".join(plan))
    for x in problems:
        print("PROBLEM", x)
    print(f"Pack -> {out}")


if __name__ == "__main__":
    main()
