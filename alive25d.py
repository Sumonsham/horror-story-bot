"""THE HORROR PICTURE COMES ALIVE (owner, 6 Dec 2026: "horror bot er video animation aro unnoto, aro realistic -
onek din chollo, temon kono unnoti hoi ni").

The painted 2.5D engine (cartoon25d.py) moved the camera over still paintings and slid a stiff cut-out person.
Now, every frame:
  * TREES AND PLANTS sway in rolling gusts of wind (the tops more than the bushes), found once per painting;
  * WATER (pond, river) ripples, light glints run over it, rings open now and then (a fish, a drop);
  * THE PERSON is no longer a rigid sticker: the body sways a little from the feet up and breathes (the chest and
    shoulders rise and fall), the head moves a touch more - natural life on top of the story's own acting;
  * BIRDS cross the sky by day, BATS at night (never in a close-up) - from tvtoon/ambient.py.
All drawn on the painting BEFORE the camera move, so the depth parallax carries them. Cheap (cv2.remap of a box).
Switches (=0 off): C25D_ALIVE (all), C25D_LEAVES, C25D_WATER, C25D_BODY, C25D_SKY.
"""
import math
import os
import random

import numpy as np


def on(name="C25D_ALIVE"):
    return os.environ.get("C25D_ALIVE", "1") != "0" and os.environ.get(name, "1") != "0"


def prepare(L, seed=1, night=True, wind=0.45, length=900.0):
    """masks of the leaves and the water of this painting (once) -> L['alive']"""
    import cv2
    if "alive" in L:
        return L["alive"]
    bg = L["bg"]
    H, W = bg.shape[:2]
    out = {"leaf": None, "water": None, "rings": [], "amb": None, "wind": float(wind), "night": bool(night)}
    try:
        small = cv2.resize(bg, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        h_, s_, v_ = hsv[..., 0], hsv[..., 1], hsv[..., 2]
        sh, sw = h_.shape
        yy = np.arange(sh)[:, None].repeat(sw, 1) / float(sh)
        smin, vmin = (35, 22) if night else (55, 35)       # night paintings are dark: lower thresholds
        leaf = ((h_ >= 28) & (h_ <= 95) & (s_ >= smin) & (v_ >= vmin)).astype(np.uint8)
        g = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)
        lap = cv2.GaussianBlur(np.abs(cv2.Laplacian(g, cv2.CV_32F)), (0, 0), 4)
        busy = lap > max(1.5, float(np.median(lap)) * 1.05)  # foliage is textured (a smooth green wall is not)
        leaf &= busy.astype(np.uint8)
        blue = ((h_ >= 86) & (h_ <= 132) & (s_ >= 25) & (v_ >= 40)).astype(np.uint8)
        n_, lab_, st_, _c = cv2.connectedComponentsWithStats(blue, 8)
        water = blue.copy()
        for i in range(1, n_):
            if st_[i, cv2.CC_STAT_TOP] <= 0.06 * sh:      # the sky touches the top - never water
                water[lab_ == i] = 0
        water[yy <= 0.5] = 0
        feet = float(L.get("feet_y", H)) / H
        if L.get("has_fg"):
            water[yy >= feet - 0.02] = 0                 # never under the person's feet
        for name, m in (("leaf", leaf), ("water", water)):
            m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
            n, lab, stats, _ = cv2.connectedComponentsWithStats(m, 8)
            keep = np.zeros_like(m)
            for i in range(1, n):
                if stats[i, cv2.CC_STAT_AREA] >= 0.002 * sh * sw:
                    keep[lab == i] = 1
            if L.get("has_fg") and "fg_a" in L:          # the person is not a tree
                keep[cv2.resize(L["fg_a"], (sw, sh)) > 0.2] = 0
            a = cv2.resize(cv2.GaussianBlur(keep.astype(np.float32), (0, 0), 3.0), (W, H))
            if float(a.mean()) >= 0.003:
                out[name] = a.astype(np.float32)
        if out["water"] is not None:
            ys, xs = np.nonzero(out["water"] > 0.85)
            if len(ys) > 40:
                r = random.Random(seed)
                t = r.uniform(0.3, 1.5)
                while t < length:
                    k = r.randrange(len(ys))
                    out["rings"].append((t, float(xs[k]), float(ys[k]), r.uniform(0.7, 1.3)))
                    t += r.uniform(0.6, 1.6)
        try:
            from tvtoon import ambient as AM
            out["amb"] = AM.Ambient(seed, 22.0 if night else 16.0, True, None, wind, length)
        except Exception:
            out["amb"] = None
    except Exception:
        pass
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    out["xx"], out["yy"] = xx, yy
    L["alive"] = out
    return out


