"""PROFESSIONAL ELEMENT ART for the story sets (owner, 19 Dec 2026: "gach, jhop jhar sob kichu eto kharap aka ...
professional level er").

Every tree / palm / banana / bamboo / bush / grass is drawn the way background artists of TV cartoons paint them:
  * no heavy black outline - a thin line in a deeper shade of the shape's own colour;
  * volume from light: every leaf clump has a shadow tone, a body tone and a lit rim on the light's side, darker
    clumps tucked inside the crown, a few leaf flecks; trunks with bark strokes, a root flare, forked branches;
  * palms with ringed, curving trunks and fronds made of many tapered leaflets; banana leaves with a midrib and
    wind tears; bamboo culms with nodes and leaf sprays; grass as tapered blades;
  * the colours are muted, film-like (cinematic), never neon.
Each drawing comes with a SWAY WEIGHT (0 at its root, 1 at its top) so the set can make every element sway on its
own (set_studio writes the map, tvtoon/livebg moves it). Same file in both repos. SET_ART2=0 = the old drawings.
"""
import math
import os

import numpy as np

S = 512                                    # the canvas of one element


def on():
    return os.environ.get("SET_ART2", "1") != "0"


def _ctx():
    import cairo
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
    c = cairo.Context(surf)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    return surf, c


def _mix(a, b, t):
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3))


def _sh(c3, k):
    return tuple(max(0.0, min(1.0, v * k)) for v in c3)


def _fill_line(c, fill, lw=2.4, line=None, alpha=1.0):
    c.set_source_rgba(*fill, alpha)
    c.fill_preserve()
    c.set_source_rgba(*(line or _sh(fill, 0.55)), alpha)
    c.set_line_width(lw)
    c.stroke()


