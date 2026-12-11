import os
os.environ.setdefault("MOCK", "1")
import thumb_story as TS
import thumb_director as TD
from PIL import Image


def test_hook_not_title_again():
    assert TS.hook_line({"thumbnail_text": "রানীগঞ্জের তিন নম্বর পিট"}, "রানীগঞ্জের তিন নম্বর পিট") == ""


def test_hook_from_writer():
    assert TS.hook_line({"thumbnail_text": "বন্ধ খাতায় কার নাম লেখা ছিল?"}, "রানীগঞ্জের পিট") == "বন্ধ খাতায় কার নাম লেখা ছিল?"


def test_hook_banned_words():
    assert TS.hook_line({"thumbnail_text": "সত্য ঘটনা থেকে নেওয়া এক রাত"}, "পিট") == ""


def test_hook_off(monkeypatch):
    monkeypatch.setenv("THUMB_HOOK", "0")
    assert TS.hook_line({"thumbnail_text": "বন্ধ খাতায় কার নাম?"}, "পিট") == ""


def test_render_with_hook(tmp_path):
    base = tmp_path / "b.jpg"
    Image.new("RGB", (1280, 720), (40, 60, 50)).save(base)
    for i, sk in enumerate(["2026-12-10@14", "2026-12-10@20", "2026-12-11@14", "2026-12-12@20"]):
        d = TD.design("horror" if i % 2 else "cartoon", sk)
        for tall in (False, True):
            o = tmp_path / f"o{i}{tall}.jpg"
            TD.render(str(base), "রানীগঞ্জের তিন নম্বর পিট", str(o), d, tall=tall, hook="বন্ধ খাতায় কার নাম? 🕯️")
            assert Image.open(o).size == ((1080, 1920) if tall else (1280, 720))


def test_clean_hook():
    assert TD.clean_hook('"কে ডাকে?" 👻') == "কে ডাকে?"


def test_three_concepts_differ():
    base = "Wide landscape 16:9 thumbnail picture of the story."
    ps = {k: TS.concept_prompt(base, k, {"others": "Aniket", "object": "a brass tally", "place": "a river"}) for k in "ABC"}
    assert len(set(ps.values())) == 3 and all(len(p) <= 1990 for p in ps.values())
    assert "PSYCHOLOGICAL FEAR" in ps["B"] and "MYSTERY" in ps["C"]