def background(L, sec):
    """this frame's painting: the leaves swayed, the water rippled and glinting, rings on it"""
    import cv2
    A = L.get("alive")
    bg = L["bg"]
    if not A or not on() or (A["leaf"] is None and A["water"] is None):
        return bg
    H, W = bg.shape[:2]
    px = H / 720.0
    xx, yy = A["xx"], A["yy"]
    q = 4                                              # the soft wind / wave fields on a 1/4 grid (speed)
    if "sm" not in A:
        sx, sy = np.meshgrid(np.arange(0, W, q, dtype=np.float32), np.arange(0, H, q, dtype=np.float32))
        A["sm"] = (sx, sy, None if A["leaf"] is None else cv2.resize(A["leaf"], (sx.shape[1], sx.shape[0]),
                                                                       interpolation=cv2.INTER_AREA),
                   None if A["water"] is None else cv2.resize(A["water"], (sx.shape[1], sx.shape[0]),
                                                              interpolation=cv2.INTER_AREA))
    sx, sy, lf, wt = A["sm"]
    dx = np.zeros_like(sx)
    dy = np.zeros_like(sx)
    w = A["wind"]
    if lf is not None and on("C25D_LEAVES"):
        gust = 0.6 + 0.5 * np.sin(2 * math.pi * 0.07 * sec - sx * 0.0016 / px) ** 2
        tall = np.clip(1.25 - sy / H, 0.3, 1.05)
        sway = (np.sin(2 * math.pi * 0.29 * sec + sx * 0.011 / px + sy * 0.006 / px)
                + 0.35 * np.sin(2 * math.pi * 1.3 * sec + sx * 0.05 / px))
        a = (1.6 + 4.5 * w) * px * gust * tall * lf
        dx += a * sway
        dy += 0.35 * a * np.sin(2 * math.pi * 0.41 * sec + sx * 0.02 / px)
    if wt is not None and on("C25D_WATER"):
        dy += wt * (1.4 * px) * np.sin(sy * 0.22 / px - sec * 2.6 + np.sin(sx * 0.013 / px) * 2)
        dx += wt * (1.0 * px) * np.sin(sx * 0.035 / px + sec * 1.7)
    dx = cv2.resize(dx, (W, H), interpolation=cv2.INTER_LINEAR)
    dy = cv2.resize(dy, (W, H), interpolation=cv2.INTER_LINEAR)
    out = cv2.remap(bg, xx + dx, yy + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if A["water"] is not None and on("C25D_WATER"):
        wm = A["water"]
        if "wbox" not in A:                            # glints only inside the water's own box
            ys_, xs_ = np.nonzero(wm > 0.05)
            A["wbox"] = (ys_.min(), ys_.max() + 1, xs_.min(), xs_.max() + 1) if len(ys_) else None
        gl = np.zeros((H, W), np.float32)
        if A["wbox"] is not None:
            b0, b1, a0, a1 = A["wbox"]
            g_ = np.sin(xx[b0:b1, a0:a1] * 0.09 / px + sec * 3.1) * np.sin(yy[b0:b1, a0:a1] * 0.31 / px - sec * 2.2)
            gl[b0:b1, a0:a1] = np.clip(g_ - 0.82, 0, None) * 5.5 * wm[b0:b1, a0:a1] * (0.45 if A["night"] else 1.0)
        out = np.clip(out.astype(np.float32) + gl[..., None] * np.array([70, 75, 80], np.float32), 0, 255).astype(np.uint8)
        for (t0, x, y, sz) in A["rings"]:              # rings open and fade
            age = sec - t0
            life = 2.4 * sz
            if 0 <= age <= life:
                p = age / life
                rx = int((6 + 60 * sz) * p ** 0.7 * px)
                c = int(150 * (1 - p) ** 1.3 * (0.55 if A["night"] else 1.0))
                if rx > 1 and c > 6:
                    ov = out.copy()
                    cv2.ellipse(ov, (int(x), int(y)), (rx, max(1, int(rx * 0.3))), 0, 0, 360,
                                (235, 240, 245), max(1, int(2 * px)), cv2.LINE_AA)
                    out = cv2.addWeighted(ov, c / 255.0, out, 1 - c / 255.0, 0)
    return out


def body(L, src, alpha, sec, speaking=False, mouth=0.0):
    """the person breathes and sways a little (top more than the feet) - src BGR float32 (H x W x 3), alpha H x W"""
    import cv2
    if not on("C25D_BODY") or not L.get("has_fg") or "bbox" not in L:
        return src, alpha
    A = L.get("alive") or {}
    H, W = alpha.shape[:2]
    x0, y0, x1, y1 = L["bbox"]
    m = int(10 * H / 720)
    x0, y0, x1, y1 = max(0, x0 - m), max(0, y0 - m), min(W, x1 + m), min(H, y1 + 2)
    if x1 - x0 < 8 or y1 - y0 < 8:
        return src, alpha
    px = H / 720.0
    hh = float(max(1, L["feet_y"] - L["bbox"][1]))
    ys = np.arange(y0, y1, dtype=np.float32)
    t = np.clip((L["feet_y"] - ys) / hh, 0, 1)            # 0 at the feet, 1 at the top of the head
    w = float(A.get("wind", 0.45))
    sway = ((1.1 + 1.4 * w) * px * (math.sin(2 * math.pi * 0.21 * sec + 0.7)
                                     + 0.4 * math.sin(2 * math.pi * 0.53 * sec + 2.1)))
    breathe = 1.3 * px * math.sin(2 * math.pi * 0.26 * sec)        # ~15 breaths a minute
    nod = (1.2 * px * mouth * math.sin(2 * math.pi * 2.2 * sec)) if speaking else 0.0
    dxr = sway * t ** 1.6 + nod * np.clip((t - 0.8) / 0.2, 0, 1)
    dyr = -breathe * np.clip((t - 0.35) / 0.4, 0, 1)                   # chest, shoulders and head rise
    gx, gy = np.meshgrid(np.arange(x0, x1, dtype=np.float32), ys)
    mx = gx - dxr[:, None]
    my = gy - dyr[:, None]
    src = src.copy()
    alpha = alpha.copy()
    src[y0:y1, x0:x1] = cv2.remap(src, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    alpha[y0:y1, x0:x1] = cv2.remap(alpha, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    return src, alpha


def sky(frame, L, sec, close=False):
    """birds by day, bats at night, over the far part of the picture (float32 BGR frame)"""
    A = L.get("alive") or {}
    amb = A.get("amb")
    if amb is None or close or not on("C25D_SKY"):
        return frame
    if not any(0 <= (sec - f_["t0"]) / f_["dur"] <= 1 for f_ in amb.flocks):
        return frame
    import cairo
    H, W = frame.shape[:2]
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    amb.draw_sky(ctx, W, H, sec, 0.0)
    surf.flush()
    arr = np.ndarray((H, surf.get_stride() // 4, 4), np.uint8, surf.get_data())[:, :W]
    a = arr[..., 3:4].astype(np.float32) / 255.0
    if a.max() <= 0:
        return frame
    col = arr[..., :3].astype(np.float32) / np.maximum(a, 1e-3)
    return frame * (1 - a) + col * a
