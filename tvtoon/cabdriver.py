"""THE BUS DRIVER IS A REAL CHARACTER (owner, 15 Dec 2026 20:15: "Bus driver ta jeno originally character bose thake,
edik odik takabe").

A bus (three-quarter view) gets one of our own puppets in its driver's seat, seen through the windshield from the
chest up: he breathes and blinks like everyone (his own animator Perf) and LOOKS ABOUT - at the road ahead, out of
the side, at the people at the stop - holding each look for a while. Nobody of the story drives the bus then.
Cars (taxis), trams and train engines too: the driver seen side-on in the front window, leaning a little to the
wheel. TVTOON_CAB_DRIVER=0 = the quiet silhouette."""
import math
import os

DRIVERS = ("ramu_chowkidar", "haripada", "bhattacharya", "abhishek", "ojha")
LOOKS = (0.0, -0.55, 0.0, 0.5, 0.25, -0.3, 0.6, 0.0)     # head / body turn targets, held ~2.4 s each


def on():
    return os.environ.get("TVTOON_CAB_DRIVER", "1") != "0"


def look_at(t, seed=0):
    """a look held, then an eased turn to the next one"""
    hold = 2.4
    k = int(t / hold) + seed
    a, b = LOOKS[k % len(LOOKS)], LOOKS[(k + 1) % len(LOOKS)]
    u = (t % hold) / hold
    if u < 0.72:
        return a
    v = (u - 0.72) / 0.28
    return a + (b - a) * v * v * (3 - 2 * v)


def attach(scene):
    if not on():
        return
    from tvtoon import animator as AN, characters as CH, puppet as PP
    cast = set(scene.perf)
    for v in scene.vehicles.values():
        if v.kind not in ("bus", "car", "tram", "train"):
            continue
        cid = next((d for d in DRIVERS if d not in cast), DRIVERS[0])
        try:
            pp = PP.make(CH.get(cid))
            pf = AN.Perf(cid + "__cab_" + v.id, pp, 0.0)
            pf.scale = 1.0
            pf.scene = scene
        except Exception:
            continue
        v.cab_hook = _hook(scene, v, pp, pf, sum(map(ord, v.id)) % 5)


class _Cab:
    """the scene as the driver's animator sees it: he rides nothing, speaks never"""

    def __init__(self, scene):
        self._s = scene

    def __getattr__(self, k):
        return getattr(self._s, k)

    def riding(self, cid, t):
        return None


def gaze(v, t, mode, seed=0):
    """(owner, 15 Dec 2026 20:29: "samner dik e takiye forward posture e. Se majhe majhe side diye takai bus darale")
    the driver looks ahead along the road; only now and then a short glance to the side - more often while the
    vehicle stands (at a stop), rarely while it runs. -> (head turn, body turn)"""
    # (owner, 20:35: "gari ta je dik e jachhe driver sei dik e bose chalabe") he faces the way the vehicle goes: the
    # drawing is mirrored with the vehicle's direction, so +turn is always its front
    ahead = 0.42 if mode == "front" else 0.85
    side = (0.0 if (int(t / 5.0) + seed) % 2 else 0.85) if mode == "front" else 0.2
    try:
        moving = abs(v.speed(t)) > 25
    except Exception:
        moving = False
    period, dur = (9.0, 1.3) if moving else (4.5, 2.0)
    u = (t + seed * 1.7) % period
    w = 0.0
    if u < dur:
        w = min(1.0, u / 0.35, (dur - u) / 0.35)
        w = w * w * (3 - 2 * w)
    head = ahead + (side - ahead) * w
    return head, ahead + (side - ahead) * w * 0.25


def _hook(scene, v, pp, pf, seed):
    prox = _Cab(scene)
    from tvtoon import animator as AN

    def hook(ctx, rect, u, t, mode="front"):
        try:
            st, _x = pf.state(t, prox)
        except Exception:
            return False
        st = dict(st)
        st["rot"] = dict(st.get("rot", {}))
        head, body = gaze(v, t, mode, seed)
        st["turn"] = body
        st["head_turn"] = head
        st["side"] = False
        st.pop("walk", None)
        st["rot"]["spine"] = st["rot"].get("spine", 0.0) + (0.10 if mode == "side" else 0.0)   # leaning to the wheel
        # both hands on the steering wheel in front of the chest
        st["ik_arms"] = {"a": (0.34, 0.62, 90, "fist", 1.0), "b": (0.34, 0.62, 90, "fist", 1.0)}
        st["hands"] = {"a": "fist", "b": "fist"}
        x, y, w, h = rect
        ctx.save()
        ctx.new_path()
        ctx.rectangle(x, y, w, h)
        ctx.clip()
        k_ = 1.08 if mode == "front" else 1.0
        sc = k_ * u / pp.P["H"]                           # (the windshield is the near end: a little bigger)
        cx = x + w * (0.4 if mode == "front" else 0.42)
        feet = y + h * 0.30 + pp.P["H"] * sc * 0.97       # seated: the head in the upper part of the glass
        try:
            pp.draw(ctx, st, cx, feet, sc, 1.0, solver=lambda pp_, st_, W_, x_, y_, s_: AN.solve_legs(pp_, st_, W_, x_, y_, s_))
        except Exception:
            ctx.restore()
            return False
        T = pp.P["torso"] * sc                            # the steering wheel (its rim seen at an angle)
        wy = feet - pp.P["H"] * sc * 0.97 + pp.P["head_h"] * sc * 1.0 + T * 0.62
        ctx.new_path()
        if mode == "front":
            ctx.save()
            ctx.translate(cx, wy + T * 0.1)
            ctx.scale(pp.P["shoulder"] * sc * 0.85, T * 0.13)
            ctx.arc(0, 0, 1, 0, 2 * math.pi)
            ctx.restore()
        else:
            ctx.save()
            ctx.translate(cx + pp.P["shoulder"] * sc * 0.75, wy + T * 0.05)
            ctx.scale(T * 0.06, T * 0.3)
            ctx.arc(0, 0, 1, 0, 2 * math.pi)
            ctx.restore()
        ctx.set_line_width(max(2.0, T * 0.05))
        ctx.set_source_rgb(0.12, 0.12, 0.13)
        ctx.stroke()
        ctx.restore()
        return True
    return hook
