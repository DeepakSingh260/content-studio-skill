#!/usr/bin/env python3
"""Content Studio clip pipeline: find videos people are talking about, pull the moments, cut credited 9:16 clips
or weave several voices into one story video.

  clips.py doctor                                        check tools, fonts, whisper, config
  clips.py config [--init]                               show the settings in use (or write content-studio.json)
  clips.py discover [--brief brief.json] [--query Q]...  search YouTube by views in a time window -> trending.tsv
  clips.py add URL [URL ...]                             add Instagram / TikTok / YouTube links (anything yt-dlp opens)
  clips.py transcripts ID [ID ...]                       YouTube captions, or whisper when a video has none
  clips.py times SPEC.json                               fill exact start/end from the quoted phrases
  clips.py render SPEC.json [--only 01,03]               one clip per moment -> final/NN-name.mp4 + CREDITS.md
  clips.py story STORY.json                              several moments, one narrative -> final/story-NAME.mp4

Global options: --work DIR (batch folder), --jobs N (parallel downloads/transcripts/renders), --config FILE.
Cuts are moved into real pauses in the audio (caption timings are rough), with short audio fades and crossfades,
so nothing starts or stops mid-word. Picking moments is Claude's job: see ../SKILL.md and ../reference/clips.md.
"""
import argparse, base64, json, re, shutil, subprocess, sys, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import CLIPPER, FONT_B, FONT_R, load_config, DEFAULT_CONFIG  # noqa: E402

WINDOWS = {"hour": 1, "today": 2, "week": 3, "month": 4, "year": 5, "any": 0}
FADE = 0.4                    # crossfade between pieces (clip -> end card, segment -> segment)
AFADE_IN, AFADE_OUT = 0.12, 0.3
CFG = dict(DEFAULT_CONFIG)


