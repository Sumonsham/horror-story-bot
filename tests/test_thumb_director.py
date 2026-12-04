"""thumb_director (4 Dec 2026): a new look every video, no red, the title on it, both shapes"""
import numpy as np
from PIL import Image

import thumb_director as T

KEYS = ["2026-12-05@14", "2026-12-05@20", "2026-12-06@14", "2026-12-06@20", "2026-12-07@14"]
FIELDS = ("style", "camera", "palette", "layout", "textfx", "framefx", "tall_layout")


def test_consecutive_videos_share_nothing():
    ds = [T.design("horror", k) for k in KEYS]
    for a, b in zip(ds, ds[1:]):
        assert all(a[f] != b[f] for f in FIELDS)


def test_same_slot_same_design():
    assert T.design("horror", "2026-12-05@20") == T.design("horror", "2026-12-05@20")


def test_no_red_in_any_palette():
    import colorsys
    for p in T.H_PALETTES + T.C_PALETTES:
        for rgb in p[2:]:
            h, s, v = colorsys.rgb_to_hsv(*[c / 255 for c in rgb])
            assert not ((h < 0.04 or h > 0.95) and s > 0.4 and v > 0.3), p


def test_de_red_removes_red():
    im = Image.new("RGB", (40, 40), (200, 20, 20))
    out = np.asarray(T.de_red(im, (40, 200, 190)))
    assert out[..., 0].mean() < out[..., 1].mean()


def test_prompts_ghost_title_and_no_red():
    d = T.design("horror", "2026-12-05@20")
    p = T.image_prompt(d, {"subject": "an old woman", "moment": "blood on the floor"})
    assert "ghost" in p.lower() and "NO RED" in p and "blood on" not in p
    o = T.owner_prompt(d, {"subject": "a ghost"}, "শ্মশানের বাড়ি | Bengali Horror", tall=True)
    assert "«শ্মশানের বাড়ি»" in o and "9:16" in o


def test_render_both_shapes(tmp_path):
    base = str(tmp_path / "b.jpg")
    Image.new("RGB", (1280, 720), (30, 40, 60)).save(base)
    d = T.design("horror", "2026-12-05@20")
    for tall, size in ((False, (1280, 720)), (True, (1080, 1920))):
        out = str(tmp_path / f"t{tall}.jpg")
        T.render(base, "শ্মশানের পাশের বাড়ি", out, d, small="পর্ব ২", tall=tall, fallback_font="fonts/NotoSansBengali-Bold.ttf")
        assert Image.open(out).size == size
