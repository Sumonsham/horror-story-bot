"""Story-aware thumbnails (owner, 5 Dec 2026, master prompts): 8 horror genres + the cartoon side, MOCK (no Gemini)."""
import os
import tempfile

from PIL import Image, ImageDraw

import thumb_director as TD
import thumb_story as TS

os.environ.setdefault("MOCK", "1")


def story(title, setting, ghost, moment, scenes):
    return {"title": title, "setting": setting,
            "thumbnail_image": {"ghost": ghost, "moment": moment, "place": setting, "hero": "অমল"},
            "scenes": [{"place": setting, "lines": [{"speaker": "narrator", "text": t} for t in sc]} for sc in scenes]}


HORROR = {
    "river": story("পদ্মার ঘাটে মাঝরাতে", "a riverside ghat on the Padma at midnight", "a drowned boatman rising from black water",
                   "the boatman's lantern glowing under the water", [["নদী শান্ত।"], ["হঠাৎ জলের নিচে আলো, ভয়ে চিৎকার।"], ["ভোর হল।"]]),
    "village": story("কুয়াশাপুরের শেষ রাত", "a foggy Bengal village of mud huts", "a whole ghost market that appears at night",
                     "empty stalls lit by ghost lamps in the fog", [["গ্রাম ঘুমিয়ে।"], ["অন্ধকারে ভূতের হাট, ফিসফিস।"], ["সকাল।"]]),
    "object": story("অভিশপ্ত আয়না", "an old zamindar house", "a woman's face inside an antique mirror",
                    "the reflection smiling while the hero is not", [["আয়না কেনা হল।"], ["আয়নায় ছায়া হাসছে, ভয়।"], ["শেষ।"]]),
    "woman": story("লাল পাড়ের শাড়ি", "a bamboo grove at dusk", "a woman in a white sari with her face hidden",
                   "she stands at the end of the path, feet not touching the ground", [["পথ।"], ["অশরীরী নারী, আতঙ্ক।"], ["বিদায়।"]]),
    "tech": story("গোসাবার কাদা ও লাইভ স্ক্রিন", "Gosaba mudflats at night", "a figure that appears only on a live phone screen",
                  "a phone screen showing a shape standing behind the streamer", [["লাইভ শুরু।"], ["স্ক্রিনে ছায়া, চিৎকার।"], ["লাইভ বন্ধ।"]]),
    "psych": story("নিজের পায়ের শব্দ", "a Kolkata mess room", "the hero's own double",
                   "the hero sees himself sitting on his bed", [["রাতে ফেরা।"], ["নিজেকেই দেখে ভয়ে কাঁপে।"], ["আলো জ্বলে।"]]),
    "forest": story("সুন্দরবনের ডাক", "the Sundarbans mangrove forest", "a voice that calls names from the trees",
                    "a lantern-lit boat stopped while a shape watches from the mangroves", [["নৌকা।"], ["গাছের ভেতর থেকে ডাক, ভূত।"], ["ফেরা।"]]),
    "history": story("সাহেবের বাংলো ১৮৫৭", "a British-era bungalow", "a colonial officer's ghost in an old uniform",
                     "the officer's shadow on the verandah under a hurricane lamp", [["বাংলো।"], ["সাহেবের ভূত, অন্ধকার।"], ["সকাল।"]]),
}


def test_eight_horror_stories_get_their_own_story_thumbnail_prompt():
    seen = set()
    for i, (genre, st) in enumerate(HORROR.items()):
        bp = TS.blueprint(st, st["title"], "horror", log=lambda *a: None)
        assert bp["title"] == st["title"]
        assert bp["scene"]["scene"] == 2, genre                     # the frightening scene, not the ending
        d = TD.design("horror", f"2026-12-{10 + i:02d}@14", hours=(14, 20))
        p = TD.image_prompt(d, TD.read_story(st, st["title"], "horror", log=lambda *a: None))
        key = st["thumbnail_image"]["ghost"].split()[1]
        assert key in p, (genre, key)                               # its own subject is in the picture prompt
        assert "NO blood" in p and "NO gore" in p and len(p) <= 1990
        seen.add(p[:400])
    assert len(seen) == 8                                           # eight different prompts


def test_blood_free_rewrite():
    s = TS.safe("a corpse in a pool of blood with severed hands and a gaping wound, bloody walls", "horror")
    for bad in ("corpse", "blood", "severed", "wound", "bloody"):
        assert bad not in s.lower()
    assert "empty chair" in s


def test_scene_weights_pick_the_best():
    bp = {"candidates": [{"scene": 1, "what": "a", "scores": {"relevance": 9, "mystery": 2, "impact": 2, "emotion": 2, "title_fit": 2}},
                         {"scene": 3, "what": "b", "scores": {"relevance": 7, "mystery": 9, "impact": 8, "emotion": 7, "title_fit": 6}}]}
    assert TS.pick_scene(bp, "horror")["scene"] == 3


def test_place_word_and_highlight():
    assert TS.place_word("কলকাতার উলুমেরিয়া") == "কলকাতার"
    assert TS.place_word("অভিশপ্ত আয়না") == ""
    d = TD.design("horror", "2026-12-06@14", hours=(14, 20))
    assert "কলকাতার" in TD.title_clause(d, "কলকাতার উলুমেরিয়া")


def _pic(path, blank=False):
    im = Image.new("RGB", (1280, 720), (60, 70, 90))
    if not blank:
        ImageDraw.Draw(im).ellipse([600, 100, 900, 650], fill=(220, 220, 230))
    im.save(path)


def test_quality_loop_regenerates_a_bad_picture():
    w = tempfile.mkdtemp()
    base, fin = os.path.join(w, "b.jpg"), os.path.join(w, "t.jpg")
    calls = []

    def make(a, fix):
        calls.append(a)
        _pic(base, blank=(a == 0))
        return True

    def compose():
        Image.open(base).save(fin)
    rep = TS.run(make, compose, base, fin, "অভিশপ্ত আয়না", {"subject": "x"}, "horror", w, log=lambda *a: None)
    assert calls == [0, 1] and rep["passed"] and rep["chosen"] == "thumb_base_try2.jpg"
    assert os.path.exists(os.path.join(w, "thumb_base_try1.jpg")) and os.path.exists(os.path.join(w, "thumbnail_report.json"))


def test_quality_loop_stops_at_three():
    w = tempfile.mkdtemp()
    base, fin = os.path.join(w, "b.jpg"), os.path.join(w, "t.jpg")
    calls = []

    def make(a, fix):
        calls.append(a)
        _pic(base, blank=True)
        return True
    rep = TS.run(make, lambda: Image.open(base).save(fin), base, fin, "t", {}, "horror", w, log=lambda *a: None)
    assert calls == [0, 1, 2] and not rep["passed"]


def test_technical_check():
    w = tempfile.mkdtemp()
    p = os.path.join(w, "s.jpg")
    Image.new("RGB", (640, 640), (0, 0, 0)).save(p)
    probs = TS.technical(p)
    assert any("small" in x for x in probs) and any("shape" in x for x in probs)
