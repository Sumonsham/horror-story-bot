"""The whole village seen from above (owner, 20 Dec 2026, a reference clip: "Eta ki vabe baniyeche? ... Din baniye r push
kore din").

The reference opens on ONE rich illustration: a village seen from high up at night - stars, dark hills, a band of mist,
many houses (thatched huts, tin roofs, two-storey pucca houses in blue / teal / purple), a red-flowering tree, palms,
a fenced pond, dirt paths - and three cheap things make it live: strings of fairy lights on the roofs that blink red /
green / blue, the mist, and a slow camera push. This world draws such a village in OUR own vector drawing (no picture
from outside; every story gets its own layout from its seed / variant), by day or night, and the fairy lights only when
the story is festive (puja, Diwali, a wedding, 'টুনি / আলোকসজ্জা').

It is used as the 4-second establishing shot when a part opens a new outdoor village place (bot.part_spec sets
`establish_ext = "village_overview"`), so the viewer first sees the whole village, then the yard / road / ghat where the
people are. TVTOON_OVERVIEW=0 = off.
"""
import math
import os
import random

import cairo

from tvtoon import geom as G
from tvtoon import world as WD

FEST_RX = (r"দীপাবলি|দিওয়ালি|দেওয়ালি|কালীপুজো|কালী পুজো|দুর্গাপুজো|পুজোর|উৎসব|বিয়ে|বিয়েবাড়ি|টুনি|আলোকসজ্জা|"
           r"diwali|deepavali|festival|wedding|puja|fairy light|दिवाली|त्योहार|शादी")


