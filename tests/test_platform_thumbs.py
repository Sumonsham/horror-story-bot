"""platform_thumbs.py (owner's thumbnail master prompts, 15 Dec 2026): three platform thumbnails, exact sizes, their
own pictures, Bengali title drawn by our typesetter, honest reports (a failed picture is never reported as made)."""
import json
import os

from PIL import Image, ImageDraw

os.environ.setdefault("MOCK", "1")


def _story():
    return {"title": "শ্মশানঘাটের লণ্ঠন", "tagline": "কে জ্বালায় সেই আলো?",
            "characters": [{"name": "Haripada", "gender": "male", "age": "adult", "kind": "human", "look": "thin man"}],
            "scenes": [{"place": "cremation ghat at night", "lines": [
                {"speaker": "narrator", "text": "নদীর ধারে শ্মশানঘাটে রোজ রাতে একটা লণ্ঠন জ্বলে ওঠে।"}]}]}


def _pic_factory(fail=()):
    def pic(prompt, out, w, h, seed, name):
        if name in fail:
            return False
        im = Image.new("RGB", (w, h), (20 + seed % 60, 30, 60))
        d = ImageDraw.Draw(im)
        for k in range(12):                                   # some structure (not an empty picture)
            d.ellipse([k * 37 % w, (k * 91 + seed) % h, k * 37 % w + 120, (k * 91 + seed) % h + 160],
                      fill=(200 - k * 9, 120 + (seed % 90), 40 + k * 12))
        im.save(out)
        return True
    return pic


def test_three_platform_thumbnails(tmp_path):
    import platform_thumbs as PT
    yt = tmp_path / "yt.jpg"
    _pic_factory()("", str(yt), 1280, 720, 5, "youtube")
    st = _story()
    res = PT.run(st, st["title"], "horror", str(tmp_path), "2026-12-15@20", _pic_factory(), youtube_path=str(yt))
    assert set(res["report"]["made"]) == {"facebook_story", "youtube_thumbnail", "reels_cover"}
    assert Image.open(res["facebook_story"]).size == (1080, 1920)
    assert Image.open(res["reels_cover"]).size == (1080, 1920)
    assert Image.open(res["youtube_thumbnail"]).size == (1280, 720)
    d = res["dir"]
    assert d.endswith(os.path.join("output", "thumbnails", "2026-12-15@20"))
    for f in ("thumbnail_analysis.json", "title_options.json", "generation_prompts.json", "quality_report.json"):
        assert os.path.exists(os.path.join(d, f)), f
    pr = json.load(open(os.path.join(d, "generation_prompts.json"), encoding="utf-8"))
    assert len({pr["facebook_story"], pr["youtube_thumbnail"], pr["reels_cover"]}) == 3
    assert all("no text" in p for p in pr.values())
    q = json.load(open(os.path.join(d, "quality_report.json"), encoding="utf-8"))
    assert q["platforms"]["reels_cover"]["checks"]["bengali_glyphs"]


def test_failed_picture_is_not_reported_as_made(tmp_path):
    import platform_thumbs as PT
    st = _story()
    res = PT.run(st, st["title"], "horror", str(tmp_path), "x", _pic_factory(fail=("reels_cover",)), youtube_path=None)
    assert res["reels_cover"] is None and "reels_cover" not in res["report"]["made"]
    assert res["report"]["platforms"]["reels_cover"]["passed"] is False
    assert "youtube_thumbnail" not in res["report"]["made"]


def test_choose_rejects_bait_and_spoilers():
    import platform_thumbs as PT
    an = {"titles": [{"text": "সত্য ঘটনা! দেখুন", "scores": {}}, {"text": "দরজার ওপাশে কে?", "scores": {}},
                     {"text": "লাইক করুন", "scores": {}}],
          "hooks": [{"text": "রাত তিনটের সেই আলো", "scores": {}}], "concepts": []}
    sel = PT.choose(an, {"title": "x"}, "শ্মশানঘাটের লণ্ঠন")
    assert sel["short_title"] == "দরজার ওপাশে কে?" and sel["hook"] == "রাত তিনটের সেই আলো"
