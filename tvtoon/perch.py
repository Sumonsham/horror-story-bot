"""A BIRD ON THE BRANCH (owner, 14 Dec 2026: "Pakhi giye daal e bosche na" - Mithu the parrot was meant to fly up and
hang from a branch; he floated in a pale sky, cut off at the top of the picture).

  * the story's words put a bird on a branch: "মিঠু ডালে বসল / গাছে উঠল / ডালে ঝুলে দোল খাচ্ছে", "the parrot sat on a
    branch", the bird's own "আমি ডালে ..." -> it flies up (wings flapping) to a branch of a tree drawn beside it and
    sits there, or HANGS upside down from it and swings ("ঝুল", "দোল", "hang", "swing");
  * "ডাল থেকে নেমে এল / নামল", "came down" -> it flies down to the ground again;
  * a bird's take-off in a place on the ground no longer flies out of the top of the picture: it goes up into the tree;
  * the tree is ours (a vector trunk, a crown and the branch, swaying in the scene's wind, drawn behind the people),
    so the branch is always really there, where the bird sits;
  * the camera frames the bird where it is (scene.gy_eff / reach), so it is never cut by the top of the picture.

TVTOON_PERCH=0 turns it off."""
import math
import os
import re

from tvtoon import geom as G

BIRDS = ("crow", "parrot", "sparrow", "owl", "peacock")
RISE = 0.9          # seconds of flight up to the branch (or down from it)
FLIP = 0.5          # seconds to swing round under the branch

BRANCH = r"(ডালে|ডালের|ডালটা|ডালটায়|ডালটির|ডালগুলো|গাছে|গাছের ওপর|গাছের উপর|গাছের মাথায়|মগডাল|শাখায়|डाल|डाली|पेड़ पर|" \
         r"branch|bough|twig|perch|up the tree|in the tree|on the tree|into the tree)"
UP = r"(বস|উঠ|ঝুল|দোল|উড়ে গিয়ে|উড়ে গেল|উড়ে বস|লাফিয়ে|চড়|আটকে আছ|আটকে পড়|बैठ|लटक|झूल|चढ़|sat|sits|sitting|perch|" \
     r"hang|hung|swing|dangl|flew up|landed on|climb)"
HANG = re.compile(r"(ঝুল|দোল|লটক|लटक|झूल|hang|hung|swing|swinging|dangl|upside)", re.I)
DOWN = re.compile(r"((ডাল|গাছ)[^।.!?]{0,30}(নেমে|নামল|নামলো|নামলেন|নামলাম|পড়ল|পড়ে গেল)|নামিয়ে (আনল|আনলেন|আনলো|দিল|দিলেন)|"
                  r"উড়ে নামল|নেমে এল|নেমে এলো|নেমে আসে|came down|flew down|hopped down|got down|climbed down|"
                  r"(पेड़|डाल)[^।.!?]{0,30}(उतर|नीचे))", re.I)
ME = re.compile(r"(আমি |আমাকে|আমার পা|আমার ডানা|\bi\b|\bme\b|\bmy (wing|feet|claw)|मैं )", re.I)
REQUEST = re.compile(r"(নামাও|নামান|নামিয়ে দাও|নামিয়ে আনছি|নামাচ্ছি|নামাব|get me down|bring me down|help me down)", re.I)


def on():
    return os.environ.get("TVTOON_PERCH", "1") != "0"


def is_bird(spec):
    return str(((spec or {}).get("animal") or {}).get("species", "")) in BIRDS


def cue(text, bird_named, bird_speaks):
    """'sit' / 'hang' / 'down' / None for one line about a bird (named in it, or speaking about itself)"""
    if not on():
        return None
    t = str(text or "")
    if not (bird_named or (bird_speaks and ME.search(t))):
        return None
    if DOWN.search(t) and not REQUEST.search(t):
        return "down"
    if re.search(BRANCH, t, re.I) and (re.search(UP, t, re.I) or HANG.search(t)):
        return "hang" if HANG.search(t) else "sit"
    return None


