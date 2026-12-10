"""THE PLACE LIVES ON ITS OWN (owner, 6 Dec 2026: "gaach, pukur, pakhi, manush - sudhu camera movement noi,
originally jeno nore").

Drawn, separately moving things over the painted set, each with its own life (not the camera's):
  * BIRDS   - small flocks cross the sky, flapping and gliding, near ones bigger and quicker; never at night
              (a horror night gets a few bats instead), never in a close-up
  * RIPPLES - rings open and fade on the pond / river of the painting (from the painting's own water mask), now and
              then a fish's splash, as if something touched the water
  * BUTTERFLIES - by day, one or two flutter low over the plants
The trees' own sway (gusts bending the tree tops more than the trunks) is in livebg.py, the passers-by in life.py.
TVTOON_AMBIENT=0 turns this off.
"""
import math
import os
import random

import numpy as np


def on():
    return os.environ.get("TVTOON_AMBIENT", "1") != "0"


class Ambient:
    def __init__(self, seed, hour=12.0, horror=False, water=None, wind=0.4, length=900.0):
        self.rng = random.Random(seed)
        self.hour = float(hour)
        self.night = self.hour >= 18.6 or self.hour < 5.3
        self.dusk = 17.2 <= self.hour < 18.6 or 5.3 <= self.hour < 6.4
        self.horror = horror
        self.wind = float(wind)
        self.flocks = []
        self.ripples = []
        self.flies = []
        r = self.rng
        if not self.night or horror:
            t = r.uniform(0.5, 4.0)
            while t < length:                                   # a flock every 6-14 s
                n = r.randint(1, 3) if self.night else r.choice((1, 2, 3, 3, 4, 5, 6))
                dist = r.uniform(0.0, 1.0)                     # 0 = near (big, quick), 1 = far
                self.flocks.append({
                    "t0": t, "dur": 7.0 + 7.0 * dist + r.uniform(-1, 1), "dir": r.choice((-1, 1)),
                    "y": r.uniform(0.07, 0.30), "dy": r.uniform(-0.06, 0.04), "size": 38 - 18 * dist,
                    "birds": [(r.uniform(-0.09, 0.0) * i ** 0.6 * (1 if i % 2 else -1), 0.035 * i + r.uniform(-.01, .01),
                               r.uniform(0, 6.28), r.uniform(3.2, 4.6)) for i in range(n)],
                    "bat": self.night})
                t += r.uniform(5.0, 11.0)
        if water is not None:                                   # spots well inside the water (painting px)
            buf, w, h = water
            ys, xs = np.nonzero(buf[:, :w] > 230)
            if len(ys) > 50:
                t = r.uniform(0.2, 1.0)
                while t < length:
                    k = r.randrange(len(ys))
                    self.ripples.append((t, float(xs[k]), float(ys[k]), r.uniform(0.7, 1.3), r.random() < 0.07))
                    t += r.uniform(0.15, 0.55)
        if not self.night and not self.dusk and not horror:
            for i in range(r.choice((0, 1, 1, 2))):
                self.flies.append((r.uniform(0.1, 0.9), r.uniform(0.62, 0.8), r.uniform(0, 100),
                                   r.choice(((0.98, 0.85, 0.3), (0.95, 0.6, 0.2), (0.85, 0.9, 0.98)))))

    # ---------------------------------------------------------------- birds (screen space, behind the people)
    def _bird(self, ctx, x, y, s, flap, bat):
        up = math.sin(flap)
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(s / 20.0, s / 20.0)
        ctx.new_path()
        if bat:
            ctx.move_to(-20, -4 * up)
            ctx.curve_to(-13, -10 * up - 2, -6, -2, -2, 0)
            ctx.line_to(0, -3)
            ctx.line_to(2, 0)
            ctx.curve_to(6, -2, 13, -10 * up - 2, 20, -4 * up)
            ctx.curve_to(14, 3, 9, 1, 0, 4)
            ctx.curve_to(-9, 1, -14, 3, -20, -4 * up)
            ctx.set_source_rgba(0.05, 0.04, 0.07, 0.92)
            ctx.fill()
        else:
            wy = -13 * up                                       # the wings: up - level - down
            ctx.move_to(-21, wy - 1)
            ctx.curve_to(-14, wy * 0.6 - 4, -6, -3, 0, 1.5)
            ctx.curve_to(6, -3, 14, wy * 0.6 - 4, 21, wy - 1)
            ctx.curve_to(13, wy * 0.4 + 1, 6, 1.5, 0, 4.5)
            ctx.curve_to(-6, 1.5, -13, wy * 0.4 + 1, -21, wy - 1)
            ctx.set_source_rgba(0.13, 0.12, 0.14, 0.9)
            ctx.fill()
            ctx.arc(0, 2.5, 2.6, 0, 2 * math.pi)
            ctx.fill()
        ctx.restore()

    def draw_sky(self, ctx, W, H, t, cam_dx=0.0):
        k = H / 1080.0
        for f in self.flocks:
            p = (t - f["t0"]) / f["dur"]
            if not (0.0 <= p <= 1.0):
                continue
            span = W * 1.3
            x0 = -0.15 * W + p * span - cam_dx * 0.25 * k
            if f["dir"] < 0:
                x0 = W - (x0 + cam_dx * 0.5 * k)
            for (ox, oy, ph, hz) in f["birds"]:
                glide = (math.sin(t * 0.7 + ph) > 0.55) and not f["bat"]
                flap = 0.5 if glide else t * hz * (2.4 if f["bat"] else 1.0) * 2 * math.pi + ph
                x = x0 + ox * W * f["dir"]
                y = (f["y"] + f["dy"] * p + oy + 0.008 * math.sin(t * 1.7 + ph)) * H
                self._bird(ctx, x, y, f["size"] * k * (1.0 - 0.1 * abs(oy) / 0.1), flap, f["bat"])

    # ---------------------------------------------------------------- water + butterflies (painting / screen)
    def draw_water(self, ctx, t, px=1.0):
        """ctx already in the painting's own coordinates"""
        light = 0.35 if self.night else 1.0
        for (t0, x, y, sz, fish) in self.ripples:
            age = t - t0
            life = 2.6 * sz
            if not (0.0 <= age <= life):
                continue
            p = age / life
            for j, lag in enumerate((0.0, 0.28)):
                q = p - lag
                if q <= 0:
                    continue
                rx = (10 + 120 * sz) * q ** 0.7
                ctx.save()
                ctx.translate(x, y)
                ctx.scale(1.0, 0.3)
                ctx.new_path()
                ctx.arc(0, 0, rx, 0, 2 * math.pi)
                ctx.restore()
                ctx.set_line_width((5.0 - 1.5 * j) * max(0.8, px))
                ctx.set_source_rgba(0.95, 0.98, 1.0, 0.75 * light * (1 - q) ** 1.3)
                ctx.stroke()
            if fish and age < 0.6:                            # a fish's little splash
                for i in range(6):
                    a = math.pi * (0.15 + 0.7 * i / 5)
                    d = 40 * age
                    ctx.arc(x + math.cos(a) * d * 1.2, y - math.sin(a) * d * 1.6 + 60 * age * age, 3.2, 0, 2 * math.pi)
                    ctx.set_source_rgba(0.92, 0.97, 1.0, 0.8 * light * (1 - age / 0.6))
                    ctx.fill()

    def draw_flies(self, ctx, W, H, t):
        k = H / 1080.0
        for (bx, by, ph, col) in self.flies:
            x = (bx + 0.12 * math.sin(t * 0.23 + ph) + 0.05 * math.sin(t * 0.9 + ph * 2)) * W
            y = (by + 0.05 * math.sin(t * 0.41 + ph) + 0.015 * math.sin(t * 3.1 + ph)) * H
            fl = abs(math.sin(t * 11.0 + ph))
            for side in (-1, 1):
                ctx.save()
                ctx.translate(x, y)
                ctx.scale(side * (0.25 + 0.75 * fl) * k, k)
                ctx.new_path()
                ctx.move_to(0, 0)
                ctx.curve_to(7, -12, 17, -10, 14, -1)
                ctx.curve_to(16, 4, 9, 9, 0, 1)
                ctx.restore()
                ctx.set_source_rgba(*col, 0.95)
                ctx.fill()
            ctx.set_source_rgba(0.1, 0.08, 0.06, 0.9)
            ctx.rectangle(x - 1.2 * k, y - 4 * k, 2.4 * k, 9 * k)
            ctx.fill()


