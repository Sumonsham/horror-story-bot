"""THE PLACE'S OWN WEATHER AND SKY (owner, 14 Dec 2026: "background jeno animated hoi like realistic cinema er moto all
movement. Jemon bisti hochhe, biddut chonkachhe, haoa dichhe, ghorer chal urche, dhulo urche, ratre chand utheche").

Read from the part's own words (and the place / weather), so only what the story says moves:
  * LIGHTNING ('বাজ', 'বিদ্যুৎ চমকাল', 'ঝড়', thunder, lightning): a forked bolt in the painting's own sky (behind the
    trees and roofs) and the whole place lit cold-white for a blink, twice - every 5-9 s; in a room only the flash
    through the windows (weaker);
  * the MOON ('চাঁদ', 'জ্যোৎস্না', moon - and every clear horror night outdoors): a glowing moon in the painting's
    sky, behind its trees; 'চাঁদ উঠল / উঠছে' = it RISES slowly through the part. Never a second moon: a painting
    that already has one is left alone. Never in rain, a storm or a room;
  * DUST ('ধুলো', dust, a storm without rain): dust blown along the ground in gusts, low over the floor;
  * the ROOF / STRAW / LEAVES flying ('চাল উড়ে গেল', 'খড় উড়ছে', thatch, every storm outdoors): straw, bits of thatch
    and leaves tumbling through the air across the picture with the wind.
The sky effects are drawn in the painting's space (they move with the camera); dust and flying straw are in the air in
front. TVTOON_SKYFX=0 turns it all off; TVTOON_LIGHTNING / TVTOON_MOON / TVTOON_DUST / TVTOON_DEBRIS=0 one by one."""
import json
import math
import os
import random
import re

import numpy as np

STORM = r"ঝড়|ঝড়|তুফান|ঘূর্ণি|কালবৈশাখী|storm|cyclone|gale|tempest|आंधी|तूफान"
LIGHT = r"বাজ|বজ্র|বিদ্যুৎ|বিদ্যুত|বিজলি|চমকা|thunder|lightning|बिजली|गरज"
MOON = r"চাঁদ|চাঁদ|জ্যোৎস্না|জোছনা|পূর্ণিমা|moon|चाँद|चांद|पूर्णिमा|चांदनी"
RISE = r"(চাঁদ|চাঁদ)[^।.!?]{0,20}(উঠ|উঁকি)|moon[^.!?]{0,15}(rose|rising|rises|came up|climbed)|(चाँद|चांद)[^।.!?]{0,15}(निकल|उग)"
DUST = r"ধুলো|ধুলা|ধূলো|ধূলি|বালি উড়|dust|sandstorm|धूल"
ROOF = r"(চাল|চালা|খড়|খড়|টিন|ছাউনি)[^।.!?]{0,20}(উড়|উড়)|roof[^.!?]{0,20}(flew|blew|ripped|tore)|thatch|(छप्पर|छत)[^।.!?]{0,15}उड़"
RAIN = r"বৃষ্টি|বর্ষা|rain|drizzle|बारिश"


def on(name=None):
    if os.environ.get("TVTOON_SKYFX", "1") == "0":
        return False
    return name is None or os.environ.get("TVTOON_" + name, "1") != "0"


def _words(scene):
    sp = scene.spec
    w_ = sp.get("world") or {}
    return json.dumps([sp.get("part_text"), sp.get("place"), sp.get("weather"), w_.get("place"), w_.get("text"),
                       w_.get("weather"), w_.get("_nature")], ensure_ascii=False).lower()


def _sky_mask(rgb):
    """the painting's open sky: smooth sky-coloured pixels joined to the top edge (trees / roofs cut it)"""
    import cv2
    H, W = rgb.shape[:2]
    top = int(H * 0.55)
    hsv = cv2.cvtColor(np.ascontiguousarray(rgb[:top]), cv2.COLOR_RGB2HSV)
    h, s_, v = (hsv[..., i].astype(np.int16) for i in range(3))
    r, b = rgb[:top, :, 0].astype(np.int16), rgb[:top, :, 2].astype(np.int16)
    col = ((h >= 85) & (h <= 135) & (v >= 60)) | ((v < 120) & (b >= r - 1)) | ((s_ < 40) & (v >= 170))
    g = cv2.cvtColor(np.ascontiguousarray(rgb[:top]), cv2.COLOR_RGB2GRAY).astype(np.float32)
    grad = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3))
    smooth = cv2.GaussianBlur(grad, (0, 0), 3) < 22
    cand = (col & smooth).astype(np.uint8)
    n, lab = cv2.connectedComponents(cand, connectivity=4)
    keep = set(np.unique(lab[0][cand[0] > 0]).tolist()) - {0}
    m = np.isin(lab, list(keep)) if keep else np.zeros_like(cand, bool)
    full = np.zeros((H, W), np.float32)
    full[:top] = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 2.0)
    return full