def plan(lines, subs, names, ids, who_in, spec_of):
    """[{'who', 'at', 'mode'}] for a part: lines (dicts with speaker / text / en / action), subs [(start, len, nar, tx)],
    names {speaker lower -> actor}, who_in(text) -> actors named, spec_of(actor) -> character spec"""
    out = []
    if not on():
        return out
    for k, ln in enumerate(lines):
        if k >= len(subs):
            break
        st, du = subs[k][0], subs[k][1]
        text = " ".join(str(ln.get(x, "")) for x in ("text", "en", "action"))
        sp = names.get(str(ln.get("speaker", "")).lower())
        named = [a for a in who_in(text) if a in ids]
        for a in [x for x in ids if _bird(spec_of, x)]:
            m = cue(text, a in named, a == sp)
            if m:
                out.append({"who": a, "at": round(st + (0.35 if m != "down" else du * 0.5), 2), "mode": m})
    return out


def _bird(spec_of, a):
    try:
        return is_bird(spec_of(a))
    except Exception:
        return False


def _ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


# ------------------------------------------------------------------------------------------------ the bird's state
def setup(scene):
    """after the scene's plan: the perch events -> pf.perch_ev; a bird's take-off on the ground -> up into the tree;
    the tree for each perched bird"""
    scene.trees = []
    if not on():
        return
    evs = {}
    for e in scene.spec.get("perch") or []:
        if e.get("who") in scene.perf:
            evs.setdefault(e["who"], []).append((float(e.get("at", 0.0)), str(e.get("mode", "sit"))))
    for c in scene.order:
        pf = scene.perf[c]
        if not is_bird(pf.pp.spec):
            continue
        if not getattr(scene, "sky", False):
            keep = []
            for a0, a1, kind in list(getattr(pf, "acts", []) or []):
                if kind in ("takeoff", "cruise"):            # (a parrot never leaves the top of the picture any more)
                    evs.setdefault(c, []).append((a0, "sit"))
                elif kind == "land":
                    evs.setdefault(c, []).append((a0, "down"))
                else:
                    keep.append((a0, a1, kind))
            if hasattr(pf, "acts"):
                pf.acts = keep
    adult = max([scene.height(c) for c in scene.order if not (scene.puppets[c].spec.get("animal"))] or [560.0])
    for c, ev in evs.items():
        ev.sort()
        clean, up = [], False
        for te, m in ev:                                     # (no 'down' while on the ground, no second climb)
            if m == "down" and not up:
                continue
            if m == "sit" and up and clean and clean[-1][1] in ("sit", "hang"):
                continue
            clean.append((te, m))
            up = m != "down"
        if not clean:
            continue
        pf = scene.perf[c]
        pf.perch_ev = clean
        pf.perch_h = 0.98 * adult
        px = pf.x_at(clean[0][0])
        others = [scene.perf[o].x_at(clean[0][0]) for o in scene.order if o != c]
        near = min(others, key=lambda o: abs(o - px)) if others else px - 1
        side = 1.0 if near <= px else -1.0                   # the trunk stands on the side away from the people
        pf.perch_x = px
        scene.trees.append({"who": c, "x": px + side * 0.42 * adult, "px": px, "by": None, "adult": adult,
                            "side": side, "seed": len(c) * 7 + int(px) % 13})


def state(pf, t):
    """(lift, flying, flip 0..1) of a bird at time t"""
    ev = getattr(pf, "perch_ev", None)
    if not ev:
        return 0.0, False, 0.0
    H = pf.perch_h
    level, flip, flying = 0.0, 0.0, False
    for i, (te, m) in enumerate(ev):
        if te > t:
            break
        start = level
        target = 0.0 if m == "down" else H
        nxt = ev[i + 1][0] if i + 1 < len(ev) else 1e9
        if abs(target - start) > 1.0:
            u = (min(t, nxt) - te) / RISE
            level = start + (target - start) * _ease(u)
            flying = u < 1.0 and t < nxt
            if m == "down":
                flip = 0.0
            elif m == "hang":
                flip = _ease((min(t, nxt) - te - RISE) / FLIP)
            else:
                flip = 0.0
        else:
            level = target
            if m == "hang":
                flip = max(flip, _ease((min(t, nxt) - te) / FLIP))
            elif m == "sit":
                flip = 0.0
    return level, flying, flip


