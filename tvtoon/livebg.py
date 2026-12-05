"""THE LIVING PAINTING (owner, 5 Dec 2026: "chul urbe, pukurer jol norbe, haoa debe, gaach dulbe - golpo onujayi").

A painted set (paintbg, made by the bot) is a still picture; this makes it breathe like a hand-drawn TV cartoon:
  * LEAVES: every green, leafy part of the painting (trees, bananas, bushes, grass) sways in the scene's wind - a
    slow sway plus a quick flutter, each place on its own phase, stronger in a storm, nearly still on a calm night;
  * WATER: every pond / river / sea in the lower half of the painting ripples, and light glints run over it.
The masks are found once per painting (colour + where it is), drawn with the SAME camera matrix as the painting, and
the frame is displaced only where they are (cv2.remap of the masks' box). Wind comes from Scene.wind (story words:
storm -> strong, breeze -> medium, still night -> calm). TVTOON_LIVE_BG=0 turns it off."""
import math
import os

import numpy as np


def on():
    return os.environ.get("TVTOON_LIVE_BG", "1") != "0"


def build(rgb, feet=0.8):
    """rgb: the painting (H x W x 3, uint8, RGB) as it is drawn. -> {"leaf": cairo A8 surface, "water": ..., "cover"}"""
    import cairo
    import cv2
    h, w = rgb.shape[:2]
    small = cv2.resize(rgb, (max(1, w // 2), max(1, h // 2)), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(small, cv2.COLOR_RGB2HSV)
    H_, S_, V_ = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    sh, sw = H_.shape
    yy = np.arange(sh)[:, None].repeat(sw, 1) / float(sh)
    leaf = ((H_ >= 28) & (H_ <= 92) & (S_ >= 55) & (V_ >= 35)).astype(np.uint8)
    blue = ((H_ >= 86) & (H_ <= 130) & (S_ >= 30) & (V_ >= 55)).astype(np.uint8)
    n_, lab_, st_, _c = cv2.connectedComponentsWithStats(blue, 8)
    sky_ids = {i for i in range(1, n_) if st_[i, cv2.CC_STAT_TOP] <= 0.06 * sh}     # the sky touches the top
    water = blue.copy()
    for i in sky_ids:
        water[lab_ == i] = 0
    water[yy <= max(0.45, feet - 0.4)] = 0                  # water lies on the ground, below the horizon
    out = {"cover": {}}
    k = np.ones((5, 5), np.uint8)
    for name, m in (("leaf", leaf), ("water", water)):
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, k)
        n, lab, stats, _ = cv2.connectedComponentsWithStats(m, 8)
        keep = np.zeros_like(m)
        for i in range(1, n):                          # only real areas (a tree, a pond), not specks
            if stats[i, cv2.CC_STAT_AREA] >= 0.0015 * sh * sw:
                keep[lab == i] = 1
        if name == "water":                            # a pond is wide and flat, the sky's blue never reaches here
            keep = cv2.morphologyEx(keep, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        a = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 3.0)
        a = cv2.resize(a, (w, h), interpolation=cv2.INTER_LINEAR)
        cover = float(a.mean())
        out["cover"][name] = round(cover, 4)
        if cover < 0.002:
            out[name] = None
            continue
        a8 = np.ascontiguousarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
        stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8, w)
        buf = np.zeros((h, stride), np.uint8)
        buf[:, :w] = a8
        surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_A8, w, h, stride)
        out[name] = (surf, buf)
    return out


def _screen_mask(surf_a8, matrix, ox, oy, W, H):
    import cairo
    stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8, W)
    buf = np.zeros((H, stride), np.uint8)
    tgt = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_A8, W, H, stride)
    c = cairo.Context(tgt)
    c.set_matrix(matrix)
    c.set_source_surface(surf_a8, ox, oy)
    c.paint()
    tgt.flush()
    return buf[:, :W].astype(np.float32) / 255.0


