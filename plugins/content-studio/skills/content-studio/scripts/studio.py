"""Shared helpers for content-studio scripts: tool PATH, shell runner, cover and card images."""
import json, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from env import FONT_B  # noqa: E402  (also puts the clipper engine on sys.path and tools on PATH)


def sh(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"FAILED: {' '.join(map(str, cmd))[:200]}\n{r.stderr[-800:]}")
    return r.stdout


def duration(path):
    return float(sh(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]))


def load_spec(pack_path, pack):
    """Map clip file name -> (video id, start) from the clip spec the pack points at (path relative to the pack)."""
    if not pack.get("spec"):
        return {}
    spec = json.loads((Path(pack_path).parent / pack["spec"]).expanduser().read_text())
    return {f"{c['n']}-{c['name']}.mp4": (c["id"], float(c["start"])) for c in spec["clips"]}


def cover(clip, at, text, brand_line, out, starts=None, source_dir=None, brand_color="0xFED50C"):
    """1080x1920 cover: a clean frame (from the source video when available, so no burned-in captions),
    blurred-fill layout, darkened, cover text in the middle third (inside the 4:5 grid crop), brand line underneath."""
    from captions import hook_png
    out = Path(out); tmp_f = out.with_suffix(".frame.jpg"); tmp_t = out.with_suffix(".text.png")
    vid, st = (starts or {}).get(Path(clip).name, (None, 0))
    src_vid = Path(source_dir).expanduser() / f"{vid}.mp4" if (vid and source_dir) else None
    fsrc, t = (src_vid, st + at) if src_vid and src_vid.exists() else (clip, at)
    sh(["ffmpeg", "-v", "error", "-y", "-ss", t, "-i", fsrc, "-frames:v", "1", "-vf",
        "split=2[a][b];[a]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,gblur=sigma=6,scale=1080:1920[bg];"
        "[b]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2", tmp_f])
    hook_png(text, tmp_t, fg="#ffffff", outline=True, w=1080, h=520)
    sh(["ffmpeg", "-v", "error", "-y", "-i", tmp_f, "-i", tmp_t, "-filter_complex",
        "[0:v]scale=1080:1920,eq=brightness=-0.35:saturation=0.8[b];[b][1:v]overlay=0:700,"
        f"drawtext=fontfile='{FONT_B}':text='{brand_line}':fontsize=38:fontcolor={brand_color}:x=(w-text_w)/2:y=1420",
        "-q:v", "2", out])
    tmp_f.unlink(); tmp_t.unlink()
    return out


def grid_crop(cover_jpg, out):
    """1080x1350 (4:5) centre crop: how a 9:16 cover shows on an Instagram profile grid."""
    sh(["ffmpeg", "-v", "error", "-y", "-i", cover_jpg, "-vf", "crop=1080:1350:0:285", "-q:v", "3", out])


def text_card(text, brand_line, out, bg="0x0b1220", brand_color="0xFED50C"):
    """1080x1350 image card for a post without video (a quote, a stat, a one-line lesson)."""
    from captions import hook_png
    out = Path(out); tmp_t = out.with_suffix(".text.png")
    hook_png(text, tmp_t, fg="#ffffff", outline=False, w=1080, h=800)
    sh(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={bg}:s=1080x1350:d=1", "-i", tmp_t, "-filter_complex",
        f"[0:v][1:v]overlay=0:280,drawtext=fontfile='{FONT_B}':text='{brand_line}':fontsize=36:fontcolor={brand_color}:x=(w-text_w)/2:y=1180",
        "-frames:v", "1", "-q:v", "2", out])
    tmp_t.unlink()
    return out