def _blob(c, cx, cy, r, rng, n=11, j=0.16, squash=0.86):
    pts = []
    for k in range(n):
        a = 2 * math.pi * k / n
        rr = r * (1 + rng.uniform(-j, j))
        pts.append((cx + rr * math.cos(a), cy + rr * squash * math.sin(a)))
    c.move_to((pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2)
    for k in range(n):
        p0, p1 = pts[k], pts[(k + 1) % n]
        c.curve_to(p0[0], p0[1], p0[0], p0[1], (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
    c.close_path()


def _foliage(c, cx, cy, r, rng, n=None):
    """a leafy mass: a scalloped outline of small leaf bumps round a body (reads as leaves, not as a stone)"""
    n = n or int(9 + r / 9)
    c.new_path()
    c.save()
    c.translate(cx, cy)
    c.scale(1.0, 0.84)
    c.arc(0, 0, r * 0.78, 0, 2 * math.pi)
    c.restore()
    for k in range(n):
        a = 2 * math.pi * k / n + rng.uniform(-0.12, 0.12)
        rr = r * rng.uniform(0.72, 0.86)
        br = r * rng.uniform(0.22, 0.32)
        c.new_sub_path()
        c.arc(cx + rr * math.cos(a), cy + rr * 0.84 * math.sin(a), br, 0, 2 * math.pi)


def _clump(c, cx, cy, r, base, light_dx, rng, night):
    """one leaf clump: shadow tone, body, lit rim on the light's side, leaf flecks"""
    import cairo
    dark, lit = _sh(base, 0.62), _mix(base, (0.95, 0.95, 0.80) if not night else (0.70, 0.80, 0.95), 0.32)
    c.set_fill_rule(cairo.FILL_RULE_WINDING)
    _foliage(c, cx, cy + r * 0.06, r, rng)
    c.set_source_rgb(*_sh(base, 0.42))
    c.set_line_width(2.4)
    c.stroke_preserve()
    c.set_source_rgb(*dark)
    c.fill()
    _foliage(c, cx + light_dx * r * 0.10, cy - r * 0.06, r * 0.82, rng)
    c.set_source_rgb(*base)
    c.fill()
    _foliage(c, cx + light_dx * r * 0.30, cy - r * 0.28, r * 0.46, rng, 7)
    c.set_source_rgba(*lit, 0.85)
    c.fill()
    for _ in range(int(5 + r / 14)):                       # leaf flecks on the lit side
        a = rng.uniform(-1.4, 0.4) + (0 if light_dx > 0 else math.pi)
        rr = rng.uniform(0.35, 0.85) * r
        x, y = cx + rr * math.cos(a), cy + rr * 0.8 * math.sin(a) - r * 0.1
        c.save()
        c.translate(x, y)
        c.rotate(rng.uniform(-0.9, 0.9))
        c.scale(r * 0.09, r * 0.045)
        c.arc(0, 0, 1, 0, 2 * math.pi)
        c.restore()
        c.set_source_rgba(*_mix(lit, (1, 1, 0.9), 0.25), 0.75)
        c.fill()


def _trunk(c, x0, y0, x1, y1, w0, w1, col, rng, bend=0.0):
    """a tapered, slightly bent trunk with bark strokes"""
    mx, my = (x0 + x1) / 2 + bend, (y0 + y1) / 2
    c.move_to(x0 - w0 / 2, y0)
    c.curve_to(mx - (w0 + w1) / 4, my, mx - (w0 + w1) / 4, my, x1 - w1 / 2, y1)
    c.line_to(x1 + w1 / 2, y1)
    c.curve_to(mx + (w0 + w1) / 4, my, mx + (w0 + w1) / 4, my, x0 + w0 / 2, y0)
    c.close_path()
    _fill_line(c, col, 2.4)
    c.move_to(x0 + w0 * 0.15, y0)                          # the shadow side
    c.curve_to(mx + (w0 + w1) / 8, my, mx + (w0 + w1) / 8, my, x1 + w1 * 0.1, y1)
    c.line_to(x1 + w1 / 2, y1)
    c.curve_to(mx + (w0 + w1) / 4, my, mx + (w0 + w1) / 4, my, x0 + w0 / 2, y0)
    c.close_path()
    c.set_source_rgba(*_sh(col, 0.65), 0.8)
    c.fill()
    for _ in range(int(abs(y0 - y1) / 22)):                # bark
        t = rng.uniform(0.05, 0.95)
        x = x0 + (x1 - x0) * t + bend * math.sin(math.pi * t) + rng.uniform(-0.25, 0.2) * (w0 * (1 - t) + w1 * t)
        y = y0 + (y1 - y0) * t
        c.move_to(x, y)
        c.line_to(x + rng.uniform(-2, 2), y - rng.uniform(8, 18))
        c.set_source_rgba(*_sh(col, 0.5), 0.7)
        c.set_line_width(1.6)
        c.stroke()


def tree(pal, rng, night, light_dx=1.0):
    surf, c = _ctx()
    leaf = pal["leaf"]
    trunk = pal["trunk"]
    bx = S / 2 + rng.uniform(-20, 20)
    crown_y = rng.uniform(170, 210)
    _trunk(c, bx, S, bx + rng.uniform(-14, 14), crown_y + 40, rng.uniform(46, 60), 22, trunk, rng, rng.uniform(-18, 18))
    for s in (-1, 1):                                      # forked branches into the crown
        c.move_to(bx, crown_y + 90)
        c.curve_to(bx + s * 30, crown_y + 60, bx + s * 60, crown_y + 40, bx + s * 90, crown_y + 10)
        c.set_source_rgb(*_sh(trunk, 0.8))
        c.set_line_width(12)
        c.stroke()
    clumps = []
    for k in range(rng.randint(11, 15)):
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(0.0, 1.0) ** 0.7
        clumps.append((bx + 165 * rr * math.cos(a), crown_y - 10 + 105 * rr * math.sin(a), rng.uniform(58, 84)))
    clumps.sort(key=lambda q: q[1])                        # back (top) first
    for k, (x, y, r) in enumerate(clumps):
        tone = _sh(leaf, rng.uniform(0.86, 1.06))
        _clump(c, x, y, r, tone, light_dx, rng, night)
    surf.flush()
    return surf


def palm(pal, rng, night, light_dx=1.0):
    surf, c = _ctx()
    leaf, trunk = pal["leaf"], pal["trunk"]
    bend = rng.uniform(-70, 70)
    bx, top = S / 2 - bend * 0.3, (S / 2 + bend * 0.7, 120)
    n = 26                                                 # the ringed trunk
    for k in range(n):
        t0, t1 = k / n, (k + 1) / n
        def pt(t):
            return (bx + (top[0] - bx) * t + bend * 0.35 * math.sin(math.pi * t), S + (top[1] - S) * t)
        (x0, y0), (x1, y1) = pt(t0), pt(t1)
        w0, w1 = 30 - 12 * t0, 30 - 12 * t1
        c.move_to(x0 - w0 / 2, y0); c.line_to(x1 - w1 / 2, y1); c.line_to(x1 + w1 / 2, y1); c.line_to(x0 + w0 / 2, y0)
        c.close_path()
        _fill_line(c, _sh(trunk, 1.05 if k % 2 else 0.9), 1.4)
    tx, ty = top
    for k in range(13):                                    # fronds of tapered leaflets
        a = math.pi * (-0.05 + k / 12 * 1.1) + rng.uniform(-0.08, 0.08)
        L = rng.uniform(190, 250)
        droop = rng.uniform(60, 120)
        ex, ey = tx + L * math.cos(a + math.pi), ty - L * 0.55 * math.sin(a) + droop
        cx_, cy_ = tx + (ex - tx) * 0.5, ty + (ey - ty) * 0.2 - 50
        tone = _sh(leaf, 0.75 if k % 3 == 0 else 1.0)
        c.move_to(tx, ty)
        c.curve_to(cx_, cy_, cx_, cy_, ex, ey)
        c.set_source_rgb(*_sh(tone, 0.6))
        c.set_line_width(3)
        c.stroke()
        for j in range(16):                                # leaflets along the rib
            t = (j + 1) / 17
            px = (1 - t) ** 2 * tx + 2 * (1 - t) * t * cx_ + t * t * ex
            py = (1 - t) ** 2 * ty + 2 * (1 - t) * t * cy_ + t * t * ey
            for s in (-1, 1):
                ln = 44 * (1 - t * 0.6)
                c.move_to(px, py)
                c.line_to(px + s * ln * 0.35, py + ln * 0.9)
                c.set_source_rgb(*_mix(tone, (1, 1, 0.85), 0.18 if s * light_dx > 0 else 0.0))
                c.set_line_width(5.5 * (1 - t * 0.5))
                c.stroke()
    surf.flush()
    return surf


def banana(pal, rng, night, light_dx=1.0):
    """a banana plant: a pseudo-stem and long oblong leaves rising from its top, arching out and drooping at the tip,
    each with a pale midrib, fine side veins and wind tears"""
    surf, c = _ctx()
    leaf = pal["leaf"]
    bx, top = S / 2 + rng.uniform(-10, 10), 250
    _trunk(c, bx, S, bx + rng.uniform(-6, 6), top, 40, 28, _mix(pal["trunk"], (0.45, 0.55, 0.25), 0.55), rng)
    angs = sorted(rng.uniform(-2.9, -0.25) for _ in range(8))
    for k, a in enumerate(angs):
        L = rng.uniform(190, 245)
        droop = rng.uniform(0.35, 0.75)
        tone = _sh(leaf, rng.uniform(0.82, 1.08))
        ex, ey = bx + L * math.cos(a), top + L * math.sin(a) + L * droop * 0.6
        mx, my = bx + L * 0.55 * math.cos(a), top + L * 0.55 * math.sin(a) - 20
        nx, ny = -(ey - top), (ex - bx)                      # the leaf's width direction
        nn = math.hypot(nx, ny) or 1
        nx, ny = nx / nn * 34, ny / nn * 34
        c.move_to(bx, top)
        c.curve_to(mx + nx, my + ny, ex + nx * 0.6, ey + ny * 0.6, ex, ey)
        c.curve_to(ex - nx * 0.6, ey - ny * 0.6, mx - nx, my - ny, bx, top)
        c.close_path()
        _fill_line(c, tone, 2.0)
        c.move_to(bx, top)
        c.curve_to(mx, my, mx, my, ex, ey)
        c.set_source_rgb(*_mix(tone, (0.95, 0.95, 0.75), 0.35))
        c.set_line_width(3)
        c.stroke()
        for j in range(9):                                   # side veins + a few tears
            t = (j + 1) / 10
            px = (1 - t) ** 2 * bx + 2 * (1 - t) * t * mx + t * t * ex
            py = (1 - t) ** 2 * top + 2 * (1 - t) * t * my + t * t * ey
            for sg in (-1, 1):
                c.move_to(px, py)
                c.line_to(px + sg * nx * 0.8 * (1 - t * 0.5), py + sg * ny * 0.8 * (1 - t * 0.5))
                c.set_source_rgba(*_sh(tone, 0.7 if rng.random() < 0.8 else 0.45), 0.6)
                c.set_line_width(1.2 if rng.random() < 0.8 else 2.4)
                c.stroke()
    surf.flush()
    return surf


def bamboo(pal, rng, night, light_dx=1.0):
    surf, c = _ctx()
    leaf = pal["leaf"]
    culm = _mix(pal["leaf"], (0.75, 0.7, 0.35), 0.45)
    for k in range(rng.randint(5, 7)):
        x = 150 + k * 40 + rng.uniform(-12, 12)
        lean = rng.uniform(-40, 40)
        top = rng.uniform(20, 90)
        c.move_to(x - 9, S); c.line_to(x + lean - 6, top); c.line_to(x + lean + 6, top); c.line_to(x + 9, S); c.close_path()
        _fill_line(c, _sh(culm, rng.uniform(0.85, 1.05)), 2.0)
        for y in range(int(S - 40), int(top), -54):        # nodes
            t = (S - y) / (S - top)
            c.move_to(x - 9 + lean * t, y); c.line_to(x + 9 + lean * t, y)
            c.set_source_rgb(*_sh(culm, 0.55)); c.set_line_width(2.5); c.stroke()
        for j in range(6):                                 # leaf sprays
            t = rng.uniform(0.45, 1.0)
            px, py = x + lean * t, S - (S - top) * t
            for q in range(4):
                a = rng.uniform(-2.6, -0.5) if rng.random() < 0.5 else rng.uniform(-2.6, -0.5) + math.pi
                L = rng.uniform(30, 55)
                c.move_to(px, py)
                c.curve_to(px + L * 0.5 * math.cos(a), py + L * 0.3 * math.sin(a) - 6,
                           px + L * math.cos(a), py + L * math.sin(a) * 0.5,
                           px + L * math.cos(a) * 1.05, py + L * math.sin(a) * 0.5 + 10)
                c.set_source_rgb(*_sh(leaf, rng.uniform(0.8, 1.1)))
                c.set_line_width(7)
                c.stroke()
    surf.flush()
    return surf


def bush(pal, rng, night, light_dx=1.0, low=False):
    surf, c = _ctx()
    leaf = pal["leaf2"] if rng.random() < 0.5 else pal["leaf"]
    n = rng.randint(6, 9)
    clumps = []
    for k in range(n):
        x = 90 + k * (S - 180) / max(1, n - 1) + rng.uniform(-20, 20)
        r = rng.uniform(55, 90) * (0.6 if low else 1.0)
        clumps.append((x, S - r * 0.75 - rng.uniform(0, 40) * (0.5 if low else 1), r))
    clumps.sort(key=lambda q: q[1])
    for x, y, r in clumps:
        _clump(c, x, y, r, _sh(leaf, rng.uniform(0.85, 1.05)), light_dx, rng, night)
    surf.flush()
    return surf


def grass(pal, rng, night, light_dx=1.0):
    surf, c = _ctx()
    leaf = pal["leaf"]
    for k in range(70):
        x = rng.uniform(40, S - 40)
        L = rng.uniform(90, 220)
        a = rng.uniform(-0.45, 0.45)
        c.move_to(x - 4, S)
        c.curve_to(x + L * 0.3 * a, S - L * 0.5, x + L * 0.6 * a, S - L * 0.8, x + L * a, S - L)
        c.curve_to(x + L * 0.6 * a + 3, S - L * 0.8, x + L * 0.3 * a + 4, S - L * 0.5, x + 4, S)
        c.close_path()
        c.set_source_rgb(*_sh(leaf, rng.uniform(0.6, 1.1)))
        c.fill()
    surf.flush()
    return surf


DRAW = {"tree": tree, "palm": palm, "banana": banana, "bamboo": bamboo, "bush": bush, "grass": grass}


def draw(kind, pal, rng, night=False, light_dx=1.0):
    """-> RGBA uint8 (S x S) or None for a kind this file does not draw"""
    fn = DRAW.get(kind)
    if not fn:
        return None
    surf = fn(pal, rng, night, light_dx)
    a = np.ndarray((S, S, 4), np.uint8, surf.get_data()).copy()
    rgb = a[..., [2, 1, 0]].astype(np.float32)
    al = a[..., 3:4].astype(np.float32)
    rgb = np.where(al > 0, rgb * 255.0 / np.maximum(al, 1), 0)
    return np.concatenate([np.clip(rgb, 0, 255).astype(np.uint8), a[..., 3:4]], -1)


SWAYING = {"tree", "palm", "banana", "bamboo", "bush", "grass", "cloud"}


# ------------------------------------------------------------------ cinematic colour (the whole set, at the end)
def cinematic(img, night=False, kids=False):
    """muted, filmic colour: less saturation, a soft S-curve with lifted blacks and rolled-off highlights, split toning
    (cool shadows; warm highlights by day, silver-blue moonlight by night), a gentle vignette. img: HxWx3 uint8 RGB"""
    import cv2
    f = img.astype(np.float32) / 255.0
    lum = (0.299 * f[..., 0] + 0.587 * f[..., 1] + 0.114 * f[..., 2])[..., None]
    sat = 0.80 if kids else 0.68
    f = lum + (f - lum) * sat
    f = 0.035 + 0.93 * (f + 0.18 * f * (1 - f) * (2 * f - 1) * -1.0)      # soft S, lifted blacks
    f = np.clip(f, 0, 1)
    sh_w = np.clip(1.0 - lum * 1.8, 0, 1)
    hi_w = np.clip(lum * 1.6 - 0.6, 0, 1)
    cool = np.array([0.86, 0.95, 1.10], np.float32)
    warm = np.array([1.08, 1.0, 0.88], np.float32) if not night else np.array([0.95, 1.0, 1.08], np.float32)
    f = f * (1 + (cool - 1) * sh_w * 0.55) * (1 + (warm - 1) * hi_w * 0.5)
    h, w = f.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = ((xx / w - 0.5) ** 2 + (yy / h - 0.5) ** 2 * 1.4)
    f = f * (1 - 0.30 * np.clip(d * 1.6, 0, 1))[..., None]
    return np.clip(f * 255, 0, 255).astype(np.uint8)


def haze(rgba, sky_rgb, k):
    """far things take the air's colour (aerial perspective) - lighter and bluer, never darker"""
    out = rgba.copy()
    out[..., :3] = (rgba[..., :3].astype(np.float32) * (1 - k) + np.array(sky_rgb, np.float32) * k).astype(np.uint8)
    return out


# ------------------------------------------------------------------ landmark buildings (owner, 19 Dec 2026: "golper sathe
# ekhono all scene ase ni horror e" - the 8 PM story's bungalow entrance was drawn as a village yard with palms and a hut)
# A place that IS a building (bungalow, mansion, rajbari, temple, school, hospital, station, factory) is drawn big and
# centred BEHIND the open ground where the people stand; an 'iron gate' in the words puts its gate in front.
LANDMARK_WORDS = [
    ("bungalow", r"বাংলো|bungalow|kothi|কুঠি|dak bungalow|ডাকবাংলো|cottage|villa"),
    ("mansion", r"রাজবাড়ি|জমিদারবাড়ি|জমিদার বাড়ি|প্রাসাদ|মহল|অট্টালিকা|rajbari|zamindar|mansion|palace|haveli|हवेली|महल"),
    ("temple", r"মন্দির|দেউল|temple|shrine|mandir|मंदिर"),
    ("school", r"স্কুল|বিদ্যালয়|পাঠশালা|school|college|स्कूल"),
    ("hospital", r"হাসপাতাল|hospital|অস্পতাল|अस्पताल"),
    ("station", r"স্টেশন|station|platform|প্ল্যাটফর্ম|स्टेशन"),
    ("factory", r"কারখানা|মিল|factory|mill|warehouse|গুদাম|godown"),
]
GATE_RX = r"গেট|ফটক|সিংহদুয়ার|দরজার সামনে|প্রবেশপথ|gate|entrance|गेट|फाटक"


def landmark_of(text):
    import re as _re
    t = str(text or "")
    for k, rx in LANDMARK_WORDS:
        if _re.search(rx, t, _re.I):
            return k, bool(_re.search(GATE_RX, t, _re.I))
    return None, False


def landmark(kind, night=False, old=True, gate=False, seed=0):
    """-> RGBA uint8 (1000 x 1600 wide) of the building, its base at the bottom"""
    import cairo
    import random as _r
    rng = _r.Random(seed)
    W, H = 1600, 1000
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(surf)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    wall = {"bungalow": (0.86, 0.80, 0.68), "mansion": (0.80, 0.55, 0.42), "temple": (0.78, 0.56, 0.38),
            "school": (0.88, 0.78, 0.56), "hospital": (0.88, 0.88, 0.84), "station": (0.80, 0.45, 0.32),
            "factory": (0.62, 0.52, 0.46)}.get(kind, (0.8, 0.72, 0.6))
    if old:
        wall = _mix(wall, (0.45, 0.42, 0.38), 0.32)
    if night:
        wall = _mix(wall, (0.12, 0.15, 0.25), 0.45)
    line = _sh(wall, 0.4)
    roof = _mix((0.55, 0.25, 0.18), (0.12, 0.14, 0.22), 0.45 if night else 0.0)
    dark_win = (0.06, 0.07, 0.11)
    lit = (1.0, 0.82, 0.45)

    def rect(x, y, w, h, col, lw=3.0):
        c.rectangle(x, y, w, h)
        _fill_line(c, col, lw, line)

    def window(x, y, w, h, arch=True):
        c.new_path()
        if arch:
            c.move_to(x, y + h)
            c.line_to(x, y + w / 2)
            c.arc(x + w / 2, y + w / 2, w / 2, math.pi, 2 * math.pi)
            c.line_to(x + w, y + h)
            c.close_path()
        else:
            c.rectangle(x, y, w, h)
        on_ = night and not old and rng.random() < 0.35
        _fill_line(c, lit if on_ else dark_win, 2.5, line)
        c.set_source_rgba(*_sh(wall, 0.55), 1.0)
        c.set_line_width(3)
        c.move_to(x + w / 2, y + (w / 2 if arch else 0))
        c.line_to(x + w / 2, y + h)
        c.stroke()
        if old and rng.random() < 0.35:                    # a broken pane
            c.move_to(x + w * 0.2, y + h * 0.5)
            c.line_to(x + w * 0.5, y + h * 0.35)
            c.line_to(x + w * 0.7, y + h * 0.7)
            c.set_source_rgba(0.75, 0.78, 0.85, 0.8)
            c.set_line_width(2)
            c.stroke()
    base = H - 20
    if kind in ("bungalow", "mansion", "school", "hospital", "factory", "station"):
        floors = 2 if kind in ("mansion", "school", "hospital") or (kind == "bungalow" and rng.random() < 0.5) else 1
        fh = 300
        bw = {"bungalow": 1100, "mansion": 1400, "school": 1300, "hospital": 1300, "factory": 1350, "station": 1350}[kind]
        x0 = (W - bw) / 2
        top = base - 60 - fh * floors
        rect(x0 - 30, base - 60, bw + 60, 60, _sh(wall, 0.8))                 # the plinth + steps
        for k in range(3):
            rect(W / 2 - 160 + k * 20, base - 60 + k * 20, 320 - k * 40, 20, _sh(wall, 0.9 - k * 0.05), 2)
        rect(x0, top, bw, fh * floors, wall)                                   # the walls
        if kind in ("bungalow", "mansion"):                                    # the verandah: columns + shade
            c.rectangle(x0 + 30, base - 60 - fh + 40, bw - 60, fh - 40)
            c.set_source_rgba(*_sh(wall, 0.55), 1.0)
            c.fill()
            n_col = 7 if kind == "bungalow" else 9
            for k in range(n_col):
                cx = x0 + 40 + k * (bw - 80) / (n_col - 1)
                rect(cx - 16, base - 60 - fh + 30, 32, fh - 30, _sh(wall, 1.12), 2.5)
            rect(x0, base - 60 - fh, bw, 34, _sh(wall, 0.85))
            for k in range(4):                                                 # doors / windows behind the columns
                window(x0 + 130 + k * (bw - 260) / 3 - 40, base - 60 - fh + 90, 80, 170)
        else:
            for k in range(int(bw / 160)):
                window(x0 + 50 + k * 160, base - 60 - fh + 70, 70, 150, arch=kind != "factory")
            rect(W / 2 - 70, base - 60 - 210, 140, 210, dark_win)              # the main door
        for f in range(1, floors):                                             # upper floors
            yy = base - 60 - fh * (f + 1)
            rect(x0, yy + fh - 18, bw, 18, _sh(wall, 0.85), 2)
            for k in range(int(bw / 170)):
                window(x0 + 60 + k * 170, yy + 70, 72, 150)
        if kind in ("bungalow", "station", "factory"):                         # a sloping tiled roof
            c.move_to(x0 - 70, top + 10)
            c.line_to(x0 + 140, top - 190)
            c.line_to(x0 + bw - 140, top - 190)
            c.line_to(x0 + bw + 70, top + 10)
            c.close_path()
            _fill_line(c, roof, 3, _sh(roof, 0.5))
            for k in range(1, 9):
                y_ = top - 190 + k * 22
                c.move_to(x0 + 140 - k * 26, y_)
                c.line_to(x0 + bw - 140 + k * 26, y_)
                c.set_source_rgba(*_sh(roof, 0.65), 1.0)
                c.set_line_width(2)
                c.stroke()
            if kind == "factory":
                rect(x0 + bw - 220, top - 420, 70, 260, _sh(wall, 0.8))        # the chimney
        else:                                                                  # a parapet with balusters
            rect(x0 - 10, top - 50, bw + 20, 50, _sh(wall, 1.05))
            for k in range(int(bw / 40)):
                rect(x0 + 10 + k * 40, top - 44, 14, 38, _sh(wall, 0.9), 1.5)
            if kind == "mansion":                                              # a pediment over the middle
                c.move_to(W / 2 - 260, top - 50)
                c.line_to(W / 2, top - 200)
                c.line_to(W / 2 + 260, top - 50)
                c.close_path()
                _fill_line(c, _sh(wall, 1.05), 3, line)
        if kind == "hospital":
            c.rectangle(W / 2 - 26, top + 40, 52, 140)
            c.rectangle(W / 2 - 70, top + 84, 140, 52)
            _fill_line(c, (0.8, 0.2, 0.2), 2, line)
        if kind in ("school", "station", "hospital"):                          # a name board (no letters)
            rect(W / 2 - 230, top + 8, 460, 60, (0.95, 0.92, 0.8) if not night else (0.45, 0.45, 0.48), 2.5)
    elif kind == "temple":
        x0 = W / 2 - 330
        rect(x0 - 60, base - 70, 780, 70, _sh(wall, 0.85))
        rect(x0, base - 70 - 360, 660, 360, wall)
        c.move_to(x0 - 20, base - 70 - 360)                                    # the curved Bengal roof (chala)
        c.curve_to(x0 + 200, base - 70 - 470, x0 + 460, base - 70 - 470, x0 + 680, base - 70 - 360)
        c.line_to(x0 + 610, base - 70 - 420)
        c.curve_to(x0 + 450, base - 70 - 640, x0 + 210, base - 70 - 640, x0 + 50, base - 70 - 420)
        c.close_path()
        _fill_line(c, _sh(wall, 0.9), 3, line)
        c.move_to(W / 2, base - 70 - 560)
        c.line_to(W / 2, base - 70 - 700)
        c.set_source_rgb(*line)
        c.set_line_width(5)
        c.stroke()
        for k in range(3):                                                     # three arched doorways
            window(x0 + 80 + k * 190, base - 70 - 280, 120, 280)
    if old:                                                                    # cracks, damp, creepers
        for k in range(6):
            x = rng.uniform(W * 0.2, W * 0.8)
            y = rng.uniform(H * 0.25, H * 0.8)
            c.move_to(x, y)
            for j in range(4):
                x += rng.uniform(-30, 30)
                y += rng.uniform(15, 45)
                c.line_to(x, y)
            c.set_source_rgba(*_sh(wall, 0.35), 0.9)
            c.set_line_width(2)
            c.stroke()
        leaf = (0.20, 0.36, 0.17) if not night else (0.09, 0.16, 0.11)
        # (27 Dec 2026) creepers that CLIMB the wall: a wavy stem up from the plinth with small leaves along it,
        # only on the wall (the old floating dark dots hung over windows and the sky)
        wx0, wx1 = (W - 1400) / 2, (W + 1400) / 2
        for side in (0.20, 0.80):
            for v in range(2):
                x = wx0 + (wx1 - wx0) * side + rng.uniform(-60, 60)
                y = base - 60
                top_y = base - 60 - rng.uniform(220, 520)
                pts = []
                while y > top_y:
                    pts.append((x, y))
                    x += rng.uniform(-14, 14)
                    y -= rng.uniform(16, 26)
                if len(pts) > 3:
                    c.move_to(*pts[0])
                    for p in pts[1:]:
                        c.line_to(*p)
                    c.set_source_rgba(*_sh(leaf, 0.7), 1.0)
                    c.set_line_width(4)
                    c.stroke()
                    for (px, py) in pts[::2]:
                        for sd in (-1, 1):
                            c.save()
                            c.translate(px + sd * 6, py)
                            c.rotate(sd * rng.uniform(0.5, 1.1))
                            c.move_to(0, 0)
                            c.curve_to(8, -8, 18, -8, 24, 0)
                            c.curve_to(18, 8, 8, 8, 0, 0)
                            c.set_source_rgba(*leaf, 1.0)
                            c.fill()
                            c.restore()
    if gate:                                                                   # an old iron gate in front
        gw = 700
        gx = (W - gw) / 2
        for px in (gx - 60, gx + gw):
            rect(px, base - 420, 60, 420, _sh(wall, 0.9))
            rect(px - 10, base - 440, 80, 26, _sh(wall, 0.8))
        iron = (0.12, 0.12, 0.13)
        for k in range(18):
            x = gx + 10 + k * (gw - 20) / 17
            c.move_to(x, base)
            c.line_to(x, base - 330 - 20 * math.sin(k / 17 * math.pi))
            c.set_source_rgb(*iron)
            c.set_line_width(7)
            c.stroke()
        for yy in (base - 60, base - 250):
            c.move_to(gx, yy)
            c.line_to(gx + gw, yy)
            c.set_source_rgb(*iron)
            c.set_line_width(9)
            c.stroke()
    a = np.ndarray((H, W, 4), np.uint8, surf.get_data()).copy()
    rgb = a[..., [2, 1, 0]].astype(np.float32)
    al = a[..., 3:4].astype(np.float32)
    rgb = np.where(al > 0, rgb * 255.0 / np.maximum(al, 1), 0)
    return np.concatenate([np.clip(rgb, 0, 255).astype(np.uint8), a[..., 3:4]], -1)
