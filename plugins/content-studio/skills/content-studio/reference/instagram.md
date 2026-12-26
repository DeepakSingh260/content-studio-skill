# Instagram reels that teach

The clips come from the clips path (`reference/clips.md`). This skill turns them into ready-to-post Instagram packs. The script is `scripts/instagram.py`; copy the shape of `examples/instagram-example.json`.

Claude writes the words (step 2). The script builds covers, copies the reels, checks caption limits and writes the posting plan. Nothing is posted: the user posts by hand.

## Steps

1. **Pick the order.** Start with the most surprising clip (concrete and visual). Then alternate a "do this today" tip with a "this could be your career" post. Put clips with weak rights (clip inside a clip, big broadcasters) last. Three posts a week (Mon/Wed/Fri) is the default.
2. **Write each post** in the pack JSON: `cover_text`, `cover_at` (seconds into the clip for the cover frame), `lesson`, `caption`, `credit`, `hashtags`, `alt`, and `check` if something must be verified first.
3. **Build:** `python3 "${CLAUDE_SKILL_DIR}/scripts/instagram.py" <repo>/content/instagram-<batch>.json`. Fix every `PROBLEM` line and rebuild.
4. **Look at the covers.** Stack 4-5 `NN-grid.jpg` files with ffmpeg `hstack` and view them. Check the text is readable and doesn't clash with broadcaster banners. Change `cover_at` if it does.
5. **Report** the pack folder, the plan, and what to check before posting.

## How to write for this audience

- **One idea per post.** First explain the term in plain words (the brand file's field: a trade term, a technical word), then give **one thing to do** that the audience can actually do this week.
- **Career angle every other post** when the audience is students or early-career (the brand file says so): the field needs people, how to start, what counts.
- **First line at most 125 characters** (that's what shows before "more"). Make it a fact or a question, not a scare.
- **No fear, no selling.** Never pitch the brand's paid product to this audience, and never ask them to book a call or run a scan. The call to action is learning: "Free beginner path → link in bio" (bio link: the free learning link in the brand file).
- **Safety and legal lines:** if the topic can hurt someone (electrical work, lockout, hacking, medical), state the safe rule from an official source and never improvise steps. Never explain how to cause harm, including in replies.
- **Attribute every claim to the speaker** ("the speaker says…"). Don't restate their numbers as facts.
- Keep captions at 600-900 characters and use 3-5 hashtags (the script flags more than 5).
- **Alt text for every reel:** who is on screen and the headline.

## Credits (every post)

The caption ends with `🎥 Source: <channel>, "<original title>"`, plus `Shared for commentary; all rights belong to the creator.` Tag the creator if they're on Instagram. The clips already show the credit at the top and on the end card. Ask independent creators for permission first. Expect Instagram to mute or block some broadcaster footage (CNN, BBC, TED); if it does, drop that post rather than editing around it.

## Music

- **Never bake music into the video file.** Add it in the Instagram app when posting, so Instagram handles the licence. A song mixed into the file gets the reel muted or blocked.
- **A brand or business account is commercial use.** Use Meta's Sound Collection, which is cleared for commercial use on Facebook and Instagram, not the general popular-music library. Popular chart songs are only safe from a personal account that isn't promoting a business. Sound Collection tracks don't carry over to TikTok or YouTube.
- **These clips are speech.** Set music to 5-10% so every word stays clear. If the speaker is hard to follow, no music is better.
- **Match the mood to the clip**, not the chart: suspense for a surprising claim, upbeat for tips, cinematic for big claims, lo-fi for careers. Holiday and novelty trends don't fit this content.
- Put a `music` line in each post in the pack JSON. It lands in POSTING-PLAN.md.

## Safety for a young audience (when the brand's audience includes teens)

- Don't use comment-to-DM automations ("comment LEARN") with this audience. Use the bio link or a story link: no private messages to minors and no collecting their details.
- Don't ask followers to share personal information, screenshots of their accounts, or where they go to school.
- Instagram requires users to be at least 13. Write for teenagers and young adults, not children.

## Output

The `out` folder in the pack holds, per post: `NN-reel.mp4`, `NN-cover.jpg` (1080x1920, text inside the 4:5 grid crop), `NN-grid.jpg` (preview of the grid crop) and `NN-caption.txt` (ready to paste). It also holds `POSTING-PLAN.md` with the dates, lessons, alt text and checks.
