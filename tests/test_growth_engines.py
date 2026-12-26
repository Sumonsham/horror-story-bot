"""(owner, 16 Dec 2026) the growth engines: keywords, tags, SEO (YouTube + Facebook), thumbnail click score,
competitors, audience, optimal length, idea board - same file in both repos"""
import json
import os

import growth_engines as GE


def fake_fetch(q, client, hl):
    return [f"{q} {client} {i}" for i in range(4)] + ["ভূতের গল্প নতুন"]


def test_keywords_tags_seo(tmp_path, monkeypatch):
    monkeypatch.setattr(GE, "_suggest", fake_fetch)
    kw = GE.keywords("ভূতের গল্প", str(tmp_path), fetch=fake_fetch)
    assert kw and len(kw) <= 20 and os.path.exists(tmp_path / "keywords.json")
    tags = GE.tags_for("ভূতের গল্প | শ্মশানের রাত", ["horror"] + [f"t{i}" * 20 for i in range(40)], kw)
    assert sum(len(t) + 1 for t in tags) <= 481 and tags[0] == "horror"
    d, t2, rep = GE.seo_youtube("ভূতের গল্প | শ্মশানের রাত", "একটা গল্প।", ["horror"], kw)
    assert rep["added_hashtags"] and "#" in d and "🔎" in d and rep["score"] <= 100
    many = " ".join(f"#h{i}" for i in range(20))
    d, _, rep = GE.seo_youtube("x", many, [], [])
    assert d.count("#") == 10           # (19 Dec 2026: 1-10 hashtags)
    fb, rep = GE.seo_facebook("ভূতের গল্প", "ভূতের গল্প আজ " + " ".join(f"#h{i}" for i in range(9)), kw)
    assert fb.count("#") == 5


def test_wrap_and_thumb(tmp_path, monkeypatch):
    here = tmp_path
    (here / "assets").mkdir()
    monkeypatch.setattr(GE, "_suggest", fake_fetch)
    seen = {}

    def up(video, thumb, title, description, tags, lang, localizations=None):
        seen.update(tags=tags, desc=description)
        return "vid1"
    w = GE.wrap_youtube(up, str(here), log=lambda *a: None)
    assert w("v.mp4", "none.png", "ভূতের গল্প রাত", "গল্প।", ["a"], "bn") == "vid1"
    assert seen["tags"][0] == "a" and "🔎" in seen["desc"]
    assert json.load(open(here / "assets" / "seo_log.json"))[0]["platform"] == "youtube"
    import numpy as np
    import cv2
    im = np.zeros((360, 640, 3), np.uint8)
    cv2.rectangle(im, (250, 100), (400, 300), (40, 200, 240), -1)
    cv2.putText(im, "TITLE", (40, 70), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 6)
    cv2.imwrite(str(tmp_path / "t.png"), im)
    s = GE.thumb_click_score(str(tmp_path / "t.png"))
    assert s is not None and 0 <= s <= 10


def test_length_ideas_daily(tmp_path, monkeypatch):
    monkeypatch.setattr(GE, "_suggest", fake_fetch)
    em = {f"v{i}": {"length_s": 300 + (i % 2) * 600, "youtube": {"avg_s": 200 if i % 2 else 90}} for i in range(8)}
    json.dump(em, open(tmp_path / "episode_metrics.json", "w"))
    note = GE.length_note(str(tmp_path))
    assert note and "15-18" in note[0]
    b = GE.idea_board("horror", str(tmp_path), ask=lambda p: {"videos": [{"title": "এক", "why": "", "search": "s"}],
                                                             "shorts": []})
    assert b["videos"][0]["title"] == "এক"
    out = GE.daily("horror", [], str(tmp_path), None, None, log=lambda *a: None)
    assert out and json.load(open(tmp_path / "brain.json"))["engine_notes"]
    assert len(GE.ENGINES) == 22


def test_youseo_checklist():
    import numpy as np, cv2, subprocess, tempfile, os
    td = tempfile.mkdtemp()
    cv2.imwrite(os.path.join(td, "t.png"), np.full((360, 640, 3), 90, np.uint8))
    th, note = GE.fix_thumb(os.path.join(td, "t.png"))
    assert th.endswith("_hd.jpg") and "1280x720" in note
    v = os.path.join(td, "v.mp4")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=1280x720:d=1", v])
    d = "ভূতের গল্প শুরু...\n" * 20 + "\n0:00 শুরু\n0:40 ঘাট\n2:10 শেষ\n#ভূতেরগল্প"
    rows, sc = GE.checklist("youtube", v, th, "শ্মশান ঘাটের রাত | ভূতের গল্প", d, list("abcde"), ["ভূতের গল্প"])
    assert sc == 100 and len(rows) == 6
    rows, sc = GE.checklist("youtube", v, th, "x", "no chapters", [], ["ভূতের গল্প"])
    assert sc < 50
