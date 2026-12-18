"""PENCIL SKETCH FINISH (owner, 15 Dec 2026 10:13: "gramer ratrer scene ... puro cinematic ultra realistic banan pencil
sketch e"). The finished frame becomes a graphite drawing on paper: the pencil's own outlines (a colour-dodge sketch
of the picture), hatching that gets denser where the picture is dark (one direction, then crossed), a faint paper grain,
and a thin wash of the scene's own colour left underneath (the cold night blue, a lamp's or a headlight's warm light)
so it stays cinematic. Same in both bots. ON by default (owner, 15 Dec 2026 10:27); TVTOON_PENCIL=0 off; TVTOON_PENCIL_COLOR
= how much colour is kept (default 0.5)."""
import os

import numpy as np

_CACHE = {}


def on(spec=None):
    """ON by default since the owner's order (15 Dec 2026 10:27: "sob kichu kore chalu kore din"); TVTOON_PENCIL=0
    (repo variable) turns it off, a part's spec 'pencil': False too"""
    if ((spec or {}).get("world") or {}).get("_story_set") and os.environ.get("STORY_SET_PENCIL") != "1":
        return False      # (owner, 18 Dec 2026) the story's own vivid sets keep the reference's clean colours
    v = os.environ.get("TVTOON_PENCIL")
    if v is not None:
        return v != "0"
    return (spec or {}).get("pencil", True) is not False


def _hatch(H, W):
    key = (H, W)
    if key not in _CACHE:
        import cv2
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        p = max(4.0, H / 120.0)                                 # the stroke spacing grows with the picture
        rng = np.random.RandomState(7)
        wob = cv2.resize(rng.normal(0, 1, (H // 24 + 1, W // 24 + 1)).astype(np.float32), (W, H)) * p * 0.35
        h1 = (np.sin((xx + yy + wob) * (2 * np.pi / p)) > 0.55).astype(np.float32)      # one way
        h2 = (np.sin((xx - yy - wob) * (2 * np.pi / (p * 1.1))) > 0.6).astype(np.float32)  # crossed
        h1 = cv2.GaussianBlur(h1, (0, 0), 0.6)
        h2 = cv2.GaussianBlur(h2, (0, 0), 0.6)
        paper = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 0.9) * 5.0
        _CACHE[key] = (h1, h2, paper)
    return _CACHE[key]


def bg_only():
    """(owner, 16 Dec 2026 08:50: "Ei rokom jhapsa keno scene gulo?" - the whole frame in graphite made the people grey
    and the night murky) the pencil finish goes on the PLACE only; the people are drawn crisp, in full colour, on top.
    TVTOON_PENCIL_ALL=1 = the old whole-frame finish"""
    return os.environ.get("TVTOON_PENCIL_ALL") != "1"


def apply(img, keep=None, hatch=1.0):
    """img: H x W x 3 uint8 (BGR or RGB - the colour is kept in the same order) -> the pencil-drawn frame"""
    import cv2
    H, W = img.shape[:2]
    f = img.astype(np.float32)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    inv_blur = cv2.GaussianBlur(255.0 - gray, (0, 0), max(2.0, H / 260.0))
    dodge = np.clip(gray * 255.0 / np.maximum(1.0, 255.0 - inv_blur), 0, 255)       # the pencil outlines
    lines = np.clip((dodge - 120.0) / 135.0, 0, 1) ** 1.6                           # 1 = paper, 0 = graphite
    h1, h2, paper = _hatch(H, W)
    tone = gray / 255.0
    dark1 = np.clip((0.62 - tone) / 0.35, 0, 1)                                   # hatching in the mid tones
    dark2 = np.clip((0.36 - tone) / 0.3, 0, 1)                                    # crossed in the shadows
    shade = 1.0 - hatch * (0.38 * dark1 * h1 + 0.42 * dark2 * h2 + 0.25 * dark2)
    body = 0.16 + 0.84 * np.power(tone, 0.85)                                    # night stays dark: the tone is
    graphite = np.clip(lines * shade * body * 250.0 + paper + 6.0, 0, 255)         # laid in graphite, not paper white
    if keep is None:
        try:
            keep = float(os.environ.get("TVTOON_PENCIL_COLOR") or 0.5)
        except ValueError:
            keep = 0.5
    # the scene's own colour, laid under the graphite like a thin wash
    wash = f * (graphite[..., None] / 255.0)
    out = graphite[..., None] * (1.0 - keep) + wash * keep * 1.25
    return np.clip(out, 0, 255).astype(np.uint8)