def _mix(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def _sh(c, k):
    return tuple(max(0.0, min(1.0, v * k)) for v in c)


class VillageOverview(WD.World):
    """a high wide view of a whole village; ignores the scene camera and makes its own slow push"""

    def __init__(self, spec=None):
        super().__init__(spec)
        spec = spec or {}
        import re
        txt = " ".join(str(spec.get(k, "")) for k in ("text", "things_text", "festive_text"))
        self.festive = bool(spec.get("festive")) or bool(re.search(FEST_RX, txt, re.I))
        self.seed = int(spec.get("seed", 3)) + 104729 * self.variant
        self._img = {}
        self._plan()

    # ---------------------------------------------------------------- the layout (seeded: every story its own village)
    def _plan(self):
        r = random.Random(self.seed)
        self.horizon = 0.30
        items = []
        # rows from far to near; y = the house's base on the 1920x1080 canvas
        rows = [(0.34, 0.42, 11), (0.40, 0.55, 10), (0.48, 0.72, 8), (0.58, 0.95, 7), (0.70, 1.2, 6), (0.86, 1.55, 4)]
        self.pond = (r.uniform(0.50, 0.66), r.uniform(0.62, 0.70), r.uniform(0.26, 0.32))   # x, y, width (screen share)
        px, py, pw = self.pond
        for yk, s, n in rows:
            for k in range(n):
                x = (k + 0.5 + r.uniform(-0.35, 0.35)) / n
                y = yk + r.uniform(-0.02, 0.02)
                if abs(x - px) < pw * 0.7 and abs(y - py) < 0.08:
                    continue                                  # not on the pond
                if abs(x - 0.42 - (y - 0.3) * 0.25) < 0.05:
                    continue                                  # the main path stays open
                kind = r.choices(["hut", "tin", "pucca", "tree", "palm", "redtree", "banana"],
                                 [3, 3, 1.2 if yk < 0.8 else 0.5, 2.2, 1.4, 0.45, 0.8])[0]
                items.append((y, x, s * r.uniform(0.88, 1.12), kind, r.random()))
                if r.random() < (0.6 if yk < 0.75 else 0.25) and not (abs(x - px) < pw * 0.8 and y > py - 0.12):   # a tree beside most houses
                    items.append((y - 0.012, x + r.choice([-1, 1]) * r.uniform(0.04, 0.07), s * r.uniform(0.8, 1.1),
                                  r.choice(["tree", "tree", "palm", "banana"]), r.random()))
        items.sort()
        self.items = items
        cols = [(0.22, 0.40, 0.62), (0.40, 0.30, 0.56), (0.18, 0.50, 0.52), (0.50, 0.38, 0.30), (0.30, 0.34, 0.60),
                (0.55, 0.30, 0.42)]
        self.cols = [cols[int(q * len(cols)) % len(cols)] for _, _, _, _, q in items]
        # fairy-light strings: on some roofs (filled when the houses are drawn)
        self.strings = []

    # ---------------------------------------------------------------- the picture (drawn once per day / night)
    def _canvas(self, night):
        key = bool(night)
        if key in self._img:
            return self._img[key]
        W, H = 1920, 1080
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
        c = cairo.Context(surf)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        r = random.Random(self.seed + 1)
        dim = (lambda col: _mix(col, (0.05, 0.07, 0.14), 0.5)) if night else (lambda col: col)
        hz = H * self.horizon
        # sky
        g = cairo.LinearGradient(0, 0, 0, hz)
        if night:
            g.add_color_stop_rgb(0, 0.02, 0.03, 0.08)
            g.add_color_stop_rgb(1, 0.10, 0.13, 0.22)
        else:
            g.add_color_stop_rgb(0, 0.42, 0.66, 0.92)
            g.add_color_stop_rgb(1, 0.80, 0.90, 0.96)
        c.rectangle(0, 0, W, hz + 40)
        c.set_source(g)
        c.fill()
        # hills
        for layer, (col, amp, base) in enumerate((((0.30, 0.42, 0.34), 60, hz - 10), ((0.24, 0.36, 0.26), 40, hz + 25))):
            c.move_to(0, H)
            for x in range(0, W + 41, 40):
                y = base - amp * (0.5 + 0.5 * math.sin(x / (230 + 90 * layer) + layer * 2 + self.seed % 7)) \
                    - 18 * math.sin(x / 70.0 + layer)
                c.line_to(x, y)
            c.line_to(W, H)
            c.close_path()
            c.set_source_rgb(*dim(col))
            c.fill()
        # the ground plane
        g = cairo.LinearGradient(0, hz, 0, H)
        g.add_color_stop_rgb(0, *dim((0.36, 0.46, 0.30)))
        g.add_color_stop_rgb(1, *dim((0.30, 0.44, 0.24)))
        c.rectangle(0, hz + 20, W, H)
        c.set_source(g)
        c.fill()
        # dirt paths (the main one + branches), wider when near
        path_col = dim((0.50, 0.40, 0.30))
        for k, (x0, x1) in enumerate(((0.42, 0.30), (0.42, 0.75), (0.42, 0.10))):
            c.new_path()
            ys = [0.32, 0.5, 0.7, 1.02]
            pts = [(W * (x0 + (x1 - x0) * (yy - 0.32) / 0.7 * (1 if k else 0.4) + (yy - 0.3) * 0.25 * (k == 0)), H * yy) for yy in ys]
            for i, (x, y) in enumerate(pts):
                w_ = 10 + 90 * (y / H - 0.3)
                pts[i] = (x, y, w_)
            c.move_to(pts[0][0] - pts[0][2], pts[0][1])
            for x, y, w_ in pts[1:]:
                c.line_to(x - w_, y)
            for x, y, w_ in reversed(pts):
                c.line_to(x + w_, y)
            c.close_path()
            c.set_source_rgb(*path_col)
            c.fill()
        # grass tufts
        for _ in range(260):
            x, y = r.uniform(0, W), r.uniform(hz + 30, H)
            s = 0.3 + (y / H)
            c.move_to(x, y)
            c.line_to(x - 3 * s, y - 9 * s)
            c.move_to(x, y)
            c.line_to(x + 3 * s, y - 10 * s)
            c.set_source_rgba(*dim((0.22, 0.36, 0.18)), 0.8)
            c.set_line_width(1.4 * s)
            c.stroke()
        # the pond: bank, water, fence, lotus
        px, py, pw = self.pond
        cx, cy, ww, hh = W * px, H * py, W * pw, H * pw * 0.42
        c.new_path()
        G.ellipse(c, cx, cy, ww * 0.56, hh * 0.62)
        c.set_source_rgb(*dim((0.42, 0.34, 0.24)))
        c.fill()
        c.new_path()
        c.move_to(cx - ww * 0.5, cy)
        c.line_to(cx - ww * 0.3, cy - hh * 0.5)
        c.line_to(cx + ww * 0.5, cy - hh * 0.45)
        c.line_to(cx + ww * 0.42, cy + hh * 0.5)
        c.line_to(cx - ww * 0.42, cy + hh * 0.45)
        c.close_path()
        c.set_source_rgb(*((0.16, 0.42, 0.58) if night else (0.30, 0.66, 0.82)))
        c.fill_preserve()
        c.set_source_rgb(*dim((0.20, 0.30, 0.22)))
        c.set_line_width(3)
        c.stroke()
        for k in range(3):
            c.new_path()
            G.ellipse(c, cx - ww * 0.2 + k * ww * 0.18, cy + (k - 1) * hh * 0.18, 16, 6)
            c.set_source_rgb(*dim((0.24, 0.50, 0.26)))
            c.fill()
        for k in range(14):                                   # the bamboo fence along its far side
            x = cx - ww * 0.3 + k * ww * 0.06
            y = cy - hh * 0.5 + k * hh * 0.004 - 4
            c.move_to(x, y)
            c.line_to(x, y - 22)
            c.set_source_rgb(*dim((0.45, 0.36, 0.24)))
            c.set_line_width(3)
            c.stroke()
        c.move_to(cx - ww * 0.3, cy - hh * 0.5 - 14)
        c.line_to(cx + ww * 0.54, cy - hh * 0.45 - 14)
        c.stroke()
        # houses and trees, far to near
        self.strings = []
        for (y, x, s, kind, q), col in zip(self.items, self.cols):
            X, Y = W * x, H * y
            if kind in ("hut", "tin", "pucca"):
                self._house(c, X, Y, s, kind, col, night, dim, r)
            else:
                self._tree(c, X, Y, s, kind, night, dim, r)
        # people far away, tiny (the place is lived in)
        for _ in range(4):
            x, y = r.uniform(W * 0.2, W * 0.8), r.uniform(H * 0.45, H * 0.7)
            s = 0.4 + (y / H - 0.3)
            c.rectangle(x - 4 * s, y - 34 * s, 8 * s, 22 * s)
            c.set_source_rgb(*dim(r.choice([(0.85, 0.7, 0.2), (0.2, 0.5, 0.8), (0.8, 0.3, 0.3)])))
            c.fill()
            c.arc(x, y - 40 * s, 5 * s, 0, 2 * math.pi)
            c.set_source_rgb(*dim((0.55, 0.38, 0.28)))
            c.fill()
            c.rectangle(x - 3 * s, y - 12 * s, 6 * s, 12 * s)
            c.set_source_rgb(*dim((0.9, 0.9, 0.85)))
            c.fill()
        self._img[key] = surf
        return surf

    def _house(self, c, X, Y, s, kind, col, night, dim, r):
        w, h = (150 if kind != "pucca" else 190) * s, (105 if kind != "pucca" else 170) * s
        d = 60 * s                                            # the side wall going back (seen from above, at 3/4)
        wall = dim({"hut": (0.55, 0.42, 0.30), "tin": col, "pucca": _mix(col, (0.2, 0.6, 0.6), 0.4)}[kind])
        line = _sh(wall, 0.45)
        # side wall
        c.new_path()
        c.move_to(X + w, Y)
        c.line_to(X + w + d, Y - d * 0.55)
        c.line_to(X + w + d, Y - d * 0.55 - h)
        c.line_to(X + w, Y - h)
        c.close_path()
        c.set_source_rgb(*_sh(wall, 0.72))
        c.fill_preserve()
        c.set_source_rgb(*line)
        c.set_line_width(1.6)
        c.stroke()
        # front wall
        c.rectangle(X, Y - h, w, h)
        c.set_source_rgb(*wall)
        c.fill_preserve()
        c.set_source_rgb(*line)
        c.stroke()
        if kind == "hut":                                     # woven mat texture
            for k in range(1, 6):
                c.move_to(X, Y - h * k / 6)
                c.line_to(X + w, Y - h * k / 6)
            c.set_source_rgba(*line, 0.4)
            c.set_line_width(1)
            c.stroke()
        floors = 2 if kind == "pucca" else 1
        lit = (1.0, 0.82, 0.45)
        for f in range(floors):
            for k in range(2 if kind != "pucca" else 3):
                wx = X + w * (0.18 + k * (0.5 if kind != "pucca" else 0.3))
                wy = Y - h + h * (0.2 + f * 0.48) / floors * (1 if floors == 1 else 1.0)
                on_ = night and r.random() < 0.45
                c.rectangle(wx, wy, w * 0.16, h * (0.28 / floors))
                c.set_source_rgb(*(lit if on_ else dim((0.20, 0.16, 0.14))))
                c.fill()
        if kind == "pucca":                                   # the first-floor balcony rail
            c.rectangle(X - 4, Y - h * 0.52, w + 8, 5 * s)
            c.set_source_rgb(*_sh(wall, 0.6))
            c.fill()
        if kind != "pucca":                                   # the door
            c.rectangle(X + w * 0.42, Y - h * 0.62, w * 0.18, h * 0.62)
            c.set_source_rgb(*dim((0.30, 0.20, 0.14)))
            c.fill()
        # the roof
        rh = (70 if kind == "hut" else 46) * s
        roof = dim({"hut": (0.62, 0.50, 0.30), "tin": (0.44, 0.52, 0.66), "pucca": (0.40, 0.46, 0.60)}[kind])
        c.new_path()
        if kind == "pucca":                                   # a flat roof with a parapet
            c.move_to(X - 4, Y - h)
            c.line_to(X + w + 4, Y - h)
            c.line_to(X + w + d + 4, Y - h - d * 0.55)
            c.line_to(X + d - 4, Y - h - d * 0.55)
            c.close_path()
            c.set_source_rgb(*_sh(roof, 1.1))
        else:                                                 # a pitched roof over the front
            c.move_to(X - 12 * s, Y - h + 6 * s)
            c.line_to(X + w + 12 * s, Y - h + 6 * s)
            c.line_to(X + w + d + 6 * s, Y - h - rh - d * 0.3)
            c.line_to(X + d * 0.4, Y - h - rh - d * 0.3)
            c.close_path()
            c.set_source_rgb(*roof)
        c.fill_preserve()
        c.set_source_rgb(*_sh(roof, 0.5))
        c.set_line_width(1.8)
        c.stroke()
        if kind != "pucca":                                   # thatch lines / corrugation
            for k in range(1, 9):
                u = k / 9
                c.move_to(X - 12 * s + u * (w + 24 * s), Y - h + 6 * s)
                c.line_to(X + d * 0.4 + u * (w + d * 0.6), Y - h - rh - d * 0.3)
            c.set_source_rgba(*_sh(roof, 0.65), 0.8)
            c.set_line_width(1)
            c.stroke()
            # fairy lights run down the roof in rows (blink in draw_back)
            if r.random() < 0.55:
                rows_ = []
                for k in range(1, 7):
                    u = k / 7
                    a = (X - 12 * s + u * (w + 24 * s), Y - h + 6 * s)
                    b = (X + d * 0.4 + u * (w + d * 0.6), Y - h - rh - d * 0.3)
                    rows_.append((a, b))
                self.strings.append((rows_, r.random(), s))
        elif r.random() < 0.6:                                # down the front of a pucca house
            rows_ = [((X + w * k / 5, Y - h), (X + w * k / 5, Y - h * 0.08)) for k in range(1, 5)]
            self.strings.append((rows_, r.random(), s))

    def _tree(self, c, X, Y, s, kind, night, dim, r):
        trunk = dim((0.32, 0.22, 0.16))
        if kind == "palm":
            lean = r.uniform(-0.25, 0.25)
            top = (X + lean * 200 * s, Y - 300 * s)
            c.move_to(X, Y)
            c.curve_to(X, Y - 120 * s, top[0] - lean * 40 * s, top[1] + 90 * s, *top)
            c.set_source_rgb(*trunk)
            c.set_line_width(9 * s)
            c.stroke()
            for k in range(10):
                a = math.pi * (0.05 + 0.9 * k / 9) + math.pi
                ex, ey = top[0] + math.cos(a) * 110 * s, top[1] + math.sin(a) * 55 * s + 45 * s
                c.move_to(*top)
                c.curve_to(top[0] + math.cos(a) * 60 * s, top[1] - 25 * s, ex, ey - 30 * s, ex, ey)
                c.set_source_rgb(*dim((0.16, 0.40, 0.24)))
                c.set_line_width(11 * s)
                c.stroke()
            return
        if kind == "banana":
            for k in range(5):
                a = -math.pi / 2 + (k - 2) * 0.45
                c.new_path()
                G.ellipse(c, X + math.cos(a) * 45 * s, Y - 90 * s + math.sin(a) * 45 * s, 52 * s, 16 * s, a)
                c.set_source_rgb(*dim((0.32, 0.58, 0.24)))
                c.fill()
            return
        s = s * 0.8
        h = 210 * s
        c.move_to(X - 9 * s, Y)
        c.line_to(X - 5 * s, Y - h * 0.55)
        c.line_to(X + 5 * s, Y - h * 0.55)
        c.line_to(X + 9 * s, Y)
        c.close_path()
        c.set_source_rgb(*trunk)
        c.fill()
        crown = dim((0.62, 0.12, 0.12)) if kind == "redtree" else dim((0.20, 0.42 + r.uniform(-0.05, 0.05), 0.22))
        cx_, cy_ = X, Y - h * 0.72
        blobs = [(cx_ + r.uniform(-70, 70) * s, cy_ + r.uniform(-55, 45) * s, r.uniform(34, 52) * s) for _ in range(14)]
        for bx, by, rr in blobs:                              # the dark mass first, then the lit tops (one volume)
            c.new_path()
            c.arc(bx, by + 6 * s, rr, 0, 2 * math.pi)
            c.set_source_rgb(*_sh(crown, 0.72))
            c.fill()
        for bx, by, rr in blobs:
            if by < cy_ + 10 * s:
                c.new_path()
                c.arc(bx - 4 * s, by - 4 * s, rr * 0.8, 0, 2 * math.pi)
                c.set_source_rgb(*_sh(crown, 1.12))
                c.fill()

    # ---------------------------------------------------------------- per frame
    def draw_back(self, ctx, W, H, cam, t):
        _top, _bot, _tint, sun_h = WD.tod_palette(self.hour(t))
        night = sun_h < -0.05
        surf = self._canvas(night)
        k = min(1.0, t / 6.0)                                 # a slow push in and a little drift
        z = 1.0 + 0.10 * k
        ox = 1920 * (0.5 + 0.02 * math.sin(self.seed)) + 60 * k
        oy = 1080 * 0.52
        ctx.save()
        ctx.identity_matrix()
        sc = W / 1920.0 * z
        ctx.translate(W / 2, H / 2)
        ctx.scale(sc, sc)
        ctx.translate(-ox, -oy)
        ctx.set_source_surface(surf, 0, 0)
        ctx.get_source().set_filter(cairo.FILTER_GOOD)
        ctx.paint()
        if night:                                             # twinkling stars + the moon
            rr = random.Random(self.seed + 5)
            for i in range(70):
                x, y = rr.uniform(0, 1920), rr.uniform(0, 1080 * self.horizon * 0.9)
                tw = 0.5 + 0.5 * math.sin(t * (1.5 + rr.random() * 2) + i)
                ctx.arc(x, y, 1.6 + rr.random(), 0, 2 * math.pi)
                ctx.set_source_rgba(1, 1, 0.92, 0.35 + 0.6 * tw)
                ctx.fill()
            ctx.arc(1920 * 0.84, 1080 * 0.08, 24, 0, 2 * math.pi)
            ctx.set_source_rgba(0.95, 0.85, 0.6, 0.9)
            ctx.fill()
        if self.festive and (night or os.environ.get("TVTOON_OVERVIEW_DAY_LIGHTS") == "1"):
            cyc = [(1.0, 0.15, 0.15), (0.2, 1.0, 0.3), (0.25, 0.35, 1.0)]
            for rows_, ph, s in self.strings:
                for j, (a, b) in enumerate(rows_):
                    col = cyc[int(t / 0.9 + ph * 3 + j * 0.0) % 3]
                    on_ = 0.55 + 0.45 * math.sin(2 * math.pi * (t * 0.8 + ph + j * 0.15))
                    n = 7
                    for i in range(n):
                        u = (i + 0.5) / n
                        x, y = a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u
                        ctx.arc(x, y, 6 * s + 3, 0, 2 * math.pi)
                        ctx.set_source_rgba(*col, 0.18 * on_)
                        ctx.fill()
                        ctx.arc(x, y, 2.4 * s + 1.6, 0, 2 * math.pi)
                        ctx.set_source_rgba(*_mix(col, (1, 1, 1), 0.25 * on_), 0.4 + 0.6 * on_)
                        ctx.fill()
        # the band of mist drifting across the far village
        fog = 0.55 if night else 0.25
        for k in range(2):
            y = 1080 * (self.horizon + 0.04 + 0.06 * k)
            x = (t * (14 + 8 * k)) % 400 - 200
            g = cairo.LinearGradient(0, y - 40, 0, y + 40)
            g.add_color_stop_rgba(0, 0.75, 0.78, 0.82, 0.0)
            g.add_color_stop_rgba(0.5, 0.75, 0.78, 0.82, fog * (0.55 - 0.2 * k))
            g.add_color_stop_rgba(1, 0.75, 0.78, 0.82, 0.0)
            ctx.rectangle(x - 200, y - 40, 2400, 80)
            ctx.set_source(g)
            ctx.fill()
        ctx.restore()

    def draw_mid(self, ctx, W, H, cam, t, top, bot, sun_h):
        pass

    def draw_front(self, ctx, W, H, cam, t):
        pass

    def draw_fore(self, ctx, W, H, cam, t):
        pass

    def draw_weather(self, ctx, W, H, cam, t, tint):
        pass


def register(LOCATIONS, NAMES_BN):
    if os.environ.get("TVTOON_OVERVIEW", "1") != "0":
        LOCATIONS["village_overview"] = VillageOverview
        NAMES_BN["village_overview"] = "ওপর থেকে গ্রাম"
