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


def _a8(arr):
    import cairo
    h, w = arr.shape[:2]
    stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8, w)
    buf = np.zeros((h, stride), np.uint8)
    buf[:, :w] = arr
    return (cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_A8, w, h, stride), buf)


def build(rgb, feet=0.8, sway=None):
    """rgb: the painting (H x W x 3, uint8, RGB) as it is drawn. -> {"leaf": cairo A8 surface, "water": ..., "cover"}
    sway (19 Dec 2026): the story set's own element map (set_studio: R weight 0 at the root .. 255 at the top, G the
    element's phase, B kind 60 plant / 160 water) - then EVERY tree / bush / palm sways on its own, from its root"""
    import cairo
    import cv2
    h, w = rgb.shape[:2]
    if sway is not None and os.environ.get("TVTOON_SWAY_MAP", "1") != "0":
        sw = np.asarray(sway)
        if sw.shape[:2] != (h, w):
            sw = cv2.resize(sw, (w, h), interpolation=cv2.INTER_NEAREST)
        out = {"cover": {}, "feet": float(feet), "sky": None, "lamp": None, "leaf": None}
        wgt = np.ascontiguousarray(sw[..., 0])
        out["sway_w"] = _a8(wgt) if wgt.any() else None
        out["sway_p"] = _a8(np.ascontiguousarray(sw[..., 1]))
        wat = (np.abs(sw[..., 2].astype(np.int16) - 160) < 30).astype(np.float32)
        out["water"] = _a8(np.ascontiguousarray((cv2.GaussianBlur(wat, (0, 0), 2.0) * 255).astype(np.uint8))) \
            if wat.any() else None
        return out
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
    # (owner, 14 Dec 2026: "background animated korun sothik vabe jibonto") the open sky gets drifting clouds
    try:
        g_ = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY).astype(np.float32)
        lap = cv2.GaussianBlur(np.abs(cv2.Laplacian(g_, cv2.CV_32F)), (0, 0), 4)
        pale = ((S_ <= 60) & (V_ >= 150)).astype(np.uint8)
        skyc = ((blue | pale) & (1 - leaf) & (lap < max(2.0, float(np.median(lap)) * 0.9))).astype(np.uint8)
        n2, lab2, st2, _ = cv2.connectedComponentsWithStats(skyc, 8)
        sky = np.zeros_like(skyc)
        for i in range(1, n2):
            if st2[i, cv2.CC_STAT_TOP] <= 0.03 * sh and st2[i, cv2.CC_STAT_AREA] >= 0.01 * sh * sw:
                sky[lab2 == i] = 1
        sky[yy > min(0.62, feet - 0.1)] = 0
        sky = cv2.morphologyEx(sky, cv2.MORPH_OPEN, k)
        if sky.mean() >= 0.04 and os.environ.get("TVTOON_CLOUDS", "1") != "0":
            a = cv2.resize(cv2.GaussianBlur(sky.astype(np.float32), (0, 0), 2.0), (w, h))
            a8 = np.ascontiguousarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
            stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8, w)
            buf = np.zeros((h, stride), np.uint8)
            buf[:, :w] = a8
            out["sky"] = (cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_A8, w, h, stride), buf)
    except Exception:
        out["sky"] = None
    # (owner, 14 Dec 2026: "background tao reference video er moto ... all animated") the painting's LAMPS and lit
    # windows: warm, very bright spots - their glow flickers like a flame / a lantern
    try:
        lamp = ((H_ >= 8) & (H_ <= 40) & (S_ >= 60) & (V_ >= 225)).astype(np.uint8)
        n3, lab3, st3, _ = cv2.connectedComponentsWithStats(lamp, 8)
        keep3 = np.zeros_like(lamp)
        for i in range(1, n3):
            ar = st3[i, cv2.CC_STAT_AREA]
            if 0.00004 * sh * sw <= ar <= 0.03 * sh * sw:
                keep3[lab3 == i] = 1
        if keep3.any() and os.environ.get("TVTOON_LAMP_FLICKER", "1") != "0":
            g3 = cv2.GaussianBlur(keep3.astype(np.float32), (0, 0), max(2.0, 0.012 * sw))
            g3 = np.clip(g3 / max(1e-6, float(g3.max())), 0, 1)
            a = cv2.resize(g3, (w, h))
            a8 = np.ascontiguousarray((a * 255).astype(np.uint8))
            stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8, w)
            buf = np.zeros((h, stride), np.uint8)
            buf[:, :w] = a8
            out["lamp"] = (cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_A8, w, h, stride), buf)
    except Exception:
        out["lamp"] = None
    out["feet"] = float(feet)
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
    if masks.get("sway_w"):                            # (19 Dec 2026) every element on its own, bending from its root
        sw = _screen_mask(masks["sway_w"][0], matrix, ox, oy, W, H)
        ys, xs = np.nonzero(sw > 0.01)
        if len(ys):
            y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
            box = (y0, y1, x0, x1)
            dx_all = np.zeros((H, W), np.float32)
            dy_all = np.zeros((H, W), np.float32)
            ph = _screen_mask(masks["sway_p"][0], matrix, ox, oy, W, H)[y0:y1, x0:x1] * 2 * math.pi
            ww = sw[y0:y1, x0:x1]
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            gust = 0.7 + 0.4 * math.sin(2 * math.pi * 0.06 * t) ** 2
            a = (4.0 + 10.0 * wind) * px * gust
            f1 = 0.28 + 0.10 * wind
            dx = a * ww * np.sin(2 * math.pi * f1 * t + ph) + \
                0.22 * a * ww * np.sin(2 * math.pi * (1.4 + 0.6 * wind) * t + ph * 3.0 + yy * 0.05 / px)
            dy = 0.12 * a * ww * np.sin(2 * math.pi * 0.8 * t + ph * 2.0 + xx * 0.03 / px)
            dx_all[y0:y1, x0:x1] = dx
            dy_all[y0:y1, x0:x1] = dy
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
    if masks.get("sky"):
        try:
            _clouds(view, W, H, _screen_mask(masks["sky"][0], matrix, ox, oy, W, H), t, wind, masks)
        except Exception:
            masks["sky"] = None
    if masks.get("lamp"):                              # a lamp's glow breathes and flickers
        try:
            lm = _screen_mask(masks["lamp"][0], matrix, ox, oy, W, H)
            fl = 0.55 * math.sin(2 * math.pi * 1.7 * t) + 0.3 * math.sin(2 * math.pi * 4.3 * t + 1.1) + \
                0.15 * math.sin(2 * math.pi * 9.1 * t + 2.3)
            k_ = 34.0 * fl                                # brighter / dimmer by a little, around the flame
            if abs(k_) > 0.5 and lm.max() > 0.05:
                add = lm[..., None] * np.array([0.55, 0.85, 1.0], np.float32) * k_     # (B, G, R): a warm light
                view[..., :3] = np.clip(view[..., :3].astype(np.float32) + add, 0, 255).astype(np.uint8)
        except Exception:
            masks["lamp"] = None
    if masks.get("mist"):                              # a night mist drifting slowly along the ground
        try:
            _mist(view, W, H, matrix, ox, oy, t, wind, masks)
        except Exception:
            masks["mist"] = None
    if box is None:
        surf.mark_dirty()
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