def build(scene, rgb, ox, oy):
    """once per painted set -> the effects to run (or None). rgb = the painting, (ox, oy) = where it is painted"""
    if not on() or rgb is None:
        return None
    txt = _words(scene)
    indoor = bool(getattr(scene, "_indoor", lambda: False)())
    storm = bool(re.search(STORM, txt))
    rain = bool(re.search(RAIN, txt))
    light = on("LIGHTNING") and (storm or bool(re.search(LIGHT, txt)) or
                                 float((scene.spec.get("world") or {}).get("lightning") or 0) > 0)
    fx = {"ox": float(ox), "oy": float(oy), "indoor": indoor, "seed": sum(map(ord, txt[:200])) % 997}
    sky = None
    if not indoor:
        try:
            sky = _sky_mask(rgb)
            if sky.mean() < 0.02:
                sky = None
        except Exception:
            sky = None
    if light:
        fx["lightning"] = 0.45 if indoor else 1.0
    import cv2
    top = rgb[: max(8, int(rgb.shape[0] * 0.3))]
    night = float(cv2.cvtColor(np.ascontiguousarray(top), cv2.COLOR_RGB2HSV)[..., 2].mean()) < 105
    want_moon = re.search(MOON, txt) or (scene.spec.get("horror") or scene.look() == "horror")
    if on("MOON") and sky is not None and night and want_moon and not storm and not rain:
        m = _moon_place(rgb, sky)
        if m:
            fx["moon"] = dict(m, rise=bool(re.search(RISE, txt)))
    if not indoor and on("DUST") and (re.search(DUST, txt) or (storm and not rain)):
        fx["dust"] = 1.0 if re.search(DUST, txt) else 0.6
    if not indoor and on("DEBRIS") and (storm or re.search(ROOF, txt)):
        fx["debris"] = 1.0 if re.search(ROOF, txt) else 0.55
    if sky is not None and (fx.get("lightning") or fx.get("moon")):
        fx["sky"] = sky
    keys = {"lightning", "moon", "dust", "debris"} & set(fx)
    return fx if keys else None


def _moon_place(rgb, sky):
    """(x, y, r) in painting px for a moon in an open patch of sky, or None when the painting already has a moon"""
    import cv2
    H, W = rgb.shape[:2]
    v = cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2HSV)[..., 2]
    top = int(H * 0.5)
    bright = ((v[:top] > 215).astype(np.uint8))
    n, lab, stats, _c = cv2.connectedComponentsWithStats(bright)
    for i in range(1, n):                                   # a round bright blob up there = the painted moon
        x, y, w, h, a = stats[i]
        if a > H * W * 0.0006 and 0.6 < w / max(1, h) < 1.6 and a > 0.55 * w * h:
            return None
    r = int(H * 0.055)
    m8 = np.zeros((top + 2, W + 2), np.uint8)                # padded: the picture's edge is not sky
    m8[1:-1, 1:-1] = (sky[:top] > 0.6).astype(np.uint8)
    dist = cv2.distanceTransform(m8, cv2.DIST_L2, 5)[1:-1, 1:-1]
    dist[:, : int(W * 0.12)] = 0
    dist[:, int(W * 0.88):] = 0
    dist[: int(H * 0.08)] = 0
    dist[int(H * 0.4):] = 0
    ok = dist >= r * 1.3
    if not ok.any():
        return None
    ys, xs = np.nonzero(ok)                                 # low in the sky (just above the trees: in the picture),
    score = ys / float(H) - 0.6 * np.abs(xs / float(W) - 0.6)   # a little right of the middle
    i = int(np.argmax(score))
    return {"x": float(xs[i]), "y": float(ys[i]), "r": float(r)}