# ---------- small helpers ----------
def sh(cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if r.returncode:
        sys.exit(f"FAILED: {' '.join(map(str, cmd))[:300]}\n{r.stderr[-1500:]}")
    return r.stdout


def pmap(fn, items, jobs=None):
    """Run fn over items with a thread pool (each item is mostly an ffmpeg / yt-dlp subprocess)."""
    items = list(items)
    jobs = max(1, int(jobs or CFG["jobs"]))
    if jobs == 1 or len(items) < 2:
        return [fn(x) for x in items]
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        return list(ex.map(fn, items))


def ytdlp_base():
    base = ["yt-dlp", "--no-warnings"]
    if CFG.get("cookies_from_browser"):
        base += ["--cookies-from-browser", CFG["cookies_from_browser"]]
    return base


def check_tools():
    missing = [t for t in ("yt-dlp", "ffmpeg", "ffprobe") if not shutil.which(t)]
    if missing:
        sys.exit(f"Missing tools: {', '.join(missing)}. Run `clips.py doctor` for install hints.")


def fmt(t):
    t = int(t)
    return f"{t // 3600:02d}:{t % 3600 // 60:02d}:{t % 60:02d}"


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


# ---------- sources registry: id -> where it came from ----------
def registry(work):
    p = work / "sources.json"
    return json.loads(p.read_text()) if p.exists() else {}


def register(work, rows):
    reg = registry(work)
    for r in rows:
        reg.setdefault(r["id"], {}).update({k: v for k, v in r.items() if k != "id" and v not in (None, "")})
    (work / "sources.json").write_text(json.dumps(reg, indent=1, ensure_ascii=False))


def link(work, vid, t=None):
    """Public link to a source (at a time, when the platform supports it)."""
    r = registry(work).get(vid, {})
    url = r.get("url")
    if not url or r.get("platform", "youtube") == "youtube":
        return f"https://youtu.be/{r.get('yt_id', vid)}" + (f"?t={int(t)}" if t else "")
    return url


def clip_titles(work):
    """id -> (channel, title), from the registry first, then trending.tsv (older batches)."""
    titles = {}
    tsv = work / "trending.tsv"
    if tsv.exists():
        for l in tsv.read_text().splitlines()[1:]:
            p = l.split("\t")
            if len(p) >= 5:
                titles[p[4]] = (p[2], p[3])
    for vid, r in registry(work).items():
        if r.get("title") or r.get("channel"):
            titles[vid] = (r.get("channel", ""), r.get("title", ""))
    return titles


# ---------- discover ----------
def yt_filter(window):
    """YouTube search 'sp' filter: sort by view count, videos only, uploaded within `window`."""
    d = WINDOWS.get(window, 4)
    inner = (b"\x08" + bytes([d]) if d else b"") + b"\x10\x01"
    raw = b"\x08\x03\x12" + bytes([len(inner)]) + inner
    return urllib.parse.quote(urllib.parse.quote(base64.b64encode(raw).decode(), safe=""), safe="")


def load_brief(path):
    return json.loads(Path(path).read_text()) if path else {}


def discover(a, work):
    check_tools()
    brief = load_brief(a.brief)
    dcfg = dict(CFG["discover"])
    dcfg.update(brief.get("discover", {}))
    queries = a.query or brief.get("queries") or []
    if not queries:
        sys.exit("Give search phrases: --query \"...\" (repeatable) or a brief.json with \"queries\".")
    window = a.window or brief.get("window") or dcfg["window"]
    per = a.per_query or dcfg["per_query"]
    min_s = dcfg["min_seconds"] if a.min_seconds is None else a.min_seconds
    sp = yt_filter(window)

    def search(q):
        url = f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(q)}&sp={sp}"
        out = subprocess.run(ytdlp_base() + ["--flat-playlist", "--playlist-end", str(per), "--print",
                                             "%(view_count)s\t%(duration)s\t%(channel)s\t%(title)s\t%(id)s", url],
                             capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
        return [l.split("\t") + [q] for l in out.splitlines() if l.count("\t") == 4]

    rows = [r for rs in pmap(search, queries) for r in rs]
    seen, best = set(), []
    for r in sorted(rows, key=lambda r: -int(r[0]) if r[0].isdigit() else 0):
        if r[4] in seen or not r[1].replace(".", "").isdigit() or float(r[1]) < min_s:
            continue
        seen.add(r[4]); best.append(r)
    write_trending(work, [{"views": r[0], "seconds": r[1], "channel": r[2], "title": r[3], "id": r[4], "query": r[5],
                           "platform": "youtube", "url": f"https://www.youtube.com/watch?v={r[4]}"} for r in best], append=a.append)
    print(f"window: {window}, {len(queries)} queries, min {min_s}s")


def write_trending(work, new_rows, append=False):
    f = work / "trending.tsv"
    cols = ["views", "seconds", "channel", "title", "id", "query", "platform", "url"]
    old = []
    if append and f.exists():
        lines = f.read_text().splitlines()
        hdr = lines[0].split("\t")
        old = [dict(zip(hdr, l.split("\t"))) for l in lines[1:] if l.strip()]
    ids = {r["id"] for r in new_rows}
    rows = [r for r in old if r.get("id") not in ids] + new_rows
    rows.sort(key=lambda r: -int(r["views"]) if str(r.get("views", "")).isdigit() else 0)
    f.write_text("\t".join(cols) + "\n" + "\n".join("\t".join(str(r.get(c, "")).replace("\t", " ") for c in cols) for r in rows))
    register(work, [{"id": r["id"], "url": r["url"], "platform": r["platform"], "channel": r["channel"], "title": r["title"],
                     "yt_id": r.get("yt_id", "")} for r in new_rows])
    for r in new_rows[:30]:
        v = int(r["views"]) if str(r["views"]).isdigit() else 0
        print(f"{v:>11,}  {r['platform'][:9]:9}  {r['channel'][:26]:26}  {r['title'][:64]}  {r['url']}")
    print(f"\n{len(new_rows)} videos -> {f}")


def add(a, work):
    """Register links from any site yt-dlp opens (Instagram reels, TikTok, YouTube, a profile or playlist)."""
    check_tools()

    def meta(url):
        out = subprocess.run(ytdlp_base() + ["--flat-playlist", "--playlist-end", str(a.limit), "--print",
                                             "%(extractor_key)s\t%(id)s\t%(view_count)s\t%(duration)s\t%(channel,uploader)s\t%(title)s\t%(webpage_url,url)s",
                                             url], capture_output=True, text=True, encoding="utf-8", errors="replace")
        rows = []
        for l in out.stdout.splitlines():
            p = l.split("\t")
            if len(p) != 7:
                continue
            ext, vid, views, secs, chan, title, page = p
            plat = re.sub(r"(tab|shorts|ie)$", "", (ext or "web").lower())
            plat = "youtube" if plat.startswith("youtube") else plat
            sid = vid if plat == "youtube" else f"{plat[:2]}-{re.sub(r'[^A-Za-z0-9_-]', '', vid)}"
            rows.append({"views": views if views.isdigit() else "", "seconds": secs.split(".")[0] if secs not in ("NA", "") else "",
                         "channel": "" if chan == "NA" else chan, "title": "" if title == "NA" else title[:150], "id": sid,
                         "query": a.note or "added", "platform": plat, "url": page if page.startswith("http") else url,
                         "yt_id": vid if plat == "youtube" else ""})
        if not rows:
            hint = " (Instagram often needs a login: set \"cookies_from_browser\" in the config)" if "instagram" in url else ""
            print(f"COULD NOT OPEN {url}{hint}: {out.stderr.strip()[-200:]}")
        return rows

    rows = [r for rs in pmap(meta, a.urls) for r in rs]
    if rows:
        write_trending(work, rows, append=True)


# ---------- transcripts ----------
def json3_path(tdir, vid):
    for suf in ("en-orig", "en-US", "en"):
        p = tdir / f"{vid}.{suf}.json3"
        if p.exists():
            return p
    return None


def whisper_transcript(work, vid, lang):
    """No captions (every Instagram/TikTok video, some YouTube): download, then whisper.cpp via the clipper's
    transcribe.py. Writes transcripts/ID.words.json and ID.txt."""
    tdir = work / "transcripts"
    src = download(work, vid)
    wd = tdir / "_whisper" / vid; wd.mkdir(parents=True, exist_ok=True)
    if not (wd / "audio.wav").exists():
        sh(["ffmpeg", "-y", "-v", "error", "-i", src, "-vn", "-ac", "1", "-ar", "16000", wd / "audio.wav"])
    r = subprocess.run([sys.executable, str(CLIPPER / "transcribe.py"), str(wd), "--lang", lang], capture_output=True, text=True)
    if r.returncode or not (wd / "words.json").exists():
        return f"WHISPER FAILED {vid}: {(r.stderr or r.stdout).strip()[-300:]}  (run `clips.py doctor`)"
    shutil.copy(wd / "words.json", tdir / f"{vid}.words.json")
    shutil.copy(wd / "transcript.txt", tdir / f"{vid}.txt")
    return f"OK {vid} (whisper) -> {tdir / (vid + '.txt')}"


def transcripts(a, work):
    check_tools()
    tdir = work / "transcripts"; tdir.mkdir(parents=True, exist_ok=True)
    reg = registry(work)

    def one(vid):
        if (tdir / f"{vid}.words.json").exists() and (tdir / f"{vid}.txt").exists():
            return f"OK {vid} (cached, whisper)"
        plat = reg.get(vid, {}).get("platform", "youtube")
        if plat == "youtube" and not json3_path(tdir, vid):
            yt = reg.get(vid, {}).get("yt_id", vid)
            subprocess.run(ytdlp_base() + ["--skip-download", "--write-auto-subs", "--write-subs", "--sub-langs", "en,en-orig,en-US",
                                           "--sub-format", "json3", "-o", str(tdir / vid), "--", yt], capture_output=True)
        f = json3_path(tdir, vid)
        if not f:
            if a.no_whisper:
                return f"NO CAPTIONS {vid} (whisper skipped)"
            return whisper_transcript(work, vid, a.lang)
        lines, cur, start = [], [], None
        for e in json.loads(f.read_text(encoding="utf-8")).get("events", []):
            t = " ".join(s.get("utf8", "") for s in e.get("segs") or []).replace("\n", " ").strip()
            if not t:
                continue
            start = e["tStartMs"] / 1000 if start is None else start
            cur.append(t)
            if e["tStartMs"] / 1000 - start >= 10:
                lines.append(f"[{fmt(start)}] " + " ".join(cur)); cur, start = [], None
        if cur:
            lines.append(f"[{fmt(start)}] " + " ".join(cur))
        (tdir / f"{vid}.txt").write_text("\n".join(lines))
        return f"OK {vid}: {len(lines)} lines -> {tdir / (vid + '.txt')}"

    for msg in pmap(one, a.ids):
        print(msg)


# ---------- words ----------
def apply_fixes(out, fixes):
    for a, b in fixes:
        aw = a.split()
        if len(aw) == 1:
            for w in out:
                w["w"] = re.sub(r"\b" + re.escape(a) + r"\b", b, w["w"])
            continue
        # Multi-word fix: match a run of words (case and punctuation ignored), spread the replacement over its span.
        key = [norm(x) for x in aw]
        bw, i = b.split(), 0
        while i <= len(out) - len(aw):
            if [norm(w["w"]) for w in out[i:i + len(aw)]] == key:
                s, e = out[i]["s"], out[i + len(aw) - 1]["e"]
                step = (e - s) / max(len(bw), 1)
                new = [{"w": x, "s": round(s + k * step, 2), "e": round(s + (k + 1) * step, 2)} for k, x in enumerate(bw)]
                out[i:i + len(aw)] = new
                i += max(len(new), 1)
            else:
                i += 1
    return out


def json3_words(f):
    """Word timings from YouTube captions: split phrase-level segments into words (timing spread by length),
    drop '>>' speaker markers."""
    raw = []
    for e in json.loads(f.read_text(encoding="utf-8"))["events"]:
        for seg in e.get("segs") or []:
            w = seg["utf8"].strip()
            if w:
                raw.append({"w": w, "s": (e["tStartMs"] + seg.get("tOffsetMs", 0)) / 1000,
                            "end_cap": (e["tStartMs"] + e.get("dDurationMs", 0)) / 1000})
    raw.sort(key=lambda x: x["s"])
    out = []
    for i, x in enumerate(raw):
        nxt = raw[i + 1]["s"] if i + 1 < len(raw) else x["end_cap"]
        en = min(x["end_cap"], nxt) if x["end_cap"] > x["s"] else nxt
        e = max(en, x["s"] + 0.08)
        parts = x["w"].split()
        tot, t0 = sum(len(p) + 1 for p in parts), x["s"]
        for p in parts:
            t1 = t0 + (e - x["s"]) * (len(p) + 1) / tot
            out.append({"w": p, "s": round(t0, 2), "e": round(t1, 2)}); t0 = t1
    return [w for w in out if w["w"] != ">>"]


def words_for(work, vid, fixes):
    tdir = work / "transcripts"
    if (tdir / f"{vid}.words.json").exists():          # whisper: already word level
        out = json.loads((tdir / f"{vid}.words.json").read_text())
    else:
        f = json3_path(tdir, vid)
        if not f:
            sys.exit(f"No transcript for {vid}: run `transcripts {vid}` first.")
        out = json3_words(f)
    return apply_fixes(out, fixes)


# ---------- times ----------
def times(a, work):
    spec = json.loads(Path(a.spec).read_text())
    for c in spec["clips"]:
        if not c.get("start_phrase"):
            continue
        w = words_for(work, c["id"], spec.get("fixes", {}).get(c["id"], []))
        toks = [norm(x["w"]) for x in w]

        def find(ph, lo, hi):
            p = [norm(t) for t in ph.split()]
            return [i for i in range(len(toks) - len(p) + 1) if toks[i:i + len(p)] == p and lo <= w[i]["s"] <= hi]
        near = float(c.get("near", c.get("start", 0)))
        s = find(c["start_phrase"], near - 40, near + 40)
        if not s:
            print(f"{c['n']} START NOT FOUND: {c['start_phrase']}"); continue
        e = find(c["end_phrase"], w[s[0]]["s"], w[s[0]]["s"] + 95)
        if not e:
            print(f"{c['n']} END NOT FOUND: {c['end_phrase']}"); continue
        ei = e[0] + len(c["end_phrase"].split()) - 1
        c["start"], c["end"] = round(max(0, w[s[0]]["s"] - 0.25), 2), round(w[ei]["e"] + 0.5, 2)
        print(f"{c['n']} {c['start']}-{c['end']} ({c['end'] - c['start']:.1f}s) next: '{' '.join(x['w'] for x in w[ei + 1:ei + 4])}'")
    Path(a.spec).write_text(json.dumps(spec, indent=1, ensure_ascii=False))


# ---------- download ----------
def download(work, vid):
    src = work / "source" / f"{vid}.mp4"
    src.parent.mkdir(parents=True, exist_ok=True)
    if src.exists():
        return src
    r0 = registry(work).get(vid, {})
    target = r0.get("url") if r0.get("platform", "youtube") != "youtube" else r0.get("yt_id", vid)
    tmp = src.with_suffix(".part.mp4")
    err = ""
    # 720p: 360p looks soft on a 1080x1920 reel. Last entry: whatever the site offers.
    for fmt_ in ("bv*[height<=720][ext=mp4]+ba[ext=m4a]/b[height<=720][ext=mp4]", "b[height<=720]/bv*[height<=720]+ba", "b"):
        try:
            r = subprocess.run(ytdlp_base() + ["-f", fmt_, "--merge-output-format", "mp4", "-o", str(tmp), "--", target],
                               capture_output=True, text=True, timeout=1200)
            err = r.stderr
        except subprocess.TimeoutExpired:
            err = "timed out after 20 min"; continue
        if r.returncode == 0 and tmp.exists():
            tmp.rename(src)  # only a finished file gets the real name, so nothing cuts a half-downloaded video
            return src
    sys.exit(f"Download failed for {vid}: {err[-500:]}")


# ---------- render helpers ----------
def fit_text(text, font, max_w=960, size=46, min_size=28):
    """Wrap each line of text to max_w pixels, shrinking the font (down to min_size) until the block fits
    without extra wrapping; at min_size, wrap. Returns (wrapped text, font size)."""
    from PIL import ImageFont

    def wrap(sz):
        f = ImageFont.truetype(font, sz); out = []
        for para in text.split("\n"):
            line = ""
            for w in para.split(" "):
                t = (line + " " + w).strip()
                if line and f.getlength(t) > max_w:
                    out.append(line); line = w
                else:
                    line = t
            out.append(line)
        return out, max(f.getlength(l) for l in out) if out else 0
    for sz in range(size, min_size - 1, -2):
        lines, widest = wrap(sz)
        if widest <= max_w and len(lines) == text.count("\n") + 1:
            return "\n".join(lines), sz
    return "\n".join(wrap(min_size)[0]), min_size


def probe_dur(f):
    return float(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]).strip())