def lift(pf, t):
    return state(pf, t)[0]


def apply(pf, st, t, P):
    """lay the perch over the frame's state: float_y, the wings, upside down under the branch"""
    if not getattr(pf, "perch_ev", None):
        return
    lv, fly, flip = state(pf, t)
    if lv <= 0.5 and not fly:
        return
    st["float_y"] = st.get("float_y", 0.0) + lv
    st.pop("walk", None)
    if fly:
        st["perch_fly"] = True
    if flip > 0.0:
        sw = 0.32 * math.sin(2 * math.pi * t / 1.7) * flip       # it swings from its feet
        st["perch_rot"] = math.pi * flip + sw
        st.setdefault("face", {})["wide"] = 1.0


# ------------------------------------------------------------------------------------------------ the tree
def _scallop(ctx, cx, cy, rx, ry, n, seed, wob=0.16):
    """a leafy cluster: a round outline made of small bumps"""
    pts = []
    for k in range(n):
        a = 2 * math.pi * k / n
        r = 1.0 + wob * math.sin(seed * 1.7 + k * 2.3)
        pts.append((cx + math.cos(a) * rx * r, cy + math.sin(a) * ry * r))
    ctx.new_path()
    for k in range(n):
        x0, y0 = pts[k]
        x1, y1 = pts[(k + 1) % n]
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        ox, oy = mx - cx, my - cy
        L = math.hypot(ox, oy) or 1.0
        bump = 0.42 * math.hypot(x1 - x0, y1 - y0)
        if k == 0:
            ctx.move_to(x0, y0)
        ctx.curve_to(x0 + ox / L * bump, y0 + oy / L * bump, x1 + ox / L * bump, y1 + oy / L * bump, x1, y1)
    ctx.close_path()


def _limb(ctx, pts, w0, w1, col, line, lw):
    """a tapered branch along a polyline"""
    n = len(pts)
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        x0, y0 = pts[max(0, i - 1)]
        x1, y1 = pts[min(n - 1, i + 1)]
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) or 1.0
        w = w0 + (w1 - w0) * i / max(1, n - 1)
        left.append((x - dy / L * w, y + dx / L * w))
        right.append((x + dy / L * w, y - dx / L * w))
    ctx.new_path()
    ctx.move_to(*left[0])
    for p in left[1:]:
        ctx.line_to(*p)
    for p in right[::-1]:
        ctx.line_to(*p)
    ctx.close_path()
    ctx.set_source_rgb(*col)
    ctx.fill_preserve()
    ctx.set_source_rgb(*line)
    ctx.set_line_width(lw)
    ctx.stroke()


