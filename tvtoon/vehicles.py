"""VEHICLES (side view, flat TV-cartoon style): bus, train, tram, auto-rickshaw, toto (e-rickshaw), cycle, motorbike.

Every vehicle is drawn by code at any size; wheels turn by the distance driven (no sliding), the body bounces a
little with speed, exhaust puffs come out of engines, headlights and windows glow at night. A vehicle moves with an
eased start and stop (it accelerates, cruises, brakes). Riders sit on the seats it reports (cycle / bike / auto /
toto driver); passengers inside buses, trams and trains are hidden while inside.

World units: the ground plane of the characters (an adult man is ~620 px tall at scale 1)."""
import math

import cairo

from tvtoon import geom as G

LINE = (0.16, 0.10, 0.08)


def _f(ctx, c, keep=True):
    ctx.set_source_rgb(*(G.rgb(c) if isinstance(c, str) else c))
    ctx.fill_preserve() if keep else ctx.fill()


def _s(ctx, w=4, col=LINE):
    ctx.set_source_rgb(*col)
    ctx.set_line_width(w)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke()


def _rr(ctx, x, y, w, h, r):
    ctx.new_path()
    ctx.move_to(x + r, y)
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def _rgb(c):
    if isinstance(c, (tuple, list)):
        return tuple(c)
    c = str(c).lstrip("#")
    return tuple(int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def wheel(ctx, cx, cy, r, ang, spokes=0, tyre="#202020", rim="#9a9a9a"):
    ctx.new_path()
    ctx.arc(cx, cy, r, 0, 2 * math.pi)
    _f(ctx, tyre)
    _s(ctx, 3)
    ctx.new_path()
    ctx.arc(cx, cy, r * (0.82 if spokes else 0.55), 0, 2 * math.pi)
    _f(ctx, "#cfcfcf" if spokes else rim, keep=False) if not spokes else None
    if spokes:
        ctx.new_path()
        ctx.arc(cx, cy, r * 0.84, 0, 2 * math.pi)
        ctx.set_source_rgb(0.85, 0.85, 0.85)
        ctx.set_line_width(2)
        ctx.stroke()
        for k in range(spokes):
            a = ang + k * 2 * math.pi / spokes
            G.line(ctx, [(cx, cy), (cx + math.cos(a) * r * 0.84, cy + math.sin(a) * r * 0.84)], 1.6, (0.75, 0.75, 0.75),
                   smooth_it=False)
    else:
        for k in range(5):                                   # wheel nuts show the turning
            a = ang + k * 2 * math.pi / 5
            ctx.new_path()
            ctx.arc(cx + math.cos(a) * r * 0.32, cy + math.sin(a) * r * 0.32, r * 0.07, 0, 2 * math.pi)
            _f(ctx, "#555555", keep=False)
    ctx.new_path()
    ctx.arc(cx, cy, r * 0.12, 0, 2 * math.pi)
    _f(ctx, "#444444", keep=False)


def _lights(ctx, x, y, d, on, length=520):
    if on <= 0:
        return
    ctx.save()
    g = cairo.LinearGradient(x, y, x + d * length, y)
    g.add_color_stop_rgba(0, 1, 0.95, 0.7, 0.55 * on)
    g.add_color_stop_rgba(1, 1, 0.95, 0.7, 0.0)
    ctx.set_source(g)
    ctx.move_to(x, y - 12)
    ctx.line_to(x + d * length, y - 90)
    ctx.line_to(x + d * length, y + 120)
    ctx.line_to(x, y + 12)
    ctx.close_path()
    ctx.fill()
    ctx.restore()


# size factor: the drawings are made small; k brings each to its real size next to the people
# (a bicycle is about as long as a man is tall, an auto a little taller than a man, a bus about 1.5x his height)
BUS_34 = __import__("os").environ.get("TVTOON_BUS_34", "1") != "0"   # (15 Dec 2026) the bus seen three-quarter
SIZE_K = {"car": 1.6, "bus": 1.9, "tram": 1.9, "train": 1.9, "auto": 1.55, "toto": 1.55, "cycle": 1.85, "bike": 1.75,
          "bullock_cart": 1.0}
# (owner, 15 Dec 2026: "gari, cycle, toto, rikshow, auto, bus sob kichu sothik size e ... jeno toy na mone hoi") REAL
# sizes next to a 1.70 m man (620 world px): Ambassador 4.3 x 1.5 m, bus ~3.1 m high, tram ~3.3 m, auto-rickshaw
# 2.6 x 1.7 m, toto 2.8 x 1.8 m, cycle-rickshaw 2.6 x 1.9 m (hood up), bicycle saddle ~0.95 m, motorbike seat ~0.8 m
# (tests/test_tvtoon.py checks each one). TVTOON_REAL_VEHICLES=0 = the earlier (toy-like) sizes.
if __import__("os").environ.get("TVTOON_REAL_VEHICLES", "1") != "0":
    SIZE_K.update({"car": 2.47, "bus": 2.37, "tram": 2.65, "auto": 1.8, "toto": 1.78, "rickshaw": 1.75})
REAL = __import__("os").environ.get("TVTOON_REAL_VEHICLES", "1") != "0"

SPEC = {   # length, height, wheel radius, wheel x positions (fraction from the back), colour
    # (owner, 14 Dec 2026: "keu rastai jachhe toh se gari te uthche, gari jachhe") a car: the old Ambassador shape
    "car": {"L": 1000, "H": 360, "r": 62, "wx": (0.17, 0.81), "col": "#f2f0e6", "col2": "#3b4a5a"},
    "bus": {"L": 2400 if REAL else 1900, "H": 760, "r": 95, "wx": (0.18, 0.80), "col": "#d84315", "col2": "#fbc02d"},
    "tram": {"L": 2300 if REAL else 1700, "H": 700, "r": 70, "wx": (0.15, 0.30, 0.70, 0.85), "col": "#1565c0", "col2": "#f5f5f0"},
    "train": {"L": 2300, "H": 720, "r": 70, "wx": (0.12, 0.24, 0.76, 0.88), "col": "#8d2a1e", "col2": "#f0c040"},
    "auto": {"L": 860 if REAL else 640, "H": 560, "r": 60, "wx": (0.2, 0.88), "col": "#2e7d32", "col2": "#fdd835"},
    "toto": {"L": 930 if REAL else 760, "H": 600, "r": 62, "wx": (0.18, 0.86), "col": "#00897b", "col2": "#eceff1"},
    "cycle": {"L": 520, "H": 300, "r": 95, "wx": (0.18, 0.82), "col": "#1a237e"},
    "bike": {"L": 640, "H": 360, "r": 100, "wx": (0.16, 0.84), "col": "#b71c1c"},
    # a cycle-rickshaw: the puller's saddle in front, the passengers' seat with its folding hood over the back axle
    "rickshaw": {"L": 900, "H": 640, "r": 105, "wx": (0.2, 0.88), "col": "#2e6b4f", "col2": "#1f2a44"},
    # (owner, 18 Dec 2026: the reference's bullock cart) a Bengal gorur gari: a wooden platform on ONE axle with two
    # big wooden spoked wheels (~1.4 m), a curved woven bamboo-mat hood (chhoi), the long pole forward to the yoke on
    # the necks of TWO white zebu bullocks that walk it (~4.9 m in all; 1 m = ~365 world px next to a 1.70 m man)
    "bullock_cart": {"L": 2000, "H": 700, "r": 255, "wx": (0.22,), "col": "#8a5a2b", "col2": "#c9a46a"},
}


def _nwin(kind, L):
    """how many passenger windows fit along a bus / tram of length L (drawing units)"""
    return max(1, int((L - 260) // 230)) if kind == "bus" else max(1, int((L - 100) // 205))


class Vehicle:
    def __init__(self, vid, kind, x, z=0.0, colour=None, cars=1, lane=None):
        self.id, self.kind = vid, kind
        self.sp = dict(SPEC[kind])
        if colour:
            self.sp["col"] = colour
        self.x0, self.z = float(x), float(z)
        self.cars = int(cars) if kind == "train" else 1
        self.lane = lane                                     # "tracks": drawn on the station's track layer
        self.moves = []                                      # (t0, t1, xa, xb)

    def x_at(self, t):
        x = self.x0
        for t0, t1, xa, xb in self.moves:
            if t >= t1:
                x = xb
            elif t >= t0:
                u = (t - t0) / max(1e-6, t1 - t0)
                # accelerate (first 25 %), cruise, brake (last 25 %): a smooth S-curve in distance
                e = u * u * (3 - 2 * u) if (t1 - t0) < 2.5 else _trapezoid(u, 0.25)
                return xa + (xb - xa) * e
        return x

    def speed(self, t):
        return (self.x_at(t + 0.02) - self.x_at(t - 0.02)) / 0.04

    def direction(self, t):
        for t0, t1, xa, xb in self.moves:
            if t0 - 0.5 <= t <= t1 + 0.5:
                return 1.0 if xb >= xa else -1.0
        return getattr(self, "facing", 1.0)

    @property
    def k(self):
        return SIZE_K.get(self.kind, 1.0) * getattr(self, "kmul", 1.0)

    def length(self):
        return self.sp["L"] * self.k * (self.cars if self.kind == "train" else 1)

    def height(self):
        return self.sp["H"] * self.k

    def seat(self, k=0):
        """(dx from the vehicle's centre in its forward direction, seat height above the ground) in world px at scale 1"""
        L, H = self.sp["L"] * self.k, self.sp["H"] * self.k
        if self.kind == "car":                              # k 0 = the driver (front window), k 1 = the back seat
            return ((0.12 if k == 0 else -0.12) * L, 0.0)
        if self.kind in ("bus", "tram"):                    # passengers sit behind the windows, one per window
            Lr = self.sp["L"]
            step, first = (230, 60 + 95) if self.kind == "bus" else (205, 50 + 80)
            return ((-Lr / 2 + first + step * min(k, _nwin(self.kind, Lr) - 1)) * self.k, 0.0)
        return {"cycle": [(-0.13 * L, 0.64 * H)], "bike": [(0.02 * L, 0.6 * H), (-0.22 * L, 0.64 * H)],
                "auto": [(0.22 * L, 0.3 * H), (-0.2 * L, 0.3 * H), (-0.32 * L, 0.3 * H)],
                "toto": [(0.28 * L, 0.3 * H), (-0.08 * L, 0.3 * H), (-0.26 * L, 0.3 * H)],
                "rickshaw": [(0.12 * L, 0.52 * H), (-0.22 * L, 0.48 * H), (-0.32 * L, 0.48 * H)],
                "bullock_cart": [(0.06 * L, 0.42 * H), (-0.2 * L, 0.42 * H), (-0.32 * L, 0.42 * H)]
                }.get(self.kind, [(0.0, 0.0)])[min(k, 2 if self.kind in ("auto", "toto", "rickshaw", "bullock_cart") else 1)]

    def rig_world(self, k, t, x, gy, scale):
        """where a rider's body goes, in world coordinates: hip (on the saddle / seat), feet (pedals, pegs, the floor),
        hands (the handlebar; None for passengers), whether the feet pedal, the crank angle, the lean"""
        d = self.direction(t)
        kk = scale * self.k
        yb = gy - self.bob(t) * 0.3 * self.k

        def w(p):
            return (x + d * p[0] * kk, yb + p[1] * kk)

        rg = self.rig_local(k, self.crank_angle(t, scale))
        out = dict(rg)
        out["hip"], out["feet"] = w(rg["hip"]), [w(f) for f in rg["feet"]]
        out["bars"] = w(rg["bars"]) if rg.get("bars") else None
        return out

    def rig_local(self, k, ca):
        """rig_world in the vehicle's own drawing units (facing +x, ground y = 0); ca = the crank angle"""
        L, H, r = self.sp["L"], self.sp["H"], self.sp["r"]
        x0 = -L / 2

        def w(p):
            return (float(p[0]), float(p[1]))

        k = min(k, 2 if self.kind in ("auto", "toto", "rickshaw", "bullock_cart") else 1)
        if self.kind == "bullock_cart":
            if k == 0:                                       # the driver on the front of the platform, legs down by
                return {"hip": w((x0 + 0.56 * L, -300)),     # the pole, a stick in his hand toward the bullocks
                        "feet": [w((x0 + 0.62 * L, -120))] * 2, "bars": w((x0 + 0.66 * L, -360)), "lean": 10}
            hx = x0 + (0.34 if k == 1 else 0.2) * L         # the riders sit cross-legged on the platform under the hood
            return {"hip": w((hx, -300)), "feet": [w((hx + 0.07 * L, -290))] * 2, "bars": None, "lean": 2}
        if self.kind == "rickshaw":
            if k == 0:                                       # the puller pedals on the front saddle
                crank = (x0 + 0.66 * L, -r * 0.95)
                pedals = [(crank[0] + math.cos(ca) * 40 * s_, crank[1] + math.sin(ca) * 40 * s_) for s_ in (1, -1)]
                return {"hip": w((x0 + 0.6 * L, -345)), "feet": [w(p) for p in pedals], "bars": w((x0 + 0.8 * L, -385)),
                        "pedal": True, "crank": ca, "lean": 20}
            hx = x0 + (0.27 if k == 1 else 0.17) * L       # the passengers on the raised seat, feet on the footboard
            return {"hip": w((hx, -318)), "feet": [w((x0 + 0.44 * L, -r * 1.05))] * 2, "bars": None, "lean": 2}
        if self.kind == "cycle":
            crank = (x0 + 0.45 * L, -r)
            pedals = [(crank[0] + math.cos(ca) * 40 * s_, crank[1] + math.sin(ca) * 40 * s_) for s_ in (1, -1)]
            return {"hip": w((x0 + 0.37 * L, -r - 200)), "feet": [w(p) for p in pedals], "bars": w((x0 + 0.74 * L - 58, -r - 244)),
                    "pedal": True, "crank": ca, "lean": 24}
        if self.kind == "bike":
            if k == 0:
                return {"hip": w((x0 + 0.33 * L, -r - 178)), "feet": [w((x0 + 0.5 * L, -r - 40))] * 2,
                        "bars": w((x0 + 0.68 * L, -r - 278)), "lean": 16}
            return {"hip": w((x0 + 0.14 * L, -r - 182)), "feet": [w((x0 + 0.3 * L, -r - 45))] * 2, "bars": None, "lean": 4}
        if self.kind == "auto":
            if k == 0:
                return {"hip": w((x0 + 0.7 * L, -0.33 * H)), "feet": [w((x0 + 0.9 * L, -r * 0.8))] * 2,
                        "bars": w((x0 + 0.86 * L, -0.6 * H)), "lean": 12}
            hx = x0 + (0.3 if k == 1 else 0.18) * L
            return {"hip": w((hx, -0.4 * H)), "feet": [w((hx + 0.22 * L, -r * 0.8))] * 2, "bars": None, "lean": 2}
        if self.kind == "toto":
            if k == 0:
                return {"hip": w((x0 + 0.76 * L, -0.33 * H)), "feet": [w((x0 + 0.95 * L, -0.15 * H))] * 2,
                        "bars": w((x0 + 0.9 * L, -0.57 * H)), "lean": 12}
            hx = x0 + (0.42 if k == 1 else 0.24) * L
            return {"hip": w((hx, -0.4 * H)), "feet": [w((hx + 0.2 * L, -0.15 * H))] * 2, "bars": None, "lean": 2}
        return {"hip": w((0.0, -0.3 * H)), "feet": [w((0.2 * L, 0.0))] * 2, "bars": None, "lean": 2}

    def crank_angle(self, t, scale):
        dist = self.x_at(t) / (scale * self.k) if scale else 0.0
        return dist / self.sp["r"] * self.direction(t) * 1.2

    def open_ride(self):
        return self.kind in ("cycle", "bike", "auto", "toto", "rickshaw", "bullock_cart")

    def bob(self, t):
        v = abs(self.speed(t))
        return min(1.0, v / 400.0) * 4 * math.sin(t * 17 + sum(map(ord, self.id)) % 7)

    def draw(self, ctx, x, gy, scale, t, night=0.0, part="all"):
        """part: 'all', or for vehicles people sit IN (auto, toto): 'back' (behind the passengers) and 'front' (the
        lower body and wheels in front of their legs)"""
        d = self.direction(t)
        v = abs(self.speed(t))
        self._t = t
        dist = self.x_at(t) / (scale * self.k) if scale else 0.0
        ctx.save()
        ctx.translate(x, gy)
        ctx.scale(scale * self.k * d, scale * self.k)
        ctx.translate(0, -self.bob(t) / max(scale, 1e-3) * 0.3)
        ang = dist / self.sp["r"] * d                        # forward: the top of the wheel moves the way it goes
        if part == "front":
            self._front(ctx, t, ang, v, night)
        else:
            getattr(self, "_" + self.kind)(ctx, t, ang, v, night)
            if self.needs_driver(t):
                self._own_driver(ctx, t, ang, night)
        ctx.restore()

    # (owner, 15 Dec 2026 10:30: "je garir driver ba chalok thake sei garir kintu chalok ba driver thakte hobe") a
    # vehicle that has a driver in life always shows one: when nobody of the story sits on its seat 0 (the scene sets
    # self.driven), its own quiet driver is drawn - a seated man at the wheel / handlebar / pedals of an auto, toto,
    # cycle-rickshaw, a rider on a moving cycle / motorbike, the driver's head and shoulders in the cab window of a
    # bus, tram or train (the car had one already). TVTOON_AUTO_DRIVER=0 off.
    def needs_driver(self, t):
        if __import__("os").environ.get("TVTOON_AUTO_DRIVER", "1") == "0" or getattr(self, "driven", False):
            return False
        if self.kind in ("cycle", "bike"):
            return abs(self.speed(t)) > 5 or getattr(self, "keep_driver", False)
        return self.kind in ("bus", "tram", "train", "auto", "toto", "rickshaw", "bullock_cart")

    def _own_driver(self, ctx, t, ang, night):
        if self.kind in ("bus", "tram", "train"):
            return self._cab_driver(ctx, night)
        u = 1000.0 / self.k                                  # the man's height in this drawing's units
        rg = self.rig_local(0, ang * 1.2)
        seed = sum(map(ord, self.id)) % 4
        skin = ((0.55, 0.38, 0.27), (0.49, 0.33, 0.23), (0.6, 0.43, 0.31), (0.45, 0.3, 0.21))[seed]
        shirt = ((0.86, 0.84, 0.76), (0.36, 0.45, 0.58), (0.55, 0.42, 0.3), (0.42, 0.52, 0.4))[seed]
        lower = ((0.3, 0.33, 0.45), (0.85, 0.82, 0.72), (0.32, 0.4, 0.36), (0.88, 0.86, 0.78))[seed]
        dim = 1.0 - 0.45 * max(0.0, min(1.0, night))
        skin, shirt, lower = [tuple(c * dim for c in col) for col in (skin, shirt, lower)]
        ctx.save()
        if self.kind in ("auto", "toto"):                    # sitting IN the cab: the panel hides the legs
            H = self.sp["H"]
            ctx.new_path()
            ctx.rectangle(-self.sp["L"], -H * 1.2, self.sp["L"] * 2, H * (1.2 - (0.44 if self.kind == "auto" else 0.5)))
            ctx.clip()
        draw_seated_man(ctx, rg["hip"], rg["feet"], rg.get("bars"), rg.get("lean", 8), u, skin, shirt, lower, t,
                        cap=self.kind == "rickshaw")
        ctx.restore()

    def _cab_driver(self, ctx, night):
        """the driver's head and shoulders behind the front cab window (bus / tram / locomotive)"""
        if self.kind == "bus" and BUS_34:
            return                                           # (the three-quarter bus draws him in its windshield)
        L, H = self.sp["L"], self.sp["H"]
        x0 = -L / 2
        if self.kind == "bus":
            win = (x0 + L - 160, -H * 0.86, 120, H * 0.3)
        elif self.kind == "tram":
            win = (x0 + L - 205, -H * 0.86, 150, H * 0.32)
        else:
            cx0 = L * (self.cars / 2.0) - L
            win = (cx0 + L - 330, -H * 0.86, 230, H * 0.32)
        wx, wy, ww, wh = win
        _rr(ctx, wx, wy, ww, wh, 10)
        _f(ctx, (0.55 + 0.35 * night, 0.68 + 0.18 * night, 0.82 - 0.4 * night))
        _s(ctx, 3)
        u = 1000.0 / self.k
        hook_ = getattr(self, "cab_hook", None)              # (owner, 20:29) a real driver, looking ahead
        if hook_ and hook_(ctx, win, u, getattr(self, "_t", 0.0), "side"):
            ctx.save()
            _rr(ctx, wx, wy, ww, wh, 10)
            ctx.set_source_rgba(0.85, 0.92, 1.0, 0.16)
            ctx.fill()
            ctx.restore()
            return
        ctx.save()
        _rr(ctx, wx, wy, ww, wh, 10)
        ctx.clip()
        hx, hy = wx + ww * 0.55, wy + wh * 0.48
        ctx.set_source_rgba(0.16, 0.12, 0.1, 0.88)
        ctx.new_path()
        G.ellipse(ctx, hx, hy, 0.062 * u, 0.078 * u)
        ctx.fill()
        ctx.new_path()
        G.ellipse(ctx, hx - 0.01 * u, hy + 0.2 * u, 0.15 * u, 0.12 * u)
        ctx.fill()
        ctx.restore()
        ctx.save()
        _rr(ctx, wx, wy, ww, wh, 10)
        ctx.set_source_rgba(0.85, 0.92, 1.0, 0.16)
        ctx.fill()
        ctx.restore()

    def _front(self, ctx, t, ang, v, night):
        """the parts in front of seated passengers (auto / toto): lower body panel, the stripe, the wheels"""
        L, H, r = self.sp["L"], self.sp["H"], self.sp["r"]
        x0 = -L / 2
        if self.kind == "rickshaw":                         # (the near wheels in front of the riders' legs)
            for f_ in self.sp["wx"]:
                wheel(ctx, x0 + f_ * L, -r, r, ang, spokes=14)
            return
        if self.kind == "auto":
            ctx.new_path()
            G.smooth(ctx, [(x0, -r * 0.8), (x0, -H * 0.44), (x0 + L * 0.95, -H * 0.44), (x0 + L, -H * 0.4), (x0 + L, -r * 0.8)],
                     tension=0.15)
            _f(ctx, self.sp["col"])
            _s(ctx, 4)
            ctx.new_path()
            ctx.rectangle(x0, -H * 0.4, L, H * 0.12)
            _f(ctx, self.sp["col2"], keep=False)
            G.line(ctx, [(x0 + L * 0.8, -H * 0.98), (x0 + L * 0.86, -H * 0.44)], 6, G.shade(self.sp["col"], 0.6), smooth_it=False)
        else:
            ctx.new_path()
            ctx.rectangle(x0, -H * 0.42, L * 0.75, H * 0.3)
            _f(ctx, self.sp["col2"])
            _s(ctx, 3)
            ctx.new_path()
            G.smooth(ctx, [(x0 + L * 0.75, -H * 0.12), (x0 + L * 0.75, -H * 0.5), (x0 + L * 0.92, -H * 0.55), (x0 + L, -H * 0.2)],
                     tension=0.3)
            _f(ctx, self.sp["col"])
            _s(ctx, 3)
        self._wheels(ctx, ang)

    def window_rects(self, x, gy, scale, t):
        """the passenger windows of a bus / tram in world coordinates (x, y, w, h)"""
        L, H = self.sp["L"], self.sp["H"]
        x0 = -L / 2
        loc = {"car": [(x0 + 0.27 * L, -H * 0.93, 0.21 * L, H * 0.3), (x0 + 0.52 * L, -H * 0.93, 0.2 * L, H * 0.3)],
               "bus": [(x0 + 60 + i * 230, -H * 0.88, 190, H * 0.34) for i in range(_nwin("bus", L))],
               "tram": [(x0 + 50 + i * 205, -H * 0.86, 160, H * 0.32) for i in range(_nwin("tram", L))]}.get(self.kind, [])
        d = self.direction(t)
        k = scale * self.k
        yb = gy - self.bob(t) * 0.3 * self.k
        out = []
        for lx, ly, w, h in loc:
            a, b = x + d * lx * k, x + d * (lx + w) * k
            out.append((min(a, b), yb + ly * k, abs(b - a), h * k))
        return out

    # ------------------------------------------------------------------ the drawings (facing +x, ground y = 0)
    def _wheels(self, ctx, ang, spokes=0, xs=None, dx=0.0):
        L, r = self.sp["L"], self.sp["r"]
        for f in (xs or self.sp["wx"]):
            wheel(ctx, dx - L / 2 + f * L, -r, r, ang, spokes)

    def _exhaust(self, ctx, x, y, t, v):
        for k in range(4):
            u = (t * (0.8 + v / 600.0) + k / 4.0) % 1.0
            ctx.new_path()
            G.ellipse(ctx, x - u * 160, y - u * 60, 14 + 30 * u, 10 + 20 * u)
            ctx.set_source_rgba(0.6, 0.6, 0.62, 0.45 * (1 - u))
            ctx.fill()

    def _bus(self, ctx, t, ang, v, night):
        if BUS_34:
            return self._bus34(ctx, t, ang, v, night)
        L, H, r = self.sp["L"], self.sp["H"], self.sp["r"]
        x0 = -L / 2
        _rr(ctx, x0, -H, L, H - r * 0.6, 40)
        _f(ctx, self.sp["col"])
        _s(ctx, 5)
        ctx.new_path()
        ctx.rectangle(x0, -H * 0.42, L, H * 0.1)
        _f(ctx, self.sp["col2"], keep=False)
        for i in range(_nwin("bus", L)):                      # windows (glow at night)
            wx = x0 + 60 + i * 230
            _rr(ctx, wx, -H * 0.88, 190, H * 0.34, 14)
            _f(ctx, (0.55 + 0.4 * night, 0.7 + 0.15 * night, 0.85 - 0.4 * night))
            _s(ctx, 3)
        _rr(ctx, x0 + L - 170, -H * 0.88, 140, H * 0.72, 14)  # the door / driver
        _f(ctx, "#33393f")
        _s(ctx, 3)
        ctx.new_path()
        ctx.rectangle(x0 + L - 40, -H * 0.3, 30, 40)
        _f(ctx, "#fff3b0" if night > 0.2 else "#f0f0f0")
        _s(ctx, 2)
        _lights(ctx, x0 + L, -H * 0.27, 1, night, 700)
        self._wheels(ctx, ang)
        self._exhaust(ctx, x0 - 10, -r * 0.6, t, v)

    def _bus34(self, ctx, t, ang, v, night):
        """(owner, 15 Dec 2026, the reference video's bus) the bus seen three-quarter from the front: the long side
        receding a little toward the back, the FRONT FACE on the leading end with its big windshield and the driver
        behind it, the route board, headlights, grille and bumper; wheels as ellipses"""
        L, H, r = self.sp["L"], self.sp["H"], self.sp["r"]
        x0 = -L / 2
        xf = x0 + L * 0.86                                   # where the side meets the front face
        fw = L * 0.17                                        # the front face's width on screen
        top_b, top_f = -H * 0.93, -H * 1.0                   # (the back is a little farther: a little smaller)
        bot_b, bot_f = -r * 0.62, -r * 0.5
        col, col2 = self.sp["col"], self.sp["col2"]
        side = [(x0, top_b + 30), (x0 + 30, top_b), (xf, top_f), (xf, bot_f), (x0, bot_b)]
        ctx.new_path()
        G.smooth(ctx, side, tension=0.05)
        ctx.close_path()
        _f(ctx, col)
        _s(ctx, 5)

        def yl(x, yb, yf):                                   # a height that recedes along the side
            u_ = (x - x0) / (xf - x0)
            return yb + (yf - yb) * u_
        ctx.new_path()                                       # the stripe
        ctx.move_to(x0, yl(x0, -H * 0.40, -H * 0.43))
        ctx.line_to(xf, -H * 0.43)
        ctx.line_to(xf, -H * 0.32)
        ctx.line_to(x0, yl(x0, -H * 0.30, -H * 0.32))
        ctx.close_path()
        _f(ctx, col2, keep=False)
        glass = (0.55 + 0.4 * night, 0.7 + 0.15 * night, 0.85 - 0.4 * night)
        for i in range(_nwin("bus", L)):                      # passenger windows (same places as window_rects)
            wx = x0 + 60 + i * 230
            if wx + 190 > xf - 170:
                break
            yt = yl(wx, -H * 0.84, -H * 0.88)
            _rr(ctx, wx, yt, 190, H * 0.34, 14)
            _f(ctx, glass)
            _s(ctx, 3)
        _rr(ctx, xf - 175, -H * 0.86, 140, H * 0.76, 12)     # the door by the front
        _f(ctx, "#33393f")
        _s(ctx, 3)
        G.line(ctx, [(xf - 105, -H * 0.84), (xf - 105, -H * 0.14)], 3, (0.6, 0.65, 0.7), smooth_it=False)
        # the front face (a little taller: it is nearer)
        fx1 = xf + fw
        face = [(xf, top_f), (fx1 - 20, top_f - 18), (fx1, top_f + 10), (fx1, bot_f + 8), (xf, bot_f)]
        ctx.new_path()
        G.smooth(ctx, face, tension=0.05)
        ctx.close_path()
        _f(ctx, G.shade(G.rgb(col) if isinstance(col, str) else col, 1.08))
        _s(ctx, 5)
        bx0, bx1 = xf + 18, fx1 - 18                        # the route board (no words)
        _rr(ctx, bx0, top_f + 20, bx1 - bx0, H * 0.08, 6)
        _f(ctx, "#1d1f22")
        _s(ctx, 2)
        ctx.new_path()
        ctx.rectangle(bx0 + 12, top_f + 20 + H * 0.025, (bx1 - bx0) - 24, H * 0.03)
        _f(ctx, (1.0, 0.75, 0.25) if night > 0.2 else (0.95, 0.6, 0.2), keep=False)
        wy0, wy1 = top_f + 30 + H * 0.08, -H * 0.5           # the windshield, split in two
        _rr(ctx, bx0, wy0, bx1 - bx0, wy1 - wy0, 12)
        _f(ctx, glass)
        _s(ctx, 4)
        hook = getattr(self, "cab_hook", None)               # (owner, 20:15) a real character at the wheel
        drawn = bool(hook and not getattr(self, "driven", False) and hook(ctx, (bx0, wy0, bx1 - bx0, wy1 - wy0),
                                                                            1000.0 / self.k, t, "front"))
        if not drawn and (self.needs_driver(t) or getattr(self, "driven", False)):
            ctx.save()                                       # the driver behind the windshield
            _rr(ctx, bx0, wy0, bx1 - bx0, wy1 - wy0, 12)
            ctx.clip()
            u = 1000.0 / self.k
            hx, hy = bx0 + (bx1 - bx0) * 0.32, wy0 + (wy1 - wy0) * 0.45
            ctx.set_source_rgba(0.16, 0.12, 0.1, 0.85)
            ctx.new_path()
            G.ellipse(ctx, hx, hy, 0.065 * u, 0.08 * u)
            ctx.fill()
            ctx.new_path()
            G.ellipse(ctx, hx, hy + 0.22 * u, 0.17 * u, 0.13 * u)
            ctx.fill()
            G.line(ctx, [(hx + 0.08 * u, hy + 0.2 * u), (hx + 0.2 * u, hy + 0.17 * u)], 0.03 * u, (0.12, 0.12, 0.12))  # wheel
            ctx.restore()
        ctx.save()
        _rr(ctx, bx0, wy0, bx1 - bx0, wy1 - wy0, 12)
        ctx.set_source_rgba(1, 1, 1, 0.18)
        ctx.fill()
        ctx.restore()
        G.line(ctx, [((bx0 + bx1) / 2, wy0), ((bx0 + bx1) / 2, wy1)], 5, (0.2, 0.2, 0.22), smooth_it=False)
        G.line(ctx, [(bx0 + 20, wy0 + 30), (bx0 + 70, wy0 + 10)], 4, (1, 1, 1), smooth_it=False)   # a glint
        ctx.new_path()                                       # the stripe across the front
        ctx.rectangle(xf, -H * 0.43, fw, H * 0.11)
        _f(ctx, col2, keep=False)
        gy0 = -H * 0.30                                      # grille, headlights, bumper
        for k in range(4):
            G.line(ctx, [(bx0 + 30, gy0 + k * 16), (bx1 - 30, gy0 + k * 16)], 5, (0.18, 0.18, 0.2), smooth_it=False)
        for hx in (bx0 + 18, bx1 - 18):
            ctx.new_path()
            G.ellipse(ctx, hx, -H * 0.27, 22, 20)
            _f(ctx, "#fff3b0" if night > 0.2 else "#f4f4f4")
            _s(ctx, 2.5)
        _lights(ctx, fx1, -H * 0.27, 1, night, 700)
        _rr(ctx, xf - 6, bot_f - 22, fw + 16, 30, 8)
        _f(ctx, (0.25, 0.26, 0.28))
        _s(ctx, 2)
        _rr(ctx, (bx0 + bx1) / 2 - 45, -H * 0.18, 90, 28, 4)  # a blank number plate
        _f(ctx, (0.96, 0.96, 0.92))
        _s(ctx, 2)
        for wxf in self.sp["wx"]:                            # wheels: ellipses (seen at an angle), turning
            cx_ = x0 + wxf * L
            ctx.save()
            ctx.translate(cx_, -r)
            ctx.scale(0.82, 1.0)
            wheel(ctx, 0, 0, r, ang, 0)
            ctx.restore()
        self._exhaust(ctx, x0 - 10, -r * 0.6, t, v)

    def _car(self, ctx, t, ang, v, night):
        """an Ambassador-like car (side view): a rounded body, the cabin with two windows, chrome, the boot behind"""
        L, H, r = self.sp["L"], self.sp["H"], self.sp["r"]
        x0 = -L / 2
        ctx.new_path()                                       # the lower body: bonnet, doors, boot
        G.smooth(ctx, [(x0 + 10, -r * 0.55), (x0, -H * 0.42), (x0 + 0.08 * L, -H * 0.55), (x0 + 0.24 * L, -H * 0.58),
                       (x0 + 0.78 * L, -H * 0.58), (x0 + 0.95 * L, -H * 0.5), (x0 + L, -H * 0.36), (x0 + L - 8, -r * 0.55)],
                 tension=0.25)
        ctx.close_path()
        _f(ctx, self.sp["col"])
        _s(ctx, 4)
        ctx.new_path()                                       # the cabin roof
        G.smooth(ctx, [(x0 + 0.22 * L, -H * 0.58), (x0 + 0.3 * L, -H * 0.97), (x0 + 0.7 * L, -H), (x0 + 0.8 * L, -H * 0.58)],
                 tension=0.3)
        ctx.close_path()
        _f(ctx, self.sp["col"])
        _s(ctx, 4)
        for (wx, wy, ww, wh) in ((x0 + 0.27 * L, -H * 0.93, 0.21 * L, H * 0.3), (x0 + 0.52 * L, -H * 0.93, 0.2 * L, H * 0.3)):
            _rr(ctx, wx, wy, ww, wh, 12)
            _f(ctx, (0.5 + 0.35 * night, 0.62 + 0.2 * night, 0.72 - 0.3 * night))
            _s(ctx, 3)
        hook_ = getattr(self, "cab_hook", None)              # (owner, 20:29) a real driver at the wheel
        drew_ = bool(hook_ and not getattr(self, "driven", False) and
                     hook_(ctx, (x0 + 0.52 * L, -H * 0.93, 0.2 * L, H * 0.3), 1000.0 / self.k, t, "side"))
        if not getattr(self, "driven", False) and not drew_:  # the driver behind the front window (a quiet shape)
            ctx.save()                                       # (unless one of the story's people drives it)
            _rr(ctx, x0 + 0.52 * L, -H * 0.93, 0.2 * L, H * 0.3, 12)
            ctx.clip()
            ctx.new_path()
            G.ellipse(ctx, x0 + 0.63 * L, -H * 0.8, 30, 36)
            ctx.set_source_rgba(0.18, 0.14, 0.12, 0.85)
            ctx.fill()
            ctx.new_path()
            G.ellipse(ctx, x0 + 0.62 * L, -H * 0.6, 62, 40)
            ctx.fill()
            ctx.restore()
        G.line(ctx, [(x0 + 0.5 * L, -H * 0.58), (x0 + 0.5 * L, -r * 0.7)], 3, LINE, smooth_it=False)   # the door seam
        G.line(ctx, [(x0 + 0.02 * L, -H * 0.4), (x0 + 0.98 * L, -H * 0.36)], 6, (0.78, 0.8, 0.82), smooth_it=False)
        for hx in (0.42, 0.66):                              # door handles
            G.line(ctx, [(x0 + hx * L, -H * 0.5), (x0 + hx * L + 34, -H * 0.5)], 5, (0.5, 0.5, 0.52), smooth_it=False)
        ctx.new_path()                                       # the head lamp
        ctx.arc(x0 + L - 26, -H * 0.43, 18, 0, 2 * math.pi)
        _f(ctx, "#fff3b0" if night > 0.2 else "#e8e8e0")
        _s(ctx, 2)
        _lights(ctx, x0 + L, -H * 0.43, 1, night, 650)
        self._wheels(ctx, ang)
        self._exhaust(ctx, x0 - 10, -r * 0.5, t, v)

    def _tram(self, ctx, t, ang, v, night):
        L, H, r = self.sp["L"], self.sp["H"], self.sp["r"]
        x0 = -L / 2
        _rr(ctx, x0, -H, L, H - r * 0.9, 26)
        _f(ctx, self.sp["col2"])
        _s(ctx, 5)
        ctx.new_path()
        ctx.rectangle(x0, -H * 0.4, L, H * 0.28)
        _f(ctx, self.sp["col"], keep=False)
        for i in range(_nwin("tram", L)):
            wx = x0 + 50 + i * 205
            _rr(ctx, wx, -H * 0.86, 160, H * 0.32, 10)
            _f(ctx, (0.6 + 0.35 * night, 0.72 + 0.15 * night, 0.85 - 0.4 * night))
            _s(ctx, 3)
        # the trolley pole up to the overhead wire, springing a little
        G.line(ctx, [(x0 + L * 0.35, -H), (x0 + L * 0.55, -H - 560 + 6 * math.sin(t * 9))], 6, (0.2, 0.2, 0.2), smooth_it=False)
        ctx.new_path()
        ctx.arc(x0 + L * 0.55, -H - 560 + 6 * math.sin(t * 9), 10, 0, 2 * math.pi)
        _f(ctx, "#ffcc33" if v > 20 and int(t * 12) % 7 == 0 else "#333333", keep=False)   # a spark now and then
        _lights(ctx, x0 + L, -H * 0.3, 1, night, 600)
        self._wheels(ctx, ang)

    def _train(self, ctx, t, ang, v, night):
        L, H, r = self.sp["L"], self.sp["H"], self.sp["r"]
        for c in range(self.cars):                           # the locomotive leads, the coaches follow
            cx0 = L * (self.cars / 2.0) - L * (c + 1)
            loco = c == 0
            _rr(ctx, cx0 + 20, -H, L - 40, H - r * 0.9, 30 if loco else 16)
            _f(ctx, self.sp["col"] if loco else "#2e5e8e")
            _s(ctx, 5)
            ctx.new_path()
            ctx.rectangle(cx0 + 20, -H * 0.42, L - 40, H * 0.08)
            _f(ctx, self.sp["col2"], keep=False)
            if loco:
                _rr(ctx, cx0 + L - 330, -H * 0.86, 230, H * 0.32, 12)
                _f(ctx, "#a8c8e0")
                _s(ctx, 3)
                G.line(ctx, [(cx0 + L * 0.4, -H), (cx0 + L * 0.5, -H - 90), (cx0 + L * 0.6, -H)], 5, (0.2, 0.2, 0.2), smooth_it=False)
                _lights(ctx, cx0 + L - 20, -H * 0.3, 1, max(night, 0.4), 900)
            else:
                for i in range(9):
                    wx = cx0 + 70 + i * 240
                    _rr(ctx, wx, -H * 0.84, 150, H * 0.26, 8)
                    _f(ctx, (0.55 + 0.4 * night, 0.68 + 0.2 * night, 0.82 - 0.4 * night))
                    _s(ctx, 3)
                    for k in range(3):                       # window bars
                        G.line(ctx, [(wx + 38 * (k + 1), -H * 0.84), (wx + 38 * (k + 1), -H * 0.58)], 2, (0.25, 0.25, 0.25),
                               smooth_it=False)
            for f in self.sp["wx"]:
                wheel(ctx, cx0 + f * L, -r, r, ang)
            if c < self.cars - 1:
                G.line(ctx, [(cx0 + 20, -r * 1.6), (cx0 - 20, -r * 1.6)], 10, (0.2, 0.2, 0.2), smooth_it=False)

    def _auto(self, ctx, t, ang, v, night):
        L, H, r = self.sp["L"], self.sp["H"], self.sp["r"]
        x0 = -L / 2
        ctx.new_path()                                       # body: rounded nose, open sides, canvas roof
        G.smooth(ctx, [(x0, -r * 0.8), (x0, -H * 0.55), (x0 + L * 0.1, -H * 0.95), (x0 + L * 0.8, -H * 0.98), (x0 + L, -H * 0.6),
                       (x0 + L, -r * 0.8)], tension=0.25)
        _f(ctx, self.sp["col"])
        _s(ctx, 4)
        ctx.new_path()
        ctx.rectangle(x0 + L * 0.12, -H * 0.86, L * 0.62, H * 0.42)
        _f(ctx, "#20262a" if night < 0.3 else "#3a3220", keep=False)
        ctx.new_path()
        ctx.rectangle(x0, -H * 0.4, L, H * 0.12)
        _f(ctx, self.sp["col2"], keep=False)
        ctx.new_path()
        ctx.arc(x0 + L - 18, -H * 0.36, 14, 0, 2 * math.pi)
        _f(ctx, "#fff3b0", keep=False)
        _lights(ctx, x0 + L, -H * 0.36, 1, night, 450)
        self._wheels(ctx, ang)
        self._exhaust(ctx, x0, -r * 0.7, t, v)

    def _toto(self, ctx, t, ang, v, night):
        L, H, r = self.sp["L"], self.sp["H"], self.sp["r"]
        x0 = -L / 2
        ctx.new_path()                                       # the canopy on thin posts, open sides
        ctx.rectangle(x0 + 20, -H, L - 40, 40)
        _f(ctx, self.sp["col"])
        _s(ctx, 3)
        for fx in (0.08, 0.5, 0.92):
            G.line(ctx, [(x0 + fx * L, -H + 40), (x0 + fx * L, -H * 0.4)], 5, (0.3, 0.3, 0.3), smooth_it=False)
        ctx.new_path()
        ctx.rectangle(x0, -H * 0.42, L * 0.75, H * 0.3)
        _f(ctx, self.sp["col2"])
        _s(ctx, 3)
        ctx.new_path()                                       # the front with the handlebar
        G.smooth(ctx, [(x0 + L * 0.75, -H * 0.12), (x0 + L * 0.75, -H * 0.5), (x0 + L * 0.92, -H * 0.55), (x0 + L, -H * 0.2)],
                 tension=0.3)
        _f(ctx, self.sp["col"])
        _s(ctx, 3)
        _lights(ctx, x0 + L, -H * 0.4, 1, night, 400)
        self._wheels(ctx, ang)

    def _bullock_cart(self, ctx, t, ang, v, night):
        """a Bengal bullock cart (side view): two white zebu bullocks walking under the yoke, the long pole, the wooden
        platform on one axle with a big wooden spoked wheel, the curved woven bamboo-mat hood over the back half"""
        L, H, r = self.sp["L"], self.sp["H"], self.sp["r"]
        x0 = -L / 2
        wood, mat = self.sp["col"], self.sp["col2"]
        dk = 1.0 - 0.45 * max(0.0, min(1.0, night))
        walk = abs(v) > 3
        ph = (self.x_at(self._t) / max(1e-3, self.k) / 95.0) if walk else 0.0   # the legs follow the distance
        for far in (True, False):                            # the far bullock first, a little up and darker
            self._bullock(ctx, x0 + 0.98 * L - (50 if far else 0), -22 if far else 0, ph + (1.3 if far else 0.0),
                          max(0.74, dk) * (0.84 if far else 1.0), walk)
            if far:                                          # the pole runs between them to the yoke
                G.line(ctx, [(x0 + 0.5 * L, -300), (x0 + 0.95 * L, -560)], 16, tuple(c * dk for c in _rgb(wood)), smooth_it=False)
                G.line(ctx, [(x0 + 0.92 * L, -566), (x0 + 1.02 * L, -578)], 22, tuple(c * dk * 0.8 for c in _rgb(wood)),
                       smooth_it=False)                  # the yoke on their necks
        ctx.new_path()                                       # the platform (planks) on the axle
        _rr(ctx, x0 + 0.02 * L, -330, 0.56 * L, 44, 6)
        _f(ctx, tuple(c * dk for c in _rgb(wood)))
        _s(ctx, 4)
        for i in range(1, 8):
            xx = x0 + 0.02 * L + i * 0.07 * L
            G.line(ctx, [(xx, -330), (xx, -286)], 2, tuple(c * dk * 0.7 for c in _rgb(wood)), smooth_it=False)
        ctx.new_path()                                       # the hood: a curved woven mat on bamboo hoops
        G.smooth(ctx, [(x0 + 0.04 * L, -330), (x0 + 0.05 * L, -H * 0.86), (x0 + 0.16 * L, -H), (x0 + 0.3 * L, -H * 0.98),
                       (x0 + 0.38 * L, -H * 0.86), (x0 + 0.39 * L, -330)], tension=0.3)
        ctx.close_path()
        _f(ctx, tuple(c * dk for c in _rgb(mat)))
        _s(ctx, 4)
        ctx.save()                                           # the weave
        G.smooth(ctx, [(x0 + 0.04 * L, -330), (x0 + 0.05 * L, -H * 0.86), (x0 + 0.16 * L, -H), (x0 + 0.3 * L, -H * 0.98),
                       (x0 + 0.38 * L, -H * 0.86), (x0 + 0.39 * L, -330)], tension=0.3)
        ctx.close_path()
        ctx.clip()
        ctx.set_source_rgba(0.35 * dk, 0.24 * dk, 0.12 * dk, 0.55)
        ctx.set_line_width(3)
        for i in range(-12, 26):
            xx = x0 + i * 0.025 * L
            ctx.move_to(xx, -330)
            ctx.line_to(xx + 0.12 * L, -H)
            ctx.move_to(xx + 0.12 * L, -330)
            ctx.line_to(xx, -H)
        ctx.stroke()
        ctx.restore()
        for hx in (0.06, 0.2, 0.36):                         # the bamboo hoops
            G.line(ctx, [(x0 + hx * L, -330), (x0 + (hx + 0.01) * L, -H * 0.9)], 5,
                   tuple(c * dk * 0.75 for c in _rgb(mat)), smooth_it=False)
        cx, cy = x0 + 0.22 * L, -r                           # the big wooden wheel (and the far one's rim behind)
        ctx.new_path()
        ctx.arc(cx + 14, cy - 8, r, 0, 2 * math.pi)
        ctx.set_source_rgb(0.25 * dk, 0.17 * dk, 0.1 * dk)
        ctx.set_line_width(14)
        ctx.stroke()
        ctx.new_path()
        ctx.arc(cx, cy, r, 0, 2 * math.pi)
        ctx.set_source_rgb(0.38 * dk, 0.25 * dk, 0.13 * dk)
        ctx.set_line_width(26)
        ctx.stroke_preserve()
        ctx.set_source_rgb(0.1, 0.08, 0.06)
        ctx.set_line_width(3)
        ctx.stroke()
        for k_ in range(12):
            a = ang + k_ * math.pi / 6
            G.line(ctx, [(cx + math.cos(a) * r * 0.2, cy + math.sin(a) * r * 0.2), (cx + math.cos(a) * r * 0.95,
                                                                                   cy + math.sin(a) * r * 0.95)],
                   10, tuple(c * dk for c in _rgb(wood)), smooth_it=False)
        ctx.new_path()
        ctx.arc(cx, cy, r * 0.2, 0, 2 * math.pi)
        _f(ctx, tuple(c * dk * 0.8 for c in _rgb(wood)))
        _s(ctx, 3)
        if night > 0.3:                                      # a hurricane lantern hangs under the platform at night
            lx, ly = x0 + 0.46 * L, -250 + 6 * math.sin(self._t * 2.1)
            G.line(ctx, [(lx, -286), (lx, ly - 30)], 2, (0.1, 0.1, 0.1), smooth_it=False)
            ctx.new_path()
            ctx.arc(lx, ly, 70, 0, 2 * math.pi)
            ctx.set_source_rgba(1.0, 0.72, 0.3, 0.28)
            ctx.fill()
            _rr(ctx, lx - 16, ly - 26, 32, 48, 8)
            _f(ctx, (1.0, 0.84, 0.45))
            _s(ctx, 2)

    def _bullock(self, ctx, bx, by, ph, dk, walk):
        """one white zebu bullock in side view facing +x: hump, dewlap, horns, a swinging walk (4 legs, diagonal pairs)"""
        body = (0.95 * dk, 0.94 * dk, 0.9 * dk)
        shade = (0.78 * dk, 0.76 * dk, 0.72 * dk)
        bl, bh, leg = 470.0, 240.0, 300.0                    # ~1.45 m at the hump next to a 1.70 m man
        top = by - leg - bh
        s_ = math.sin(ph * math.pi) if walk else 0.0
        for i, (lx, phase, near) in enumerate(((-0.36, 0.0, False), (0.34, 1.0, False), (-0.3, 1.0, True), (0.4, 0.0, True))):
            sw = math.sin((ph + phase) * math.pi) * 0.32 if walk else 0.0
            hx, hy = bx + lx * bl, top + bh * 0.8
            kx, ky = hx + math.sin(sw) * leg * 0.5, hy + leg * 0.5
            fx, fy = kx + math.sin(sw * 0.6 - (0.25 if walk and math.cos((ph + phase) * math.pi) > 0 else 0)) * leg * 0.5, by
            col = body if near else shade
            G.line(ctx, [(hx, hy), (kx, ky), (fx, fy - 18)], 34 if near else 30, col, smooth_it=False)
            ctx.new_path()                                   # the hoof
            _rr(ctx, fx - 18, fy - 24, 36, 24, 6)
            _f(ctx, (0.2, 0.18, 0.16))
        ctx.new_path()                                       # the body
        G.ellipse(ctx, bx, top + bh / 2 + 3 * s_, bl / 2, bh / 2)
        _f(ctx, body)
        _s(ctx, 4)
        ctx.new_path()                                       # the hump
        G.ellipse(ctx, bx + bl * 0.3, top + 10, 60, 48)
        _f(ctx, body)
        _s(ctx, 4)
        nx, ny = bx + bl * 0.42, top + bh * 0.2
        ctx.new_path()                                       # the neck and the soft hanging dewlap
        ctx.move_to(nx - 70, top + 14)
        ctx.curve_to(nx - 10, top - 30, nx + 50, top - 40, nx + 80, top - 20)
        ctx.curve_to(nx + 100, top + 20, nx + 80, top + 50, nx + 60, top + 60)
        ctx.curve_to(nx + 40, top + bh * 0.75, nx + 10, top + bh * 1.02, nx - 30, top + bh * 0.95)
        ctx.curve_to(nx - 60, top + bh * 0.8, nx - 80, top + bh * 0.5, nx - 70, top + 14)
        ctx.close_path()
        _f(ctx, body)
        _s(ctx, 4)
        ctx.new_path()                                       # the long tapered head, nose down
        ctx.move_to(nx + 60, top - 34)
        ctx.curve_to(nx + 110, top - 50, nx + 170, top - 20, nx + 196, top + 34)
        ctx.curve_to(nx + 200, top + 56, nx + 170, top + 60, nx + 150, top + 48)
        ctx.curve_to(nx + 120, top + 30, nx + 80, top + 30, nx + 60, top + 20)
        ctx.close_path()
        _f(ctx, body)
        _s(ctx, 4)
        ctx.new_path()                                       # the muzzle
        _rr(ctx, nx + 166, top + 22, 36, 34, 12)
        _f(ctx, (0.86 * dk, 0.68 * dk, 0.64 * dk))
        _s(ctx, 3)
        G.line(ctx, [(nx + 88, top - 40), (nx + 74, top - 92), (nx + 98, top - 118)], 13, (0.82 * dk, 0.74 * dk, 0.58 * dk),
               smooth_it=False)                         # a horn
        ctx.new_path()                                       # the eye
        ctx.arc(nx + 128, top - 14, 8, 0, 2 * math.pi)
        _f(ctx, (0.08, 0.06, 0.05), keep=False)
        G.line(ctx, [(bx - bl / 2, top + bh * 0.3), (bx - bl / 2 - 30, top + bh * 0.9 + 10 * s_)], 6, shade, smooth_it=False)

    def _rickshaw(self, ctx, t, ang, v, night):
        """a Bengal cycle-rickshaw (side view): big spoked wheels, the passengers' seat box over the back axle with its
        folding hood, the footboard, the frame forward to the puller's saddle, handlebar and front wheel"""
        L, H, r = self.sp["L"], self.sp["H"], self.sp["r"]
        x0 = -L / 2
        col, col2 = self.sp["col"], self.sp["col2"]
        rb, ff = (x0 + 0.2 * L, -r), (x0 + 0.88 * L, -r)
        ctx.new_path()                                       # the folding hood (ribs over a dark canvas)
        G.smooth(ctx, [(x0 + 0.03 * L, -300), (x0 + 0.06 * L, -H * 0.9), (x0 + 0.2 * L, -H), (x0 + 0.38 * L, -H * 0.93),
                       (x0 + 0.44 * L, -H * 0.72), (x0 + 0.38 * L, -H * 0.76), (x0 + 0.12 * L, -H * 0.85), (x0 + 0.08 * L, -300)],
                 tension=0.25)
        ctx.close_path()
        _f(ctx, col2)
        _s(ctx, 4)
        for fx_ in (0.14, 0.26):
            G.line(ctx, [(x0 + 0.06 * L, -310), (x0 + fx_ * L + 0.1 * L, -H * 0.96)], 3, (0.75, 0.72, 0.6), smooth_it=False)
        _rr(ctx, x0 + 0.02 * L, -330, 0.38 * L, 70, 14)      # the cushioned seat
        _f(ctx, col)
        _s(ctx, 4)
        _rr(ctx, x0 + 0.04 * L, -265, 0.34 * L, 120, 10)     # the seat box (painted panel)
        _f(ctx, G.shade(col, 0.8) if hasattr(G, "shade") else col)
        _s(ctx, 4)
        for k_ in range(3):                                  # a little painted decoration
            ctx.new_path()
            ctx.arc(x0 + (0.1 + 0.1 * k_) * L, -205, 14, 0, 2 * math.pi)
            _f(ctx, "#e8c547", keep=False)
        G.line(ctx, [(x0 + 0.38 * L, -r * 1.05), (x0 + 0.5 * L, -r * 1.05)], 10, (0.25, 0.22, 0.2), smooth_it=False)
        wheel(ctx, rb[0], rb[1], r, ang, spokes=14)
        wheel(ctx, ff[0], ff[1], r, ang, spokes=14)
        crank = (x0 + 0.66 * L, -r * 0.95)
        seat = (x0 + 0.6 * L, -330)
        head = (x0 + 0.82 * L, -350)
        frame = (0.18, 0.18, 0.2)
        for a_, b_ in (((x0 + 0.38 * L, -230), crank), (crank, seat), ((x0 + 0.38 * L, -260), seat), (seat, head),
                       (crank, head), (head, ff), ((x0 + 0.4 * L, -r), rb)):
            G.line(ctx, [a_, b_], 9, frame, smooth_it=False)
        G.line(ctx, [head, (head[0] - 6, head[1] - 40), (head[0] - 50, head[1] - 46)], 7, (0.15, 0.15, 0.15), smooth_it=False)
        ctx.new_path()
        G.ellipse(ctx, seat[0], seat[1] - 8, 40, 11)
        _f(ctx, "#222222", keep=False)
        ca = ang * 1.2
        for s_ in (1, -1):
            px, py = crank[0] + math.cos(ca) * 40 * s_, crank[1] + math.sin(ca) * 40 * s_
            G.line(ctx, [crank, (px, py)], 6, (0.3, 0.3, 0.3), smooth_it=False)
            G.line(ctx, [(px - 16, py), (px + 16, py)], 7, (0.15, 0.15, 0.15), smooth_it=False)
        ctx.new_path()                                       # the bell
        ctx.arc(head[0] - 40, head[1] - 52, 9, 0, 2 * math.pi)
        _f(ctx, "#c9c9c9")
        _s(ctx, 2)

    def _cycle(self, ctx, t, ang, v, night):
        L, r = self.sp["L"], self.sp["r"]
        x0 = -L / 2
        rb, ff = (x0 + 0.18 * L, -r), (x0 + 0.82 * L, -r)
        wheel(ctx, rb[0], rb[1], r, ang, spokes=12)
        wheel(ctx, ff[0], ff[1], r, ang, spokes=12)
        col = G.rgb(self.sp["col"])
        crank = (x0 + 0.45 * L, -r)
        seat = (x0 + 0.38 * L, -r - 175)
        head = (x0 + 0.74 * L, -r - 190)
        for a, b in ((rb, crank), (crank, seat), (seat, rb), (crank, head), (seat, (head[0] - 30, head[1] + 10)), (head, ff)):
            G.line(ctx, [a, b], 9, col, smooth_it=False)
        G.line(ctx, [head, (head[0] - 10, head[1] - 50), (head[0] - 60, head[1] - 56)], 7, (0.2, 0.2, 0.2), smooth_it=False)
        ctx.new_path()
        G.ellipse(ctx, seat[0], seat[1] - 10, 42, 12)
        _f(ctx, "#222222", keep=False)
        ca = ang * 1.2                                       # the pedals go round (= crank_angle)
        for s_ in (1, -1):
            px, py = crank[0] + math.cos(ca) * 40 * s_, crank[1] + math.sin(ca) * 40 * s_
            G.line(ctx, [crank, (px, py)], 6, (0.3, 0.3, 0.3), smooth_it=False)
            G.line(ctx, [(px - 16, py), (px + 16, py)], 7, (0.15, 0.15, 0.15), smooth_it=False)
        self.pedal = ca

    def _bike(self, ctx, t, ang, v, night):
        L, H, r = self.sp["L"], self.sp["H"], self.sp["r"]
        x0 = -L / 2
        ctx.new_path()                                       # tank, seat, engine
        G.smooth(ctx, [(x0 + 0.25 * L, -r - 120), (x0 + 0.5 * L, -r - 200), (x0 + 0.72 * L, -r - 190), (x0 + 0.7 * L, -r - 90),
                       (x0 + 0.3 * L, -r - 70)], tension=0.3)
        _f(ctx, self.sp["col"])
        _s(ctx, 4)
        _rr(ctx, x0 + 0.1 * L, -r - 175, 0.4 * L, 40, 18)
        _f(ctx, "#1e1e1e")
        _s(ctx, 3)
        ctx.new_path()
        ctx.rectangle(x0 + 0.38 * L, -r - 80, 0.22 * L, 80)
        _f(ctx, "#5a5a5a")
        _s(ctx, 3)
        G.line(ctx, [(x0 + 0.72 * L, -r - 190), (x0 + 0.84 * L, -r)], 10, (0.6, 0.6, 0.62), smooth_it=False)
        G.line(ctx, [(x0 + 0.7 * L, -r - 200), (x0 + 0.78 * L, -r - 270), (x0 + 0.68 * L, -r - 280)], 7, (0.15, 0.15, 0.15),
               smooth_it=False)
        ctx.new_path()
        ctx.arc(x0 + 0.8 * L, -r - 215, 22, 0, 2 * math.pi)
        _f(ctx, "#fff3b0" if night > 0.2 else "#e0e0e0")
        _s(ctx, 2)
        _lights(ctx, x0 + 0.8 * L, -r - 215, 1, night, 650)
        G.line(ctx, [(x0 + 0.2 * L, -r - 40), (x0 - 0.05 * L, -r - 30)], 9, (0.5, 0.5, 0.5), smooth_it=False)
        self._wheels(ctx, ang, spokes=8)
        self._exhaust(ctx, x0 - 0.05 * L, -r - 30, t, v)


def _ik(a, b, l1, l2, bend):
    """two-bone joint between a and b (lengths l1, l2); bend = +1 / -1 picks the side the joint points to"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    dd = max(1e-6, math.hypot(dx, dy))
    dd_ = min(dd, (l1 + l2) * 0.999)
    ca = max(-1.0, min(1.0, (l1 * l1 + dd_ * dd_ - l2 * l2) / (2 * l1 * dd_)))
    base = math.atan2(dy, dx)
    ang = base - bend * math.acos(ca)
    return (a[0] + math.cos(ang) * l1, a[1] + math.sin(ang) * l1)


def _limb(ctx, pts, w, col, line=LINE):
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    for ww, c in ((w + 5, line), (w, col)):
        ctx.new_path()
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.set_line_width(ww)
        ctx.set_source_rgb(*c)
        ctx.stroke()
    ctx.restore()


def draw_seated_man(ctx, hip, feet, bars, lean, u, skin, shirt, lower, t, cap=False):
    """a quiet seated driver in side view (facing +x), drawn in the vehicle's own units; u = his standing height.
    Legs to the pedals / footrest (knees forward), arms to the handlebar (or resting on the knees), breathing a little"""
    th, sh, to, ua, fa = 0.23 * u, 0.212 * u, 0.28 * u, 0.18 * u, 0.16 * u
    lw, aw = 0.05 * u, 0.034 * u
    a = math.radians(lean) + 0.012 * math.sin(t * 1.7)
    hx, hy = hip
    sho = (hx + math.sin(a) * to, hy - 0.05 * u - math.cos(a) * to)
    far, near = (feet[1], feet[0]) if len(feet) > 1 else (feet[0], feet[0])
    hands = bars or (hx + 0.17 * u, hy - 0.06 * u)
    dk = tuple(c * 0.78 for c in lower)
    sk_dk = tuple(c * 0.8 for c in skin)
    sd = tuple(c * 0.8 for c in shirt)
    # the far arm and leg first (in shade)
    kn = _ik((hx - 0.01 * u, hy), (far[0] - 0.03 * u, far[1]), th, sh, -1)
    _limb(ctx, [(hx - 0.01 * u, hy), kn, (far[0] - 0.03 * u, far[1])], lw * 0.95, dk)
    el = _ik((sho[0] - 0.01 * u, sho[1]), (hands[0] - 0.02 * u, hands[1]), ua, fa, 1)
    _limb(ctx, [(sho[0] - 0.01 * u, sho[1]), el], aw * 1.05, sd)
    _limb(ctx, [el, (hands[0] - 0.02 * u, hands[1])], aw * 0.85, sk_dk)
    # the body: hips, a shirt (kurta / vest) leaning forward, the neck, the head in profile
    ctx.save()
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.new_path()
    G.smooth(ctx, [(hx - 0.075 * u, hy + 0.02 * u), (hx - 0.08 * u + math.sin(a) * to * 0.5, hy - to * 0.5),
                   (sho[0] - 0.07 * u, sho[1] - 0.01 * u), (sho[0] + 0.05 * u, sho[1] - 0.005 * u),
                   (hx + 0.07 * u + math.sin(a) * to * 0.55, hy - to * 0.45), (hx + 0.085 * u, hy + 0.025 * u)], tension=0.3)
    ctx.close_path()
    ctx.set_source_rgb(*shirt)
    ctx.fill_preserve()
    ctx.set_source_rgb(*LINE)
    ctx.set_line_width(4)
    ctx.stroke()
    nk = (sho[0] + 0.012 * u, sho[1] - 0.04 * u)
    _limb(ctx, [(sho[0], sho[1] + 0.01 * u), nk], 0.045 * u, skin)
    hc = (nk[0] + 0.012 * u, nk[1] - 0.07 * u)
    ctx.new_path()                                           # the head (a little nose and chin toward +x)
    G.smooth(ctx, [(hc[0] - 0.06 * u, hc[1] - 0.01 * u), (hc[0] - 0.035 * u, hc[1] - 0.07 * u), (hc[0] + 0.03 * u, hc[1] - 0.075 * u),
                   (hc[0] + 0.06 * u, hc[1] - 0.02 * u), (hc[0] + 0.074 * u, hc[1] + 0.005 * u), (hc[0] + 0.058 * u, hc[1] + 0.02 * u),
                   (hc[0] + 0.05 * u, hc[1] + 0.055 * u), (hc[0] + 0.0 * u, hc[1] + 0.075 * u), (hc[0] - 0.05 * u, hc[1] + 0.04 * u)],
             tension=0.25)
    ctx.close_path()
    ctx.set_source_rgb(*skin)
    ctx.fill_preserve()
    ctx.set_source_rgb(*LINE)
    ctx.set_line_width(4)
    ctx.stroke()
    ctx.new_path()                                           # hair, or a gamchha tied round the head (a puller)
    G.smooth(ctx, [(hc[0] - 0.066 * u, hc[1] + 0.01 * u), (hc[0] - 0.05 * u, hc[1] - 0.065 * u), (hc[0] + 0.02 * u, hc[1] - 0.085 * u),
                   (hc[0] + 0.055 * u, hc[1] - 0.045 * u), (hc[0] + 0.02 * u, hc[1] - 0.04 * u), (hc[0] - 0.02 * u, hc[1] - 0.02 * u),
                   (hc[0] - 0.035 * u, hc[1] + 0.02 * u)], tension=0.3)
    ctx.close_path()
    ctx.set_source_rgb(*((0.78, 0.2, 0.18) if cap else (0.09, 0.07, 0.07)))
    ctx.fill_preserve()
    ctx.set_source_rgb(*LINE)
    ctx.set_line_width(3)
    ctx.stroke()
    if cap:                                                  # checks on the gamchha
        for k in range(3):
            G.line(ctx, [(hc[0] - 0.045 * u + k * 0.03 * u, hc[1] - 0.07 * u), (hc[0] - 0.05 * u + k * 0.03 * u, hc[1] - 0.02 * u)],
                   2, (0.95, 0.9, 0.85), smooth_it=False)
    ctx.new_path()                                           # the eye and the brow
    ctx.arc(hc[0] + 0.035 * u, hc[1] - 0.012 * u, 0.007 * u, 0, 2 * math.pi)
    ctx.set_source_rgb(0.08, 0.06, 0.05)
    ctx.fill()
    G.line(ctx, [(hc[0] + 0.02 * u, hc[1] - 0.03 * u), (hc[0] + 0.05 * u, hc[1] - 0.032 * u)], 3, (0.12, 0.08, 0.06), smooth_it=False)
    G.line(ctx, [(hc[0] + 0.045 * u, hc[1] + 0.035 * u), (hc[0] + 0.03 * u, hc[1] + 0.04 * u)], 2.5, (0.25, 0.12, 0.1),
           smooth_it=False)
    ctx.restore()
    # the near leg (lungi / dhoti over the thigh) and the near arm
    kn = _ik((hx + 0.01 * u, hy), near, th, sh, -1)
    _limb(ctx, [(hx + 0.01 * u, hy), kn], lw * 1.25, lower)
    _limb(ctx, [kn, near], lw * 0.8, skin)
    ctx.new_path()
    G.ellipse(ctx, near[0] + 0.03 * u, near[1] + 0.005 * u, 0.05 * u, 0.018 * u)
    ctx.set_source_rgb(*sk_dk)
    ctx.fill()
    el = _ik((sho[0] + 0.01 * u, sho[1]), hands, ua, fa, 1)
    _limb(ctx, [(sho[0] + 0.01 * u, sho[1]), el], aw * 1.1, shirt)
    _limb(ctx, [el, hands], aw * 0.88, skin)
    ctx.new_path()
    ctx.arc(hands[0], hands[1], aw * 0.75, 0, 2 * math.pi)
    ctx.set_source_rgb(*skin)
    ctx.fill_preserve()
    ctx.set_source_rgb(*LINE)
    ctx.set_line_width(3)
    ctx.stroke()


def _trapezoid(u, a):
    """distance share for accelerate (a) - cruise - brake (a) with continuous speed"""
    vmax = 1.0 / (1.0 - a)
    if u < a:
        return 0.5 * vmax * u * u / a
    if u > 1 - a:
        w = 1 - u
        return 1 - 0.5 * vmax * w * w / a
    return 0.5 * vmax * a + vmax * (u - a)