def silences(src, a, b):
    """Pauses in the source audio between a and b seconds, as (start, end) in source time. Tries stricter
    thresholds first, then looser ones, so speech over background music still finds its breaths."""
    a = max(0.0, a)
    for db in (-38, -32, -27, -22):
        r = subprocess.run(["ffmpeg", "-v", "info", "-ss", f"{a:.2f}", "-t", f"{b - a:.2f}", "-i", str(src), "-vn",
                            "-af", f"silencedetect=noise={db}dB:d=0.12", "-f", "null", "-"], capture_output=True, text=True).stderr
        st = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", r)]
        en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r)]
        gaps = [(a + max(s, 0), a + e) for s, e in zip(st, en)]
        if len(st) > len(en):
            gaps.append((a + st[-1], b))
        if gaps:
            return gaps
    return []


def smooth_cut(src, start, end):
    """Move start/end from caption timings (often 0.2-0.5 s off) into real pauses in the audio. `start` is
    ~0.25 s before the first word and `end` ~0.5 s after the last word, as `times` writes them."""
    w0, w1 = start + 0.25, end - 0.5
    g = [x for x in silences(src, w0 - 1.3, w0 + 0.45) if x[1] <= w0 + 0.45]
    if g:
        s, e = min(g, key=lambda x: abs(x[1] - w0))
        new_start = max(s, e - 0.22)
    else:
        new_start = max(0, w0 - 0.4)
    g = [x for x in silences(src, w1 - 0.6, w1 + 1.4) if x[0] >= w1 - 0.6]
    if g:
        s, e = min(g, key=lambda x: abs(x[0] - w1))
        new_end = min(e, s + 0.35)
    else:
        new_end = w1 + 0.6
    return round(new_start, 2), round(new_end, 2)