def _curve(p0, p1, bend, n=8):
    out = []
    mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy) or 1.0
    cx_, cy_ = mx - dy / L * bend, my + dx / L * bend
    for i in range(n + 1):
        u = i / n
        out.append(((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * cx_ + u * u * p1[0],
                    (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * cy_ + u * u * p1[1]))
    return out


def draw_tree(ctx, tr, gy, t, wind=0.5, night=False):
    """a tree beside the bird: a tapering trunk with a root flare, limbs up into a leafy crown of many lit clusters,
    and the long branch the bird sits on (tapering, with twigs and leaves at its tip)"""
    import cairo
    A = tr["adult"]
    x, px, side = tr["x"], tr["px"], tr["side"]
    by = gy - 0.98 * A                                           # the branch the bird sits on
    w_ = 0.6 + max(0.0, wind)
    sway = w_ * 0.012 * A * math.sin(t * 1.25 + tr["seed"])
    if not night:
        bark, bark_d, line = G.rgb("#8a6038"), G.rgb("#553620"), G.rgb("#3a2414")
        greens = [G.rgb(c) for c in ("#2c6a30", "#3a8236", "#4c9a40", "#62b04c")]
        gline = G.rgb("#1f4a22")
    else:
        bark, bark_d, line = G.rgb("#4a3a2e"), G.rgb("#2c2219"), G.rgb("#181210")
        greens = [G.rgb(c) for c in ("#17301f", "#1f3e27", "#284d30", "#315c39")]
        gline = G.rgb("#0e1d12")
    lw = max(1.6, A * 0.0045)
    tw = A * 0.07
    top = by - 0.34 * A
    ctx.save()
    # the crown's back clusters (darker) first, behind the trunk's top
    cx, cy = x + sway, top - 0.16 * A
    R = 0.40 * A
    back = [(-0.85, 0.15, 0.55), (0.85, 0.15, 0.55), (-0.4, -0.55, 0.58), (0.45, -0.6, 0.55), (0.0, -0.15, 0.7)]
    for j, (dx, dy, r) in enumerate(back):
        _scallop(ctx, cx + dx * R, cy + dy * R, r * R, r * R * 0.85, 9, tr["seed"] + j)
        ctx.set_source_rgb(*greens[0])
        ctx.fill_preserve()
        ctx.set_source_rgb(*gline)
        ctx.set_line_width(lw)
        ctx.stroke()
    # the trunk with a root flare
    ctx.new_path()
    ctx.move_to(x - tw * 1.9, gy + 4)
    ctx.curve_to(x - tw * 1.05, gy - 0.05 * A, x - tw * 1.0, gy - 0.3 * A, x - tw * 0.8 + sway * 0.3, by)
    ctx.curve_to(x - tw * 0.7 + sway * 0.5, by - 0.15 * A, x - tw * 0.55 + sway, top + 0.05 * A, x - tw * 0.45 + sway, top)
    ctx.line_to(x + tw * 0.45 + sway, top)
    ctx.curve_to(x + tw * 0.55 + sway, top + 0.05 * A, x + tw * 0.7 + sway * 0.5, by - 0.15 * A, x + tw * 0.8 + sway * 0.3, by)
    ctx.curve_to(x + tw * 1.0, gy - 0.3 * A, x + tw * 1.05, gy - 0.05 * A, x + tw * 1.9, gy + 4)
    ctx.close_path()
    g = cairo.LinearGradient(x - tw, 0, x + tw, 0)
    lit = -1.0                                                   # (the light from the left)
    g.add_color_stop_rgb(0, *(bark if lit < 0 else bark_d))
    g.add_color_stop_rgb(0.45, *bark)
    g.add_color_stop_rgb(1, *bark_d)
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgb(*line)
    ctx.set_line_width(lw * 1.2)
    ctx.stroke()
    for k in range(4):                                           # bark grooves
        yy = gy - (0.10 + 0.17 * k) * A
        xx = x + tw * (0.35 if k % 2 else -0.3)
        G.line(ctx, [(xx, yy), (xx + tw * 0.08, yy - 0.06 * A), (xx - tw * 0.05, yy - 0.12 * A)], lw * 0.7, bark_d)
    # limbs up into the crown
    for dx_, dy_ in ((-0.55, -0.45), (0.6, -0.4), (0.05, -0.7)):
        _limb(ctx, _curve((x + sway, top + 0.02 * A), (cx + dx_ * R, cy + dy_ * R), 0.05 * A * (1 if dx_ > 0 else -1)),
              tw * 0.42, tw * 0.12, bark, line, lw)
    # the branch out to the bird: tapering, a soft arc, sagging a little under it
    tip = px - side * 0.16 * A
    sag = A * 0.02 + 0.004 * A * math.sin(t * 2.1)
    path = _curve((x + sway * 0.4, by + 0.02 * A), (tip, by + sag), -side * 0.05 * A, n=10)
    _limb(ctx, path, A * 0.034, A * 0.011, bark, line, lw)
    tw_pts = _curve(path[6], (path[6][0] - side * 0.05 * A + (tip - path[6][0]) * 0.5, by - 0.13 * A), side * 0.02 * A, n=5)
    _limb(ctx, tw_pts, A * 0.012, A * 0.005, bark, line, lw * 0.8)   # a twig up from the branch
    for i in range(9):                                           # leaves along the end of the branch and the twig
        u = 0.62 + 0.045 * i
        bx_ = path[0][0] + (tip - path[0][0]) * min(1.05, u)
        by_ = by + sag * u + (-1 if i % 2 else 1) * A * 0.012
        _leaf(ctx, bx_, by_, A * 0.045, (-1.1 if i % 2 else 1.0) * (1 if side < 0 else -1) + 0.2 * math.sin(t * 2.6 + i),
              greens[1 + i % 3], gline, lw * 0.6)
    for i in range(4):
        px_, py_ = tw_pts[-1]
        _leaf(ctx, px_, py_, A * 0.045, -1.6 + i * 0.9 + 0.2 * math.sin(t * 2.2 + i), greens[2 + i % 2], gline, lw * 0.6)
    # the crown's front clusters, lit from above-left
    front = [(-0.7, -0.05, 0.50), (0.7, -0.05, 0.50), (-0.3, -0.42, 0.50), (0.32, -0.45, 0.48), (0.0, 0.05, 0.50),
             (-0.05, -0.78, 0.42), (-1.0, -0.35, 0.36), (1.0, -0.38, 0.36)]
    for j, (dx, dy, r) in enumerate(front):
        bxx = cx + dx * R + 0.010 * A * w_ * math.sin(t * 1.6 + j)
        byy = cy + dy * R
        _scallop(ctx, bxx, byy, r * R, r * R * 0.86, 10, tr["seed"] * 3 + j)
        gg = cairo.RadialGradient(bxx - r * R * 0.35, byy - r * R * 0.45, r * R * 0.1, bxx, byy, r * R * 1.1)
        gg.add_color_stop_rgb(0, *greens[3])
        gg.add_color_stop_rgb(0.55, *greens[2])
        gg.add_color_stop_rgb(1, *greens[1])
        ctx.set_source(gg)
        ctx.fill_preserve()
        ctx.set_source_rgb(*gline)
        ctx.set_line_width(lw)
        ctx.stroke()
        for k in range(3):                                       # little leaf strokes on each cluster
            a = j * 1.3 + k * 2.0
            lx, ly = bxx + math.cos(a) * r * R * 0.45, byy + math.sin(a) * r * R * 0.35
            G.line(ctx, [(lx - r * R * 0.10, ly), (lx, ly - r * R * 0.06), (lx + r * R * 0.10, ly)], lw * 0.7, greens[0])
    ctx.restore()
    tr["by"] = by


def _leaf(ctx, x, y, s, ang, col, line, lw):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(ang)
    ctx.new_path()
    ctx.move_to(0, 0)
    ctx.curve_to(s * 0.4, -s * 0.45, s * 1.1, -s * 0.35, s * 1.4, 0)
    ctx.curve_to(s * 1.1, s * 0.35, s * 0.4, s * 0.45, 0, 0)
    ctx.close_path()
    ctx.set_source_rgb(*col)
    ctx.fill_preserve()
    ctx.set_source_rgb(*line)
    ctx.set_line_width(lw)
    ctx.stroke()
    G.line(ctx, [(s * 0.1, 0), (s * 1.2, 0)], lw * 0.6, line)
    ctx.restore()


def look_up(pf, st, t, scene, x):
    """the others look up at a bird on its branch (eyes up and toward it) while it is up there"""
    if not on() or getattr(pf, "perch_ev", None) is not None and getattr(pf, "perch_ev"):
        return
    for b in getattr(scene, "trees", None) or []:
        bp = scene.perf.get(b["who"])
        if bp is None or bp is pf:
            continue
        lv = lift(bp, t)
        if lv < 0.5 * getattr(bp, "perch_h", 1.0):
            continue
        d = 1.0 if b["px"] >= x else -1.0
        fc = st.setdefault("face", {})
        fc["look"] = (0.75 * d, -0.85)
        return