def _mist(view, W, H, matrix, ox, oy, t, wind, masks):
    """two soft bands of mist drifting across the ground at different speeds (horror nights, misty scenes)"""
    import cv2
    import random
    if "_mist_tex" not in masks:
        r = random.Random(7)
        tw, th = W * 2, max(30, int(H * 0.30))
        tex = np.zeros((th, tw), np.float32)
        for _ in range(26):
            cx, cy = r.uniform(0, tw), r.uniform(0.35, 0.75) * th
            cv2.ellipse(tex, (int(cx), int(cy)), (int(r.uniform(0.05, 0.14) * tw), int(r.uniform(0.12, 0.3) * th)),
                        0, 0, 360, r.uniform(0.5, 1.0), -1, cv2.LINE_AA)
        tex = np.clip(cv2.GaussianBlur(tex, (0, 0), 0.03 * tw), 0, 1)
        tex *= np.sin(np.linspace(0, math.pi, th, dtype=np.float32))[:, None]
        masks["_mist_tex"] = tex
    tex = masks["_mist_tex"]
    th, tw = tex.shape
    y = int(H * 0.62)
    col = np.array([222, 214, 205], np.float32)          # (B, G, R) a cold pale mist
    for k, (sp, op, dy) in enumerate(((9.0, 0.20, 0), (15.0, 0.14, int(H * 0.08)))):
        x = int((t * sp * (0.6 + float(wind)) * H / 720.0 + k * tw * 0.37) % (tw // 2))
        part = tex[:, x:x + W]
        if part.shape[1] < W:
            continue
        ya, yb = y + dy, min(H, y + dy + th)
        a_ = part[:yb - ya, :, None] * op
        reg = view[ya:yb, :W, :3].astype(np.float32)
        view[ya:yb, :W, :3] = (reg * (1 - a_) + col * a_).astype(np.uint8)


def _clouds(view, W, H, m, t, wind, masks):
    """soft painted clouds drifting over the open sky only (behind trees and roofs); view = cairo BGRA pixels"""
    import cv2
    import random
    ys = np.nonzero(m.max(1) > 0.3)[0]
    if len(ys) < 8:
        return
    top_, bot_ = float(ys.min()), float(ys.max())
    if "_clouds" not in masks:
        r = random.Random(11)
        cw, ch = int(W * 0.42), int(max(40, (bot_ - top_) * 0.55))
        cl = []
        for k in range(3):
            c = np.zeros((ch, cw), np.float32)
            for j in range(r.randint(5, 9)):
                cx, cy = r.uniform(0.15, 0.85) * cw, r.uniform(0.45, 0.7) * ch
                rx, ry = r.uniform(0.07, 0.16) * cw, r.uniform(0.18, 0.32) * ch
                cv2.ellipse(c, (int(cx), int(cy)), (int(rx), int(ry)), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
            c = np.clip(cv2.GaussianBlur(c, (0, 0), 0.025 * cw) * 1.4, 0, 1)
            cl.append((c, np.linspace(1.0, 0.86, ch, dtype=np.float32)[:, None], r.uniform(0, W * 1.5),
                       r.uniform(0.0, 0.5), r.uniform(0.75, 1.25), r.uniform(0.45, 0.65)))
        masks["_clouds"] = cl
    speed = (7.0 + 8.0 * float(wind)) * H / 720.0
    col = np.array([252, 250, 250], np.float32)              # (B, G, R)
    for (c, shade, x0, yf, sp, op) in masks["_clouds"]:
        ch, cw = c.shape
        x = int(((x0 + t * speed * sp) % (W + cw)) - cw)
        y = int(top_ + yf * (bot_ - top_) - ch * 0.5)
        xa, xb, ya, yb = max(0, x), min(W, x + cw), max(0, y), min(H, y + ch)
        if xa >= xb or ya >= yb:
            continue
        a_ = (c[ya - y:yb - y, xa - x:xb - x] * op * m[ya:yb, xa:xb])[..., None]
        if float(a_.max()) <= 0.01:
            continue
        cc = col[None, None, :] * shade[ya - y:yb - y, :, None]
        reg = view[ya:yb, xa:xb, :3].astype(np.float32)
        view[ya:yb, xa:xb, :3] = (reg * (1 - a_) + cc * a_).astype(np.uint8)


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
