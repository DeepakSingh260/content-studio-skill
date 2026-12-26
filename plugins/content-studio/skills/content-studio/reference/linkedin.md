# LinkedIn posts (B2B)

Script: `scripts/linkedin.py PACK.json [--only 01,03]`. Example: `examples/linkedin-example.json` (video, text-only and image-card posts).
Claude writes the posts; the script copies videos, makes thumbnails and cards, checks limits and writes `LINKEDIN-PLAN.md`. Nothing is posted: the user posts by hand.

## Post kinds (the script picks by field)

| Kind | Fields | Outputs |
|---|---|---|
| video | `clip` (+ `cover_at`, `cover_text`, `credit`) | `NN-video.mp4`, `NN-thumbnail.jpg`, `NN-post.txt` |
| image card | `card_text` | `NN-card.jpg` (1080x1350), `NN-post.txt` |
| text only | neither | `NN-post.txt` |

Optional on any post: `first_comment` (→ `NN-first-comment.txt`), `angle`, `check`, `hashtags` (≤3), `no_question: true`.
Pack fields: `title`, `audience`, `author`, `clips_dir`, `out`, `brand_line`, `spec` (clip spec, path relative to the pack, for clean thumbnail frames), `source_dir`, `posts`.

## Steps

1. Read the brand file (B2B audience, voice, author, links, rules).
2. Pick the order: the clearest, most relevant clip for the buyer first. Mix in a text-only lesson and an image card every week or so: they give the feed variety and don't depend on someone else's footage. Weakest rights (clip inside a clip, big broadcasters) go last.
3. Write the pack, build, fix every `PROBLEM` line, rebuild.
4. Look at the thumbnails and cards (hstack 3-4 of them and view).
5. Report the folder, the plan and the checks.

## How to write

- **The author is in the brand file** (a person or a company page). Personal profiles usually get more reach; a company page should still sound like people ("we").
- **Hook = the first paragraph, ≤210 characters** (what shows before "see more"; mobile shows less, so put the point in the first line). A fact or a quoted claim, not a question, not a scare.
- **Short paragraphs, one idea each,** with blank lines between. Arrow lists (→) for 2-4 items. 600-1,300 characters is the sweet spot.
- **Attribute every claim** to the speaker ("the speaker said on the show…"). Don't restate their numbers as your facts.
- **Say what it means for the reader's company,** then one concrete thing to check this week.
- **End with one specific question** the reader can answer from experience. The script flags posts that don't end with "?".
- **No pitch in the post.** At most one light line about what the brand does in every 4 posts. The profile, the featured section and the replies do the selling.
- **No links in the post body** (LinkedIn cuts reach). Put the source link or a free resource in `first_comment` and post it straight after.
- **Up to 3 hashtags**, at the end.
- **Never name prospects, customers or private companies** in a post. Public news is fine; quote the official source and check the latest figures (`check`).

## Video on LinkedIn

- Upload the file natively (not a YouTube link). Vertical 9:16 works in the feed and the video tab; under ~90 s does best (the script warns above that).
- Upload `NN-thumbnail.jpg` as the custom thumbnail.
- **No music.** LinkedIn has no music library; the burned-in captions carry it (most people watch muted).
- Credit line in the post (`credit`), the source link in the first comment, and the clip's own on-screen credit and end card.

## Cadence

3 posts a week (Tue/Wed/Thu mornings in the audience's time zone), avoid holiday weeks. Spend 20 minutes after each post replying to comments and commenting on others' posts; that matters as much as the post.