INDOOR_KINDS = ("hall", "bedroom", "kitchen", "office", "hospital", "studio", "flat", "shed", "room", "classroom",
                "shop", "court", "palace", "temple_in", "cave", "hut_in", "store", "library", "school")
INDOOR_WORDS = ("room", "inside", "indoor", "interior", "hall", "court room", "courtroom", "throne", "chamber",
                "kitchen", "bedroom", "classroom", "cave", "corridor", "ঘরের ভেতর", "ঘরের ভিতর", "ভিতরে", "ভেতরে", "রান্নাঘর",
                "দরবার", "রাজসভা", "সভাঘর", "শোবার ঘর", "ক্লাসঘর", "গুহা", "কামরা", "অন্দর", "কক্ষ", "मंदिर के अंदर",
                "कमरे", "अंदर", "दरबार")


def open_sky(rgb, loc, spec):
    """(owner, 10 Dec 2026: "pakhi ghoreo urche, sob jaigai urche") is there open sky in this painting? Birds, bats
    and butterflies fly only then. Indoors by the place's kind / words = never; otherwise the painting's top band must
    really be sky (blue / clouds by day, a dark blue sky at night) - a ceiling, a wall or a roof inside is not."""
    try:
        w_ = spec.get("world") or {}
        kind = str(w_.get("kind") or "").lower()
        if loc in ("ghar",) or kind in INDOOR_KINDS or any(k_ in kind for k_ in ("room", "hall", "inside")):
            return False
        txt = " ".join(str(x) for x in (w_.get("text"), w_.get("place"), spec.get("place"), loc)).lower()
        if any(wd in txt for wd in INDOOR_WORDS) and not any(o in txt for o in ("courtyard", "উঠোন", "আঙিনা",
                                                                             "veranda", "বারান্দা", "garden")):
            return False
        if rgb is None:                                         # a drawn (not painted) place: its kind decides
            return loc not in ("ghar", "room") and not str(loc or "").startswith(("room", "interior"))
        import cv2
        top = np.ascontiguousarray(rgb[: max(8, int(rgb.shape[0] * 0.25))])
        hsv = cv2.cvtColor(top, cv2.COLOR_RGB2HSV)
        h, s_, v = hsv[..., 0].astype(int), hsv[..., 1].astype(int), hsv[..., 2].astype(int)
        r, b = top[..., 0].astype(int), top[..., 2].astype(int)
        blue = (h >= 85) & (h <= 130) & (s_ >= 35) & (v >= 110)
        cloud = (s_ < 35) & (v >= 205)
        night = (v < 95) & (b > r + 6)
        dusk = (v >= 190) & (s_ >= 40) & ((h <= 25) | (h >= 140))            # a bright orange / pink evening sky
        coloured = float((blue | night).mean())                            # a white wall / red curtain is no sky
        return float((blue | cloud | night | dusk).mean()) >= 0.30 and coloured >= 0.12
    except Exception:
        return True
