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


def _clouds_on():
    """drifting clouds: the cartoon (C25D_KIDS=1) by default, the horror only with C25D_CLOUDS=1"""
    v = os.environ.get("C25D_CLOUDS")
    return on() and (v == "1" if v is not None else os.environ.get("C25D_KIDS", "0") == "1")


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
        # (14 Dec 2026, owner: "background animated korun sothik vabe jibonto") the CLOUDS drift: the open sky
        # (blue / pale, joined to the top edge, not leaves) slides slowly sideways behind the trees and roofs
        try:
            if _clouds_on():
                pale = ((s_ <= 60) & (v_ >= 150)).astype(np.uint8)
                skyc = ((blue | pale) & (1 - leaf)).astype(np.uint8)
                n2, lab2, st2, _ = cv2.connectedComponentsWithStats(skyc, 8)
                sky = np.zeros_like(skyc)
                for i in range(1, n2):
                    if st2[i, cv2.CC_STAT_TOP] <= 0.03 * sh and st2[i, cv2.CC_STAT_AREA] >= 0.01 * sh * sw:
                        sky[lab2 == i] = 1
                sky[yy > 0.62] = 0
                if L.get("has_fg") and "fg_a" in L:
                    sky[cv2.resize(L["fg_a"], (sw, sh)) > 0.1] = 0
                sky = cv2.erode(sky, np.ones((3, 3), np.uint8))
                sky &= (lap < max(2.0, float(np.median(lap)) * 0.9)).astype(np.uint8)   # smooth sky, not fronds
                sky = cv2.morphologyEx(sky, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
                if sky.mean() >= 0.04:
                    m = cv2.resize(cv2.GaussianBlur(sky.astype(np.float32), (0, 0), 2.0), (W, H))
                    ys4 = np.nonzero(sky.any(1))[0]
                    top_, bot_ = float(ys4.min()) / sh * H, float(ys4.max()) / sh * H
                    # soft painted clouds (a few puffs each), drifting slowly, only over the open sky
                    r = random.Random(seed + 5)
                    cw, ch = int(W * 0.5), int(max(40, (bot_ - top_) * 0.5))
                    clouds = []
                    for k in range(3):
                        c = np.zeros((ch, cw), np.float32)
                        for j in range(r.randint(5, 9)):
                            cx, cy = r.uniform(0.15, 0.85) * cw, r.uniform(0.45, 0.7) * ch
                            rx, ry = r.uniform(0.07, 0.16) * cw, r.uniform(0.18, 0.32) * ch
                            cv2.ellipse(c, (int(cx), int(cy)), (int(rx), int(ry)), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
                        c = cv2.GaussianBlur(c, (0, 0), 0.025 * cw)
                        c = np.clip(c * 1.4, 0, 1)
                        shade = np.linspace(1.0, 0.86, ch, dtype=np.float32)[:, None]   # lit top, soft grey belly
                        clouds.append((c, shade, r.uniform(0, W * 1.6), top_ + r.uniform(0.0, 0.45) * (bot_ - top_),
                                       r.uniform(0.75, 1.25), r.uniform(0.45, 0.7) * (0.35 if night else 1.0)))
                    out["sky"] = (m.astype(np.float32), clouds, (7.0 + 8.0 * float(wind)) * H / 720.0)
        except Exception:
            out["sky"] = None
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
            # (owner, 10 Dec 2026: "pakhi ghoreo urche") birds / bats only where the painting has open sky
            if not AM.open_sky(cv2.cvtColor(bg, cv2.COLOR_BGR2RGB), "", {"place": L.get("place", "")}):
                out["amb"] = None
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
    if not A or not on() or (A["leaf"] is None and A["water"] is None and not A.get("sky")):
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
    if A.get("sky") and _clouds_on():
        m, clouds, speed = A["sky"]
        dt_ = out.dtype
        o = out.astype(np.float32)
        col = np.array([250, 250, 252], np.float32)
        for (c, shade, x0, y0, sp, op) in clouds:
            ch, cw = c.shape
            period = W + cw
            x = int(((x0 + sec * speed * sp) % period) - cw)
            y = int(y0 - ch * 0.5)
            xa, xb = max(0, x), min(W, x + cw)
            ya, yb = max(0, y), min(H, y + ch)
            if xa >= xb or ya >= yb:
                continue
            a_ = c[ya - y:yb - y, xa - x:xb - x] * op * m[ya:yb, xa:xb]
            cc = col[None, None, :] * shade[ya - y:yb - y, :, None]
            o[ya:yb, xa:xb] = o[ya:yb, xa:xb] * (1 - a_[..., None]) + cc * a_[..., None]
        out = np.clip(o, 0, 255).astype(dt_) if dt_ == np.uint8 else o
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


FEAR_EMO = ("scared", "shout", "crying", "terrified", "panic", "fear", "afraid", "shock", "shocked", "nervous")


def body(L, src, alpha, sec, speaking=False, mouth=0.0, emo="", motion="idle", jaw=True):
    """THE PAINTED PERSON ACTS (owner's skill 'realistic-living-cartoon': no photograph moved round the screen).
    One mesh warp of the person's own picture - never a redrawn face:
      * breathing: chest, shoulders and head rise and fall - calm ~15 / min, frightened ~30 / min and deeper;
      * the body sways a little from the feet up (weight shifting), more in the wind;
      * the HEAD moves on its own: small tilts and turns while speaking (on the stresses of the voice), slow looks
        when silent, pulled back and trembling in fear;
      * the JAW opens with the voice (the chin and the lower face stretch down a few pixels) - only when a face was
        found and is big enough, never in silence;
      * walking / running: the legs and hips sway in step and the shoulders counter-swing.
    src BGR float32 (H x W x 3), alpha H x W (both full frame). C25D_BODY=0 off; C25D_JAW=0 = no jaw."""
    import cv2
    if not on("C25D_BODY") or not L.get("has_fg") or "bbox" not in L:
        return src, alpha
    A = L.get("alive") or {}
    H, W = alpha.shape[:2]
    bx0, by0, bx1, by1 = L["bbox"]
    m = int(12 * H / 720)
    x0, y0, x1, y1 = max(0, bx0 - m), max(0, by0 - m), min(W, bx1 + m), min(H, by1 + 2)
    if x1 - x0 < 8 or y1 - y0 < 8:
        return src, alpha
    px = H / 720.0
    feet = float(L["feet_y"])
    hh = float(max(1, feet - by0))
    gx, gy = np.meshgrid(np.arange(x0, x1, dtype=np.float32), np.arange(y0, y1, dtype=np.float32))
    t = np.clip((feet - gy) / hh, 0, 1)                    # 0 at the feet, 1 at the top of the head
    w = float(A.get("wind", 0.45))
    fear = str(emo or "").lower() in FEAR_EMO
    mouth = float(mouth or 0.0) if speaking else 0.0
    # weight shift / sway
    sway = ((1.0 + 1.3 * w) * px * (math.sin(2 * math.pi * 0.19 * sec + 0.7) + 0.4 * math.sin(2 * math.pi * 0.47 * sec + 2.1)))
    DX = sway * t ** 1.6
    # breathing
    rate, amp = (0.5, 2.0) if fear else (0.26, 1.3)
    DY = -amp * px * math.sin(2 * math.pi * rate * sec) * np.clip((t - 0.35) / 0.4, 0, 1)
    # the head: its own small rotation about the neck
    faces = [f_ for f_ in (L.get("faces") or []) if f_.get("box")]
    if faces:
        fx_, fy_, fw_, fh_ = faces[0]["box"]
        hcx, neck_y, head_h = fx_ + fw_ / 2.0, fy_ + fh_ * 1.15, fh_ * 1.3
    else:
        hcx, head_h = (bx0 + bx1) / 2.0, 0.17 * hh
        neck_y = by0 + head_h
    theta = 0.006 * math.sin(2 * math.pi * 0.13 * sec + 1.3)                     # slow looks when silent
    if speaking:
        theta += 0.020 * mouth * math.sin(2 * math.pi * 1.7 * sec) + 0.008 * math.sin(2 * math.pi * 0.6 * sec)
    nod = -1.6 * px * mouth * abs(math.sin(2 * math.pi * 2.1 * sec))
    back = 0.0
    if fear:
        theta += 0.004 * math.sin(2 * math.pi * 9.0 * sec)                       # a tremble
        back = -1.2 * px
    hw = np.clip((neck_y + 0.12 * head_h - gy) / (0.25 * head_h), 0, 1)          # 1 on the head, 0 below the neck
    DX += hw * (-(gy - neck_y) * theta)
    DY += hw * ((gx - hcx) * theta + nod + back)
    # the jaw
    if jaw and speaking and faces and on("C25D_JAW") and faces[0]["box"][2] >= 60 * px and mouth > 0.05:
        fx_, fy_, fw_, fh_ = faces[0]["box"]
        mxc, myc, mw_ = faces[0].get("mouth") or (fx_ + fw_ / 2, fy_ + fh_ * 0.75, fw_ * 0.4)
        jaw = mouth * 0.055 * fh_
        chin = fy_ + fh_ * 1.02
        wy = np.clip((gy - myc) / max(1.0, chin - myc), 0, 1) * np.clip((chin + 0.18 * fh_ - gy) / (0.18 * fh_), 0, 1)
        wx = np.exp(-((gx - mxc) / (0.42 * fw_)) ** 2)
        DY += jaw * wy * wx
    # steps
    if motion in ("walk", "run"):
        f_ = 1.8 if motion == "walk" else 3.0
        st = math.sin(sec * math.pi * f_)
        legs = np.clip((0.48 - t) / 0.48, 0, 1)
        shoulders = np.clip((t - 0.6) / 0.25, 0, 1) * np.clip((0.95 - t) / 0.1, 0, 1)
        DX += (2.4 if motion == "walk" else 3.6) * px * st * legs - 1.2 * px * st * shoulders
    mx = gx - DX
    my = gy - DY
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