# ------------------------------------------------------------------------------------------------ in the painting
def apply_bg(surf, W, H, matrix, fx, t, dur=None):
    """the moon and the lightning bolt, drawn in the painting's sky (cairo surface already holding the painting)"""
    if not fx or not (fx.get("moon") or fx.get("lightning")):
        return
    import cairo
    from tvtoon import livebg as LB
    sky = fx.get("sky")
    if sky is None:
        return
    if "sky_a8" not in fx:
        h, w = sky.shape
        stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8, w)
        buf = np.zeros((h, stride), np.uint8)
        buf[:, :w] = (np.clip(sky, 0, 1) * 255).astype(np.uint8)
        fx["sky_a8"] = (cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_A8, w, h, stride), buf)
    bolt = _bolt_alpha(fx, t)
    if not fx.get("moon") and bolt <= 0:
        return
    sm = LB._screen_mask(fx["sky_a8"][0], matrix, fx["ox"], fx["oy"], W, H)
    lay = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(lay)
    c.set_matrix(matrix)
    c.translate(fx["ox"], fx["oy"])
    if fx.get("moon"):
        m = fx["moon"]
        y = m["y"]
        if m.get("rise"):                                    # it climbs through the part (from lower in the sky)
            y = m["y"] + m["r"] * 2.6 * max(0.0, 1.0 - t / 12.0)   # (from behind the trees)
        g = cairo.RadialGradient(m["x"], y, m["r"] * 0.9, m["x"], y, m["r"] * 4.0)
        g.add_color_stop_rgba(0, 0.85, 0.9, 1.0, 0.35)
        g.add_color_stop_rgba(1, 0.85, 0.9, 1.0, 0.0)
        c.set_source(g)
        c.arc(m["x"], y, m["r"] * 4.0, 0, 2 * math.pi)
        c.fill()
        c.arc(m["x"], y, m["r"], 0, 2 * math.pi)
        c.set_source_rgb(0.97, 0.96, 0.88)
        c.fill()
        for dx, dy, rr in ((-0.3, -0.2, 0.22), (0.25, 0.25, 0.16), (0.1, -0.4, 0.1)):   # soft grey maria
            c.arc(m["x"] + dx * m["r"], y + dy * m["r"], rr * m["r"], 0, 2 * math.pi)
            c.set_source_rgba(0.75, 0.76, 0.74, 0.5)
            c.fill()
    if bolt > 0:
        _draw_bolt(c, fx, t, bolt)
    lay.flush()
    src = np.ndarray((H, lay.get_stride() // 4, 4), np.uint8, lay.get_data())[:, :W].astype(np.float32)
    surf.flush()
    arr = np.ndarray((H, surf.get_stride() // 4, 4), np.uint8, surf.get_data())
    view = arr[:, :W]
    a = (src[..., 3:4] / 255.0) * sm[..., None]               # only where the painting shows open sky
    view[..., :3] = np.clip(view[..., :3].astype(np.float32) * (1 - a) + src[..., :3] * sm[..., None], 0, 255).astype(np.uint8)
    surf.mark_dirty()


def _strikes(fx):
    if "_strikes" not in fx:
        r = random.Random(fx.get("seed", 7))
        t, out = r.uniform(1.5, 4.0), []
        while t < 600:
            out.append(t)
            t += r.uniform(5.0, 9.0)
        fx["_strikes"] = out
    return fx["_strikes"]


def flash(fx, t):
    """0..1 brightness of the lightning at t: two quick blinks per strike"""
    if not fx or not fx.get("lightning"):
        return 0.0
    for s in _strikes(fx):
        k = t - s
        if -0.01 <= k <= 0.5:
            if k < 0.08:
                return fx["lightning"]
            if 0.16 <= k < 0.28:
                return fx["lightning"] * 0.75 * (1 - (k - 0.16) / 0.12)
            if k >= 0.28:
                return fx["lightning"] * 0.25 * (1 - (k - 0.28) / 0.22)
            return 0.1 * fx["lightning"]
        if s > t:
            break
    return 0.0


def _bolt_alpha(fx, t):
    return flash(fx, t) if not fx.get("indoor") else 0.0


def _draw_bolt(c, fx, t, a):
    sky = fx["sky"]
    H, W = sky.shape
    s = next((x for x in _strikes(fx) if x <= t + 0.01 and t - x <= 0.5), 0.0)
    r = random.Random(int(s * 100) + fx.get("seed", 0))
    cols = np.nonzero(sky[int(H * 0.3)] > 0.6)[0]           # where the sky is open down to the picture's middle
    if not len(cols):
        cols = np.nonzero(sky[: int(H * 0.2)].max(0) > 0.6)[0]
    if not len(cols):
        return
    x = float(cols[r.randrange(len(cols))])
    y = H * r.uniform(0.08, 0.16)
    pts = [(x, y)]
    end = H * r.uniform(0.45, 0.6)                           # (it disappears behind the trees / roofs)
    while y < end:
        y += H * r.uniform(0.03, 0.06)
        x += W * r.uniform(-0.03, 0.03)
        pts.append((x, y))
    branches = []
    for i in range(2, len(pts) - 1, 3):
        bx, by = pts[i]
        br = [(bx, by)]
        for _ in range(3):
            bx += W * r.uniform(0.01, 0.03) * r.choice((-1, 1))
            by += H * r.uniform(0.02, 0.04)
            br.append((bx, by))
        branches.append(br)
    for wid, col, al in ((H * 0.012, (0.6, 0.7, 1.0), 0.35), (H * 0.004, (0.97, 0.98, 1.0), 1.0)):
        for line in [pts] + branches:
            c.move_to(*line[0])
            for p in line[1:]:
                c.line_to(*p)
            c.set_source_rgba(*col, al * a * (1.0 if line is pts else 0.6))
            c.set_line_width(wid * (1.0 if line is pts else 0.6))
            c.stroke()


# ------------------------------------------------------------------------------------------------ in front (screen)
def apply_front(img, fx, t, wind=0.6):
    """the lightning's light over everything, dust low over the ground, straw / thatch / leaves flying (BGR or RGB
    uint8 H x W x 3, returned)"""
    if not fx:
        return img
    import cv2
    H, W = img.shape[:2]
    out = None
    fl = flash(fx, t)
    if fl > 0:
        out = img.astype(np.float32)
        out = out * (1 + 0.28 * fl) + np.array([215, 185, 160], np.float32) * 0.2 * fl   # (B, G, R) a cold blink
    if fx.get("dust"):
        if "_dust" not in fx:
            r = np.random.RandomState(11)
            n = int(W * H / 2600 * fx["dust"])
            fx["_dust"] = (r.rand(n) * W * 2, H * (0.62 + 0.36 * r.rand(n)), 1 + 2.5 * r.rand(n), r.rand(n) * 6.28)
        xs, ys, sz, ph = fx["_dust"]
        lay = np.zeros((H, W), np.float32)
        sp = W * (0.25 + 0.35 * wind)
        gust = 0.6 + 0.4 * math.sin(t * 0.9) ** 2
        px = (xs + t * sp * gust) % (W * 1.2) - W * 0.1
        py = ys + 14 * np.sin(t * 2.0 + ph) - (px / W) * H * 0.05
        for k in range(len(xs)):
            if 0 <= px[k] < W and 0 <= py[k] < H:
                cv2.circle(lay, (int(px[k]), int(py[k])), int(sz[k]), 0.5, -1, cv2.LINE_AA)
        lay = cv2.GaussianBlur(lay, (0, 0), 2.2)
        haze = np.linspace(0, 1, H, dtype=np.float32)[:, None] ** 3 * 0.10 * fx["dust"] * gust
        a = np.clip(lay + haze, 0, 0.7)[..., None]
        base = img.astype(np.float32) if out is None else out
        dust_col = np.array([150, 170, 190], np.float32)       # a warm grey-brown (B, G, R order of the surface)
        out = base * (1 - a) + dust_col * a
    if fx.get("debris"):
        if "_deb" not in fx:
            r = random.Random(fx.get("seed", 3) + 5)
            n = int(6 + 16 * fx["debris"])
            fx["_deb"] = [(r.uniform(0, 1), r.uniform(0.05, 0.75), r.uniform(0.7, 1.4), r.uniform(0, 6.28),
                           r.choice(("straw", "straw", "leaf", "thatch")), r.uniform(0.6, 1.3)) for _ in range(n)]
        base = img.astype(np.float32) if out is None else out
        lay = np.zeros((H, W, 3), np.float32)
        al = np.zeros((H, W), np.float32)
        for (x0, y0, spd, ph, kind, size) in fx["_deb"]:
            u = (x0 + t * 0.22 * spd * (0.6 + wind)) % 1.3 - 0.15
            x = u * W
            y = (y0 + 0.08 * math.sin(t * 1.7 * spd + ph) - 0.12 * (u - 0.5)) * H
            ang = t * 4.0 * spd + ph
            L = H * 0.03 * size * (1.6 if kind == "thatch" else 1.0)
            dx, dy = math.cos(ang) * L, math.sin(ang) * L * 0.6
            col = {"straw": (60, 170, 205), "thatch": (55, 120, 150), "leaf": (50, 120, 70)}[kind]
            th = 2 if kind == "straw" else 5 if kind == "thatch" else 4
            if kind == "leaf":
                cv2.ellipse(lay, (int(x), int(y)), (int(L * 0.5), int(L * 0.22)), math.degrees(ang), 0, 360, col, -1, cv2.LINE_AA)
                cv2.ellipse(al, (int(x), int(y)), (int(L * 0.5), int(L * 0.22)), math.degrees(ang), 0, 360, 1.0, -1, cv2.LINE_AA)
            else:
                for j in range(3 if kind == "thatch" else 1):    # a bit of thatch = a few straws together
                    o = (j - 1) * 3
                    p1, p2 = (int(x - dx), int(y - dy + o)), (int(x + dx), int(y + dy + o))
                    cv2.line(lay, p1, p2, col, th, cv2.LINE_AA)
                    cv2.line(al, p1, p2, 1.0, th, cv2.LINE_AA)
        a = al[..., None] * 0.9
        out = base * (1 - a) + lay * a
    if out is None:
        return img
    return np.clip(out, 0, 255).astype(np.uint8)