def place_source(src, dst):
    if dst.exists() or dst.is_symlink():
        return
    try:
        dst.symlink_to(src)
    except OSError:              # Windows without symlink rights
        shutil.copy(src, dst)


def make_body(work, spec, c, headline, tag, fade_video_in=True):
    """Cut one excerpt: smooth cut points, blurred-backdrop layout and word captions (clipper engine), then the
    credit line and headline on top, with short audio fades. Each tag gets its own build folder, so excerpts
    from the same video can render in parallel. Returns (path, start, end)."""
    from captions import hook_png
    vid = c["id"]
    src = download(work, vid)
    wd = work / "build" / vid / tag; wd.mkdir(parents=True, exist_ok=True)
    place_source(src, wd / "source.mp4")
    p = json.loads(sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", src]))
    (wd / "meta.json").write_text(json.dumps({"width": p["streams"][0]["width"], "height": p["streams"][0]["height"],
                                              "duration": float(p["format"]["duration"]), "channel": c["credit"], "title": vid}))
    (wd / "words.json").write_text(json.dumps(words_for(work, vid, spec.get("fixes", {}).get(vid, []))))
    s, e = smooth_cut(src, float(c["start"]), float(c["end"])) if c.get("smooth", True) else (float(c["start"]), float(c["end"]))
    cid = f"c{tag}"
    (wd / "clips.json").write_text(json.dumps([{"id": cid, "start": s, "end": e, "layout": c.get("layout", "blur"), "snap": False,
                                               "captions": "original", "hook": "", "zoom": 1.0, "title": c.get("name", tag)}]))
    sh([sys.executable, CLIPPER / "render.py", wd, "--only", cid])
    cut = wd / "clips" / f"{cid}.mp4"
    dur = probe_dur(cut)
    credit, csz = fit_text("Source: " + c["credit"], FONT_B, 1000, 34, 24)
    tf = wd / f"credit-{tag}.txt"; tf.write_text(credit)
    hp = wd / f"head-{tag}.png"; hook_png(headline, hp, fg="#ffffff", outline=True, w=1080, h=440)
    vfade = ",fade=t=in:st=0:d=0.25" if fade_video_in else ""
    body = wd / f"body-{tag}.mp4"
    sh(["ffmpeg", "-y", "-v", "error", "-i", cut, "-loop", "1", "-i", hp, "-filter_complex",
        f"[0:v]drawtext=fontfile='{FONT_B}':textfile='{tf}':fontsize={csz}:fontcolor=white:x=(w-text_w)/2:y=70:box=1:boxcolor=black@0.55:boxborderw=14[c];"
        f"[c][1:v]overlay=0:170{vfade}[v];[0:a]afade=t=in:st=0:d={AFADE_IN},afade=t=out:st={max(0, dur - AFADE_OUT):.2f}:d={AFADE_OUT}[a]",
        "-map", "[v]", "-map", "[a]", "-t", f"{dur:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k", body])
    return body, s, e


def card(out, sec, text, sub="", bg="0x0b1220", fg="#ffffff", sub_color="white@0.85", top=None, accent="0x00B8A9"):
    """A still card with silent audio: big centred text, optional smaller text under it (wrapped to fit),
    optional brand line on top."""
    from captions import hook_png
    out.parent.mkdir(parents=True, exist_ok=True)
    hp = out.with_suffix(".png"); hook_png(text, hp, fg=fg, outline=False, w=1080, h=720)
    filt = f"[0:v][1:v]overlay=0:{430 if sub else 600}"
    if sub:
        st = out.with_suffix(".sub.txt"); wrapped, sz = fit_text(sub, FONT_R, 940, 40, 40); st.write_text(wrapped)
        filt += f",drawtext=fontfile='{FONT_R}':textfile='{st}':fontsize={sz}:line_spacing={sz // 3}:fontcolor={sub_color}:x=(w-text_w)/2:y=1170"
    if top:
        tt = out.with_suffix(".top.txt"); tt.write_text(top)
        filt += f",drawtext=fontfile='{FONT_B}':textfile='{tt}':fontsize=32:fontcolor={accent}:x=(w-text_w)/2:y=260"
    sh(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={bg}:s=1080x1920:r=30:d={sec}", "-loop", "1", "-t", f"{sec}", "-i", hp,
        "-f", "lavfi", "-t", f"{sec}", "-i", "anullsrc=r=48000:cl=stereo", "-filter_complex", filt + "[v]",
        "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", out])
    return out


