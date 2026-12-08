import os
os.environ.setdefault("MOCK", "1")
import main


def test_long_bengali_title_fits_facebook():
    t = "অমাবস্যার স্পেশাল: রানীগঞ্জের তিন নম্বর পিট: অগ্রহায়ণের অন্ধকার অমাবস্যা ও বন্ধ খাতার রহস্য 🕯️"
    assert len(t.encode()) > 255
    r = main.fb_title(t)
    assert len(r.encode()) <= 240 and r.startswith("অমাবস্যার স্পেশাল") and r.endswith("🕯️")
    assert not r.split(" ")[-2] == "ও"


def test_short_title_unchanged():
    assert main.fb_title("ছোট নাম 👻") == "ছোট নাম 👻"


def test_no_space_title_cut():
    assert len(main.fb_title("ক" * 200).encode()) <= 240
