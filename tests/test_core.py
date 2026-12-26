"""Unit tests for the pure parts of the pipeline: no network, no ffmpeg, no downloads."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/content-studio/skills/content-studio/scripts"))

import clips  # noqa: E402
import env  # noqa: E402


def test_youtube_filter_matches_known_value():
    # sort by views + this month + videos only: the value YouTube's own UI produces
    assert clips.yt_filter("month") == "CAMSBAgEEAE%253D"
    assert clips.yt_filter("week") == "CAMSBAgDEAE%253D"
    assert clips.yt_filter("any") == "CAMSAhAB"


def test_single_and_multi_word_fixes():
    words = [{"w": w, "s": i, "e": i + 0.5} for i, w in enumerate("the mill right said peek their interest".split())]
    out = clips.apply_fixes([dict(w) for w in words], [["mill right", "millwright"], ["peek", "pique"]])
    assert [w["w"] for w in out] == ["the", "millwright", "said", "pique", "their", "interest"]
    assert out[1]["s"] == 1 and out[1]["e"] == 2.5          # spans both original words


def test_fixes_ignore_case_and_punctuation():
    words = [{"w": w, "s": i, "e": i + 0.5} for i, w in enumerate("It's to people,".split())]
    out = clips.apply_fixes(words, [["it's to people", "It's to help people,"]])
    assert " ".join(w["w"] for w in out) == "It's to help people,"


def test_json3_words_splits_segments_and_drops_markers(tmp_path):
    f = tmp_path / "v.en.json3"
    f.write_text(json.dumps({"events": [
        {"tStartMs": 1000, "dDurationMs": 2000, "segs": [{"utf8": ">>"}, {"utf8": "hello there", "tOffsetMs": 0}]},
        {"tStartMs": 3000, "dDurationMs": 1000, "segs": [{"utf8": "friend"}]},
    ]}))
    out = clips.json3_words(f)
    assert [w["w"] for w in out] == ["hello", "there", "friend"]
    assert out[0]["s"] == 1.0 and out[-1]["s"] == 3.0
    assert all(w["e"] > w["s"] for w in out)


def test_fit_text_shrinks_before_wrapping():
    text, size = clips.fit_text("Source: Bridging the Gap (Shannon Tymosko, electrical apprentice)", env.FONT_B, 1000, 34, 24)
    assert "\n" not in text and 24 <= size < 34


def test_fit_text_wraps_at_fixed_size():
    text, size = clips.fit_text("word " * 60, env.FONT_R, 940, 40, 40)
    assert size == 40 and text.count("\n") >= 2


def test_config_merges_over_defaults(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"jobs": 8, "agents": {"scout_model": "sonnet"}}))
    cfg, path = env.load_config(p)
    assert path == p and cfg["jobs"] == 8
    assert cfg["agents"]["scout_model"] == "sonnet" and cfg["agents"]["max_parallel"] == 3


def test_links_per_platform(tmp_path):
    clips.register(tmp_path, [{"id": "abc123", "platform": "youtube", "url": "https://www.youtube.com/watch?v=abc123"},
                              {"id": "in-XYZ", "platform": "instagram", "url": "https://www.instagram.com/reel/XYZ/"}])
    assert clips.link(tmp_path, "abc123", 61) == "https://youtu.be/abc123?t=61"
    assert clips.link(tmp_path, "in-XYZ") == "https://www.instagram.com/reel/XYZ/"
    assert clips.link(tmp_path, "unknown") == "https://youtu.be/unknown"


def test_times_finds_phrases_in_whisper_words(tmp_path):
    (tmp_path / "transcripts").mkdir()
    words = [{"w": w, "s": 10 + i * 0.4, "e": 10 + i * 0.4 + 0.3} for i, w in
             enumerate("so anyway the guys who taught me are retiring and it doesn't come back okay".split())]
    (tmp_path / "transcripts" / "vid.words.json").write_text(json.dumps(words))
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({"clips": [{"n": "01", "id": "vid", "start_phrase": "The guys who taught me",
                                           "end_phrase": "it doesn't come back.", "near": 12}]}))
    clips.times(SimpleNamespace(spec=str(spec)), tmp_path)
    c = json.loads(spec.read_text())["clips"][0]
    assert abs(c["start"] - (10 + 2 * 0.4 - 0.25)) < 0.01        # 0.25 s before "the"
    assert abs(c["end"] - (10 + 13 * 0.4 + 0.3 + 0.5)) < 0.01     # 0.5 s after "back"