def join(pieces, dst, fade=FADE):
    """Join clips with a crossfade in picture and sound between each pair (no hard cuts)."""
    durs = [probe_dur(p) for p in pieces]
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for p in pieces:
        cmd += ["-i", str(p)]
    f = [f"[{i}:v]fps=30,format=yuv420p,setsar=1,settb=AVTB[v{i}];[{i}:a]aresample=48000,aformat=channel_layouts=stereo[a{i}]" for i in range(len(pieces))]
    lv, la, t = "v0", "a0", durs[0]
    for i in range(1, len(pieces)):
        f.append(f"[{lv}][v{i}]xfade=transition=fade:duration={fade}:offset={t - fade:.3f}[xv{i}]")
        f.append(f"[{la}][a{i}]acrossfade=d={fade}:c1=tri:c2=tri[xa{i}]")
        lv, la, t = f"xv{i}", f"xa{i}", t + durs[i] - fade
    cmd += ["-filter_complex", ";".join(f), "-map", f"[{lv}]", "-map", f"[{la}]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(dst)]
    sh(cmd)
    bad = subprocess.run(["ffmpeg", "-v", "error", "-i", str(dst), "-f", "null", "-"], capture_output=True, text=True).stderr.strip()
    return probe_dur(dst), bad


def predownload(work, ids):
    """Fetch every source once, in parallel, before rendering (two renders never download the same file)."""
    pmap(lambda v: download(work, v), sorted(set(ids)))


# ---------- render: one clip per moment ----------
def render(a, work):
    check_tools()
    spec = json.loads(Path(a.spec).read_text())
    only = set(a.only.split(",")) if a.only else None
    titles = clip_titles(work)
    for d in ("final", "endcards", "build"):
        (work / d).mkdir(parents=True, exist_ok=True)
    todo = [c for c in spec["clips"] if not only or c["n"] in only]
    predownload(work, [c["id"] for c in todo])

    def one(c):
        n, vid, name = c["n"], c["id"], c["name"]
        body, s, e = make_body(work, spec, c, c["headline"], n)
        chan, title = titles.get(vid, (c.get("channel", c["credit"]), c.get("title", "")))
        st = int(float(c["start"])); ts = f"{st // 60}:{st % 60:02d}"
        endc = card(work / "endcards" / f"{n}.mp4", 2.5 + FADE, f'Clip from "{title}"' if title else "Clip credit",
                    sub=f"{chan}\n\n{link(work, vid)}  at {ts}\n\nShared for commentary.\nAll rights belong to the creator.")
        dst = work / "final" / f"{n}-{name}.mp4"
        dur, bad = join([body, endc], dst)
        sh(["ffmpeg", "-v", "error", "-y", "-ss", "5", "-i", dst, "-frames:v", "1", "-vf", "scale=360:-2", work / "final" / f"{n}-check.jpg"])
        return f"MADE {dst} {dur:.1f}s  cut {s}-{e}{'  DECODE ERRORS' if bad else ''}"

    for msg in pmap(one, todo):
        print(msg)
    credits = ["# Credits\n", "Short excerpts shared for commentary. All rights belong to the creators. Credit and tag them in every post.\n"]
    for c in spec["clips"]:  # always the whole batch, even with --only
        chan, title = titles.get(c["id"], (c.get("channel", c["credit"]), c.get("title", "")))
        st = int(float(c.get("start", 0)))
        credits.append(f"## {c['n']} — {c['name']}\n- Headline: {c['headline']}\n- Original: \"{title}\" — {chan}\n- Link: {link(work, c['id'], st)}\n"
                       f"- Post credit: Source: {c['credit']} — \"{title}\", {link(work, c['id'])}\n")
    (work / "final" / "CREDITS.md").write_text("\n".join(credits))


# ---------- story: several excerpts woven into one narrative video ----------
def story(a, work):
    """One video from a story spec: an opening card with the shared idea, each speaker in turn (with a label),
    short bridge cards between them, a closing card, and a sources card. Joined with crossfades. Excerpts
    render in parallel; the order in the spec is the order on screen."""
    check_tools()
    sp = Path(a.spec)
    st = json.loads(sp.read_text())
    clip_spec = json.loads((sp.parent / st["clips"]).read_text())
    by_n = {c["n"]: c for c in clip_spec["clips"]}
    titles = clip_titles(work)
    bg, top, accent = st.get("bg", "0x0b1220"), st.get("brand_line", ""), st.get("accent", "0x00B8A9")
    name = st["name"]
    out_dir = work / "stories" / name; out_dir.mkdir(parents=True, exist_ok=True)

    jobs = []
    for k, seg in enumerate(st["segments"], 1):
        if "bridge" in seg:
            jobs.append(("bridge", k, seg, None))
        else:
            c = dict(by_n[seg["clip"]])
            c.update({key: seg[key] for key in ("start", "end") if key in seg})
            jobs.append(("clip", k, seg, c))
    predownload(work, [c["id"] for kind, _, _, c in jobs if kind == "clip"])

    def build(job):
        kind, k, seg, c = job
        if kind == "bridge":
            return card(out_dir / f"{k:02d}-bridge.mp4", float(seg.get("sec", 2.4)), seg["bridge"], sub=seg.get("sub", ""),
                        bg=bg, top=top, accent=accent), None
        body, s, e = make_body(work, clip_spec, c, seg.get("label") or c["headline"], f"s{name[:12]}-{k:02d}", fade_video_in=False)
        print(f"  segment {k:02d}: clip {c['n']} {s}-{e} ({e - s:.1f}s)", flush=True)
        c = dict(c, start=s, end=e)
        return body, c

    built = pmap(build, jobs)
    o, cl = st["open"], st["close"]
    pieces = [card(out_dir / "00-open.mp4", float(o.get("sec", 3.0)), o["text"], sub=o.get("sub", ""), bg=bg, top=top, accent=accent)]
    pieces += [b for b, _ in built]
    used = [c for _, c in built if c]
    srcs = []
    for c in used:
        line = f"{c['credit']}\n{link(work, c['id'])}"
        if line not in srcs:
            srcs.append(line)
    pieces.append(card(out_dir / "98-close.mp4", float(cl.get("sec", 3.5)), cl["text"], sub=cl.get("sub", ""), bg=bg, top=top, accent=accent))
    pieces.append(card(out_dir / "99-sources.mp4", float(st.get("sources_sec", 3.5)), "Sources",
                       sub="\n\n".join(srcs) + "\n\nShared for commentary and education.\nAll rights belong to the creators.", bg=bg, top=top, accent=accent))
    dst = work / "final" / f"story-{name}.mp4"
    (work / "final").mkdir(parents=True, exist_ok=True)
    dur, bad = join(pieces, dst)
    for t in (1.5, dur / 2, dur - 2):
        sh(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", dst, "-frames:v", "1", "-vf", "scale=360:-2", out_dir / f"check-{int(t):03d}.jpg"])
    warn = "  (over 90 s: fine for Instagram, long for LinkedIn)" if dur > 90 else ""
    print(f"MADE {dst} {dur:.1f}s{warn}{'  DECODE ERRORS' if bad else ''}")
    (out_dir / "CREDITS.md").write_text("# Sources\n\n" + "\n".join(
        f"- {c['credit']}: \"{titles.get(c['id'], ('', c.get('title', '')))[1]}\", {link(work, c['id'], float(c['start']))}" for c in used)
        + "\n\nShared for commentary and education. All rights belong to the creators.\n")


# ---------- setup ----------
def doctor(a, work):
    ok = True
    for t, how in (("yt-dlp", "pipx install 'yt-dlp[default]'  (or brew install yt-dlp)"), ("ffmpeg", "brew install ffmpeg / apt install ffmpeg"),
                   ("ffprobe", "comes with ffmpeg")):
        found = shutil.which(t)
        print(f"{'ok      ' if found else 'MISSING '} {t:9} {'' if found else how}")
        ok = ok and bool(found)
    js = shutil.which("deno") or shutil.which("node")
    print(f"{'ok      ' if js else 'MISSING '} {'js':9} {'' if js else 'brew install deno  (YouTube downloads need a JavaScript runtime; node also works)'}")
    ok = ok and bool(js)
    try:
        import PIL  # noqa: F401
        print("ok       Pillow")
    except ImportError:
        print("MISSING  Pillow    pip install pillow"); ok = False
    print(f"ok       fonts     {FONT_B} | {FONT_R}")
    print(f"ok       engine    {CLIPPER}")
    from common import find_model
    m = find_model()
    wc = shutil.which("whisper-cli") or shutil.which("whisper-cpp")
    print(f"{'ok      ' if (m and wc) else 'optional'} whisper   {m or 'no model'} | {wc or 'no whisper-cli'}"
          + ("" if (m and wc) else "\n                   needed for Instagram/TikTok and videos without captions: brew install whisper-cpp, then\n"
                                   f"                   python3 {CLIPPER / 'transcribe.py'} --download-model small.en   (~470 MB)"))
    cfg, path = load_config(a.config)
    print(f"ok       config    {path or 'built-in defaults (run `clips.py config --init` to customise)'}")
    sys.exit(0 if ok else 1)


def config_cmd(a, work):
    cfg, path = load_config(a.config)
    if a.init:
        dst = Path.cwd() / "content-studio.json"
        if dst.exists():
            sys.exit(f"{dst} already exists; edit it.")
        dst.write_text(json.dumps(DEFAULT_CONFIG, indent=2) + "\n")
        print(f"wrote {dst}")
        return
    print(f"# from: {path or 'built-in defaults'}")
    print(json.dumps(cfg, indent=2))


def main():
    global CFG
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", help="batch folder (default: <work_root>/batch from the config)")
    ap.add_argument("--jobs", type=int, help="parallel downloads/transcripts/renders (default from config, 4)")
    ap.add_argument("--config", help="config file (default: ./content-studio.json, then ~/.config/content-studio/config.json)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor")
    c = sub.add_parser("config"); c.add_argument("--init", action="store_true")
    for name in ("discover", "trending"):          # `trending` kept as the old name
        t = sub.add_parser(name)
        t.add_argument("--brief"); t.add_argument("--query", action="append"); t.add_argument("--window", choices=list(WINDOWS))
        t.add_argument("--per-query", type=int); t.add_argument("--min-seconds", type=int)
        t.add_argument("--append", action="store_true", help="keep rows already in trending.tsv")
    d = sub.add_parser("add"); d.add_argument("urls", nargs="+"); d.add_argument("--limit", type=int, default=10, help="max items from a profile/playlist link")
    d.add_argument("--note", help="why these were added (shows in the query column)")
    s = sub.add_parser("transcripts"); s.add_argument("ids", nargs="+"); s.add_argument("--lang", default="en"); s.add_argument("--no-whisper", action="store_true")
    m = sub.add_parser("times"); m.add_argument("spec")
    r = sub.add_parser("render"); r.add_argument("spec"); r.add_argument("--only")
    y = sub.add_parser("story"); y.add_argument("spec")
    a = ap.parse_args()
    CFG, _ = load_config(a.config)
    if a.jobs:
        CFG["jobs"] = a.jobs
    work = Path(a.work or Path(CFG["work_root"]).expanduser() / "batch").expanduser()
    work.mkdir(parents=True, exist_ok=True)
    {"doctor": doctor, "config": config_cmd, "discover": discover, "trending": discover, "add": add, "transcripts": transcripts,
     "times": times, "render": render, "story": story}[a.cmd](a, work)


if __name__ == "__main__":
    main()
