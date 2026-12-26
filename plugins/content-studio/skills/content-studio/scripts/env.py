"""Shared setup for content-studio scripts: where the clipper engine lives, fonts, config and tool PATH.

Nothing here is machine-specific: every path has an environment-variable override and a fallback list,
so the same files work on macOS, Linux and Windows (WSL), installed as a plugin or copied into ~/.claude/skills.
"""
import json, os, sys
from pathlib import Path

HOME = Path.home()
HERE = Path(__file__).resolve().parent

# Extra tool folders (a local ffmpeg/whisper build, pipx installs). Harmless if they do not exist.
for extra in (HOME / ".youtube-clipper" / "bin", HOME / ".local" / "bin"):
    if extra.is_dir() and str(extra) not in os.environ.get("PATH", ""):
        os.environ["PATH"] = f"{extra}{os.pathsep}{os.environ.get('PATH', '')}"


def clipper_dir():
    """The youtube-clipper engine (render.py, captions.py). Sibling skill first (plugin or repo layout),
    then the personal-skill location, then $CONTENT_STUDIO_CLIPPER."""
    for c in (os.environ.get("CONTENT_STUDIO_CLIPPER"), HERE.parents[1] / "youtube-clipper" / "scripts",
              HOME / ".claude" / "skills" / "youtube-clipper" / "scripts"):
        if c and (Path(c) / "render.py").exists():
            return Path(c)
    sys.exit("Can't find the youtube-clipper scripts. Install the whole plugin (both skills), "
             "or set CONTENT_STUDIO_CLIPPER to the folder that holds render.py.")


CLIPPER = clipper_dir()
if str(CLIPPER) not in sys.path:
    sys.path.insert(0, str(CLIPPER))

_BOLD = ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"]
_REGULAR = ["/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "C:/Windows/Fonts/arial.ttf"]


def find_font(env, candidates):
    for c in [os.environ.get(env)] + candidates:
        if c and Path(c).exists():
            return c
    sys.exit(f"No usable font found. Set {env} to a .ttf file (any bold/regular sans font works).")


FONT_B = find_font("CONTENT_STUDIO_FONT_BOLD", _BOLD)
FONT_R = find_font("CONTENT_STUDIO_FONT", _REGULAR)

DEFAULT_CONFIG = {
    "work_root": "~/Documents/Content Studio",
    "jobs": 4,
    "agents": {
        "max_parallel": 3,
        "scout_model": "haiku",
        "writer_model": "sonnet",
        "checker_model": "haiku",
    },
    "discover": {"window": "month", "per_query": 15, "min_seconds": 90, "platforms": ["youtube"]},
    "cookies_from_browser": "",
}


def _merge(base, over):
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = _merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def config_paths():
    return [Path.cwd() / "content-studio.json", HOME / ".config" / "content-studio" / "config.json"]


def load_config(path=None):
    """Defaults, overlaid by the first config file found: --config, ./content-studio.json, then
    ~/.config/content-studio/config.json. Returns (config, path or None)."""
    for p in ([Path(path).expanduser()] if path else config_paths()):
        if p.exists():
            return _merge(DEFAULT_CONFIG, json.loads(p.read_text())), p
    return dict(DEFAULT_CONFIG), None