def apply(surf, W, H, matrix, ox, oy, masks, t, wind=0.45, zoom=1.0):
    """move the leaves and the water of the painting already painted on `surf` (cairo RGB24, W x H)"""
    import cv2
    if not masks or not on():
        return
    surf.flush()
    arr = np.ndarray((H, surf.get_stride() // 4, 4), np.uint8, surf.get_data())
    view = arr[:, :W]
    px = H / 1080.0 * max(0.6, min(2.5, zoom))
    wind = max(0.05, float(wind))
    dx_all = None
    dy_all = None
    shimmer = None
    box = None
    for name in ("leaf", "water"):
        m = masks.get(name)
        if not m:
            continue
        sm = _screen_mask(m[0], matrix, ox, oy, W, H)
        ys, xs = np.nonzero(sm > 0.02)
        if len(ys) == 0:
            continue
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        box = (min(box[0], y0), max(box[1], y1), min(box[2], x0), max(box[3], x1)) if box else (y0, y1, x0, x1)
        if dx_all is None:
            dx_all = np.zeros((H, W), np.float32)
            dy_all = np.zeros((H, W), np.float32)
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        mm = sm[y0:y1, x0:x1]
        if name == "leaf":                            # a slow sway + a quick flutter, travelling across the place
            # (6 Dec 2026) gusts roll across the place and the tree TOPS bend more than the low bushes
            gust = 0.65 + 0.45 * np.sin(2 * math.pi * 0.07 * t - xx * 0.0012 / px) ** 2
            tall = np.clip(1.25 - yy / float(H), 0.35, 1.05)
            a = (3.0 + 8.5 * wind) * px * gust * tall
            dx = a * np.sin(2 * math.pi * (0.32 + 0.12 * wind) * t + xx * 0.006 / px + yy * 0.004 / px) + \
                0.35 * a * np.sin(2 * math.pi * (1.3 + 0.8 * wind) * t + xx * 0.045 / px + yy * 0.03 / px)
            dy = 0.25 * a * np.sin(2 * math.pi * 0.9 * t + xx * 0.02 / px)
        else:                                         # ripples rolling across the water
            a = (1.4 + 1.6 * wind) * px
            dx = a * np.sin(2 * math.pi * 0.55 * t + yy * 0.22 / px)
            dy = 0.45 * a * np.sin(2 * math.pi * 0.7 * t + xx * 0.035 / px + yy * 0.05 / px)
            g = np.sin(xx * 0.05 / px + yy * 0.32 / px - t * (2.6 + 1.5 * wind)) * \
                np.sin(xx * 0.017 / px - yy * 0.05 / px + t * 0.9) * np.sin(xx * 0.007 / px + yy * 0.11 / px - t * 0.5)
            sh = (np.clip(g, 0, 1) ** 4) * mm * (70 + 40 * wind)     # short, scattered glints (not stripes)
            if shimmer is None:
                shimmer = np.zeros((H, W), np.float32)
            shimmer[y0:y1, x0:x1] += sh
        dx_all[y0:y1, x0:x1] += dx * mm
        dy_all[y0:y1, x0:x1] += dy * mm
    if box is None:
        return
    y0, y1, x0, x1 = box
    pad = int(12 * px) + 2
    y0, x0 = max(0, y0 - pad), max(0, x0 - pad)
    y1, x1 = min(H, y1 + pad), min(W, x1 + pad)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    mapx = xx + dx_all[y0:y1, x0:x1]
    mapy = yy + dy_all[y0:y1, x0:x1]
    region = np.ascontiguousarray(view)
    moved = cv2.remap(region, mapx, mapy, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if shimmer is not None:
        s = shimmer[y0:y1, x0:x1, None]
        moved[..., :3] = np.clip(moved[..., :3].astype(np.float32) + s, 0, 255).astype(np.uint8)
    view[y0:y1, x0:x1] = moved
    surf.mark_dirty()


WIND_WORDS = [  # (strength, words) - the first that matches the scene's own words wins
    (1.35, ("ঝড়", "তুফান", "ঘূর্ণি", "storm", "cyclone", "gale", "आंधी", "तूफान")),
    (0.95, ("হাওয়া", "হাওয়া", "বাতাস", "দমকা", "wind", "breeze", "হাওয়ায়", "बवंडर", "हवा")),
    (0.75, ("বৃষ্টি", "বর্ষা", "rain", "drizzle", "बारिश")),
    (0.18, ("নিস্তব্ধ", "থমথমে", "গুমোট", "still", "calm", "no wind", "सन्नाटा")),
]


def wind_from_words(text, default=None):
    t = str(text or "").lower()
    for k, words in WIND_WORDS:
        if any(w.lower() in t for w in words):
            return k
    return default
