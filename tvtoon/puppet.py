import os
"""the layered vector puppet: builds every part of a character from its identity spec and draws a pose.

Drawing = groups in z order. Inside a group the outlines of all parts are stroked first and the fills drawn after,
so the parts of one limb (upper arm, forearm, hand / thigh, shin, foot) join WITHOUT seams or gaps, while separate
groups (an arm in front of the body) keep their outline. Facial features are separate layers on the head."""
import math
import random

import cairo

from tvtoon import geom as G
from tvtoon import rig as R

LINE = (0.16, 0.10, 0.08)

# (owner, 18 Dec 2026, the reference cartoon: "character gulo ... reference video er moto") REF INK: the reference's
# characters are hand-drawn with a BOLD outline, cloth that shows hand-made marks (soft blotches of a deeper / lighter
# tone of the cloth, a few short fold strokes) and hair strokes on a grown man's forearms. The marks are fixed to the
# part (seeded by the character + part, drawn in the part's own space) so they move with it and never flicker.
# TVTOON_REF_INK=0 = before.
REF_INK = os.getenv("TVTOON_REF_INK", "1") != "0"
GHOST_SCARY = os.getenv("TVTOON_GHOST_SCARY", "1") != "0"   # (18 Dec 2026) the reference's ghost face, no blood
CLOTH_KEYS = ("kurta", "shirt", "lungi", "dhoti", "saree", "blouse", "vest", "ganji", "shawl", "gamchha", "pant", "trouser",
              "skirt", "frock", "salwar", "kameez", "punjabi", "coat", "jacket", "robe", "cloth", "lower", "upper", "top")
_INK_CACHE = {}


def _ink_marks(ctx, p, base, C, spec, lw):
    key = str(base).lower()
    cloth = any(k in key for k in CLOTH_KEYS)
    arm_hair = key == "skin" and p.bone.startswith("farm") and spec.get("gender", "male") == "male" \
        and float(spec.get("age") or 30) >= 18 and not spec.get("animal")
    if not (cloth or arm_hair):
        return
    ctx.save()
    p.sil(ctx, C)
    x0, y0, x1, y1 = ctx.path_extents()
    ctx.clip()
    w, h = x1 - x0, y1 - y0
    if w <= 1 or h <= 1:
        ctx.restore()
        return
    import random as _r
    rng = _r.Random(int(__import__("hashlib").md5(f"{spec.get('name_en') or spec.get('name_bn') or ''}|{p.bone}|{key}"
                                                 .encode()).hexdigest()[:8], 16))   # the same marks in every process
    col = C.col.get(base, (0.5, 0.5, 0.5))
    if cloth:
        # (owner, 19 Dec 2026: the round blotches read as stains / dirt on the clothes) no blotches unless asked -
        # only a few soft fold strokes (TVTOON_CLOTH_BLOTCH=1 = the blotches back)
        for i in range(max(3, int(w * h / max(1.0, (lw * 26) ** 2))) if os.getenv("TVTOON_CLOTH_BLOTCH", "0") == "1" else 0):
            cx, cy = x0 + rng.random() * w, y0 + rng.random() * h
            r = lw * rng.uniform(2.5, 6.0)
            k = rng.choice((0.72, 0.78, 1.15))
            ctx.new_path()
            ctx.save()
            ctx.translate(cx, cy)
            ctx.rotate(rng.uniform(0, 3.14))
            ctx.scale(1.0, rng.uniform(0.45, 0.8))
            ctx.arc(0, 0, r, 0, 6.2832)
            ctx.restore()
            ctx.set_source_rgba(*G.shade(col, k), 0.7)
            ctx.fill()
        ctx.set_source_rgba(*G.shade(col, 0.70), 0.55)      # a few short, soft fold strokes
        ctx.set_line_width(lw * 0.55)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for i in range(max(2, int(h / (lw * 22)))):
            cx, cy = x0 + rng.uniform(0.15, 0.85) * w, y0 + rng.uniform(0.15, 0.9) * h
            L = lw * rng.uniform(3, 7)
            a = rng.uniform(-0.6, 0.6) + 1.57
            ctx.move_to(cx, cy)
            ctx.curve_to(cx + L * 0.3, cy + L * 0.3, cx + L * 0.2 * __import__("math").cos(a), cy + L * 0.7, cx + L * 0.1,
                         cy + L)
            ctx.stroke()
    else:                                                   # a grown man's forearm hair: short dark strokes
        ctx.set_source_rgba(0.12, 0.08, 0.06, 0.55)
        ctx.set_line_width(lw * 0.32)
        for i in range(int(h / (lw * 3.2))):
            cx, cy = x0 + rng.uniform(0.2, 0.8) * w, y0 + rng.uniform(0.1, 0.85) * h
            ctx.move_to(cx, cy)
            ctx.line_to(cx + lw * rng.uniform(-0.8, 0.8), cy + lw * rng.uniform(1.0, 1.8))
            ctx.stroke()
    ctx.restore()


# ----------------------------------------------------------------------------------------------- proportions
# 5 Dec 2026 (owner: "many tell me the characters are below average - kindly fix"): STYLE V3 - a bigger head with
# bigger, livelier eyes (two catch-lights), smaller hands, a sturdier neck, a cleaner thinner line inside and a bold
# outer silhouette, a two-tone cel shadow on every part. TVTOON_STYLE_V3=0 = the look before.
STYLE_V3 = os.getenv("TVTOON_STYLE_V3", "1") != "0"

# (owner, 14 Dec 2026: "victor character ... aro morden r aro realistic") thinner modern lines, no sack bellies,
# a deeper lit relief (shade3d) - TVTOON_STYLE_V4=0 = the 5 Dec look
STYLE_V4 = os.getenv("TVTOON_STYLE_V4", "1") != "0"
# (owner, 14 Dec 2026: a Bengali horror-cartoon video as the model - "dutor jonnoi") REAL FACES: smaller natural
# eyes with a lid crease, a modelled nose (bridge + nostrils), thicker brows, stubble and smile lines on grown men,
# no pink cheeks on men; village dress: sleeveless vest, gamchha on the head / round the waist, a checked lungi
# (TVTOON_REAL_FACE=0 = the cartoon faces)
REAL_FACE = os.getenv("TVTOON_REAL_FACE", "1") != "0"
# (owner, 15 Dec 2026 10:29: "chul, dari, goph, dress, chok, kotha bola mukh, daat sob gulo aro realistic, prominent r
# modern hobe") FACE V5: hair drawn with strands + a sheen band, moustache / beard with hair texture and a soft
# shade, eyes with a limbal ring, a lighter inner iris and the upper lid's shadow on the eye white, fine lashes, a
# talking mouth with real lips (upper / lower lip colour, a lip highlight), a row of upper teeth that follows the lip
# with tooth gaps, lower teeth on wide sounds, a shaded tongue with its groove; clothes with a soft cloth shading,
# stitched seams and buttons that catch the light. TVTOON_FACE_V5=0 = before.
FACE_V5 = os.getenv("TVTOON_FACE_V5", "1") != "0"
# (owner, 15 Dec 2026 19:48, the Hindi-kahani reference video: "character er dress er unnoti korun") DRESS V6: a kurta
# with a round band collar, a buttoned placket and side slits; rolled sleeve cuffs; a saree whose pallu covers the
# chest (no bare midriff), with a printed dot pattern, a border on both pallu edges and fanned front pleats, a bordered
# blouse sleeve; new accessories: a gamchha over one shoulder, a sleeveless Nehru vest, patches on worn clothes.
# TVTOON_DRESS_V6=0 = the dress before.
DRESS_V6 = os.getenv("TVTOON_DRESS_V6", "1") != "0"
# (owner, 15 Dec 2026 18:41, the Rigby2D reference) RIG V2: no shadow on bare arms (a shadow split between two parts
# shows the joint when they turn - the owner's rigging course says the same) and the hand can be driven by IK to a
# point in the world (a kettle's handle). ON since 15 Dec 2026 20:00 (owner: "sob chalu korun"), TVTOON_RIG_V2=0 = before.
RIG_V2 = os.getenv("TVTOON_RIG_V2", "1") != "0"


def _lift(col, k):
    return tuple(min(1.0, c + (1.0 - c) * k) for c in col)


HAIR_V6 = os.environ.get("TVTOON_HAIR_V6", "1") != "0"   # (owner, 19 Dec 2026: "prottek ta chul jeno bojha jai, haoa te ure")


def _lock(ctx, p0, pc, p1, w, col):
    """a tapered lock of hair: width w at p0, a point at p1, curved through pc"""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * w, dx / ln * w
    ctx.new_path()
    ctx.move_to(p0[0] + nx, p0[1] + ny)
    ctx.curve_to(pc[0] + nx * 0.7, pc[1] + ny * 0.7, pc[0] + nx * 0.3, pc[1] + ny * 0.3, p1[0], p1[1])
    ctx.curve_to(pc[0] - nx * 0.3, pc[1] - ny * 0.3, pc[0] - nx * 0.7, pc[1] - ny * 0.7, p0[0] - nx, p0[1] - ny)
    ctx.close_path()
    ctx.set_source_rgb(*col)
    ctx.fill()


HAIR_V7 = os.environ.get("TVTOON_HAIR_V7", "1") != "0"   # (owner, 19 Dec 2026: "baje ... choto chele") designed locks


def _bez(p0, p1, p2, p3, u):
    a = 1 - u
    return (a * a * a * p0[0] + 3 * a * a * u * p1[0] + 3 * a * u * u * p2[0] + u * u * u * p3[0],
            a * a * a * p0[1] + 3 * a * a * u * p1[1] + 3 * a * u * u * p2[1] + u * u * u * p3[1])


def _clump_poly(p0, p1, p2, p3, w, root=0.45, k=0.0, n=18):
    """the outline of a lock along a cubic: width w at its fullest, 'root' x w at p0, a soft point at p3;
    k shifts the band to one side (-1..1) for a shadow / highlight band"""
    pts, L, R = [_bez(p0, p1, p2, p3, i / n) for i in range(n + 1)], [], []
    for i, (x, y) in enumerate(pts):
        u = i / n
        a_ = pts[max(0, i - 1)]
        b_ = pts[min(n, i + 1)]
        dx, dy = b_[0] - a_[0], b_[1] - a_[1]
        dn = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / dn, dx / dn
        if root >= 0.9:                               # a real lock: full at the root, thinning to a soft point
            prof = 1.0 if u < 0.35 else max(0.0, 1.0 - ((u - 0.35) / 0.65) ** 1.6) ** 0.9
        else:
            prof = (root + (1 - root) * math.sin(math.pi * min(1.0, u / 0.55) * 0.5)) if u < 0.55 else \
                max(0.0, math.cos(math.pi * 0.5 * (u - 0.55) / 0.45)) ** 0.8
        hw_ = w * 0.5 * prof
        L.append((x + nx * hw_ * (1 + k), y + ny * hw_ * (1 + k)))
        R.append((x - nx * hw_ * (1 - k), y - ny * hw_ * (1 - k)))
    return L + R[::-1]


def _fill_poly(ctx, pts, rgba):
    ctx.new_path()
    G.smooth(ctx, pts, tension=0.3) if len(pts) < 8 else None
    if len(pts) >= 8:
        ctx.move_to(*pts[0])
        for q in pts[1:]:
            ctx.line_to(*q)
        ctx.close_path()
    ctx.set_source_rgba(*rgba)
    ctx.fill()


def _draw_lock(ctx, p0, p1, p2, p3, w, col, lw, light_band=False, light=None, root=1.0):
    """one designed lock of hair (pro 2D TV style): a dark under-lock that shows as the line between locks, the lock
    in its colour, a shade band on its under side, two fine flow lines and, on top locks, a highlight streak"""
    dark = G.shade(col, 0.5) if sum(col) > 0.5 else G.shade(col, 0.25)
    _fill_poly(ctx, _clump_poly(p0, p1, p2, p3, w * 1.12, root=root, k=0.18), (*dark, 1.0))
    _fill_poly(ctx, _clump_poly(p0, p1, p2, p3, w, root=root), (*col, 1.0))
    _fill_poly(ctx, _clump_poly(p0, p1, p2, p3, w * 0.42, root=root, k=1.15), (*G.shade(col, 0.78), 0.85))
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for off, a_ in ((-0.18, 0.35), (0.22, 0.28)):
        ctx.new_path()
        for i in range(3, 15):
            u = i / 18
            x, y = _bez(p0, p1, p2, p3, u)
            x2, y2 = _bez(p0, p1, p2, p3, min(1, u + 0.02))
            dx, dy = x2 - x, y2 - y
            dn = math.hypot(dx, dy) or 1.0
            q = (x - dy / dn * w * off, y + dx / dn * w * off)
            ctx.line_to(*q) if i > 3 else ctx.move_to(*q)
        ctx.set_source_rgba(*dark, a_)
        ctx.set_line_width(lw * 0.22)
        ctx.stroke()
    ctx.restore()
    if light_band and light is not None:              # the sheen: a short light streak along the lock
        q0, q3 = _bez(p0, p1, p2, p3, 0.18), _bez(p0, p1, p2, p3, 0.62)
        q1, q2 = _bez(p0, p1, p2, p3, 0.33), _bez(p0, p1, p2, p3, 0.48)
        _fill_poly(ctx, _clump_poly(q0, q1, q2, q3, w * 0.14, root=0.3, k=-1.6), (*light, 0.45 if sum(col) > 0.6 else 0.55))


def _wind_of(C):
    st = getattr(C, "st", None) or {}
    sw = st.get("hair", (0.0, 0.0))
    return float(st.get("t", 0.0)), float(st.get("wind", 0.0)), float(sw[0] if isinstance(sw, (tuple, list)) else 0.0)


def _hair_tex(sil, col, P, long_=False, style=None, crown_x=None):
    """strands + a sheen over a hair silhouette (head-bone coordinates), clipped to it; with HAIR_V6 every hair is a
    single fine line flowing from the crown to the hairline / ends, and loose hairs at the outer edge lift and
    flutter in the wind and with the head's swing"""
    hw, hh, lw = P["head_w"] / 2, P["head_h"], P["lw"]
    dark, light = G.shade(col, 0.55), _lift(col, 0.42 if sum(col) < 0.6 else 0.25)   # (19 Dec 2026) black hair shines too
    mid = _lift(col, 0.18 if sum(col) < 0.6 else 0.1)
    rng0 = random.Random(int(sum(col) * 1000) + int(hh))

    def paint_v6(ctx, C):
        tt, wind, swing = _wind_of(C)
        t = C.turn * hw * 0.1
        ctx.save()
        sil(ctx, C)
        flat = ctx.copy_path_flat()
        pts = [q[1] for q in flat if q[0] in (cairo.PATH_MOVE_TO, cairo.PATH_LINE_TO)]
        if len(pts) < 6:
            ctx.restore()
            return
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        crown = (t + hw * 0.22 + C.turn * hw * 0.2, y0 + (y1 - y0) * 0.10)   # the parting / crown the hair grows from
        # the boundary, evenly resampled
        seg = [0.0]
        for a_, b_ in zip(pts, pts[1:] + pts[:1]):
            seg.append(seg[-1] + math.hypot(b_[0] - a_[0], b_[1] - a_[1]))
        L_ = seg[-1] or 1.0

        def at(u):
            d = (u % 1.0) * L_
            for k in range(len(pts)):
                if seg[k + 1] >= d:
                    a_, b_ = pts[k], pts[(k + 1) % len(pts)]
                    f_ = (d - seg[k]) / max(1e-6, seg[k + 1] - seg[k])
                    return a_[0] + (b_[0] - a_[0]) * f_, a_[1] + (b_[1] - a_[1]) * f_
            return pts[0]
        ctx.clip()
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        rng = random.Random(rng0.random())
        n = 150 if not long_ else 190
        for i in range(n):                              # single hairs, crown -> edge, each its own curve and tone
            u = (i + rng.random() * 0.8) / n
            bx, by = at(u)
            r0 = 0.12 + rng.random() * 0.40                # starts spread along the parting, not one star point
            sx_ = crown[0] + (bx - crown[0]) * r0
            sy_ = y0 + (y1 - y0) * 0.03 + (by - y0) * r0 * 0.55
            ex_, ey_ = crown[0] + (bx - crown[0]) * 1.04, crown[1] + (by - crown[1]) * 1.04
            dx, dy = ex_ - sx_, ey_ - sy_
            ln = math.hypot(dx, dy) or 1.0
            nx_, ny_ = -dy / ln, dx / ln
            bend = (rng.random() - 0.5) * ln * 0.22 + (swing * 0.35 + wind * 0.12 * math.sin(2 * math.pi * tt * 1.3 + i * 0.37)) * hw * 0.05
            c1 = (sx_ + dx * 0.35 + nx_ * bend, sy_ + dy * 0.35 + ny_ * bend)
            c2 = (sx_ + dx * 0.7 + nx_ * bend * 0.6, sy_ + dy * 0.7 + ny_ * bend * 0.6)
            ctx.new_path()
            ctx.move_to(sx_, sy_)
            ctx.curve_to(c1[0], c1[1], c2[0], c2[1], ex_, ey_)
            k_ = rng.random()
            c_ = dark if k_ < 0.45 else (mid if k_ < 0.8 else light)
            ctx.set_source_rgba(*c_, 0.55 if c_ is dark else (0.4 if c_ is mid else 0.32))
            ctx.set_line_width(lw * (0.22 + 0.16 * rng.random()))
            ctx.stroke()
        g = cairo.LinearGradient(0, y0, 0, y0 + (y1 - y0) * 0.45)   # the sheen: a band of light lines, not a smear
        g.add_color_stop_rgba(0.0, *light, 0.0)
        g.add_color_stop_rgba(0.5, *light, 0.22)
        g.add_color_stop_rgba(1.0, *light, 0.0)
        ctx.new_path()
        G.ellipse(ctx, t + hw * 0.15, y0 + (y1 - y0) * 0.22, hw * 0.8, (y1 - y0) * 0.09, -0.18)
        ctx.set_source(g)
        ctx.fill()
        ctx.restore()
        # (owner, 19 Dec 2026: "box er modhye na rekhe alada alada ... chitke ache") the hair's EDGE is made of locks:
        # tapered tufts that carry the hair's flow out past the shape (over the forehead, round the ears, at the
        # ends) - no smooth outlined helmet; the outer tips sway with the wind
        ctx.save()
        rng = random.Random(rng0.random() + 3)
        ne = 120 if not long_ else 150
        for i in range(ne):
            u = (i + rng.random() * 0.9) / ne
            bx, by = at(u)
            fx, fy = bx - crown[0], by - crown[1]
            fn = math.hypot(fx, fy) or 1.0
            fx, fy = fx / fn, fy / fn                     # out from the parting
            ax_, ay_ = at(u + 0.004)
            tx_, ty_ = ax_ - bx, ay_ - by
            tn_ = math.hypot(tx_, ty_) or 1.0
            tx_, ty_ = tx_ / tn_, ty_ / tn_
            if ty_ < 0 or (abs(ty_) < 0.2 and tx_ * fx < 0):
                tx_, ty_ = -tx_, -ty_                     # along the edge, the way hair falls
            fx, fy = fx * 0.3 + tx_ * 0.55, fy * 0.3 + ty_ * 0.55 + 0.45   # real hair lies down (gravity), not spiked
            fn = math.hypot(fx, fy) or 1.0
            fx, fy = fx / fn, fy / fn
            inner = ((bx - t) / (hw * 0.98)) ** 2 + ((by + hh * 0.56) / (hh * 0.58)) ** 2 < 1.0
            ln = hh * (0.022 + 0.03 * rng.random()) * (2.0 if long_ and not inner and by > -hh * 0.4 else 1.0) * (0.8 if inner else 1.0)
            wv = 0.0 if inner else ((0.2 + 0.6) * min(1.6, wind) * math.sin(2 * math.pi * tt * (1.2 + 0.6 * rng.random()) + i * 0.9)
                                   + swing * 0.7)
            bend = (rng.random() - 0.5) * 0.8 + wv * 0.6
            ex_, ey_ = bx + (fx + (-fy) * bend * 0.5) * ln, by + (fy + fx * bend * 0.5) * ln
            sx_, sy_ = bx - fx * ln * 1.2, by - fy * ln * 1.2
            wd = hh * (0.010 + 0.010 * rng.random())
            _lock(ctx, (sx_, sy_), (bx + (-fy) * bend * ln * 0.15, by + fx * bend * ln * 0.15), (ex_, ey_), wd,
                  col if rng.random() < 0.6 else G.shade(col, 0.8))
            ctx.new_path()                                # a fine dark line down the lock's side gives it its form
            ctx.move_to(sx_ + (-fy) * wd * 0.4, sy_ + fx * wd * 0.4)
            ctx.curve_to(bx, by, bx, by, ex_, ey_)
            ctx.set_source_rgba(*dark, 0.55)
            ctx.set_line_width(lw * 0.22)
            ctx.stroke()
        ctx.restore()
        # loose hairs over the outer edge (NOT clipped): they lift and flutter in the wind
        ctx.save()
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        rng = random.Random(rng0.random() + 7)
        cx_, cy_ = (x0 + x1) / 2, (y0 + y1) / 2
        nf = 30 if not long_ else 44
        for i in range(nf):
            u = (i + rng.random()) / nf
            bx, by = at(u)
            if by > cy_ + (y1 - y0) * (0.45 if long_ else 0.05):   # only the top / sides (not under the chin)
                continue
            if ((bx - t) / (hw * 0.98)) ** 2 + ((by + hh * 0.56) / (hh * 0.58)) ** 2 < 1.0:
                continue                                  # the hairline over the face: no loose hairs on the forehead
            ox, oy = bx - cx_, by - cy_
            on = math.hypot(ox, oy) or 1.0
            ox, oy = ox / on, oy / on                     # out of the hair
            ax, ay = at(u + 0.004)
            tx, ty = ax - bx, ay - by
            tn = math.hypot(tx, ty) or 1.0
            tx, ty = tx / tn, ty / tn                     # along the hair's edge
            if tx * (1 if ox >= 0 else -1) < 0:
                tx, ty = -tx, -ty                         # the hair lies down the way the edge falls (away from the top)
            ln = hh * (0.02 + 0.035 * rng.random()) * (1.4 if long_ else 1.0)
            fl = math.sin(2 * math.pi * tt * (1.4 + rng.random()) + i * 1.7)
            lift = (0.25 + 0.75) * min(1.6, wind) * (0.6 + 0.4 * fl) + swing * 0.6   # the wind lifts it off the head
            dx = tx * 0.75 + ox * (0.25 + 0.5 * lift) + wind * 0.25 * fl
            dy = ty * 0.75 + oy * (0.25 + 0.5 * lift)
            dn = math.hypot(dx, dy) or 1.0
            dx, dy = dx / dn, dy / dn
            sx_, sy_ = bx - ox * ln * 0.35, by - oy * ln * 0.35
            ex_, ey_ = bx + dx * ln, by + dy * ln
            curl = (0.35 + 0.3 * fl) * ln
            ctx.new_path()
            ctx.move_to(sx_, sy_)
            ctx.curve_to(bx + dx * ln * 0.3, by + dy * ln * 0.3, ex_ - dy * curl * 0.6 - dx * ln * 0.2, ey_ + dx * curl * 0.6 - dy * ln * 0.2,
                         ex_ - dy * curl, ey_ + dx * curl)
            ctx.set_source_rgba(*G.shade(col, 0.8), 0.6)
            ctx.set_line_width(lw * (0.25 + 0.12 * rng.random()))
            ctx.stroke()
        ctx.restore()

    def paint_v7(ctx, C):
        """(owner, 19 Dec 2026: "baje vabe ... choto chele baniyeche") hair the way a professional 2D series draws it:
        a mass built of ~24 designed LOCKS (not hundreds of random scratches) - each lock grows from the crown,
        curves with the hair's fall, ends in a soft point past the edge; locks overlap with a dark under-lock as the
        line between them, a shade band and two fine flow lines each; top locks carry a sheen streak; the outer
        tips bend in the wind"""
        tt, wind, swing = _wind_of(C)
        t = C.turn * hw * 0.1
        ctx.save()
        sil(ctx, C)
        flat = ctx.copy_path_flat()
        ctx.new_path()
        ctx.restore()
        pts = [q[1] for q in flat if q[0] in (cairo.PATH_MOVE_TO, cairo.PATH_LINE_TO)]
        if len(pts) < 6:
            return
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        crown = (t + hw * 0.18 + C.turn * hw * 0.2 if crown_x is None else crown_x, y0 + (y1 - y0) * 0.08)
        # (owner, 19 Dec 2026: "aro professional") the hair is COMBED by its style: a side parting sweeps every lock
        # away from the parting and down; long / tied hair falls from a centre parting; spiky / jata keep the crown
        combed = style in ("side_part", "crop", "tiki", "open_long", "braid_long", "pigtails", "bun_black", "bun_white")
        part_x = t + (hw * 0.42 if style in ("side_part", "crop", "tiki") else 0.0) + C.turn * hw * 0.25
        seg = [0.0]
        for a_, b_ in zip(pts, pts[1:] + pts[:1]):
            seg.append(seg[-1] + math.hypot(b_[0] - a_[0], b_[1] - a_[1]))
        L_ = seg[-1] or 1.0

        def at(u):
            d = (u % 1.0) * L_
            for k in range(len(pts)):
                if seg[k + 1] >= d:
                    a_, b_ = pts[k], pts[(k + 1) % len(pts)]
                    f_ = (d - seg[k]) / max(1e-6, seg[k + 1] - seg[k])
                    return a_[0] + (b_[0] - a_[0]) * f_, a_[1] + (b_[1] - a_[1]) * f_
            return pts[0]
        rng = random.Random(rng0.random())
        n = max(12, min(26, int(L_ / (hh * 0.10))))
        locks = []
        for i in range(n):
            u = (i + 0.5 + (rng.random() - 0.5) * 0.3) / n
            bx, by = at(u)
            inner = ((bx - t) / (hw * 0.98)) ** 2 + ((by + hh * 0.56) / (hh * 0.58)) ** 2 < 1.0
            if by < y0 + (y1 - y0) * 0.12 and not inner:
                continue                                  # the crown itself is covered by the locks round it
            if combed:                                   # from the parting line, not one crown point
                root = (part_x, min(by - hh * 0.05, y0 + (y1 - y0) * (0.05 + 0.2 * rng.random())))
            else:
                root = crown
            dx, dy = bx - root[0], by - root[1]
            dn = math.hypot(dx, dy) or 1.0
            ux, uy = dx / dn, dy / dn
            tip = hh * (0.04 if inner else 0.09) * (1.8 if long_ and not inner and by > -hh * 0.45 else 1.0) * (0.85 + 0.3 * rng.random())
            if combed and not long_ and by > y0 + (y1 - y0) * 0.45:
                tip *= 0.6                                # short hair: a neat edge at the sides, not a feather
            fl = 0.0 if inner else ((0.15 + 0.45) * min(1.6, wind) * math.sin(2 * math.pi * tt * (1.1 + 0.5 * rng.random()) + i * 1.3)
                                   + swing * 0.6)
            gx = (0.25 if not inner else 0.12) * (1 if ux >= 0 else -1)   # the fall: out and down
            p0 = (root[0] + dx * 0.04, root[1] + dy * 0.04)
            p3 = (bx + (ux * 0.6 + gx) * tip + fl * tip * 0.5, by + (uy * 0.6 + 0.55) * tip)
            if combed:                                   # a combed lock rises off the parting, arcs over, falls
                bend = (0.10 + 0.06 * rng.random()) * dn * (1 if ux >= 0 else -1)
                p1 = (root[0] + dx * 0.25, root[1] + dy * 0.10 - abs(dx) * 0.18 - hh * 0.02)
                p2 = (root[0] + dx * 0.80 + fl * tip * 0.15, root[1] + dy * 0.55 - abs(dx) * 0.05)
            else:
                bend = (rng.random() - 0.5) * 0.25 * dn
                p1 = (root[0] + dx * 0.42 - uy * bend, root[1] + dy * 0.42 + ux * bend - hh * 0.03)
                p2 = (root[0] + dx * 0.78 - uy * bend * 0.5 + fl * tip * 0.15, root[1] + dy * 0.78 + ux * bend * 0.5)
            w = max(hh * 0.045, L_ / n * 1.2)
            if sum(col) < 0.75:                           # black / dark hair: the locks are told apart by soft
                c_ = _lift(col, 0.06 + 0.12 * rng.random())   # lighter tones (black on black shows nothing)
            else:
                k_ = 0.92 + 0.16 * rng.random()
                c_ = tuple(max(0.0, min(1.0, v * k_)) for v in col)
            locks.append((inner, -abs(bx - part_x) if combed else -by, p0, p1, p2, p3, w, c_, by < y0 + (y1 - y0) * 0.55))
        # combed: the locks far from the parting first, those beside it on top; the fringe over the forehead last
        locks.sort(key=lambda q: (q[0], q[1]))
        ctx.save()
        ctx.push_group()
        for inner, _, p0, p1, p2, p3, w, c_, top_ in locks:
            _draw_lock(ctx, p0, p1, p2, p3, w, c_, lw, light_band=top_, light=light)
        locks_pat = ctx.pop_group()
        ctx.push_group()                                 # where hair may be: its own shape + a narrow fringe round it,
        sil(ctx, C)                                      # never over the face
        ctx.set_source_rgb(1, 1, 1)
        ctx.fill_preserve()
        ctx.set_line_width(hh * 0.09)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke()
        mask = ctx.pop_group()
        ctx.set_source(locks_pat)
        ctx.mask(mask)
        ctx.restore()

    def paint(ctx, C):
        if HAIR_V7:
            return paint_v7(ctx, C)
        if HAIR_V6:
            return paint_v6(ctx, C)
        t = C.turn * hw * 0.1
        ctx.save()
        sil(ctx, C)
        ctx.clip()
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        cx, cy = t - hw * 0.1, -hh * 0.62
        n = 40
        for i in range(n):                              # strands fanning from the crown to the hairline
            a = math.pi * (1.02 + 0.96 * i / (n - 1))
            r0, r1 = 0.18 + 0.1 * (i % 3) / 2, 1.25
            p0 = (cx + math.cos(a) * hw * r0, cy - hh * 0.38 + math.sin(a) * hh * 0.12 * r0)
            p1 = (cx + math.cos(a) * hw * r1, cy + math.sin(a) * hh * 0.62 + hh * 0.16)
            pm = ((p0[0] + p1[0]) / 2 + math.cos(a) * hw * 0.12, (p0[1] + p1[1]) / 2 - hh * 0.1)
            ctx.new_path()
            ctx.move_to(*p0)
            ctx.curve_to(pm[0], pm[1], pm[0], pm[1], *p1)
            c_ = dark if i % 2 == 0 else light
            ctx.set_source_rgba(*c_, 0.6 if i % 2 == 0 else 0.42)
            ctx.set_line_width(lw * (0.5 if i % 2 == 0 else 0.32))
            ctx.stroke()
        ctx.restore()
    return paint


def _stitch(ctx, pts, lw, col):
    """a fine dashed seam in a lighter shade of the cloth"""
    ctx.save()
    ctx.new_path()
    ctx.move_to(*pts[0])
    for p_ in pts[1:]:
        ctx.line_to(*p_)
    ctx.set_dash([lw * 1.4, lw * 1.1])
    ctx.set_line_width(lw * 0.35)
    ctx.set_source_rgba(*_lift(col, 0.35), 0.8)
    ctx.stroke()
    ctx.restore()


def _button_shine(ctx, x, y, r):
    ctx.new_path()
    G.ellipse(ctx, x - r * 0.3, y - r * 0.35, r * 0.32, r * 0.25)
    ctx.set_source_rgba(1, 1, 1, 0.8)
    ctx.fill()
    for dx in (-0.25, 0.25):
        ctx.new_path()
        G.ellipse(ctx, x + dx * r, y + r * 0.15, r * 0.12, r * 0.12)
        ctx.set_source_rgba(0.2, 0.15, 0.1, 0.6)
        ctx.fill()


def _moustache_hairs(ctx, C, P, col, mx, yy, w, hh, clip):
    """a moustache of single hairs: each grows from the upper lip out and down; clip=False draws only the tips that
    stick out past its edge (they stir in the wind)"""
    tt, wind, swing = _wind_of(C)
    dark, light = G.shade(col, 0.5), _lift(col, 0.35 if sum(col) < 0.6 else 0.2)
    rng = random.Random(int(w * 10) + 3)
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    n = 70 if clip else 26
    for i in range(n):
        u = (i + rng.random()) / n * 2 - 1                # -1 .. 1 across the moustache
        side = 1 if u >= 0 else -1
        x0 = mx + u * w * 0.92
        y0 = yy - hh * (0.03 - 0.025 * abs(u) ** 1.6) + rng.random() * hh * 0.012
        ln = hh * (0.045 + 0.02 * rng.random()) * (1.0 if clip else 1.25)
        fl = (0.15 + 0.5) * min(1.5, wind) * math.sin(2 * math.pi * tt * (2.0 + rng.random()) + i) + swing * 0.3
        x1 = x0 + side * ln * (0.25 + 0.5 * abs(u)) + fl * ln * 0.25
        y1 = y0 + ln * (0.95 - 0.3 * abs(u))
        ctx.new_path()
        ctx.move_to(x0, y0)
        ctx.curve_to(x0 + side * ln * 0.1, y0 + ln * 0.4, x1 - side * ln * 0.05, y1 - ln * 0.2, x1, y1)
        c_ = dark if rng.random() < 0.55 else light
        ctx.set_source_rgba(*c_, (0.7 if clip else 0.8) if c_ is dark else 0.55)
        ctx.set_line_width(P["lw"] * (0.22 + 0.12 * rng.random()))
        ctx.stroke()
    ctx.restore()


def _moustache_locks(ctx, C, P, col, mx, yy, w, hh):
    """(HAIR_V7) a moustache of designed locks: from the middle of the upper lip each side sweeps out and down in
    6 overlapping locks, their soft points stirring a little in the wind"""
    tt, wind, swing = _wind_of(C)
    light = _lift(col, 0.35 if sum(col) < 0.6 else 0.15)
    base = _lift(col, 0.08) if sum(col) < 0.6 else col
    for s in (-1, 1):
        for j in range(6):
            f = j / 5.0
            rx, ry = mx + s * w * (0.04 + 0.42 * f), yy - hh * (0.028 - 0.012 * f)
            fl = (0.1 + 0.3) * min(1.5, wind) * math.sin(2 * math.pi * tt * 1.7 + j + s) + swing * 0.2
            ex, ey = mx + s * w * (0.28 + 0.62 * f + 0.06 * fl), yy + hh * (0.022 + 0.010 * f)
            p1 = (rx + s * w * 0.12, ry + hh * 0.004)
            p2 = (ex - s * w * 0.1, ey - hh * 0.012)
            _draw_lock(ctx, (rx, ry), p1, p2, (ex, ey), hh * (0.04 - 0.008 * f), base, P["lw"] * 0.8,
                       light_band=j < 3, light=light)


def _beard_col(spec):
    """the beard's colour; (19 Dec 2026, logic) an old man whose hair is white has a white beard too, even when the
    base design he was made from gave a dark one"""
    hc = G.rgb(spec["colours"]["hair"])
    bc = G.rgb(spec["colours"].get("beard", spec["colours"]["hair"]))
    if sum(hc) > 2.0 and sum(bc) < 1.5 and float(spec.get("age") or 30) >= 55:
        return hc
    return bc


def _beard_locks(ctx, C, P, bcol, mx, my, hw, hh, amt):
    """(HAIR_V7) a beard of designed locks: roots along the jaw from one sideburn round under the lip to the other,
    each lock falling down and in toward the beard's point; the outer ones first, the middle on top"""
    tt, wind, swing = _wind_of(C)
    light = _lift(bcol, 0.3 if sum(bcol) < 0.6 else 0.12)
    rng = random.Random(int(hw * 10) + 9)
    yb = my + hh * (0.22 + 0.12 * amt)
    base = []                                             # a soft under-beard with a smooth top edge along the jaw:
    for i in range(25):                                   # the locks' roots sit in it (no staircase of root ends)
        a = (i / 24 * 2 - 1) * math.pi * 0.40
        base.append((mx + math.sin(a) * hw * 0.86, my + hh * 0.0 - (1 - math.cos(a)) * hh * 0.33 - hh * 0.02))
    for i in range(13):
        u = 1 - i / 12 * 2
        base.append((mx + u * hw * 0.55, yb - abs(u) ** 1.4 * hh * 0.09 - hh * 0.01))
    _fill_poly(ctx, base, (*G.shade(bcol, 0.7), 1.0))
    n = 13
    for j in sorted(range(n), key=lambda j: -abs(j - n // 2)):
        u = j / (n - 1) * 2 - 1                           # -1 .. 1 round the jaw
        a = u * math.pi * 0.36
        rx = mx + math.sin(a) * hw * 0.80
        ry = my + hh * 0.03 - (1 - math.cos(a)) * hh * 0.30
        ex = mx + u * hw * 0.30 + (rng.random() - 0.5) * hw * 0.06
        ey = yb - abs(u) ** 1.4 * hh * 0.08
        fl = (0.15 + 0.4) * min(1.5, wind) * math.sin(2 * math.pi * tt * 1.4 + j) + swing * 0.4
        ex += fl * hw * 0.05
        p1 = (rx, ry + (ey - ry) * 0.4)
        p2 = (ex + u * hw * 0.10, ry + (ey - ry) * 0.8)
        kk = 0.9 + 0.15 * rng.random()                   # (one factor for all three channels: no rainbow tints)
        c_ = _lift(bcol, 0.04 + 0.1 * rng.random()) if sum(bcol) < 0.6 else tuple(min(1.0, v * kk) for v in bcol)
        _draw_lock(ctx, (rx, ry), p1, p2, (ex, ey), hw * (0.30 - 0.06 * abs(u)), c_, P["lw"], light_band=j % 3 == 1, light=light,
                   root=0.6)


def _beard_hairs(ctx, C, P, bcol, mx, my, hw, hh, amt):
    """loose single hairs along a beard's lower edge, hanging and stirring in the wind"""
    tt, wind, swing = _wind_of(C)
    dark, light = G.shade(bcol, 0.55), _lift(bcol, 0.3)
    rng = random.Random(int(hw * 10) + 5)
    yb = my + hh * (0.26 + 0.1 * amt)
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(40):
        u = (i + rng.random()) / 40 * 2 - 1
        x0 = mx + u * hw * 0.55
        y0 = yb - hh * 0.05 - (abs(u) ** 1.8) * hh * (0.16 + 0.06 * amt)
        ln = hh * (0.03 + 0.04 * rng.random())
        fl = (0.2 + 0.6) * min(1.5, wind) * math.sin(2 * math.pi * tt * (1.5 + rng.random()) + i * 1.3) + swing * 0.5
        ctx.new_path()
        ctx.move_to(x0, y0)
        ctx.curve_to(x0 + u * ln * 0.2, y0 + ln * 0.5, x0 + fl * ln * 0.3, y0 + ln * 0.8, x0 + u * ln * 0.3 + fl * ln * 0.45, y0 + ln * 1.2)
        ctx.set_source_rgba(*(dark if i % 3 else light), 0.75)
        ctx.set_line_width(P["lw"] * (0.22 + 0.12 * rng.random()))
        ctx.stroke()
    ctx.restore()


def _hair_strokes(ctx, pts_fn, col, lw, n, rng_seed=0):
    """short hair strokes (moustache / beard texture): pts_fn(i, n) -> (p0, p1)"""
    dark, light = G.shade(col, 0.6), _lift(col, 0.25)
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(n):
        p0, p1 = pts_fn(i, n)
        ctx.new_path()
        ctx.move_to(*p0)
        ctx.line_to(*p1)
        ctx.set_source_rgba(*(dark if i % 2 == 0 else light), 0.6 if i % 2 == 0 else 0.45)
        ctx.set_line_width(lw * (0.5 if i % 2 == 0 else 0.4))
        ctx.stroke()
    ctx.restore()
# (owner, 14 Dec 2026: his reference cartoon "ভূত বন্ধু" - "chehara, mukh, body parts keno ei rokom hochhe na? etao
# vector character") grown-up faces drawn the way that series draws them: smaller almond eyes under a heavy upper
# lid, thick straight brows set low, a nose built from its shadow side and nostril wings, a moustache on most men, a
# longer face, small ears. TVTOON_REF_STYLE=0 = the face before.
REF_FACE = os.getenv("TVTOON_REF_STYLE", "1") != "0"


def _ref(spec):
    return REF_FACE and not spec.get("animal") and not spec.get("ghost_form") and not (spec.get("face") or {}).get("child") \
        and float(spec.get("age") or 30) >= 16 and float(spec.get("heads") or 5) >= 4.2


def _checks(ctx, x0, y0, x1, y1, base, step, lw):
    """a woven check over the current clip: the gamchha's / lungi's own pattern"""
    dark = G.shade(base, 0.62)
    light = tuple(min(1.0, c * 0.6 + 0.4) for c in base)
    k = 0
    x = x0
    while x < x1:
        G.line(ctx, [(x, y0), (x, y1)], lw * (1.6 if k % 3 == 0 else 0.7), dark if k % 3 == 0 else light, smooth_it=False)
        x += step
        k += 1
    y, k = y0, 0
    while y < y1:
        G.line(ctx, [(x0, y), (x1, y)], lw * (1.6 if k % 3 == 0 else 0.7), dark if k % 3 == 0 else light, smooth_it=False)
        y += step
        k += 1


def _man(spec):
    c = str(spec.get("category", ""))
    return spec.get("gender") != "female" and not any(w in c for w in ("female", "girl", "woman", "boy", "child")) \
        and not spec.get("animal") and float(spec.get("age") or 30) >= 16


def real_k(spec):
    """owner 29 Nov 2026: 'the characters should look at least a little like real people' - grown-ups about 6 heads
    tall instead of a toy's 4.9, children a little less big-headed (TVTOON_REAL_PROP=0: the old toy proportions)"""
    if os.getenv("TVTOON_REAL_PROP", "1") == "0" or spec.get("animal") or spec.get("ghost_form"):
        return 1.0
    h = float(spec.get("heads") or 5)
    if STYLE_V4:            # (14 Dec 2026, owner: "body shape gulo jeno realistic") grown-ups about 6.6 heads
        return 1.32 if h >= 4.2 else 1.14 if h >= 3.0 else 1.0
    return 1.22 if h >= 4.2 else 1.10 if h >= 3.0 else 1.0


def proportions(spec):
    H = 1000.0 * spec["height"]
    hb = H / spec["heads"]                          # (the body's widths keep the drawn build)
    hh = hb / real_k(spec)                          # 29 Nov 2026: nearer real-life proportions (a smaller head)
    b = spec["body"]
    if STYLE_V4 and float(spec.get("heads") or 5) >= 4.2 and not spec.get("animal") and not spec.get("ghost_form") \
            and os.getenv("TVTOON_REAL_BODY", "1") != "0":
        # (14 Dec 2026, the owner's 2 PM horror frames: a 34-year-old mason drawn as a short sack - legs 0.42, waist wider
        # than the chest, belly 0.2) a grown-up's body is a grown-up's: long legs, a waist narrower than the chest,
        # hips in proportion; a big belly only when the character is described as fat
        b = dict(b)
        fat = any(w in str(spec.get("look", "")) + str(spec.get("category", "")) + str(spec.get("desc", ""))
                  for w in ("fat", "plump", "pot-bell", "মোটা", "ভুঁড়ি", "मोटा"))
        fem = spec.get("gender") == "female" or any(w in str(spec.get("category", "")) for w in ("female", "girl", "woman"))
        sh_ = float(b.get("shoulder", 0.7))
        b["leg"] = max(float(b.get("leg", 0.46)), 0.47)
        if not fat:
            b["belly"] = min(float(b.get("belly", 0.0)), 0.04)
            b["waist"] = min(float(b.get("waist", 0.6)), sh_ * (0.86 if fem else 0.84))
            b["chest"] = min(float(b.get("chest", sh_ * 0.95)), sh_ * (1.0 if fem else 0.98))
            b["hip"] = min(float(b.get("hip", 0.6)), sh_ * (1.08 if fem else 0.88))
            b["arm_r"] = min(float(b.get("arm_r", 0.1)), 0.095)
    neck = H * b.get("neck", 0.035)
    leg = H * b.get("leg", 0.46)
    pelvis_up = H * 0.06
    torso = H - leg - pelvis_up - neck - hh
    foot_h = H * 0.028
    thigh = (leg - foot_h) * 0.52
    shin = (leg - foot_h) - thigh
    arm = b.get("arm", 0.42) * H
    if _ref(spec) and os.getenv("TVTOON_REF_BODY", "1") != "0":
        # (owner's reference, 14 Dec 2026) a grown-up's widths measured against a real body (about 6 heads), not the
        # drawing's toy unit: slim shoulders, a slim waist, thin arms - the stocky barrel bodies are gone
        hb = hb * min(1.0, float(spec["heads"]) / 5.8)
    return {"H": H, "head_h": hh, "head_w": hh * spec["head"]["w"], "neck": neck, "leg": leg, "pelvis_up": pelvis_up,
            "torso": torso, "foot_h": foot_h, "thigh": thigh, "shin": shin,
            "uarm": arm * 0.43, "farm": arm * 0.37, "hand": arm * (0.205 if STYLE_V3 else 0.24),
            "shoulder": hb * (min(b["shoulder"], 0.74) if (STYLE_V4 and b["shoulder"] > 0.74) else b["shoulder"]),
            "shoulder_drop": torso * 0.13, "hip": hb * b["hip"],
            "waist": hb * b["waist"], "chest": hb * b.get("chest", b["shoulder"] * 0.95),
            "arm_r": hb * b.get("arm_r", 0.1), "leg_r": hb * b.get("leg_r", 0.13), "belly": b.get("belly", 0.0),
            "stoop": b.get("stoop", 0.0),
            "lw": H * ((0.0036 if STYLE_V4 else 0.0048) if STYLE_V3 else 0.0055) * spec.get("line_scale", 1.0)}


# 29 Nov 2026 (owner: "they look like boxes - a real body structure"): limbs with their muscles - the shoulder /
# biceps on the upper arm, the forearm, the thigh and the calf swell a little in the middle instead of straight tubes
SHAPE_V2 = os.getenv("TVTOON_SHAPE_V2", "1") != "0"
MUSCLE = 0.14 if SHAPE_V2 else 0.0
POLISH = os.getenv("TVTOON_POLISH", "1") != "0"
NECK_W = (0.175, 0.16) if STYLE_V3 else (0.15, 0.14)
if os.getenv("TVTOON_REF_STYLE", "1") != "0":
    NECK_W = (0.225, 0.205)      # (the reference cartoons: a real neck, not a thin tube under the head)
SCENE_LIGHT = None          # (r, g, b, strength) of the key light - the scene sets it for its hour


def light_for(hour, look="", location=""):
    """the colour of the light that falls on the characters: warm white by day, gold at sunset, cool moonlight
    at night, a warm lamp indoors at night (premium 'lit by the scene' look, 29 Nov 2026)"""
    h = float(hour) % 24
    inside = location in ("ghar", "train_inside", "bus_inside", "tram_inside", "car_inside")
    if h >= 19.5 or h < 5:
        return (1.0, 0.78, 0.48, 0.20) if inside else (0.62, 0.74, 1.0, 0.22)
    if h >= 16.8:
        return (1.0, 0.70, 0.40, 0.24)
    if h < 7.5:
        return (1.0, 0.86, 0.66, 0.18)
    return (1.0, 0.97, 0.90, 0.16)   # 29 Nov 2026: soft volume light + contact shadow
DHOTI_W = 1.55 if os.getenv("TVTOON_SHAPE_V2", "1") != "0" else 1.25   # a dhoti hangs loose, not like tight tubes


class Part:
    def __init__(self, bone, sil, paint=None, outline=True):
        self.bone, self.sil, self.paint, self.outline = bone, sil, paint, outline


class Ctx:
    """everything a part needs while it is drawn"""

    def __init__(self, spec, P, sk, W, st, ctx):
        self.spec, self.P, self.sk, self.W, self.st, self.ctx = spec, P, sk, W, st, ctx
        self.col = {k: G.rgb(v) for k, v in spec["colours"].items()}
        self.body_turn = st.get("turn", 0.0)
        self.turn = st.get("head_turn", self.body_turn)

    def local(self, bone, wx, wy):
        m = cairo.Matrix(*self.W[bone])
        m.invert()
        return m.transform_point(wx, wy)


def fill(ctx, col, keep=True):
    ctx.set_source_rgb(*col)
    ctx.fill_preserve() if keep else ctx.fill()


def stroke(ctx, col, w):
    ctx.set_source_rgb(*col)
    ctx.set_line_width(w)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.stroke()


def shadow_side(ctx, sil, col, dx, dy):
    """the one controlled shadow tone: the silhouette's own shape, offset, clipped inside it"""
    ctx.save()
    sil(ctx)
    ctx.clip()
    ctx.translate(dx, dy)
    ctx.new_path()
    sil(ctx)
    ctx.translate(-dx, -dy)
    ctx.rectangle(-5000, -5000, 10000, 10000)
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    ctx.set_source_rgb(*col)
    ctx.fill()
    ctx.restore()


# ----------------------------------------------------------------------------------------------- head & face

HEAD_SHAPES = {   # x as a fraction of half head width, at y fractions of head height up from the chin
    "round": dict(top=1.0, crown=0.80, temple=0.99, cheek=1.0, jaw=0.88, chin=0.50),
    "oval": dict(top=1.0, crown=0.74, temple=0.95, cheek=0.96, jaw=0.74, chin=0.36),
    "egg": dict(top=1.0, crown=0.80, temple=1.0, cheek=0.93, jaw=0.64, chin=0.30),
    "square": dict(top=1.0, crown=0.82, temple=0.97, cheek=0.99, jaw=0.94, chin=0.62),
    "heart": dict(top=1.0, crown=0.80, temple=1.0, cheek=0.92, jaw=0.58, chin=0.16),
    "long": dict(top=1.0, crown=0.70, temple=0.90, cheek=0.92, jaw=0.78, chin=0.40),
    "pear": dict(top=1.0, crown=0.66, temple=0.86, cheek=1.0, jaw=1.0, chin=0.62),
}


STRONG_34 = os.environ.get("TVTOON_STRONG_34", "1") != "0"   # (15 Dec 2026) a readable three-quarter face


def head_points(P, spec, turn):
    hw, hh = P["head_w"] / 2, P["head_h"]
    s = HEAD_SHAPES[spec["head"]["shape"]]
    if REAL_FACE and _man(spec):                    # a grown man's face: longer, a firmer jaw (the model video)
        s = {k_: (0.55 * v + 0.45 * HEAD_SHAPES["long"][k_]) for k_, v in s.items()}
        s["jaw"] = max(s["jaw"], 0.8)
        s["chin"] = max(s["chin"], 0.42)
        hw *= 0.94
    elif _ref(spec):                                # a grown woman: a little longer, an oval face
        s = {k_: (0.7 * v + 0.3 * HEAD_SHAPES["long"][k_]) for k_, v in s.items()}
        hw *= 0.96
    k = 1.0 - 0.06 * abs(turn)                          # a turned head is a little narrower
    sh = turn * hw * 0.06
    R_ = [(s["crown"], -0.94), (s["temple"], -0.70), (s["cheek"], -0.44), (s["jaw"], -0.18), (s["chin"], -0.04)]
    if STRONG_34 and abs(turn) > 0.05:
        # (owner, 15 Dec 2026: people must not seem to face the camera) a REAL three-quarter: the far cheek and jaw
        # flatten away, the chin moves toward where the face looks, the near side stays full
        a_ = abs(turn)
        sh = turn * hw * 0.10
        kn, kf = 1.0 - 0.02 * a_, 1.0 - 0.2 * a_
        d_ = 1 if turn > 0 else -1
        right = [(sh + x * hw * (kn if d_ > 0 else kf) + (turn * hw * 0.16 if y > -0.3 else 0.0), y * hh) for x, y in R_]
        left = [(sh - x * hw * (kf if d_ > 0 else kn) + (turn * hw * 0.16 if y > -0.3 else 0.0), y * hh)
                for x, y in reversed(R_)]
        return [(sh, -s["top"] * hh)] + right + [(sh + turn * hw * 0.2, 0.0)] + left
    right = [(sh + x * hw * k, y * hh) for x, y in R_]
    left = [(sh - x * hw * k, y * hh) for x, y in reversed(R_)]
    return [(sh, -s["top"] * hh)] + right + [(sh, 0.0)] + left


def feature_layout(P, spec, turn):
    hw, hh = P["head_w"] / 2, P["head_h"]
    f = spec["face"]
    ey = -hh * f.get("eye_y", 0.50)
    sp = hw * f.get("eye_spacing", 0.42)
    if STRONG_34:                                       # (15 Dec 2026) a real three-quarter: the features move well
        fx = turn * hw * 0.40                           # toward the look, the far eye closes in and narrows, the
        a_ = abs(turn)                                  # nose sits out at the near cheek
        sq_far = 1.0 - 0.42 * a_
        if turn >= 0:
            eyes = [(fx - sp * (1 - 0.32 * a_), ey, -1, sq_far), (fx + sp * (1 + 0.04 * a_), ey, 1, 1.0)]
        else:
            eyes = [(fx - sp * (1 + 0.04 * a_), ey, -1, 1.0), (fx + sp * (1 - 0.32 * a_), ey, 1, sq_far)]
        return {"fx": fx, "eyes": eyes, "nose": (turn * hw * 0.58, -hh * f.get("nose_y", 0.33)),
                "mouth": (turn * hw * 0.42, -hh * f.get("mouth_y", 0.17)), "brow_y": -hh * f.get("brow_y", 0.66)}
    fx = turn * hw * 0.27
    near = 1.0 - 0.28 * max(0.0, -turn)                 # the eye on the far side gets narrower
    far = 1.0 - 0.28 * max(0.0, turn)
    return {"fx": fx, "eyes": [(fx - sp * (1 - 0.1 * turn), ey, -1, near if turn < 0 else far if turn > 0 else 1.0),
                               (fx + sp * (1 + 0.1 * turn), ey, 1, near if turn > 0 else far if turn < 0 else 1.0)],
            "nose": (turn * hw * 0.38, -hh * f.get("nose_y", 0.33)), "mouth": (turn * hw * 0.30, -hh * f.get("mouth_y", 0.17)),
            "brow_y": -hh * f.get("brow_y", 0.66)}


def draw_eye(ctx, c, P, spec, face, cx, cy, side, squash):
    hh = P["head_h"]
    f = spec["face"]
    er = hh * f.get("eye_size", 0.075) * (1.08 if STYLE_V3 else 1.0)
    if REAL_FACE and not f.get("child") and float(spec.get("age") or 30) >= 13:
        er *= 0.88                                       # natural eyes (the big cartoon eyes looked like a toy)
    ref_ = _ref(spec)
    if ref_:
        er *= 0.80
    style = f.get("eye_style", "almond")
    ew = er * (1.32 if style == "almond" else 1.0 if style == "round" else 1.5 if style == "narrow" else 1.15) * squash
    eh = er * (0.9 if style == "almond" else 1.12 if style == "round" else 0.62 if style == "narrow" else 1.25)
    if ref_:                                            # (a narrow almond under a heavy lid)
        eh *= 0.80
        ew *= 1.08
    lid = max(0.0, min(1.0, face.get("lid", 1.0)))
    wide = face.get("wide", 0.0)
    eh *= 1.0 + 0.25 * wide
    squint = face.get("squint", 0.0)
    lw = P["lw"]
    if face.get("happy_closed"):                       # laughing / delighted: ^ arcs
        G.line(ctx, [(cx - ew, cy + eh * 0.2), (cx, cy - eh * 0.55), (cx + ew, cy + eh * 0.2)], lw * 1.3, LINE)
        return
    if lid < 0.14:                                     # closed (blink): a soft downward lid curve
        G.line(ctx, [(cx - ew, cy), (cx, cy + eh * 0.35), (cx + ew, cy)], lw * 1.3, LINE)
        if f.get("lashes"):
            G.line(ctx, [(cx + side * ew * 0.9, cy + eh * 0.05), (cx + side * ew * 1.25, cy + eh * 0.25)], lw, LINE)
        return
    top = cy - eh * (2 * lid - 1)                       # upper lid height
    bot = cy + eh * (1.0 - 0.55 * squint)
    if _scary(spec):                                    # (18 Dec 2026, the reference's ghost) a sunken dark socket
        ctx.new_path()                                  # and a burning red eye with a hot white core - no blood
        G.ellipse(ctx, cx, cy + eh * 0.1, ew * 1.45, eh * 1.65)
        ctx.set_source_rgba(0.10, 0.05, 0.08, 0.55)
        ctx.fill()
        rg = cairo.RadialGradient(cx, cy, 0, cx, cy, ew * 2.8)
        rg.add_color_stop_rgba(0.0, 1.0, 0.3, 0.2, 0.85)
        rg.add_color_stop_rgba(1.0, 1.0, 0.1, 0.05, 0.0)
        ctx.new_path()
        ctx.arc(cx, cy, ew * 2.8, 0, 2 * math.pi)
        ctx.set_source(rg)
        ctx.fill()
        ctx.new_path()
        G.smooth(ctx, [(cx - ew, cy), (cx - ew * 0.55, cy - eh * 1.0), (cx + ew * 0.55, cy - eh * 1.0), (cx + ew, cy),
                       (cx + ew * 0.5, cy + eh), (cx - ew * 0.5, cy + eh)])
        ctx.set_source_rgb(0.92, 0.08, 0.06)
        ctx.fill_preserve()
        ctx.set_source_rgb(*LINE)
        ctx.set_line_width(lw * 1.2)
        ctx.stroke()
        ctx.new_path()
        G.ellipse(ctx, cx, cy, ew * 0.42, eh * 0.5)
        ctx.set_source_rgb(1.0, 0.86, 0.6)
        ctx.fill()
        return
    ctx.save()
    ctx.new_path()
    G.smooth(ctx, [(cx - ew, cy), (cx - ew * 0.55, min(top, cy) - eh * 0.25 * lid), (cx + ew * 0.55, min(top, cy) - eh * 0.25 * lid),
                   (cx + ew, cy), (cx + ew * 0.5, bot), (cx - ew * 0.5, bot)])
    fill(ctx, (0.99, 0.99, 0.97))
    ctx.clip()
    lx, ly = face.get("look", (0.0, 0.0))
    ix, iy = cx + lx * ew * 0.42, cy + ly * eh * 0.35 + eh * 0.05
    ir = eh * (0.74 if STYLE_V3 else 0.86) * (1.05 if style == "round" else 1.0) * (1.0 + 0.08 * f.get("child", 0))
    if REAL_FACE:
        ir *= 1.2                                       # a fuller dark iris (a real eye, not a dot)
    if ref_:
        ir = eh * 0.80 * (0.85 if wide > 0.5 else 1.0)  # a brown iris with a black pupil in a white almond
    if wide > 0.5:
        ir *= 0.8
    ctx.new_path()
    G.ellipse(ctx, ix, iy, ir * 0.92 * squash, ir)
    fill(ctx, G.rgb(f.get("iris", "#4a2c1a")), keep=FACE_V5)
    if FACE_V5 and not f.get("ghost_eyes"):             # the limbal ring and a lighter, warmer inner iris
        stroke(ctx, G.shade(G.rgb(f.get("iris", "#4a2c1a")), 0.45), max(0.6, ir * 0.16))
        ctx.new_path()
        G.ellipse(ctx, ix, iy + ir * 0.12, ir * 0.62 * squash, ir * 0.62)
        ctx.set_source_rgba(*_lift(G.rgb(f.get("iris", "#4a2c1a")), 0.28), 0.55)
        ctx.fill()
    ctx.new_path()
    if f.get("ghost_eyes"):                             # a ghost: a glowing pupil instead of a dark one
        G.ellipse(ctx, ix, iy, ir * 0.40 * squash, ir * 0.44)
        fill(ctx, G.rgb(f.get("glow", "#fff6c0")), keep=False)
    else:
        G.ellipse(ctx, ix, iy, ir * 0.48 * squash, ir * 0.52)
        fill(ctx, (0.06, 0.04, 0.03), keep=False)
    ctx.new_path()
    G.ellipse(ctx, ix + ir * 0.32, iy - ir * 0.35, ir * 0.24, ir * 0.24)
    fill(ctx, (1, 1, 1), keep=False)
    if STYLE_V3 and not f.get("ghost_eyes"):            # a second, small catch-light: the eye looks alive
        ctx.new_path()
        G.ellipse(ctx, ix - ir * 0.30, iy + ir * 0.34, ir * 0.11, ir * 0.11)
        ctx.set_source_rgba(1, 1, 1, 0.85)
        ctx.fill()
    if FACE_V5:                                        # the upper lid's soft shadow on the eye
        g_ = cairo.LinearGradient(0, min(top, cy) - eh * 0.3, 0, cy + eh * 0.2)
        g_.add_color_stop_rgba(0, 0.30, 0.16, 0.10, 0.24 if FACE_V6 else 0.42)   # (V6) a warm, light lid shadow
        g_.add_color_stop_rgba(1, 0.12, 0.06, 0.04, 0.0)
        ctx.set_source(g_)
        ctx.paint()
    if lid < 0.99:                                     # the eyelid (skin) over the top of the eye
        ctx.new_path()
        ctx.rectangle(cx - ew * 1.5, cy - eh * 3, ew * 3, top - (cy - eh * 3))
        fill(ctx, G.shade(spec["colours"]["skin"], 0.92), keep=False)
    ctx.restore()
    ctx.new_path()                                      # the outline: a strong upper lid, a light lower lid
    G.smooth(ctx, [(cx - ew * 1.04, cy + eh * 0.05), (cx - ew * 0.55, min(top, cy) - eh * 0.25 * lid),
                   (cx + ew * 0.55, min(top, cy) - eh * 0.25 * lid), (cx + ew * 1.06, cy)], closed=False)
    stroke(ctx, LINE, lw * (2.1 if ref_ else 1.35) * (0.8 if FACE_V6 else 1.0))
    if ref_ and lid > 0.3:                              # the heavy lid flicks out a little at the outer corner
        G.line(ctx, [(cx + side * ew * 0.95, cy - eh * 0.02), (cx + side * ew * 1.22, cy + eh * 0.10)], lw * 1.4, LINE)
    if REAL_FACE and lid > 0.3:                         # the lid crease above the eye
        G.line(ctx, [(cx - ew * 0.75, min(top, cy) - eh * 0.55), (cx, min(top, cy) - eh * 0.78),
                     (cx + ew * 0.85, min(top, cy) - eh * 0.5)], lw * 0.55, G.shade(spec["colours"]["skin"], 0.7))
    if STYLE_V3:                                        # v3: a short, light lower lid (no dark bag under the eye)
        G.line(ctx, [(cx - ew * 0.45, bot - eh * 0.08), (cx, bot + eh * 0.01), (cx + ew * 0.45, bot - eh * 0.08)], lw * 0.5,
               G.shade(spec["colours"]["skin"], 0.8))
    else:
        G.line(ctx, [(cx - ew * 0.75, bot - eh * 0.12), (cx, bot + eh * 0.02), (cx + ew * 0.75, bot - eh * 0.12)], lw * 0.6,
               G.shade(spec["colours"]["skin"], 0.62))
    if f.get("lashes") and FACE_V5 and lid > 0.3:      # fine lashes along the outer upper lid
        for k_ in range(4):
            u_ = 0.35 + 0.2 * k_
            bx_, by_ = cx + side * ew * u_, min(top, cy) - eh * 0.25 * lid * (1 - u_ * u_) - eh * 0.02
            G.line(ctx, [(bx_, by_), (bx_ + side * ew * (0.12 + 0.05 * k_), by_ - eh * (0.32 - 0.04 * k_))], lw * 0.55, LINE)
    elif f.get("lashes"):
        for k_ in (0.0, 0.35):
            G.line(ctx, [(cx + side * ew * (0.95 - k_ * 0.4), cy - eh * (0.2 + k_)),
                         (cx + side * ew * (1.3 - k_ * 0.4), cy - eh * (0.55 + k_ * 1.2))], lw * 0.9, LINE)


BROWS = {  # raise (up +), inner end dy (down +), outer end dy, curve
    "normal": (0.0, 0.0, 0.0, 1.0), "happy": (0.12, -0.05, 0.05, 1.3), "angry": (-0.05, 0.38, -0.12, 0.4),
    "sad": (0.08, -0.32, 0.18, 0.6), "surprised": (0.45, -0.05, 0.05, 1.5), "scared": (0.3, -0.35, 0.12, 0.8),
}


def draw_brow(ctx, P, spec, face, cx, by, side, squash):
    hh = P["head_h"]
    f = spec["face"]
    er = hh * f.get("eye_size", 0.075)
    b = face.get("brow", "normal")
    raise_, din, dout, curve = BROWS[b] if isinstance(b, str) else b
    u = hh * 0.10
    y0 = by - raise_ * u - face.get("brow_asym", 0.0) * side * u * 0.6      # one brow higher (asymmetric acting)
    w = er * 1.45 * squash
    inner = (cx - side * w * 0.8, y0 + din * u)
    mid = (cx + side * w * 0.05, y0 - curve * er * 0.32 + (din + dout) * u * 0.3)
    outer = (cx + side * w * 0.95, y0 + dout * u + er * 0.15)
    th = hh * 0.028 * f.get("brow_thick", 1.0) * (1.25 if REAL_FACE and _man(spec) else 1.0)
    if _ref(spec):                                       # thick, straight, set low over the eyes
        th *= 1.35 if _man(spec) else 1.05
        inner = (inner[0], inner[1] + er * 0.35)
        mid = (mid[0], mid[1] + er * 0.30 - curve * er * 0.10)     # (an arched brow, tapering at the ends)
        outer = (outer[0] + side * w * 0.08, outer[1] + er * 0.40)
    G.line(ctx, [inner, mid, outer], th, G.rgb(f.get("brow_col", spec["colours"].get("hair", "#2a1a10"))))


def draw_nose(ctx, P, spec, nx, ny, turn):
    hh, lw = P["head_h"], P["lw"]
    st = spec["face"].get("nose", "button")
    sz = hh * spec["face"].get("nose_size", 1.0)
    skin = G.rgb(spec["colours"]["skin"])
    d = 1 if turn >= 0 else -1
    if _ref(spec) and os.getenv("TVTOON_REF_NOSE", "shade") == "line":
        # (the reference: a LINE nose - one thin line down the side of the bridge to the tip, the round tip and the
        # two nostril curls)
        sz *= 1.15
        G.line(ctx, [(nx - d * 0.012 * sz, ny - 0.17 * sz), (nx - d * 0.035 * sz, ny - 0.10 * sz), (nx - d * 0.06 * sz, ny - 0.045 * sz)],
               lw * 0.8, LINE)
        G.line(ctx, [(nx - 0.085 * sz, ny - 0.03 * sz), (nx - 0.10 * sz, ny + 0.0 * sz), (nx - 0.07 * sz, ny + 0.018 * sz),
                     (nx - 0.035 * sz, ny + 0.008 * sz)], lw * 1.0, LINE)
        G.line(ctx, [(nx - 0.035 * sz, ny + 0.008 * sz), (nx, ny + 0.03 * sz), (nx + 0.035 * sz, ny + 0.008 * sz)], lw * 1.0, LINE)
        G.line(ctx, [(nx + 0.035 * sz, ny + 0.008 * sz), (nx + 0.07 * sz, ny + 0.018 * sz), (nx + 0.10 * sz, ny + 0.0 * sz),
                     (nx + 0.085 * sz, ny - 0.03 * sz)], lw * 1.0, LINE)
        return
    if _ref(spec):                                       # a nose made of its shadow: the shadow side of the bridge,
        sz *= 1.12                                       # the nostril wings and a dark line under the tip
        ctx.save()
        ctx.new_path()
        ctx.move_to(nx - d * 0.012 * sz, ny - 0.24 * sz)
        ctx.curve_to(nx - d * 0.03 * sz, ny - 0.14 * sz, nx - d * 0.05 * sz, ny - 0.06 * sz, nx - d * 0.075 * sz, ny - 0.01 * sz)
        ctx.line_to(nx - d * 0.02 * sz, ny + 0.012 * sz)
        ctx.curve_to(nx - d * 0.012 * sz, ny - 0.08 * sz, nx + d * 0.004 * sz, ny - 0.16 * sz, nx + d * 0.004 * sz, ny - 0.24 * sz)
        ctx.close_path()
        ctx.set_source_rgba(*G.shade(skin, 0.66), 0.75)
        ctx.fill()
        ctx.restore()
        for s_ in (-1, 1):
            G.line(ctx, [(nx + s_ * 0.07 * sz, ny - 0.045 * sz), (nx + s_ * 0.082 * sz, ny - 0.008 * sz),
                         (nx + s_ * 0.045 * sz, ny + 0.014 * sz)], lw * 1.0, G.shade(skin, 0.5))
        G.line(ctx, [(nx - 0.03 * sz, ny + 0.014 * sz), (nx, ny + 0.02 * sz), (nx + 0.03 * sz, ny + 0.014 * sz)], lw * 0.9,
               G.shade(skin, 0.45))
        return
    if st == "button":
        G.line(ctx, [(nx - 0.045 * sz, ny - 0.02 * sz), (nx, ny + 0.015 * sz), (nx + 0.045 * sz, ny - 0.02 * sz)], lw * 1.1, LINE)
    elif st == "round":
        ctx.new_path()
        G.ellipse(ctx, nx, ny - 0.02 * sz, 0.07 * sz, 0.058 * sz)
        fill(ctx, G.shade(skin, 0.9))
        stroke(ctx, LINE, lw)
    elif st == "long":
        G.line(ctx, [(nx - d * 0.01 * sz, ny - 0.16 * sz), (nx + d * 0.03 * sz, ny - 0.03 * sz), (nx + d * 0.01 * sz, ny + 0.01 * sz),
                     (nx - d * 0.04 * sz, ny)], lw * 1.1, LINE)
    elif st == "pointed":
        G.line(ctx, [(nx + d * 0.005 * sz, ny - 0.11 * sz), (nx + d * 0.035 * sz, ny), (nx - d * 0.025 * sz, ny + 0.005 * sz)],
               lw * 1.1, LINE, smooth_it=False)
    elif st == "broad":
        G.line(ctx, [(nx - 0.06 * sz, ny - 0.03 * sz), (nx - 0.035 * sz, ny + 0.012 * sz), (nx, ny + 0.02 * sz),
                     (nx + 0.035 * sz, ny + 0.012 * sz), (nx + 0.06 * sz, ny - 0.03 * sz)], lw * 1.1, LINE)
        if not STYLE_V3:                                 # (v3: no pale stroke on the bridge - it read as a scratch)
            G.line(ctx, [(nx - 0.02 * sz, ny - 0.12 * sz), (nx - 0.03 * sz, ny - 0.06 * sz)], lw * 0.7, G.shade(LINE, 1.8))
    if REAL_FACE and float(spec.get("age") or 30) >= 13 and not spec.get("animal"):
        sh_ = G.shade(skin, 0.72)
        # the bridge's shadow side, the wings of the nostrils and a soft shadow under the tip
        G.line(ctx, [(nx - d * 0.035 * sz, ny - 0.19 * sz), (nx - d * 0.045 * sz, ny - 0.09 * sz),
                     (nx - d * 0.06 * sz, ny - 0.02 * sz)], lw * 0.7, sh_)
        for s_ in (-1, 1):
            G.line(ctx, [(nx + s_ * 0.075 * sz, ny - 0.035 * sz), (nx + s_ * 0.085 * sz, ny - 0.005 * sz),
                         (nx + s_ * 0.05 * sz, ny + 0.012 * sz)], lw * 0.8, G.shade(skin, 0.6))
        ctx.new_path()
        G.ellipse(ctx, nx, ny + 0.03 * sz, 0.05 * sz, 0.012 * sz)
        ctx.set_source_rgba(*G.shade(skin, 0.7), 0.6)
        ctx.fill()


# mouth visemes: (width factor, open height, round, teeth top, teeth bottom, tongue)
VISEMES = {
    "X": (1.0, 0.0, False, False, False, False),     # closed / rest
    "A": (0.92, 0.58, False, True, False, True),     # a / aa
    "E": (1.05, 0.30, False, True, True, False),     # e / ee / i
    "U": (0.46, 0.36, True, False, False, False),    # u / oo
    "O": (0.62, 0.56, True, False, False, True),     # o
    "MBP": (0.95, 0.0, False, False, False, False),  # m b p: pressed lips
    "FV": (0.85, 0.16, False, True, False, False),   # f v: upper teeth on the lower lip
    "LTD": (0.85, 0.32, False, True, False, True),   # l t d n s r: open, tongue up
    "WIDE": (1.18, 0.82, False, True, False, True),  # laughing / shouting
}


def _mouth_inside(ctx, mx, my, mw, oh, vis, tt, tb, tongue, rnd, top):
    g = cairo.LinearGradient(0, my - oh * 0.4, 0, my + oh)    # the dark inside, deepest at the back
    g.add_color_stop_rgb(0, 0.30, 0.07, 0.09)
    g.add_color_stop_rgb(1, 0.16, 0.03, 0.05)
    ctx.set_source(g)
    ctx.paint()
    if tongue:
        ty = my + oh * (0.82 if vis != "LTD" else 0.55)
        ctx.new_path()
        G.ellipse(ctx, mx, ty, mw * 0.34, oh * 0.4)
        gt = cairo.LinearGradient(0, ty - oh * 0.4, 0, ty + oh * 0.4)
        gt.add_color_stop_rgb(0, 0.86, 0.42, 0.45)
        gt.add_color_stop_rgb(1, 0.62, 0.24, 0.28)
        ctx.set_source(gt)
        ctx.fill()
        G.line(ctx, [(mx, ty - oh * 0.25), (mx, ty + oh * 0.05)], max(0.5, mw * 0.02), (0.55, 0.2, 0.24))
    tooth, gap = (0.97, 0.95, 0.9), (0.72, 0.68, 0.62)
    if tt or vis == "WIDE":                             # the upper teeth: a band that follows the upper lip
        th = oh * (0.9 if vis == "FV" else 0.36 if rnd else 0.32)
        ctx.new_path()
        ctx.move_to(mx - mw, top - oh)
        ctx.line_to(mx + mw, top - oh)
        ctx.line_to(mx + mw * 0.5, top + th * 0.7)
        ctx.curve_to(mx + mw * 0.2, top + th * 1.05, mx - mw * 0.2, top + th * 1.05, mx - mw * 0.5, top + th * 0.7)
        ctx.close_path()
        ctx.set_source_rgb(*tooth)
        ctx.fill()
        for k in (-0.27, -0.09, 0.09, 0.27):            # the gaps between the teeth
            G.line(ctx, [(mx + k * mw, top + th * 0.15), (mx + k * mw * 1.02, top + th * 0.95)], max(0.5, mw * 0.012), gap)
        gs = cairo.LinearGradient(0, top, 0, top + th)  # the teeth go into shadow toward the corners and the bottom
        gs.add_color_stop_rgba(0, 0.3, 0.2, 0.15, 0.0)
        gs.add_color_stop_rgba(1, 0.3, 0.2, 0.15, 0.25)
        ctx.new_path()
        ctx.rectangle(mx - mw, top - oh, mw * 2, th * 2)
        ctx.set_source(gs)
        ctx.fill()
    if tb:                                              # the lower teeth (wide sounds / laughing)
        bt = my + oh * 0.82
        ctx.new_path()
        ctx.move_to(mx - mw * 0.45, bt + oh)
        ctx.line_to(mx - mw * 0.4, bt - oh * 0.12)
        ctx.curve_to(mx - mw * 0.15, bt - oh * 0.2, mx + mw * 0.15, bt - oh * 0.2, mx + mw * 0.4, bt - oh * 0.12)
        ctx.line_to(mx + mw * 0.45, bt + oh)
        ctx.close_path()
        ctx.set_source_rgb(*G.shade(tooth, 0.92))
        ctx.fill()
    for s_ in (-1, 1):                                  # dark corners (the cheeks inside)
        ctx.new_path()
        G.ellipse(ctx, mx + s_ * mw * 0.48, my + oh * 0.3, mw * 0.12, oh * 0.7)
        ctx.set_source_rgba(0.1, 0.02, 0.03, 0.55)
        ctx.fill()


FACE_V6 = os.environ.get("TVTOON_FACE_V6", "1") != "0"   # (owner, 19 Dec 2026: "mukh ... nikhut") finer mouth + eyes


def _lipline(spec, lip):
    """the line round a mouth: a deep shade of the lip, not a black marker line"""
    sk = G.rgb(spec["colours"]["skin"])
    return tuple(0.55 * a + 0.45 * b for a, b in zip(G.shade(lip, 0.42), G.shade(sk, 0.30)))


def _lips(ctx, P, spec, mx, my, mw, oh, rnd, cl, cr, top, bot, lip):
    """the lips round an open mouth: a thin upper lip, a fuller lower lip with a highlight"""
    lw = P["lw"]
    woman = not _man(spec) and float(spec.get("age") or 30) >= 13
    lc = lip if woman else tuple(0.5 * a + 0.5 * b for a, b in zip(lip, G.shade(G.rgb(spec["colours"]["skin"]), 0.85)))
    ctx.save()
    if rnd:
        ctx.new_path()
        G.ellipse(ctx, mx, my + oh * 0.25, mw / 2 + lw * 1.6, oh / 2 + mw * 0.05 + lw * 2.2)
        G.ellipse(ctx, mx, my + oh * 0.25, mw / 2, oh / 2 + mw * 0.05)
        ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        ctx.set_source_rgb(*lc)
        ctx.fill()
        ctx.new_path()
        G.ellipse(ctx, mx, my + oh * 0.25, mw / 2, oh / 2 + mw * 0.05)
        stroke(ctx, _lipline(spec, lip) if FACE_V6 else LINE, lw * (0.6 if FACE_V6 else 1.1))
    else:
        lt = lw * (1.5 if woman else 1.0)               # upper lip: a thin band over the opening
        ctx.new_path()
        G.smooth(ctx, [cl, (mx - mw * 0.3, top - lt), (mx - mw * 0.06, top - lt * 0.6), (mx, top - lt * 0.2),
                       (mx + mw * 0.06, top - lt * 0.6), (mx + mw * 0.3, top - lt), cr,
                       (mx + mw * 0.3, top), (mx - mw * 0.3, top)], tension=0.35)
        ctx.set_source_rgb(*lc)
        ctx.fill()
        lb = lw * (2.6 if woman else 1.9)               # lower lip: fuller
        ctx.new_path()
        G.smooth(ctx, [cl, (mx - mw * 0.28, bot), (mx + mw * 0.28, bot), cr, (mx + mw * 0.3, bot + lb), (mx - mw * 0.3, bot + lb)],
                 tension=0.35)
        ctx.set_source_rgb(*lc)
        ctx.fill()
        ctx.new_path()                                  # its highlight
        G.ellipse(ctx, mx + mw * 0.05, bot + lb * 0.45, mw * 0.14, lb * 0.22)
        ctx.set_source_rgba(1, 1, 1, 0.3)
        ctx.fill()
        ctx.new_path()
        G.smooth(ctx, [cl, (mx - mw * 0.3, top), (mx + mw * 0.3, top), cr, (mx + mw * 0.28, bot), (mx - mw * 0.28, bot)])
        stroke(ctx, _lipline(spec, lip) if FACE_V6 else LINE, lw * (0.6 if FACE_V6 else 1.1))
        ctx.new_path()                                  # the soft shade under the lower lip
        G.ellipse(ctx, mx, bot + lb + lw * 1.6, mw * 0.22, lw * 1.3)
        ctx.set_source_rgba(*G.shade(G.rgb(spec["colours"]["skin"]), 0.6), 0.14)
        ctx.fill()
    ctx.restore()


def _scary(spec):
    """a horror ghost's revealed form (characters.ghost_form): never in the children's cartoon (C25D_KIDS=1)"""
    return GHOST_SCARY and spec.get("category") == "ghost" and bool(spec.get("ghost_of")) and \
        os.environ.get("C25D_KIDS") != "1"


def _grin(ctx, P, spec, mx, my, turn):
    """the reference ghost's wide grin: a dark mouth from cheek to cheek full of long jagged teeth (no blood)"""
    hh, lw = P["head_h"], P["lw"]
    mw = hh * 0.46 * (1 - 0.2 * abs(turn))
    gh = hh * 0.11
    ctx.new_path()
    ctx.move_to(mx - mw / 2, my - gh * 0.5)
    ctx.curve_to(mx - mw * 0.2, my - gh * 0.05, mx + mw * 0.2, my - gh * 0.05, mx + mw / 2, my - gh * 0.5)
    ctx.curve_to(mx + mw * 0.3, my + gh * 1.1, mx - mw * 0.3, my + gh * 1.1, mx - mw / 2, my - gh * 0.5)
    ctx.close_path()
    ctx.set_source_rgb(0.12, 0.03, 0.05)
    ctx.fill_preserve()
    ctx.save()
    ctx.clip_preserve()
    n = 9
    for row, (y0, dirn) in enumerate(((my - gh * 0.45, 1), (my + gh * 0.95, -1))):
        for k in range(n):
            x0 = mx - mw / 2 + mw * (k + 0.5) / n
            tw = mw / n * 0.5
            tl = gh * (0.75 if k % 2 else 0.55) * dirn
            ctx.new_path()
            ctx.move_to(x0 - tw, y0)
            ctx.line_to(x0, y0 + tl)
            ctx.line_to(x0 + tw, y0)
            ctx.close_path()
            ctx.set_source_rgb(0.93, 0.9, 0.78)
            ctx.fill_preserve()
            ctx.set_source_rgb(*LINE)
            ctx.set_line_width(lw * 0.5)
            ctx.stroke()
    ctx.restore()
    ctx.set_source_rgb(*LINE)
    ctx.set_line_width(lw * 1.2)
    ctx.stroke()
    for sx in (-1, 1):                                  # deep lines at the grin's corners
        G.line(ctx, [(mx + sx * mw * 0.5, my - gh * 0.5), (mx + sx * mw * 0.56, my - gh * 1.4)], lw * 0.7,
               G.shade(spec["colours"]["skin"], 0.5))


def draw_mouth(ctx, P, spec, face, mx, my, turn):
    if _scary(spec) and not face.get("talking") and face.get("mouth", "X") in ("X", "MBP", None):
        _grin(ctx, P, spec, mx, my, turn)
        return
    _draw_mouth(ctx, P, spec, face, mx, my, turn)
    if spec["face"].get("tongue_out") and os.environ.get("TVTOON_TONGUE") != "0" and \
            not face.get("talking") and face.get("mouth", "X") in ("X", "MBP", None):
        _tongue_out(ctx, P, spec, mx, my, turn)


def _tongue_out(ctx, P, spec, mx, my, turn):
    """(owner, 16 Dec 2026: "Maa tara jiv bar kore thake ... kotha bolar por abar jiv bar kore thakbe") the lolling
    tongue of Ma Tara / Ma Kali (Wikipedia 'Tara (Mahavidya)': lolling tongue, shared with Kali) - out whenever she is
    silent; while she speaks the mouth moves as usual (no blood, ever)"""
    hh, lw = P["head_h"], P["lw"]
    mw = hh * 0.24 * spec["face"].get("mouth_w", 1.0) * (1 - 0.15 * abs(turn))
    tw, tl = mw * 0.30, hh * 0.27
    ctx.new_path()                                     # the open lips round the tongue
    G.ellipse(ctx, mx, my + lw * 0.6, mw * 0.42, mw * 0.16)
    ctx.set_source_rgb(0.30, 0.06, 0.09)
    ctx.fill()
    col = G.rgb("#d8394a")
    ctx.new_path()
    ctx.move_to(mx - tw, my)
    ctx.curve_to(mx - tw * 1.15, my + tl * 0.55, mx - tw * 0.8, my + tl, mx, my + tl)
    ctx.curve_to(mx + tw * 0.8, my + tl, mx + tw * 1.15, my + tl * 0.55, mx + tw, my)
    ctx.close_path()
    ctx.set_source_rgb(*col)
    ctx.fill_preserve()
    ctx.set_source_rgb(*G.shade(col, 0.55))
    ctx.set_line_width(lw * 0.9)
    ctx.stroke()
    G.line(ctx, [(mx, my + tl * 0.12), (mx, my + tl * 0.62)], lw * 0.7, G.shade(col, 0.7))   # its groove
    ctx.new_path()
    G.ellipse(ctx, mx - tw * 0.38, my + tl * 0.42, tw * 0.18, tl * 0.14)                  # a soft light on it
    ctx.set_source_rgba(1, 1, 1, 0.22)
    ctx.fill()


def _draw_mouth(ctx, P, spec, face, mx, my, turn):
    hh, lw = P["head_h"], P["lw"]
    vis = face.get("mouth", "X")
    wf, oh, rnd, tt, tb, tongue = VISEMES.get(vis, VISEMES["X"])
    smile = face.get("smile", 0.0)
    mw = hh * 0.26 * spec["face"].get("mouth_w", 1.0) * wf * (1 - 0.15 * abs(turn))
    oh = (oh * mw * 0.75 + face.get("jaw", 0.0) * mw * 0.3) * (0.82 if FACE_V6 else 1.0)   # (V6) no gaping cartoon mouth
    cl = (mx - mw / 2, my - smile * mw * 0.22)
    cr = (mx + mw / 2, my - smile * mw * 0.22)
    lip = G.rgb(spec["colours"].get("lip", "#a8544a"))
    if oh < 1.0:                                       # closed: one line, the smile in its curve
        dip = mw * 0.10 * smile
        pts = [cl, (mx - mw * 0.25, my + dip * 0.6), (mx, my + dip), (mx + mw * 0.25, my + dip * 0.6), cr]
        if FACE_V5:                                    # a soft lower lip and its shadow under the line
            woman = not _man(spec) and float(spec.get("age") or 30) >= 13
            lc = lip if woman else tuple(0.45 * a + 0.55 * b for a, b in zip(lip, G.shade(G.rgb(spec["colours"]["skin"]), 0.88)))
            ctx.new_path()
            G.smooth(ctx, [cl, (mx - mw * 0.25, my + dip * 0.6 + lw * 0.3), (mx + mw * 0.25, my + dip * 0.6 + lw * 0.3), cr,
                           (mx + mw * 0.22, my + dip + lw * (3.0 if woman else 2.2)), (mx - mw * 0.22, my + dip + lw * (3.0 if woman else 2.2))],
                     tension=0.35)
            ctx.set_source_rgb(*lc)
            ctx.fill()
            if woman:                                  # and the upper lip's bow
                ctx.new_path()
                G.smooth(ctx, [cl, (mx - mw * 0.25, my + dip * 0.6 - lw * 1.4), (mx - mw * 0.06, my - lw * 1.2), (mx, my - lw * 0.6),
                               (mx + mw * 0.06, my - lw * 1.2), (mx + mw * 0.25, my + dip * 0.6 - lw * 1.4), cr,
                               (mx + mw * 0.25, my + dip * 0.6), (mx - mw * 0.25, my + dip * 0.6)], tension=0.35)
                ctx.set_source_rgb(*G.shade(lc, 0.9))
                ctx.fill()
            ctx.new_path()                             # a soft shade under the lower lip (not a second line)
            G.ellipse(ctx, mx, my + dip + lw * 4.6, mw * 0.2, lw * 1.3)
            ctx.set_source_rgba(*G.shade(G.rgb(spec["colours"]["skin"]), 0.6), 0.14)
            ctx.fill()
        G.line(ctx, pts, lw * (1.5 if vis == "MBP" else 1.2) * (0.7 if FACE_V6 else 1.0), _lipline(spec, lip) if FACE_V6 else LINE)
        if vis == "MBP":
            G.line(ctx, [(mx - mw * 0.25, my + lw * 2.2), (mx, my + lw * 2.8), (mx + mw * 0.25, my + lw * 2.2)], lw * 0.7, G.shade(lip, 0.9))
        if smile > 0.35:                               # dimples at the corners
            for c_, s_ in ((cl, -1), (cr, 1)):
                G.line(ctx, [(c_[0] + s_ * mw * 0.02, c_[1] - mw * 0.05), (c_[0] + s_ * mw * 0.06, c_[1] + mw * 0.02)], lw * 0.8, LINE)
        return
    ctx.save()
    ctx.new_path()
    if rnd:
        G.ellipse(ctx, mx, my + oh * 0.25, mw / 2, oh / 2 + mw * 0.05)
    else:
        top = my - oh * 0.18 - smile * mw * 0.05
        bot = my + oh * 0.82 - smile * mw * 0.12
        G.smooth(ctx, [cl, (mx - mw * 0.3, top), (mx + mw * 0.3, top), cr, (mx + mw * 0.28, bot), (mx - mw * 0.28, bot)])
    fill(ctx, (0.35, 0.08, 0.10))
    ctx.clip()
    if FACE_V5:
        _mouth_inside(ctx, mx, my, mw, oh, vis, tt, tb, tongue, rnd, (top if not rnd else my - oh * 0.25))
        ctx.restore()
        _lips(ctx, P, spec, mx, my, mw, oh, rnd, cl, cr, (top if not rnd else None), (bot if not rnd else None), lip)
        return
    if tt:
        ctx.new_path()
        ctx.rectangle(mx - mw, my - oh, mw * 2, oh * (0.42 if vis != "FV" else 0.9))
        fill(ctx, (0.98, 0.97, 0.93), keep=False)
    if tb:
        ctx.new_path()
        ctx.rectangle(mx - mw, my + oh * 0.62, mw * 2, oh)
        fill(ctx, (0.98, 0.97, 0.93), keep=False)
    if tongue:
        ctx.new_path()
        G.ellipse(ctx, mx, my + oh * (0.85 if vis != "LTD" else 0.55), mw * 0.32, oh * 0.38)
        fill(ctx, (0.85, 0.38, 0.42), keep=False)
    ctx.restore()
    ctx.new_path()
    if rnd:
        G.ellipse(ctx, mx, my + oh * 0.25, mw / 2, oh / 2 + mw * 0.05)
    else:
        G.smooth(ctx, [cl, (mx - mw * 0.3, top), (mx + mw * 0.3, top), cr, (mx + mw * 0.28, bot), (mx - mw * 0.28, bot)])
    stroke(ctx, LINE, lw * 1.2)


def head_part(spec, P):
    def sil(ctx, C):
        ctx.new_path()
        G.smooth(ctx, head_points(P, spec, C.turn))
        hw, hh = P["head_w"] / 2, P["head_h"]
        e = spec["head"].get("ear", 1.0) * (0.72 if _ref(spec) else 1.0)
        for s in (-1, 1):                                # the ears
            vis = 1.0 - 0.6 * max(0.0, s * C.turn)          # the far ear hides behind the head as it turns
            if vis < 0.45:
                continue
            ex = C.turn * hw * 0.06 + s * hw * (0.94 - 0.3 * max(0.0, -s * C.turn)) * (1 - 0.06 * abs(C.turn))
            G.ellipse(ctx, ex, -hh * 0.45, hw * 0.16 * e * vis, hh * 0.12 * e)

    def paint(ctx, C):
        hw, hh = P["head_w"] / 2, P["head_h"]
        skin = C.col["skin"]
        ctx.new_path()
        G.smooth(ctx, head_points(P, spec, C.turn))
        shadow_side(ctx, lambda c: G.smooth(c, head_points(P, spec, C.turn)), G.shade(skin, 0.88),
                    -hw * 0.12 - C.turn * hw * 0.1, hh * 0.04)
        e = spec["head"].get("ear", 1.0) * (0.72 if _ref(spec) else 1.0)
        for s in (-1, 1):
            vis = 1.0 - 0.6 * max(0.0, s * C.turn)
            if vis < 0.45:
                continue
            ex = C.turn * hw * 0.06 + s * hw * (0.94 - 0.3 * max(0.0, -s * C.turn)) * (1 - 0.06 * abs(C.turn))
            G.line(ctx, [(ex - s * hw * 0.02, -hh * 0.52), (ex + s * hw * 0.05, -hh * 0.46), (ex - s * hw * 0.01, -hh * 0.39)],
                   P["lw"] * 0.7, G.shade(skin, 0.6))
            if "earrings" in spec.get("accessories", []) or "kundala" in spec.get("accessories", []):
                big_ = 1.9 if "kundala" in spec.get("accessories", []) else 1.0   # (a god's big golden kundala)
                ctx.new_path()
                G.ellipse(ctx, ex, -hh * (0.31 if big_ == 1.0 else 0.27), hw * 0.05 * big_, hw * 0.05 * big_)
                fill(ctx, G.rgb("#e6b422"))
                stroke(ctx, LINE, P["lw"] * 0.6)
        if C.st.get("back"):                              # THE BACK VIEW: the back of the head, no face
            bald = "bald" in str(spec.get("hair", {}).get("style", ""))
            ctx.new_path()
            G.smooth(ctx, head_points(P, spec, 0.0))
            ctx.set_source_rgb(*(skin if bald else C.col.get("hair", G.rgb("#1d1410"))))
            ctx.fill()
            if bald:                                      # a fringe of hair low at the back
                ctx.save()
                ctx.new_path()
                G.smooth(ctx, head_points(P, spec, 0.0))
                ctx.clip()
                ctx.new_path()
                ctx.rectangle(-hw * 1.2, -hh * 0.52, hw * 2.4, hh * 0.30)
                fill(ctx, C.col.get("hair", G.rgb("#e8e2d8")), keep=False)
                ctx.restore()
            else:                                         # a few strands, a crown whorl
                for k in (-1, 0, 1):
                    G.line(ctx, [(k * hw * 0.25, -hh * 0.95), (k * hw * 0.45, -hh * 0.55), (k * hw * 0.38, -hh * 0.22)],
                           P["lw"] * 0.5, G.shade(C.col.get("hair", G.rgb("#1d1410")), 1.6))
            return
        draw_face(ctx, C)
    return Part("head", sil, paint)


def draw_face(ctx, C):
    spec, P, st = C.spec, C.P, C.st
    face = st.get("face", {})
    L = feature_layout(P, spec, C.turn)
    hh, hw = P["head_h"], P["head_w"] / 2
    f = spec["face"]
    if (f.get("blush") or face.get("blush")) and not (REAL_FACE and _man(spec)):
        for ex, ey, s, sq in L["eyes"]:
            ctx.new_path()
            G.ellipse(ctx, ex + s * hw * 0.12, ey + hh * 0.16, hw * 0.16 * sq, hh * 0.05)
            ctx.set_source_rgba(0.95, 0.45, 0.45, 0.30 + 0.25 * face.get("blush", 0))
            ctx.fill()
    if REAL_FACE and _man(spec) and not f.get("beard") and not _ref(spec):
        # stubble: a soft darker shade over the jaw and the upper lip (a grown man's face, not a doll's)
        nx_, ny_ = L["nose"]
        mx_, my_ = L["mouth"]
        sc_ = G.shade(spec["colours"]["skin"], 0.78)
        ctx.save()
        ctx.new_path()
        G.smooth(ctx, [(mx_ - hw * 0.62, my_ - hh * 0.10), (mx_ - hw * 0.3, ny_ + hh * 0.02), (mx_ + hw * 0.3, ny_ + hh * 0.02),
                       (mx_ + hw * 0.62, my_ - hh * 0.10), (mx_ + hw * 0.5, my_ + hh * 0.1), (mx_, my_ + hh * 0.16),
                       (mx_ - hw * 0.5, my_ + hh * 0.1)])
        ctx.set_source_rgba(*sc_, 0.30 if f.get("stubble", 1) else 0.0)
        ctx.fill()
        ctx.restore()
        if float(spec.get("age") or 30) >= 32 and not f.get("wrinkles"):
            for s_ in (-1, 1):                              # the lines from the nose to the mouth
                G.line(ctx, [(nx_ + s_ * hw * 0.16, ny_ - hh * 0.01), (mx_ + s_ * hw * 0.27, my_ - hh * 0.02)],
                       P["lw"] * 0.5, G.shade(spec["colours"]["skin"], 0.68))
    if f.get("wrinkles"):
        lw = P["lw"] * 0.6
        wc = G.shade(spec["colours"]["skin"], 0.62)
        for k in (0, 1):
            y = -hh * (0.80 + 0.055 * k)
            G.line(ctx, [(L["fx"] - hw * 0.28, y + hh * 0.01), (L["fx"], y - hh * 0.008), (L["fx"] + hw * 0.28, y + hh * 0.01)], lw, wc)
        nx, ny = L["nose"]
        mx, my = L["mouth"]
        for s in (-1, 1):
            G.line(ctx, [(nx + s * hw * 0.2, ny - hh * 0.02), (mx + s * hw * 0.3, my - hh * 0.01), (mx + s * hw * 0.33, my + hh * 0.05)], lw, wc)
        for ex, ey, s, sq in L["eyes"]:
            G.line(ctx, [(ex + s * hw * 0.25 * sq, ey - hh * 0.01), (ex + s * hw * 0.33 * sq, ey + hh * 0.02)], lw, wc)
    for ex, ey, s, sq in L["eyes"]:
        draw_eye(ctx, None, P, spec, face, ex, ey, s, sq)
        draw_brow(ctx, P, spec, face, ex, L["brow_y"], s, sq)
    nx, ny = L["nose"]
    draw_nose(ctx, P, spec, nx, ny, C.turn)
    mx, my = L["mouth"]
    draw_mouth(ctx, P, spec, face, mx, my, C.turn)
    mo = spec["face"].get("moustache")
    if not mo and _ref(spec) and _man(spec) and not f.get("beard") and not f.get("clean_shaven") and \
            float(spec.get("age") or 30) >= 22 and (sum(map(ord, str(spec.get("id") or spec.get("name") or spec.get("colours") or ""))) % 5) != 0:
        mo = "thick"                                      # (most grown men in the reference wear a moustache)
    if mo:
        col = G.rgb(spec["colours"].get("moustache", spec["colours"]["hair"]))
        if HAIR_V7 and sum(G.rgb(spec["colours"]["hair"])) > 2.0 and sum(col) < 1.5 and float(spec.get("age") or 30) >= 55:
            col = G.rgb(spec["colours"]["hair"])            # white hair = a white moustache too
        w = hw * (0.42 if mo == "thick" else 0.5)
        yy = my - hh * 0.072 + face.get("jaw", 0) * hh * 0.01
        ctx.new_path()
        G.smooth(ctx, [(mx, yy - hh * 0.035), (mx + w * 0.5, yy - hh * 0.04), (mx + w, yy + hh * 0.02), (mx + w * 0.55, yy + hh * 0.025),
                       (mx, yy + hh * 0.005), (mx - w * 0.55, yy + hh * 0.025), (mx - w, yy + hh * 0.02), (mx - w * 0.5, yy - hh * 0.04)])
        fill(ctx, col)
        if HAIR_V6:                                       # (19 Dec 2026) single hairs, tips past the edge, wind-stirred
            ctx.save()
            ctx.clip_preserve()
            ctx.new_path()
            if HAIR_V7:
                _moustache_locks(ctx, C, P, col, mx, yy, w, hh)
            else:
                _moustache_hairs(ctx, C, P, col, mx, yy, w, hh, clip=True)
            ctx.restore()
            if HAIR_V7:
                _moustache_locks(ctx, C, P, col, mx, yy, w, hh)   # the points past the base shape
            ctx.new_path()
            G.smooth(ctx, [(mx, yy - hh * 0.035), (mx + w * 0.5, yy - hh * 0.04), (mx + w, yy + hh * 0.02), (mx + w * 0.55, yy + hh * 0.025),
                           (mx, yy + hh * 0.005), (mx - w * 0.55, yy + hh * 0.025), (mx - w, yy + hh * 0.02), (mx - w * 0.5, yy - hh * 0.04)])
            if HAIR_V7:
                ctx.new_path()
            else:
                stroke(ctx, G.shade(col, 0.45), P["lw"] * 0.35)
                _moustache_hairs(ctx, C, P, col, mx, yy, w, hh, clip=False)
        elif FACE_V5:                                     # hair texture: strokes growing out and down from the middle
            ctx.save()
            ctx.clip_preserve()
            _hair_strokes(ctx, lambda i, n: ((mx + (i / (n - 1) - 0.5) * w * 1.7, yy - hh * 0.03),
                                             (mx + (i / (n - 1) - 0.5) * w * 2.15, yy + hh * 0.03)), col, P["lw"], 16)
            g_ = cairo.LinearGradient(0, yy - hh * 0.04, 0, yy + hh * 0.03)
            g_.add_color_stop_rgba(0, *_lift(col, 0.2), 0.35)
            g_.add_color_stop_rgba(1, 0, 0, 0, 0.25)
            ctx.set_source(g_)
            ctx.paint()
            ctx.restore()
        if not HAIR_V6:
            stroke(ctx, LINE, P["lw"] * 0.9)
        else:
            ctx.new_path()
    if face.get("cheek", 0) > 0.05 and STYLE_V3 and REAL_FACE and _man(spec):
        pass                                                # (a grown man's smile: no pink cheeks)
    elif face.get("cheek", 0) > 0.05 and STYLE_V3:            # v3: a smile lifts soft round cheeks (no lines -
        for ex, ey, s, sq in L["eyes"]:                     # the lines under the eyes read as tired bags)
            ctx.new_path()
            G.ellipse(ctx, ex + s * hw * 0.10, ey + hh * 0.15, hw * 0.15 * sq, hh * 0.045)
            ctx.set_source_rgba(0.96, 0.52, 0.48, 0.16 + 0.14 * face["cheek"])
            ctx.fill()
    elif face.get("cheek", 0) > 0.05:                       # cheeks lift with a smile / laugh
        for ex, ey, s, sq in L["eyes"]:
            G.line(ctx, [(ex - s * hw * 0.05, ey + hh * 0.105), (ex + s * hw * 0.12 * sq, ey + hh * 0.085 - hh * 0.02 * face["cheek"]),
                         (ex + s * hw * 0.24 * sq, ey + hh * 0.10)], P["lw"] * 0.7, G.shade(spec["colours"]["skin"], 0.7))
    if face.get("tears", 0) > 0:                            # crying: tears run down from the eyes
        a = face["tears"]
        for k, (ex, ey, s, sq) in enumerate(L["eyes"]):
            u = (face.get("tear_t", 0.0) * 0.9 + k * 0.4) % 1.0
            ty = ey + hh * 0.06 + u * hh * 0.28
            ctx.new_path()
            ctx.move_to(ex + s * hw * 0.1, ey + hh * 0.05)
            ctx.curve_to(ex + s * hw * 0.13, ey + hh * 0.12, ex + s * hw * 0.12, ty - hh * 0.03, ex + s * hw * 0.11, ty)
            ctx.set_source_rgba(0.55, 0.8, 1.0, 0.85 * a)
            ctx.set_line_width(P["lw"] * 1.4)
            ctx.stroke()
            ctx.new_path()
            G.ellipse(ctx, ex + s * hw * 0.11, ty + hh * 0.012, hw * 0.035, hh * 0.022)
            ctx.set_source_rgba(0.55, 0.8, 1.0, 0.9 * a)
            ctx.fill()
    if "vanara" in spec.get("accessories", []):           # Hanuman's vanara face: a pale muzzle round nose and mouth
        mx_, my_ = L["mouth"]
        ctx.new_path()
        G.ellipse(ctx, (L["nose"][0] + mx_) / 2, (L["nose"][1] + my_) / 2 + hh * 0.03, hw * 0.55, hh * 0.2)
        fill(ctx, G.rgb(spec["colours"].get("muzzle", "#f0c89a")))
        stroke(ctx, LINE, P["lw"] * 0.9)
    draw_nose(ctx, P, spec, L["nose"][0], L["nose"][1], C.turn)
    if f.get("beard"):                                   # a beard round the chin (white for old men)
        bcol = _beard_col(spec)
        if HAIR_V7:                                       # only designed locks, no filled shield under them
            _beard_locks(ctx, C, P, bcol, mx, my, hw, hh, f["beard"])
    if f.get("beard") and not HAIR_V7:
        bcol = G.rgb(spec["colours"].get("beard", spec["colours"]["hair"]))
        ctx.new_path()
        G.smooth(ctx, [(mx - hw * 0.62, my - hh * 0.06), (mx - hw * 0.4, my + hh * 0.03), (mx, my + hh * 0.06),
                       (mx + hw * 0.4, my + hh * 0.03), (mx + hw * 0.62, my - hh * 0.06), (mx + hw * 0.55, my + hh * 0.12),
                       (mx + hw * 0.2, my + hh * (0.26 + 0.1 * f["beard"])), (mx - hw * 0.2, my + hh * (0.26 + 0.1 * f["beard"])),
                       (mx - hw * 0.55, my + hh * 0.12)])
        fill(ctx, bcol)
        if FACE_V5:                                       # strands down the beard, darker near the mouth
            ctx.save()
            ctx.clip_preserve()
            yb_ = my + hh * (0.26 + 0.1 * f["beard"])
            _hair_strokes(ctx, lambda i, n: ((mx + (((i * 7) % n) / (n - 1) - 0.5) * hw * 1.2, my + hh * (0.02 + 0.05 * ((i * 5) % 4))),
                                             (mx + (((i * 7) % n) / (n - 1) - 0.5) * hw * 0.95 + (i % 3 - 1) * hw * 0.04,
                                              yb_ - hh * 0.06 * ((i * 3) % 4))), bcol, P["lw"] * 0.8, 15)
            g_ = cairo.LinearGradient(0, my - hh * 0.05, 0, yb_)
            g_.add_color_stop_rgba(0, 0, 0, 0, 0.22)
            g_.add_color_stop_rgba(0.6, 0, 0, 0, 0.0)
            ctx.set_source(g_)
            ctx.paint()
            ctx.restore()
        if HAIR_V7:
            ctx.new_path()
            _beard_locks(ctx, C, P, bcol, mx, my, hw, hh, f["beard"])
        elif HAIR_V6:
            stroke(ctx, G.shade(bcol, 0.5), P["lw"] * 0.4)
            _beard_hairs(ctx, C, P, bcol, mx, my, hw, hh, f["beard"])
        else:
            stroke(ctx, LINE, P["lw"] * 0.8)
        if FACE_V5 and not HAIR_V6:                       # a few tufts at the lower edge (not a cut-out shield)
            for k_ in range(5):
                bx_ = mx + (k_ / 4 - 0.5) * hw * 0.7
                by_ = my + hh * (0.24 + 0.1 * f["beard"]) - abs(k_ / 4 - 0.5) * hh * 0.12
                G.line(ctx, [(bx_, by_ - hh * 0.02), (bx_ + (k_ - 2) * hw * 0.02, by_ + hh * 0.035)], P["lw"] * 0.9, bcol)
    draw_mouth(ctx, P, spec, face, mx, my, C.turn)
    acc_ = spec.get("accessories", [])
    if "vibhuti" in acc_:                                 # Shiva's tripundra: three ash lines
        for k_ in range(3):
            yy_ = L["brow_y"] - hh * (0.08 + 0.045 * k_)
            G.line(ctx, [(L["fx"] - hw * 0.42, yy_ + hh * 0.01), (L["fx"], yy_), (L["fx"] + hw * 0.42, yy_ + hh * 0.01)],
                   P["lw"] * 1.3, (0.93, 0.93, 0.9))
    if "third_eye" in acc_:                               # the third eye on the forehead (closed: a vertical slit)
        ctx.new_path()
        G.ellipse(ctx, L["fx"], L["brow_y"] - hh * 0.13, hw * 0.045, hh * 0.06)
        fill(ctx, G.rgb("#c8102e"))
        stroke(ctx, LINE, P["lw"] * 0.6)
    if "tilak" in spec.get("accessories", []):            # a red / sandal tilak on the forehead
        G.line(ctx, [(L["fx"], L["brow_y"] - hh * 0.02), (L["fx"], L["brow_y"] - hh * 0.16)], P["lw"] * 1.6,
               G.rgb(spec["colours"].get("tilak", "#c8102e")))
    if "sindoor" in spec.get("accessories", []):          # sindoor in the parting
        G.line(ctx, [(L["fx"], -hh * 1.0), (L["fx"], -hh * 0.9)], P["lw"] * 1.8, G.rgb("#d0021b"))
    if "bindi" in spec.get("accessories", []):
        ctx.new_path()
        G.ellipse(ctx, L["fx"], L["brow_y"] + hh * 0.01, hw * 0.045, hw * 0.045)
        fill(ctx, G.rgb("#c8102e"), keep=False)
    if "glasses_round" in spec.get("accessories", []):
        er = hh * f.get("eye_size", 0.075)
        for ex, ey, s, sq in L["eyes"]:
            ctx.new_path()
            G.ellipse(ctx, ex, ey, er * 1.75 * sq, er * 1.55)
            ctx.set_source_rgba(0.85, 0.92, 1.0, 0.18)
            ctx.fill_preserve()
            stroke(ctx, G.rgb("#3a2a1a"), P["lw"] * 1.0)
        (x1, y1, _, s1), (x2, y2, _, s2) = L["eyes"]
        G.line(ctx, [(x1 + er * 1.75 * s1, y1), ((x1 + x2) / 2, y1 - er * 0.3), (x2 - er * 1.75 * s2, y2)], P["lw"], G.rgb("#3a2a1a"))


# ----------------------------------------------------------------------------------------------- hair

def hair_parts(spec, P):
    """(back parts, front parts): drawn behind the head / over it; st['hair'] = (sway_x, sway_y) in head units"""
    style = spec["hair"]["style"]
    hw, hh = P["head_w"] / 2, P["head_h"]
    col = G.rgb(spec["colours"]["hair"])
    ref_hair = _ref(spec) and _man(spec) and style in ("crop", "side_part")
    if ref_hair:                                    # (the reference cartoons: a full side-parted head of hair)
        style = "side_part"

    def sw(C):
        return C.st.get("hair", (0.0, 0.0))

    def cap(C, k_top=1.06, k_side=1.04, low=0.58, sides=0.0):
        t = C.turn
        sh = t * hw * 0.1
        return [(sh - hw * k_side, -hh * low), (sh - hw * 0.98, -hh * 0.86), (sh - hw * 0.6, -hh * k_top),
                (sh + hw * 0.3, -hh * (k_top + 0.02)), (sh + hw * 0.95, -hh * 0.88), (sh + hw * k_side, -hh * low),
                (sh + hw * 0.88, -hh * (low + 0.06 + sides)), (sh, -hh * 0.82), (sh - hw * 0.88, -hh * (low + 0.06 + sides))]

    back, front = [], []
    if style == "side_part" and ref_hair:
        # (owner, 14 Dec 2026: "face, chul, dress same dekhte hobe") the reference's hair: a full dark mass with
        # volume on top, parted on one side, sideburns down to the ear, a soft sheen line
        def f_sil(ctx, C):
            sx, sy = sw(C)
            t = C.turn * hw * 0.12
            ctx.new_path()
            G.smooth(ctx, [(t - hw * 1.04, -hh * 0.40), (t - hw * 1.08, -hh * 0.70), (t - hw * 0.95, -hh * 0.98),
                           (t - hw * 0.55, -hh * 1.17), (t + hw * 0.15, -hh * 1.22), (t + hw * 0.78, -hh * 1.12),
                           (t + hw * 1.08, -hh * 0.86), (t + hw * 1.06, -hh * 0.40), (t + hw * 0.93, -hh * 0.40),
                           (t + hw * 0.90, -hh * 0.66), (t + hw * 0.62, -hh * 0.84), (t + hw * 0.05 + sx * hw * 0.06, -hh * 0.86),
                           (t - hw * 0.40 + sx * hw * 0.10, -hh * 0.80), (t - hw * 0.62, -hh * 0.90), (t - hw * 0.88, -hh * 0.70),
                           (t - hw * 0.92, -hh * 0.40)])

        def f_paint(ctx, C):
            t = C.turn * hw * 0.12
            G.line(ctx, [(t - hw * 0.62, -hh * 0.92), (t - hw * 0.52, -hh * 1.06), (t - hw * 0.30, -hh * 1.15)], P["lw"] * 0.9,
                   G.shade(col, 0.6))                    # the parting
            G.line(ctx, [(t - hw * 0.1, -hh * 1.12), (t + hw * 0.45, -hh * 1.06), (t + hw * 0.8, -hh * 0.92)], P["lw"] * 0.7,
                   tuple(min(1.0, c_ + 0.16) for c_ in col))      # (a soft sheen, not a white stroke)
        front.append(Part("head", f_sil, f_paint))
    elif style == "side_part":
        def f_sil(ctx, C):
            sx, sy = sw(C)
            t = C.turn * hw * 0.1
            ctx.new_path()
            G.smooth(ctx, [(t - hw * 1.03, -hh * 0.55), (t - hw * 1.02, -hh * 0.82), (t - hw * 0.7, -hh * 1.05), (t + hw * 0.1, -hh * 1.12),
                           (t + hw * 0.8, -hh * 1.02), (t + hw * 1.05, -hh * 0.78), (t + hw * 1.02, -hh * 0.55),
                           (t + hw * 0.9, -hh * 0.62), (t + hw * 0.75, -hh * 0.80), (t + hw * 0.1 + sx * hw * 0.08, -hh * 0.78 + sy * hh * 0.02),
                           (t - hw * 0.45 + sx * hw * 0.12, -hh * 0.72), (t - hw * 0.8, -hh * 0.66), (t - hw * 0.92, -hh * 0.5)])

        def f_paint(ctx, C):
            t = C.turn * hw * 0.1
            G.line(ctx, [(t - hw * 0.35, -hh * 1.06), (t - hw * 0.1, -hh * 0.92), (t + hw * 0.3, -hh * 0.84)], P["lw"] * 0.8, G.shade(col, 1.5))
            G.line(ctx, [(t + hw * 0.2, -hh * 1.08), (t + hw * 0.6, -hh * 0.95)], P["lw"] * 0.7, G.shade(col, 1.5))
        front.append(Part("head", f_sil, f_paint))
    elif style == "braid_long":
        def b_sil(ctx, C):
            sx, sy = sw(C)
            t = C.turn * hw * 0.1
            ctx.new_path()
            G.smooth(ctx, [(t - hw * 1.12, -hh * 0.6), (t - hw * 1.1, -hh * 0.95), (t, -hh * 1.12), (t + hw * 1.1, -hh * 0.95),
                           (t + hw * 1.14, -hh * 0.55), (t + hw * 1.0, -hh * 0.2), (t - hw * 1.0, -hh * 0.2)])
            # the long braid behind the back, swaying from its root
            n = 7
            for i in range(n):
                u = i / (n - 1)
                bx = t + hw * 0.35 + sx * hw * 0.9 * u * u
                by = -hh * 0.15 + u * hh * 2.0 + sy * hh * 0.1 * u
                G.ellipse(ctx, bx, by, hw * (0.30 - 0.12 * u), hh * 0.17)

        def b_paint(ctx, C):
            sx, sy = sw(C)
            t = C.turn * hw * 0.1
            bx = t + hw * 0.35 + sx * hw * 0.9
            by = -hh * 0.15 + hh * 2.0
            ctx.new_path()
            G.ellipse(ctx, bx, by - hh * 0.08, hw * 0.2, hh * 0.06)
            fill(ctx, G.rgb(spec["colours"].get("ribbon", "#c8102e")))
            stroke(ctx, LINE, P["lw"] * 0.7)
        back.append(Part("head", b_sil, b_paint))

        def f_sil(ctx, C):
            t = C.turn * hw * 0.1
            ctx.new_path()
            G.smooth(ctx, [(t - hw * 1.08, -hh * 0.42), (t - hw * 1.08, -hh * 0.85), (t - hw * 0.5, -hh * 1.1), (t + hw * 0.5, -hh * 1.1),
                           (t + hw * 1.08, -hh * 0.85), (t + hw * 1.08, -hh * 0.42), (t + hw * 0.92, -hh * 0.55), (t + hw * 0.75, -hh * 0.8),
                           (t + hw * 0.06, -hh * 0.93), (t - hw * 0.06, -hh * 0.93), (t - hw * 0.75, -hh * 0.8), (t - hw * 0.92, -hh * 0.55)])

        def f_paint(ctx, C):
            t = C.turn * hw * 0.1
            G.line(ctx, [(t, -hh * 1.1), (t, -hh * 0.94)], P["lw"] * 1.1, G.shade(col, 0.6))   # the centre parting
            ctx.new_path()                                   # sindoor-free: a simple hair shine
            G.line(ctx, [(t - hw * 0.6, -hh * 0.98), (t - hw * 0.3, -hh * 1.05)], P["lw"] * 0.8, G.shade(col, 1.6))
        front.append(Part("head", f_sil, f_paint))
    elif style == "bald_sides":
        def f_sil(ctx, C):
            sx, sy = sw(C)
            t = C.turn * hw * 0.06
            ctx.new_path()
            for s in (-1, 1):
                if s * C.turn > 0.55:
                    continue
                x0 = t + s * hw * 0.90
                G.smooth(ctx, [(x0 - s * hw * 0.04, -hh * 0.74), (x0 + s * hw * 0.10 + sx * hw * 0.05, -hh * 0.73),
                               (x0 + s * hw * 0.16 + sx * hw * 0.08, -hh * 0.64 + sy * hh * 0.02), (x0 + s * hw * 0.12, -hh * 0.57),
                               (x0 + s * hw * 0.02, -hh * 0.60), (x0 - s * hw * 0.06, -hh * 0.66)])

        if HAIR_V6:
            # (owner, 19 Dec 2026: "kaner paser sada chul ... obossoi change korun") the hair round a bald head is a
            # fringe of single locks above and behind each ear, falling down and back, the tips stirring in the wind -
            # no outlined white ring
            def f_sil6(ctx, C):
                sx, sy = sw(C)
                t = C.turn * hw * 0.06
                ctx.new_path()
                for s in (-1, 1):
                    if s * C.turn > 0.55:
                        continue
                    x0 = t + s * hw * 0.93
                    G.ellipse(ctx, x0 + s * hw * 0.03, -hh * 0.66, hw * 0.07, hh * 0.08)

            def f_paint6(ctx, C, col=col):
                tt, wind, swing = _wind_of(C)
                sx, sy = sw(C)
                t = C.turn * hw * 0.06
                rng = random.Random(int(hh) + 11)
                dark, light = G.shade(col, 0.62), _lift(col, 0.2)
                ctx.save()
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                for s in (-1, 1):
                    if s * C.turn > 0.55:
                        continue
                    x0 = t + s * hw * 0.86                 # on the skull's side, hugging it
                    if HAIR_V7:                            # 9 designed locks per side, back to front
                        rj = random.Random(int(hh) + (7 if s > 0 else 3))
                        for j in range(6):
                            v = j / 5.0
                            rx = x0 - s * hw * (0.10 - 0.04 * v) + s * hw * 0.03 * (rj.random() - 0.5)
                            ry = -hh * (0.84 - 0.24 * v) + hh * 0.02 * (rj.random() - 0.5)
                            fl = (0.15 + 0.45) * min(1.6, wind) * math.sin(2 * math.pi * tt * 1.3 + j * 0.9) + swing * 0.5
                            ln = hh * (0.16 + 0.05 * rj.random() - 0.04 * v)
                            ex, ey = rx + s * ln * (0.55 + 0.2 * rj.random() + 0.15 * fl), ry + ln * (0.55 + 0.25 * rj.random())
                            _draw_lock(ctx, (rx, ry), (rx + s * ln * 0.25, ry + ln * 0.2), (ex - s * ln * 0.05, ey - ln * 0.3), (ex, ey),
                                       hh * 0.06, col if j % 2 else G.shade(col, 0.9), P["lw"], light_band=j % 2 == 0,
                                       light=_lift(col, 0.3))
                        continue
                    for i in range(80):
                        v = rng.random()                   # from the temple (top) round behind the ear (bottom)
                        rx = x0 + s * hw * (0.02 + 0.06 * v) - s * hw * 0.03 * (1 - v)
                        ry = -hh * (0.84 - 0.30 * v)
                        ln = hh * (0.05 + 0.06 * rng.random()) * (0.7 + 0.5 * v)
                        fl = (0.2 + 0.6) * min(1.6, wind) * math.sin(2 * math.pi * tt * (1.3 + rng.random()) + i * 1.1) + swing * 0.6
                        dx = s * (0.22 + 0.3 * rng.random()) + sx * 0.2 + fl * 0.2
                        dy = 0.75 + 0.2 * rng.random()
                        dn = math.hypot(dx, dy)
                        dx, dy = dx / dn, dy / dn
                        ex_, ey_ = rx + dx * ln, ry + dy * ln
                        pc = (rx + dx * ln * 0.5 + s * ln * 0.12, ry + dy * ln * 0.5 - ln * 0.05)
                        _lock(ctx, (rx, ry), pc, (ex_, ey_), hh * (0.011 + 0.010 * rng.random()),
                              col if rng.random() < 0.55 else (light if rng.random() < 0.5 else G.shade(col, 0.85)))
                        ctx.new_path()
                        ctx.move_to(rx, ry)
                        ctx.curve_to(pc[0], pc[1], pc[0], pc[1], ex_, ey_)
                        ctx.set_source_rgba(*dark, 0.5)
                        ctx.set_line_width(P["lw"] * 0.2)
                        ctx.stroke()
                ctx.restore()
            front.append(Part("head", f_sil6, f_paint6, outline=False))
        else:
            front.append(Part("head", f_sil, None))
    elif style == "bun_white":
        def b_sil(ctx, C):
            sx, sy = sw(C)
            t = C.turn * hw * 0.1
            ctx.new_path()
            G.ellipse(ctx, t - C.turn * hw * 0.4 + sx * hw * 0.05, -hh * 1.0 + sy * hh * 0.02, hw * 0.48, hh * 0.24)
            G.smooth(ctx, [(t - hw * 1.08, -hh * 0.5), (t - hw * 1.08, -hh * 0.9), (t, -hh * 1.08), (t + hw * 1.08, -hh * 0.9),
                           (t + hw * 1.08, -hh * 0.5), (t + hw * 0.9, -hh * 0.4), (t - hw * 0.9, -hh * 0.4)])

        def b_paint(ctx, C):
            t = C.turn * hw * 0.1
            G.line(ctx, [(t - C.turn * hw * 0.4 - hw * 0.3, -hh * 1.02), (t - C.turn * hw * 0.4 + hw * 0.3, -hh * 0.96)],
                   P["lw"] * 0.7, G.shade(col, 0.75))
        back.append(Part("head", b_sil, b_paint))

        def f_sil(ctx, C):
            t = C.turn * hw * 0.1
            ctx.new_path()
            G.smooth(ctx, [(t - hw * 1.05, -hh * 0.5), (t - hw * 1.04, -hh * 0.85), (t - hw * 0.5, -hh * 1.06), (t + hw * 0.5, -hh * 1.06),
                           (t + hw * 1.04, -hh * 0.85), (t + hw * 1.05, -hh * 0.5), (t + hw * 0.94, -hh * 0.58), (t + hw * 0.78, -hh * 0.9),
                           (t, -hh * 0.99), (t - hw * 0.78, -hh * 0.9), (t - hw * 0.94, -hh * 0.58)])

        def f_paint(ctx, C):
            t = C.turn * hw * 0.1
            G.line(ctx, [(t, -hh * 1.06), (t, -hh * 0.91)], P["lw"] * 0.9, G.shade(col, 0.7))
            for s in (-1, 1):
                G.line(ctx, [(t + s * hw * 0.2, -hh * 1.0), (t + s * hw * 0.65, -hh * 0.88), (t + s * hw * 0.9, -hh * 0.66)],
                       P["lw"] * 0.6, G.shade(col, 0.75))
        front.append(Part("head", f_sil, f_paint))
    elif style == "spiky":
        def f_sil(ctx, C):
            sx, sy = sw(C)
            t = C.turn * hw * 0.1
            pts = [(t - hw * 1.05, -hh * 0.55), (t - hw * 1.0, -hh * 0.85)]
            n = 6
            for i in range(n):
                u = i / (n - 1)
                x = t - hw * 0.95 + u * hw * 1.9
                y = -hh * (1.02 + 0.06 * math.sin(math.pi * u))
                tip = (x + hw * 0.10 + sx * hw * 0.18 * (0.5 + u), y - hh * 0.11 + sy * hh * 0.04)
                pts += [(x, y), tip]
            pts += [(t + hw * 1.0, -hh * 0.85), (t + hw * 1.05, -hh * 0.55), (t + hw * 0.88, -hh * 0.66), (t + hw * 0.5, -hh * 0.78),
                    (t + hw * 0.1 + sx * hw * 0.1, -hh * 0.72), (t - hw * 0.25, -hh * 0.8), (t - hw * 0.6, -hh * 0.74), (t - hw * 0.9, -hh * 0.62)]
            ctx.new_path()
            G.smooth(ctx, pts, tension=0.25)

        def f_paint(ctx, C):
            t = C.turn * hw * 0.1
            G.line(ctx, [(t - hw * 0.4, -hh * 1.0), (t - hw * 0.1, -hh * 0.9)], P["lw"] * 0.8, G.shade(col, 1.6))
        front.append(Part("head", f_sil, f_paint))
    elif style == "pigtails":
        def b_sil(ctx, C):
            sx, sy = sw(C)
            t = C.turn * hw * 0.1
            ctx.new_path()
            G.smooth(ctx, [(t - hw * 1.1, -hh * 0.5), (t - hw * 1.1, -hh * 0.9), (t, -hh * 1.1), (t + hw * 1.1, -hh * 0.9),
                           (t + hw * 1.1, -hh * 0.5), (t, -hh * 0.4)])
            for s in (-1, 1):                               # the two pigtails swing from above the ears
                x0 = t + s * hw * 1.05
                tip = (x0 + s * hw * 0.55 + sx * hw * 0.5, -hh * 0.05 + sy * hh * 0.08)
                G.smooth(ctx, [(x0 - s * hw * 0.1, -hh * 0.72), (x0 + s * hw * 0.3, -hh * 0.62), (tip[0] + s * hw * 0.08, tip[1]),
                               (tip[0] - s * hw * 0.1, tip[1] + hh * 0.05), (x0 + s * hw * 0.05, -hh * 0.4)])

        def b_paint(ctx, C):
            sx, _ = sw(C)
            t = C.turn * hw * 0.1
            for s in (-1, 1):
                x0 = t + s * hw * 1.12
                ctx.new_path()
                for k in (-1, 1):
                    G.ellipse(ctx, x0 + k * hw * 0.12, -hh * 0.68, hw * 0.13, hh * 0.06, ang=k * 0.5)
                fill(ctx, G.rgb(spec["colours"].get("ribbon", "#d62839")))
                stroke(ctx, LINE, P["lw"] * 0.7)
        back.append(Part("head", b_sil, b_paint))

        def f_sil(ctx, C):
            sx, sy = sw(C)
            t = C.turn * hw * 0.1
            pts = [(t - hw * 1.06, -hh * 0.5), (t - hw * 1.05, -hh * 0.86), (t - hw * 0.5, -hh * 1.08), (t + hw * 0.5, -hh * 1.08),
                   (t + hw * 1.05, -hh * 0.86), (t + hw * 1.06, -hh * 0.5), (t + hw * 0.9, -hh * 0.62)]
            for i in range(5):                               # the fringe
                u = 1 - i / 4
                x = t - hw * 0.85 + u * hw * 1.7
                pts += [(x, -hh * (0.73 - 0.03 * math.sin(i * 1.7)) + sy * hh * 0.01), (x - hw * 0.2, -hh * 0.82)]
            pts += [(t - hw * 0.9, -hh * 0.62)]
            ctx.new_path()
            G.smooth(ctx, pts, tension=0.3)

        front.append(Part("head", f_sil, None))
    elif style == "open_long":                          # long loose hair (a ghost's): down to the waist, swaying
        def b_sil(ctx, C):
            sx, sy = sw(C)
            t = C.turn * hw * 0.1
            ctx.new_path()
            pts = [(t - hw * 1.15, -hh * 0.6), (t - hw * 1.12, -hh * 0.95), (t, -hh * 1.14), (t + hw * 1.12, -hh * 0.95),
                   (t + hw * 1.15, -hh * 0.6)]
            n = 7
            for i in range(n):                              # the ragged ends, each strand lock swinging a little later
                u = i / (n - 1)
                x = t + hw * (1.25 - 2.5 * u)
                lag = 0.6 + 0.4 * math.sin(i * 1.7)
                pts.append((x + sx * hw * 1.1 * lag, hh * (1.75 + 0.18 * math.sin(i * 2.3)) + sy * hh * 0.15))
                pts.append((x - hw * 0.18 + sx * hw * 0.9 * lag, hh * 1.45))
            pts += [(t - hw * 1.3, hh * 0.9), (t - hw * 1.2, -hh * 0.1)]
            G.smooth(ctx, pts, tension=0.35)

        def b_paint(ctx, C):
            sx, _ = sw(C)
            t = C.turn * hw * 0.1
            for k in (-0.6, 0.0, 0.6):
                G.line(ctx, [(t + k * hw, -hh * 0.6), (t + k * hw * 1.2 + sx * hw * 0.5, hh * 0.5),
                             (t + k * hw * 1.3 + sx * hw * 0.9, hh * 1.4)], P["lw"] * 0.6, G.shade(col, 1.5))
        back.append(Part("head", b_sil, b_paint))

        def f_sil(ctx, C):
            sx, sy = sw(C)
            t = C.turn * hw * 0.1
            ctx.new_path()
            for s_ in (-1, 1):                              # two curtains of hair over the sides of the face
                G.smooth(ctx, [(t + s_ * hw * 0.05, -hh * 1.12), (t + s_ * hw * 1.12, -hh * 0.95), (t + s_ * hw * 1.16, -hh * 0.4),
                               (t + s_ * hw * 1.1 + sx * hw * 0.2, hh * 0.35), (t + s_ * hw * 0.78 + sx * hw * 0.25, hh * 0.45),
                               (t + s_ * hw * 0.74, -hh * 0.2), (t + s_ * hw * 0.62, -hh * 0.72), (t + s_ * hw * 0.2, -hh * 0.96)],
                         tension=0.4)
        front.append(Part("head", f_sil, None))
    elif style in ("tiki", "shaved"):                   # shaven head; a tiki tuft at the back of the crown
        if style == "tiki":
            def b_sil(ctx, C):
                sx, sy = sw(C)
                t = C.turn * hw * 0.1
                ctx.new_path()
                G.smooth(ctx, [(t + hw * 0.05, -hh * 1.02), (t + hw * 0.25, -hh * 1.06), (t + hw * 0.5 + sx * hw * 0.4, -hh * 0.8),
                               (t + hw * 0.62 + sx * hw * 0.7, -hh * 0.55 + sy * hh * 0.05), (t + hw * 0.45 + sx * hw * 0.5, -hh * 0.62),
                               (t + hw * 0.3, -hh * 0.86)], tension=0.35)
            back.append(Part("head", b_sil, None))

        def f_paint_only(ctx, C):
            t = C.turn * hw * 0.1
            ctx.new_path()
            G.smooth(ctx, cap(C, 1.0, 1.0, 0.6))
            ctx.set_source_rgba(*col, 0.25)                  # a shadow of stubble
            ctx.fill()

        def f_sil(ctx, C):
            ctx.new_path()
            ctx.rectangle(0, 0, 0.01, 0.01)
        front.append(Part("head", f_sil, f_paint_only, outline=False))
    elif style == "jata":                               # a tantrik's matted locks: a tall knot and locks on the back
        def b_sil(ctx, C):
            sx, sy = sw(C)
            t = C.turn * hw * 0.1
            ctx.new_path()
            if HAIR_V7:                                 # (19 Dec 2026) no box: the sides swell and narrow like matted
                pts_ = [(t - hw * 1.1, -hh * 0.95), (t, -hh * 1.1), (t + hw * 1.1, -hh * 0.95)]   # ropes, and the
                for k in range(4):                      # bottom ends in ropes of different lengths
                    v = (k + 1) / 4
                    pts_.append((t + hw * (1.12 + 0.10 * math.sin(k * 2.1 + 0.5)) + sx * hw * 0.4 * v, -hh * 0.95 + hh * 1.45 * v))
                ends = [(1.05, 0.62), (0.62, 0.78), (0.2, 0.55), (-0.25, 0.72), (-0.68, 0.6), (-1.05, 0.7)]
                for i, (ex, ey) in enumerate(ends):
                    pts_.append((t + hw * ex + sx * hw * 0.35, hh * ey + hh * 0.04 * math.sin(i * 1.9)))
                    if i < len(ends) - 1:
                        pts_.append((t + hw * (ex + ends[i + 1][0]) / 2 + sx * hw * 0.3, hh * 0.38))
                for k in range(4):
                    v = 1 - (k + 1) / 5
                    pts_.append((t - hw * (1.12 + 0.10 * math.sin(k * 1.7 + 1.1)) + sx * hw * 0.4 * v, -hh * 0.95 + hh * 1.45 * v))
                G.smooth(ctx, pts_, tension=0.35)
            else:
                G.smooth(ctx, [(t - hw * 1.12, -hh * 0.55), (t - hw * 1.1, -hh * 0.95), (t, -hh * 1.1), (t + hw * 1.1, -hh * 0.95),
                               (t + hw * 1.12, -hh * 0.55), (t + hw * 1.25 + sx * hw * 0.4, hh * 0.55), (t + hw * 0.9 + sx * hw * 0.3, hh * 0.6),
                               (t, hh * 0.1), (t - hw * 0.9 + sx * hw * 0.3, hh * 0.6), (t - hw * 1.25 + sx * hw * 0.4, hh * 0.55)])
            G.ellipse(ctx, t + sx * hw * 0.06, -hh * 1.22, hw * 0.42, hh * 0.24)     # the knot on top

        def b_paint(ctx, C):
            t = C.turn * hw * 0.1
            for k in (-0.2, 0.15):
                G.line(ctx, [(t - hw * 0.35, -hh * (1.22 + k)), (t + hw * 0.35, -hh * (1.2 + k))], P["lw"] * 0.7, G.shade(col, 0.6))
            if "crescent_moon" in spec.get("accessories", []):   # the crescent moon in Shiva's locks
                ctx.new_path()
                ctx.arc(t - hw * 0.42, -hh * 1.2, hw * 0.2, math.pi * 0.35, math.pi * 1.65)
                ctx.arc_negative(t - hw * 0.36, -hh * 1.2, hw * 0.15, math.pi * 1.55, math.pi * 0.45)
                ctx.close_path()
                fill(ctx, (0.98, 0.97, 0.88))
                stroke(ctx, LINE, P["lw"] * 0.6)
        back.append(Part("head", b_sil, b_paint))

        def f_sil(ctx, C):
            ctx.new_path()
            G.smooth(ctx, cap(C, 1.08, 1.06, 0.5, 0.05))
        front.append(Part("head", f_sil, None))
    elif style in ("crop", "curly", "bun_black"):
        def f_sil(ctx, C):
            sx, sy = sw(C)
            ctx.new_path()
            if style == "curly":
                t = C.turn * hw * 0.1
                for i in range(9):
                    a = math.pi + i * math.pi / 8
                    G.ellipse(ctx, t + math.cos(a) * hw * 0.92, -hh * 0.72 + math.sin(a) * hh * 0.34, hw * 0.26, hh * 0.15)
            else:
                G.smooth(ctx, cap(C, 1.05 if style == "crop" else 1.07, 1.03, 0.6 if style == "crop" else 0.5))
            if style == "bun_black":
                t = C.turn * hw * 0.1
                G.ellipse(ctx, t - C.turn * hw * 0.4 + sx * hw * 0.04, -hh * 1.02, hw * 0.45, hh * 0.22)
        front.append(Part("head", f_sil, None))
    if FACE_V5 and style not in ("bald", "bald_sides", "none"):
        long_ = style in ("braid_long", "open_long", "jata", "bun_white", "bun_black", "pigtails")
        for p_ in back + front:
            if p_.bone == "head" and p_.sil is not None:
                if HAIR_V6:
                    p_.outline = False                    # the locks make the edge, not a marker line
                old_ = p_.paint
                tex_ = _hair_tex(p_.sil, col, P, long_=long_, style=style)

                def both(ctx, C, old_=old_, tex_=tex_):
                    if old_:                              # (19 Dec 2026) the strands + sheen ON TOP, not hidden
                        old_(ctx, C)
                    tex_(ctx, C)
                p_.paint = both
    headwear(spec, P, back, front)
    return back, front


def headwear(spec, P, back, front):
    """turbans and crowns for kings, ministers and guards; the gods' crown (mukut), peacock feather and halo;
    Ganesha's elephant ears and trunk. Colours: 'turban', 'crown' (default gold)."""
    acc = spec.get("accessories", [])
    hw, hh = P["head_w"] / 2, P["head_h"]
    cols = spec["colours"]

    def T(C):
        return C.turn * hw * 0.1

    if "gamchha_head" in acc:                             # a gamchha tied round the head (village men)
        def g_sil(ctx, C):
            t_ = T(C)
            G.smooth(ctx, [(t_ - hw * 1.04, -hh * 0.78), (t_ - hw * 0.6, -hh * 0.90), (t_ + hw * 0.6, -hh * 0.90),
                           (t_ + hw * 1.04, -hh * 0.78), (t_ + hw * 1.0, -hh * 0.67), (t_ + hw * 0.5, -hh * 0.76),
                           (t_ - hw * 0.5, -hh * 0.76), (t_ - hw * 1.0, -hh * 0.67)], tension=0.35)

        def g_paint(ctx, C):
            gc = G.rgb(cols.get("gamchha_head", "#b8312f"))
            ctx.save()
            ctx.new_path()
            g_sil(ctx, C)
            ctx.clip()
            _checks(ctx, T(C) - hw * 1.2, -hh * 1.0, T(C) + hw * 1.2, -hh * 0.6, gc, hh * 0.05, P["lw"] * 0.6)
            ctx.restore()
            ctx.new_path()                                   # the knot and a short tail at the side
            G.ellipse(ctx, T(C) + hw * 0.98, -hh * 0.74, hw * 0.13, hh * 0.07)
            fill(ctx, G.shade(gc, 0.85))
            stroke(ctx, LINE, P["lw"] * 0.8)
        front.append(Part("head", g_sil, g_paint))
    if "halo" in acc:                                     # a soft golden halo behind the head (no outline)
        def h_sil(ctx, C):
            ctx.arc(T(C), -hh * 0.62, hh * 0.95, 0, 2 * math.pi)

        def h_paint(ctx, C):
            ctx.new_path()
            g = cairo.RadialGradient(T(C), -hh * 0.62, hh * 0.3, T(C), -hh * 0.62, hh * 0.95)
            g.add_color_stop_rgba(0, 1.0, 0.9, 0.5, 0.0)
            g.add_color_stop_rgba(0.75, 1.0, 0.85, 0.35, 0.55)
            g.add_color_stop_rgba(1, 1.0, 0.85, 0.35, 0.0)
            ctx.set_source(g)
            ctx.arc(T(C), -hh * 0.62, hh * 0.95, 0, 2 * math.pi)
            ctx.fill()
        back.insert(0, Part("head", lambda ctx, C: None, h_paint, outline=False))
    if "elephant_head" in acc:                            # Ganesha: big ears behind, the trunk in front
        def e_sil(ctx, C):
            for s_ in (-1, 1):
                G.ellipse(ctx, T(C) + s_ * hw * 1.25, -hh * 0.55, hw * 0.7, hh * 0.5, ang=s_ * 0.2)

        def e_paint(ctx, C):
            ctx.new_path()
            e_sil(ctx, C)                       # (the base fill was the part's default colour)
            fill(ctx, G.shade(cols["skin"], 0.9), keep=False)
        back.append(Part("head", e_sil, e_paint))

        def tr_sil(ctx, C):
            sw_ = math.sin(C.st.get("t", 0.0) * 1.3) * hw * 0.12 + C.turn * hw * 0.3
            G.smooth(ctx, [(T(C) - hw * 0.22, -hh * 0.45), (T(C) + hw * 0.22, -hh * 0.45), (T(C) + hw * 0.18 + sw_, -hh * 0.05),
                           (T(C) + hw * 0.45 + sw_, hh * 0.18), (T(C) + hw * 0.32 + sw_, hh * 0.25), (T(C) + sw_ * 0.5, hh * 0.02),
                           (T(C) - hw * 0.18, -hh * 0.2)], tension=0.4)

        def tr_paint(ctx, C):
            ctx.new_path()
            tr_sil(ctx, C)                       # (the base fill was the part's default colour)
            fill(ctx, G.rgb(cols["skin"]), keep=False)
            G.line(ctx, [(T(C) + hw * 0.3, -hh * 0.3), (T(C) + hw * 0.55, -hh * 0.18)], P["lw"] * 3, (0.97, 0.95, 0.88))
        front.append(Part("head", tr_sil, tr_paint))
    if "turban" in acc:
        tc = G.rgb(cols.get("turban", "#f2efe6"))

        def t_sil(ctx, C):
            t = T(C)
            G.smooth(ctx, [(t - hw * 1.08, -hh * 0.72), (t - hw * 1.12, -hh * 1.0), (t - hw * 0.6, -hh * 1.3), (t + hw * 0.4, -hh * 1.32),
                           (t + hw * 1.1, -hh * 1.05), (t + hw * 1.06, -hh * 0.72), (t, -hh * 0.8)], tension=0.4)

        def t_paint(ctx, C):
            t = T(C)
            ctx.new_path()
            t_sil(ctx, C)                       # (the base fill was the part's default colour)
            fill(ctx, tc, keep=False)
            for k in range(3):
                G.line(ctx, [(t - hw * 1.0, -hh * (0.8 + 0.12 * k)), (t, -hh * (0.92 + 0.14 * k)), (t + hw * 1.0, -hh * (0.82 + 0.12 * k))],
                       P["lw"] * 0.9, G.shade(tc, 0.7))
            if "jewel" in acc or "plume" in acc:
                ctx.new_path()
                G.ellipse(ctx, t + C.turn * hw * 0.25, -hh * 1.0, hw * 0.12, hh * 0.08)
                fill(ctx, G.rgb("#c62828"))
                stroke(ctx, LINE, P["lw"] * 0.7)
            if "plume" in acc:
                sw_ = math.sin(C.st.get("t", 0.0) * 2.0) * hw * 0.08
                G.line(ctx, [(t + C.turn * hw * 0.25, -hh * 1.08), (t + hw * 0.1 + sw_, -hh * 1.35), (t + hw * 0.35 + sw_ * 2, -hh * 1.55)],
                       P["lw"] * 3.2, (0.98, 0.98, 0.96))
        front.append(Part("head", t_sil, t_paint))
    if "crown" in acc or "mukut" in acc:
        cc = G.rgb(cols.get("crown", "#e0b030"))
        tall = 0.55 if "mukut" in acc else 0.35

        def c_sil(ctx, C):
            t = T(C)
            pts = [(t - hw * 0.9, -hh * 0.82), (t - hw * 0.95, -hh * (0.95 + tall * 0.6))]
            for k in range(5):
                x = t - hw * 0.7 + k * hw * 0.35
                pts += [(x, -hh * (0.95 + tall * (1.0 if k == 2 else 0.75))), (x + hw * 0.17, -hh * (0.95 + tall * 0.45))]
            pts += [(t + hw * 0.95, -hh * (0.95 + tall * 0.6)), (t + hw * 0.9, -hh * 0.82)]
            ctx.move_to(*pts[0])
            for p in pts[1:]:
                ctx.line_to(*p)
            ctx.close_path()

        def c_paint(ctx, C):
            t = T(C)
            ctx.new_path()
            c_sil(ctx, C)                       # (the base fill was the part's default colour)
            fill(ctx, cc, keep=False)
            G.line(ctx, [(t - hw * 0.9, -hh * 0.9), (t + hw * 0.9, -hh * 0.9)], P["lw"] * 2.5, G.shade(cc, 0.7))
            for k, c in ((-1, "#c62828"), (0, "#1e88e5"), (1, "#2e7d32")):
                ctx.new_path()
                G.ellipse(ctx, t + k * hw * 0.45, -hh * 1.0, hw * 0.09, hh * 0.06)
                fill(ctx, G.rgb(c))
                stroke(ctx, LINE, P["lw"] * 0.6)
            if "peacock_feather" in acc:                  # Krishna's peacock feather
                sw_ = math.sin(C.st.get("t", 0.0) * 1.7) * hw * 0.06
                G.line(ctx, [(t + hw * 0.3, -hh * (1.0 + tall)), (t + hw * 0.5 + sw_, -hh * (1.25 + tall))], P["lw"] * 1.5, G.rgb("#2a6a3a"))
                ctx.new_path()
                G.ellipse(ctx, t + hw * 0.55 + sw_, -hh * (1.32 + tall), hw * 0.16, hh * 0.13, ang=0.4)
                fill(ctx, G.rgb("#2a9a6a"))
                stroke(ctx, LINE, P["lw"] * 0.6)
                ctx.new_path()
                G.ellipse(ctx, t + hw * 0.56 + sw_, -hh * (1.32 + tall), hw * 0.07, hh * 0.06)
                fill(ctx, G.rgb("#1a3a9a"), keep=False)
        front.append(Part("head", c_sil, c_paint))


# ----------------------------------------------------------------------------------------------- body

def torso_pts(P, spec, C, hem):
    T = P["torso"]
    k = 1.0 - 0.10 * abs(C.body_turn)
    sh, ch, wa, hp = P["shoulder"] * k, P["chest"] * k, P["waist"] * k, P["hip"] * k
    belly = min(P["belly"], 0.07) if STYLE_V4 else P["belly"]     # (V4: a round belly, never a sack)
    nw = P["head_w"] * 0.17
    if STYLE_V4 and spec.get("gender") != "female" and not any(w in str(spec.get("category", ""))
                                                                 for w in ("female", "girl", "woman")):
        # (14 Dec 2026, owner: "body shape gulo jeno realistic") a man's kurta falls from the shoulders: never wider
        # at the hips than at the chest, a straight hem (it read as a sack / a ball)
        ch = min(ch, sh * 1.0)
        wa = min(wa, sh * 0.93)
        hp = min(hp, sh * 0.97)
    if os.getenv("TVTOON_SHAPE_V2", "1") != "0":
        # (owner 29 Nov 2026: 'no low-effort look') real shoulders that slope down from the neck instead of a flat box
        # top, and a round belly that is widest at the middle and tucks in at the hem (it looked like a sack)
        # a body: the chest is the widest part of a slim man, the waist goes in, the hips come out a little
        waist_in = 0.93 if belly < 0.05 else 1.0
        if STYLE_V3:                    # v3: the belly is round in the MIDDLE and the shirt falls straight to the hem
            right = [(max(hp, wa) * (1.0 - 0.10 * min(1.0, belly * 4)), hem),       # (the low bulge read as a pillow)
                     (max(hp, wa * waist_in) * (1 + belly * 0.55), -0.14 * T),
                     (wa * waist_in * (1 + belly * 1.0), -0.38 * T), (ch * (1 + belly * 0.35), -0.60 * T),
                     (sh * 0.99, -T * 0.80), (sh * 0.92, -T * 0.90), (sh * 0.70, -T * 0.965), (nw * 1.55, -T * 1.02)]
            left = [(-x, y) for x, y in reversed(right)]
            if STYLE_V4:                # a straight hem (two points on it), not a round bottom
                return [(right[0][0] * 0.35, hem)] + right + [(0, -T * 1.0)] + left + [(-right[0][0] * 0.35, hem)]
            return right + [(0, -T * 1.0)] + left
        right = [(max(hp, wa) * (1.0 - 0.18 * min(1.0, belly * 4)), hem), (max(hp, wa * waist_in) * (1 + belly * 1.25), -0.14 * T),
                 (wa * waist_in * (1 + belly * 0.9), -0.36 * T), (ch * (1 + belly * 0.3), -0.60 * T), (sh * 0.99, -T * 0.80),
                 (sh * 0.92, -T * 0.90), (sh * 0.70, -T * 0.965), (nw * 1.55, -T * 1.02)]
    else:
        right = [(hp * 1.0, hem), (wa * (1 + belly), -0.18 * T), (wa * (1 + belly * 0.5), -0.42 * T), (ch, -0.66 * T),
                 (sh, -T * 0.85), (sh * 0.86, -T * 0.96), (sh * 0.55, -T * 1.01), (nw * 1.3, -T * 1.03)]
    left = [(-x, y) for x, y in reversed(right)]
    return right + [(0, -T * 1.0)] + left


def _muscles(ctx, P, C, skin, lw, k=0.6):
    """a bare, strong chest: pectorals, the breastbone, the six-pack, the obliques (in the skin's own shade)"""
    T = P["torso"]
    sh, wa = P["shoulder"], P["waist"]
    m = G.shade(skin, 0.72)
    hl = _lift(skin, 0.18)
    w_ = lw * (0.6 + 0.5 * k)
    if k < 0.15:                                   # (16 Dec 2026) an ordinary bare body: a soft chest line + the navel only
        for s_ in (-1, 1):
            G.line(ctx, [(s_ * sh * 0.14, -T * 0.68), (s_ * sh * 0.42, -T * 0.64), (s_ * sh * 0.58, -T * 0.7)], w_ * 0.7, m)
        ctx.new_path()
        G.ellipse(ctx, 0, -T * 0.16, lw * 0.8, lw * 1.0)
        fill(ctx, m, keep=False)
        return
    for s_ in (-1, 1):
        G.line(ctx, [(s_ * sh * 0.06, -T * 0.86), (s_ * sh * 0.22, -T * 0.66), (s_ * sh * 0.5, -T * 0.64),
                     (s_ * sh * 0.68, -T * 0.74)], w_, m)                                  # the pectoral's lower edge
        G.line(ctx, [(s_ * sh * 0.18, -T * 0.86), (s_ * sh * 0.45, -T * 0.82)], w_ * 0.8, hl)   # its light
        for r_ in range(3):                                                                # the abdominal blocks
            y_ = -T * (0.50 - 0.13 * r_)
            G.line(ctx, [(s_ * wa * 0.08, y_), (s_ * wa * 0.24, y_ + T * 0.01), (s_ * wa * 0.34, y_ - T * 0.005)], w_ * 0.8, m)
        G.line(ctx, [(s_ * wa * 0.62, -T * 0.58), (s_ * wa * 0.52, -T * 0.32), (s_ * wa * 0.36, -T * 0.08)], w_ * 0.8, m)
    G.line(ctx, [(0, -T * 0.86), (0, -T * 0.62)], w_ * 0.7, m)
    G.line(ctx, [(0, -T * 0.56), (0, -T * 0.16)], w_ * 0.6, m)
    ctx.new_path()
    G.ellipse(ctx, 0, -T * 0.1, lw * 0.9, lw * 1.2)
    fill(ctx, m, keep=False)


def _midriff(spec):
    """a bare midriff under a saree only when the character's own design asks for it (V6)"""
    return (not DRESS_V6) or bool((spec.get("costume") or {}).get("midriff"))


def _cuff(ctx, half, y, r, col, C, cos, lw):
    """a rolled / turned-back sleeve cuff: a band a little lighter than the sleeve with its two edges"""
    band = r * 0.55
    border = C.col.get("border") if cos.get("type") == "saree" else None
    ctx.save()
    ctx.new_path()
    ctx.rectangle(-half * 1.12, y - band, half * 2.24, band)
    fill(ctx, border if border is not None else G.shade(col, 1.07), keep=False)
    ctx.restore()
    G.line(ctx, [(-half * 1.12, y - band), (0, y - band + r * 0.1), (half * 1.12, y - band)], lw * 0.7, G.shade(col, 0.55))
    G.line(ctx, [(-half * 1.15, y), (0, y + r * 0.15), (half * 1.15, y)], lw * 0.9, LINE)


def _kurta_v6(ctx, P, C, main, nw, hem, lw):
    """a kurta: a round band collar, a placket with three buttons, side slits at the hem"""
    T, H = P["torso"], P["H"]
    up = [(-nw * 1.62, -T * 1.045), (0, -T * 0.985), (nw * 1.62, -T * 1.045)]
    lo = [(nw * 1.72, -T * 0.975), (0, -T * 0.905), (-nw * 1.72, -T * 0.975)]
    ctx.new_path()
    G.smooth(ctx, up + lo, tension=0.35)
    fill(ctx, G.shade(main, 1.05))
    stroke(ctx, LINE, lw * 0.8)
    pw = nw * 0.42                                          # the placket
    ctx.new_path()
    ctx.rectangle(-pw, -T * 0.905, pw * 2, T * 0.40)
    fill(ctx, G.shade(main, 1.03))
    stroke(ctx, G.shade(main, 0.58), lw * 0.6)
    G.line(ctx, [(0, -T * 0.99), (0, -T * 0.905)], lw * 0.7, LINE)
    for k in range(3):
        by = -T * (0.84 - 0.12 * k)
        ctx.new_path()
        G.ellipse(ctx, 0, by, lw * 0.95, lw * 0.95)
        fill(ctx, G.shade(main, 0.62))
        if FACE_V5:
            _button_shine(ctx, 0, by, lw * 0.95)
    for sgn in (-1, 1):                                     # the side slits
        x = sgn * P["hip"] * 0.97
        G.line(ctx, [(x, hem - H * 0.10), (x * 1.01, hem)], lw * 0.75, LINE)
        G.line(ctx, [(x - sgn * lw * 1.2, hem - H * 0.10), (x - sgn * lw * 1.4, hem - H * 0.005)], lw * 0.4, G.shade(main, 0.7))


def _dots(ctx, x0, y0, x1, y1, col, step, rad):
    ctx.set_source_rgb(*col)
    y, k = y0, 0
    while y < y1:
        x = x0 + (step * 0.5 if k % 2 else 0)
        while x < x1:
            ctx.new_path()
            ctx.arc(x, y, rad, 0, 2 * math.pi)
            ctx.fill()
            x += step
        y += step * 0.86
        k += 1


def _saree_skirt_v6(ctx, P, C, pts, main, lw, H):
    """(clipped to the saree skirt) a printed dot pattern and the pleats fanning out from the waist"""
    dotc = C.col.get("print") or tuple(min(1.0, c * 0.55 + 0.45) for c in C.col["border"])
    _dots(ctx, -P["hip"] * 3, -P["pelvis_up"] * 1.4, P["hip"] * 3, pts[5][1] - H * 0.05, dotc, P["hip"] * 0.24, lw * 0.9)
    hy = pts[5][1]
    sw = C.st.get("cloth", 0) * P["hip"] * 0.1
    cx = P["waist"] * 0.25                                  # the pleats sit a little to one side of the middle
    for k in range(-2, 3):
        x0 = cx + k * P["hip"] * 0.045
        x1 = cx + k * P["hip"] * 0.14 + sw
        G.line(ctx, [(x0, -P["pelvis_up"] * 0.4), (x0 + (x1 - x0) * 0.5, H * 0.12), (x1, hy - H * 0.05)],
               lw * 0.6, G.shade(main, 0.62))
    ctx.new_path()                                          # the pleats' own shadow on one side
    ctx.move_to(cx - P["hip"] * 0.09, -P["pelvis_up"] * 0.4)
    ctx.line_to(cx - P["hip"] * 0.30 + sw, hy - H * 0.05)
    ctx.line_to(cx - P["hip"] * 0.15 + sw, hy - H * 0.05)
    ctx.line_to(cx - P["hip"] * 0.03, -P["pelvis_up"] * 0.4)
    ctx.close_path()
    ctx.set_source_rgba(0, 0, 0, 0.10)
    ctx.fill()


def _pallu_v6(ctx, P, C, lw, torso=None):
    """the pallu: a WIDE band from the right waist up across the chest and over the left shoulder, a border along
    both edges, the dot print; it covers the chest and the midriff like a real draped saree"""
    T, H = P["torso"], P["H"]
    sh, wa = P["shoulder"], P["waist"]
    col, bord = C.col["saree"], C.col["border"]
    band = [(wa * 1.12, -T * 0.02), (wa * 1.05, P["pelvis_up"] * 0.35), (-wa * 0.15, -T * 0.10), (-sh * 0.70, -T * 0.62),
            (-sh * 1.06, -T * 0.97), (-sh * 0.55, -T * 1.07), (-sh * 0.05, -T * 0.86), (sh * 0.62, -T * 0.42)]

    def path(c):
        G.smooth(c, band, tension=0.35)
    if torso is not None:                                   # below the blouse the saree itself wraps the waist
        ctx.save()
        ctx.new_path()
        torso(ctx)
        ctx.clip()
        ctx.new_path()
        ctx.rectangle(-5000, -T * 0.25, 10000, 5000)
        fill(ctx, col, keep=False)
        dotc0 = C.col.get("print") or tuple(min(1.0, c * 0.55 + 0.45) for c in bord)
        _dots(ctx, -sh * 1.4, -T * 0.25, sh * 1.4, P["pelvis_up"] * 0.6, dotc0, P["hip"] * 0.24, lw * 0.9)
        G.line(ctx, [(-5000, -T * 0.25), (5000, -T * 0.25)], lw * 0.7, G.shade(col, 0.6))
        ctx.restore()
    ctx.new_path()
    path(ctx)
    fill(ctx, col)
    ctx.save()
    ctx.new_path()
    path(ctx)
    ctx.clip()
    dotc = C.col.get("print") or tuple(min(1.0, c * 0.55 + 0.45) for c in bord)
    _dots(ctx, -sh * 1.4, -T * 1.15, sh * 1.4, P["pelvis_up"] * 0.5, dotc, P["hip"] * 0.24, lw * 0.9)
    bw = H * 0.016                                          # borders along both long edges
    G.line(ctx, [(wa * 1.10, P["pelvis_up"] * 0.30), (-wa * 0.12, -T * 0.08), (-sh * 0.72, -T * 0.60), (-sh * 1.06, -T * 0.96)],
           bw, bord)
    G.line(ctx, [(wa * 1.14, -T * 0.04), (sh * 0.60, -T * 0.44), (-sh * 0.06, -T * 0.88), (-sh * 0.55, -T * 1.08)],
           bw, bord)
    G.line(ctx, [(sh * 0.3, -T * 0.40), (-sh * 0.45, -T * 0.80)], lw * 0.6, G.shade(col, 0.68))   # one soft fold
    G.line(ctx, [(wa * 0.6, -T * 0.10), (-sh * 0.2, -T * 0.55)], lw * 0.5, G.shade(col, 0.72))
    ctx.restore()
    ctx.new_path()
    path(ctx)
    stroke(ctx, LINE, lw * 0.9)


def _accessories_v6(ctx, P, C, spec, acc, main, hem, lw, typ):
    T, H = P["torso"], P["H"]
    sh = P["shoulder"]
    if "nehru_vest" in acc:                                 # a sleeveless jacket over the kurta, open in front
        vc = C.col.get("vest", G.rgb("#3a3330"))
        nw_ = P["head_w"] * 0.24
        vh = min(hem, P["pelvis_up"] * 0.35)
        for s_ in (-1, 1):
            pts = [(s_ * nw_ * 1.5, -T * 1.03), (s_ * sh * 0.78, -T * 0.99), (s_ * sh * 1.02, -T * 0.86),
                   (s_ * P["chest"] * 0.92, -T * 0.62), (s_ * P["waist"] * 1.05, -T * 0.2), (s_ * P["hip"] * 0.98, vh),
                   (s_ * nw_ * 0.18, vh + H * 0.005), (s_ * nw_ * 0.18, -T * 0.78), (s_ * nw_ * 1.0, -T * 0.96)]
            ctx.new_path()
            G.smooth(ctx, pts, tension=0.18)
            fill(ctx, vc)
            stroke(ctx, LINE, lw * 0.9)
            G.line(ctx, [(s_ * sh * 0.62, -T * 0.97), (s_ * P["chest"] * 0.55, -T * 0.55), (s_ * P["waist"] * 0.6, -T * 0.05)],
                   lw * 0.5, G.shade(vc, 1.35))                # a seam that catches the light
            ctx.new_path()                                    # a small pocket
            ctx.rectangle(s_ * P["chest"] * 0.30 - P["chest"] * 0.14, -T * 0.32, P["chest"] * 0.28, lw * 1.3)
            fill(ctx, G.shade(vc, 1.3), keep=False)
        for k in range(4):
            ctx.new_path()
            G.ellipse(ctx, -nw_ * 0.18, -T * (0.70 - 0.17 * k), lw * 0.9, lw * 0.9)
            fill(ctx, G.rgb("#c9b48a"))
    if "snake_neck" in acc:                                 # a cobra round the neck, its hood raised over a shoulder
        sc_ = G.rgb("#3a6a5a")
        nw_ = P["head_w"] * 0.2
        pts = [(-sh * 0.62, -T * 0.92), (-nw_ * 1.6, -T * 0.80), (0, -T * 0.76), (nw_ * 1.6, -T * 0.80), (sh * 0.55, -T * 0.92),
               (sh * 0.70, -T * 1.06)]
        G.line(ctx, pts, P["arm_r"] * 0.62, LINE)
        G.line(ctx, pts, P["arm_r"] * 0.46, sc_)
        for k_ in range(1, 5):                                 # scales
            x_, y_ = pts[k_]
            G.line(ctx, [(x_ - P["arm_r"] * 0.1, y_ - P["arm_r"] * 0.08), (x_ + P["arm_r"] * 0.1, y_ + P["arm_r"] * 0.08)],
                   lw * 0.5, G.shade(sc_, 1.4))
        hx_, hy_ = sh * 0.72, -T * 1.12
        ctx.new_path()
        G.ellipse(ctx, hx_, hy_, P["arm_r"] * 0.55, P["arm_r"] * 0.62)
        fill(ctx, sc_)
        stroke(ctx, LINE, lw * 0.8)
        for s_ in (-1, 1):
            ctx.new_path()
            G.ellipse(ctx, hx_ + s_ * P["arm_r"] * 0.2, hy_ - P["arm_r"] * 0.1, P["arm_r"] * 0.07, P["arm_r"] * 0.07)
            fill(ctx, (0.95, 0.85, 0.2), keep=False)
    if "patched" in acc:                                    # worn clothes: two square patches with stitches
        for (px, py, ang) in ((-sh * 0.45, -T * 0.42, 0.12), (sh * 0.35, -T * 0.15, -0.1)):
            ctx.save()
            ctx.translate(px, py)
            ctx.rotate(ang)
            q = P["chest"] * 0.13
            ctx.new_path()
            ctx.rectangle(-q, -q * 0.85, q * 2, q * 1.7)
            fill(ctx, G.shade(main, 0.88))
            stroke(ctx, G.shade(main, 0.5), lw * 0.6)
            ctx.set_dash([lw * 1.2, lw * 1.0])
            ctx.new_path()
            ctx.rectangle(-q * 0.78, -q * 0.65, q * 1.56, q * 1.3)
            ctx.set_source_rgb(*G.shade(main, 0.5))
            ctx.set_line_width(lw * 0.45)
            ctx.stroke()
            ctx.set_dash([])
            ctx.restore()
    if "gamchha_shoulder" in acc:                           # a checked gamchha over one shoulder, hanging in front
        gc = C.col.get("gamchha_shoulder", C.col.get("gamchha", G.rgb("#c8342c")))
        x0 = sh * 0.46
        gw = sh * 0.46
        sw_ = C.st.get("cloth", 0.0) * gw * 0.3
        lo = T * 0.02
        pts = [(x0 - gw * 0.55, -T * 1.06), (x0 + gw * 0.75, -T * 1.02), (x0 + gw * 0.58 + sw_, lo),
               (x0 - gw * 0.42 + sw_, lo)]
        ctx.save()
        ctx.new_path()
        G.smooth(ctx, pts, tension=0.12)
        fill(ctx, gc, keep=True)
        ctx.clip()
        _checks(ctx, x0 - gw, -T * 1.1, x0 + gw, lo + T * 0.05, gc, gw * 0.3, lw * 0.6)
        ctx.restore()
        ctx.new_path()
        G.smooth(ctx, pts, tension=0.12)
        stroke(ctx, LINE, lw * 0.8)
        for k in range(7):                                  # the fringe
            fx = x0 - gw * 0.45 + sw_ + gw * (0.05 + 0.14 * k)
            G.line(ctx, [(fx, lo), (fx + sw_ * 0.3, lo + T * 0.05)], lw * 0.55, G.shade(gc, 0.6))


def body_parts(spec, P):
    """the body group: lower garment, skirt, torso (with costume details), neck"""
    cos = spec["costume"]
    typ = cos["type"]
    T, H = P["torso"], P["H"]
    parts = []
    lw = P["lw"]

    # neck
    def neck_sil(ctx, C):
        ctx.new_path()
        ctx.save()
        ctx.scale(1, -1)
        G.capsule(ctx, P["neck"] * 1.6 + P["head_w"] * 0.1, P["head_w"] * NECK_W[0], P["head_w"] * NECK_W[1])
        ctx.restore()

    def neck_paint(ctx, C):
        ctx.save()
        ctx.new_path()
        ctx.save()
        ctx.scale(1, -1)
        G.capsule(ctx, P["neck"] * 1.6 + P["head_w"] * 0.1, P["head_w"] * NECK_W[0], P["head_w"] * NECK_W[1])
        ctx.restore()
        ctx.clip()
        ctx.new_path()
        ctx.rectangle(-P["head_w"], -P["neck"] * 1.6, P["head_w"] * 2, P["neck"] * 0.9)
        fill(ctx, G.shade(C.col["skin"], 0.85), keep=False)
        ctx.restore()
    neck = Part("neck", neck_sil, neck_paint)

    # lower garment over the hips (covers the thigh tops)
    if typ in ("shirt_trousers", "tshirt_shorts", "kurta_dhoti"):
        gcol = "trousers" if typ == "shirt_trousers" else "shorts" if typ == "tshirt_shorts" else "dhoti"

        def pel_sil(ctx, C):
            hp = P["hip"] * (1 - 0.1 * abs(C.body_turn))
            if typ == "kurta_dhoti" and os.getenv("TVTOON_KURTA_FALL", "1") != "0" and not cos.get("bare") \
                    and cos.get("sleeve") != "none":
                hp = min(hp, P["shoulder"] * 0.82)          # (19 Dec 2026) hidden under the kurta, never beside it
            ctx.new_path()
            G.smooth(ctx, [(-hp * 0.97, -P["pelvis_up"] * 1.2), (hp * 0.97, -P["pelvis_up"] * 1.2), (hp * 0.99, H * 0.03),
                           (hp * 0.45, H * 0.055), (0, H * 0.045), (-hp * 0.45, H * 0.055), (-hp * 0.99, H * 0.03)], tension=0.15)

        def pel_paint(ctx, C):
            G.line(ctx, [(0, -P["pelvis_up"] * 0.6), (0, H * 0.04)], lw * 0.7, G.shade(C.col[gcol], 0.6))
        parts.append(Part("root", pel_sil, pel_paint))

    if typ == "kurta_dhoti" and STYLE_V4:
        # (owner, 14 Dec 2026: "dress jeno realistic indian traditional hoi") a real DHOTI: one loose cloth draped
        # round both thighs down past the knees (not two tubes), the pleated front fold (kochi) hanging in the
        # middle to the shins, soft folds - it follows the knees as the legs move
        lungi = cos.get("lower") == "lungi"

        def dh_pts(C):
            ka = C.local("root", *C.sk.joint(C.W, "shin_a", 0.0))
            if lungi:                                       # a lungi: a straight checked tube to the mid-shin
                kb_ = C.local("root", *C.sk.joint(C.W, "shin_b", 0.0))
                r_ = P["leg_r"]
                lo_ = max(ka[1], kb_[1]) + P["shin"] * 0.55
                xl, xr = min(ka[0], kb_[0]) - r_ * 1.5, max(ka[0], kb_[0]) + r_ * 1.5
                sw_ = C.st.get("cloth", 0.0) * r_ * 0.5
                return [(-P["hip"] * 1.03, -P["pelvis_up"] * 1.1), (P["hip"] * 1.03, -P["pelvis_up"] * 1.1),
                        (max(P["hip"] * 1.08, xr), H * 0.06), (xr + sw_, lo_ - r_ * 0.3), ((xl + xr) / 2 + sw_, lo_),
                        (xl + sw_, lo_ - r_ * 0.3), (min(-P["hip"] * 1.08, xl), H * 0.06)]
            kb = C.local("root", *C.sk.joint(C.W, "shin_b", 0.0))
            r = P["leg_r"]
            hp = P["hip"] * 1.02
            if os.getenv("TVTOON_KURTA_FALL", "1") != "0" and not cos.get("bare") and cos.get("sleeve") != "none":
                hp = min(hp, P["shoulder"] * 0.84)          # (19 Dec 2026) the dhoti's top stays under the kurta
            top = -P["pelvis_up"] * 1.1
            lo_a, lo_b = ka[1] + P["shin"] * 0.18, kb[1] + P["shin"] * 0.18
            if cos.get("lower") == "langot":                # (Hanuman's / a wrestler's short dhoti: above the knees)
                lo_a, lo_b = ka[1] - P["thigh"] * 0.22, kb[1] - P["thigh"] * 0.22
            mid_y = min(ka[1], kb[1]) - P["thigh"] * 0.12
            sway = C.st.get("cloth", 0.0) * r * 0.6
            l_, r_ = (ka, lo_a, -1) if ka[0] <= kb[0] else (kb, lo_b, -1), (kb, lo_b, 1) if ka[0] <= kb[0] else (ka, lo_a, 1)
            (kl, yl, _), (kr, yr, _) = l_, r_
            # (14 Dec 2026: the first drape read as a balloon skirt) closer to the legs, a clear gap between the knees
            return [(-hp, top), (hp, top), (hp * 1.0, H * 0.05), (kr[0] + r * 1.3 + sway, yr - r * 0.2),
                    (kr[0] + r * 1.0 + sway, yr + r * 0.25), (kr[0] - r * 0.8 + sway, yr + r * 0.1),
                    ((kl[0] + kr[0]) / 2 + sway, mid_y - P["thigh"] * 0.18), (kl[0] + r * 0.8 + sway, yl + r * 0.1),
                    (kl[0] - r * 1.0 + sway, yl + r * 0.25), (kl[0] - r * 1.3 + sway, yl - r * 0.2),
                    (-hp * 1.0, H * 0.05)]

        def dh_sil(ctx, C):
            ctx.new_path()
            G.smooth(ctx, dh_pts(C), tension=0.25 if lungi else 0.32)

        def dh_paint(ctx, C):
            main = C.col["dhoti"]
            pts = dh_pts(C)
            if lungi:
                ctx.save()
                ctx.new_path()
                G.smooth(ctx, pts, tension=0.25)
                ctx.clip()
                xs_ = [p_[0] for p_ in pts]
                ys_ = [p_[1] for p_ in pts]
                _checks(ctx, min(xs_), min(ys_), max(xs_), max(ys_), main, P["leg_r"] * 0.55, lw * 0.6)
                ctx.restore()
                G.line(ctx, [(-P["hip"] * 0.2, -P["pelvis_up"] * 0.9), (P["hip"] * 0.1, H * 0.06)], lw * 0.6, G.shade(main, 0.6))
                return
            shadow_side(ctx, lambda c: G.smooth(c, dh_pts(C), tension=0.32), G.shade(main, 0.86), -P["hip"] * 0.3, 0)
            if cos.get("pattern") == "tiger":                # Shiva's tiger skin: dark wavy stripes
                ctx.save()
                ctx.new_path()
                G.smooth(ctx, pts, tension=0.32)
                ctx.clip()
                xs_, ys_ = [p_[0] for p_ in pts], [p_[1] for p_ in pts]
                for k_ in range(9):
                    yy_ = min(ys_) + (max(ys_) - min(ys_)) * (k_ + 0.5) / 9
                    G.line(ctx, [(min(xs_), yy_), (min(xs_) * 0.4, yy_ + P["leg_r"] * 0.35 * (-1) ** k_), (0, yy_),
                                 (max(xs_) * 0.4, yy_ - P["leg_r"] * 0.35 * (-1) ** k_), (max(xs_), yy_)],
                           P["leg_r"] * 0.22, (0.12, 0.08, 0.06))
                ctx.restore()
            fold = G.shade(main, 0.72)
            r = P["leg_r"]
            for (kx, ky) in (pts[4], pts[8]):                  # the cloth gathers round each knee
                G.line(ctx, [(kx * 0.55, H * 0.06), (kx * 0.92, ky - r * 1.2)], lw * 0.55, fold)
                G.line(ctx, [(kx * 0.3, H * 0.09), (kx * 0.75, ky - r * 0.4)], lw * 0.45, fold)
            # the kochi: the pleated front fold from the waist down the middle, its hem in a zigzag
            cy0, cy1 = -P["pelvis_up"] * 0.6, pts[6][1] + (P["thigh"] * 0.45 if cos.get("lower") == "langot" else P["shin"] * 0.75)
            w0, w1 = P["hip"] * 0.12, P["hip"] * 0.17
            sw = C.st.get("cloth", 0.0) * r * 0.8
            kp = [(-w0, cy0), (w0, cy0), (w1 + sw, cy1 - r * 0.3), (w1 * 0.5 + sw, cy1), (sw, cy1 - r * 0.35),
                  (-w1 * 0.5 + sw, cy1), (-w1 + sw, cy1 - r * 0.3)]
            ctx.new_path()
            G.smooth(ctx, kp, tension=0.2)
            fill(ctx, G.shade(main, 1.04), keep=True)
            stroke(ctx, LINE, lw * 1.2)
            for k in (-1, 0, 1):
                G.line(ctx, [(k * w0 * 0.55, cy0 + r), (k * w1 * 0.6 + sw, cy1 - r * 0.5)], lw * 0.45, fold)
            if C.col.get("border") is not None:                # a thin coloured border along the kochi's edge
                G.line(ctx, [(w0, cy0), (w1 + sw, cy1 - r * 0.3)], lw * 0.9, C.col["border"])
            if "kamarbandh" in spec.get("accessories", []):   # a golden waist sash with its knot
                gold = G.rgb(spec["colours"].get("crown", "#e0b030"))
                yb_ = -P["pelvis_up"] * 1.02
                ctx.new_path()
                G.smooth(ctx, [(-P["hip"] * 1.04, yb_ - H * 0.012), (P["hip"] * 1.04, yb_ - H * 0.012),
                               (P["hip"] * 1.05, yb_ + H * 0.016), (-P["hip"] * 1.05, yb_ + H * 0.016)], tension=0.1)
                fill(ctx, gold)
                stroke(ctx, LINE, lw * 0.8)
                for s_ in (-1, 1):
                    G.line(ctx, [(s_ * P["hip"] * 0.15, yb_ + H * 0.01), (s_ * P["hip"] * 0.22 + sw, yb_ + H * 0.07)],
                           lw * 2.2, G.shade(gold, 0.85))
        parts.append(Part("root", dh_sil, dh_paint))

    if typ in ("saree", "frock"):
        def skirt_pts(C):
            fa = C.local("root", *C.sk.joint(C.W, "foot_a", 0.5))
            fb = C.local("root", *C.sk.joint(C.W, "foot_b", 0.5))
            sway = C.st.get("cloth", 0.0) * P["hip"] * 0.25
            if typ == "saree":
                hem_y = max(fa[1], fb[1]) - P["foot_h"] * 0.6
                lo = min(fa[0], fb[0]) - P["hip"] * 0.55
                hi = max(fa[0], fb[0]) + P["hip"] * 0.55
                top = -P["pelvis_up"] * 1.3
                return [(-P["waist"] * 1.02, top), (P["waist"] * 1.02, top), (P["hip"] * 1.12, H * 0.05),
                        (hi + sway, hem_y - H * 0.02), (hi + sway * 1.2, hem_y), ((lo + hi) / 2 + sway, hem_y + H * 0.008),
                        (lo + sway * 1.2, hem_y), (lo + sway, hem_y - H * 0.02), (-P["hip"] * 1.12, H * 0.05)]
            knee = C.local("root", *C.sk.joint(C.W, "shin_a", 0.0))[1]
            hem_y = knee + P["shin"] * 0.08
            w = P["hip"] * 1.75
            return [(-P["waist"], -P["pelvis_up"] * 1.25), (P["waist"], -P["pelvis_up"] * 1.25),
                    (w * 0.8 + sway, hem_y - H * 0.04), (w + sway * 1.2, hem_y), (w * 0.35 + sway, hem_y + H * 0.012),
                    (-w * 0.35 + sway, hem_y + H * 0.012), (-w + sway * 1.2, hem_y), (-w * 0.8 + sway, hem_y - H * 0.04)]

        def sk_sil(ctx, C):
            ctx.new_path()
            G.smooth(ctx, skirt_pts(C), tension=0.35)

        def sk_paint(ctx, C):
            pts = skirt_pts(C)
            main = C.col["saree" if typ == "saree" else "frock"]
            shadow_side(ctx, lambda c: G.smooth(c, skirt_pts(C), tension=0.35), G.shade(main, 0.85), -P["hip"] * 0.25, 0)
            hem = [pts[5], pts[4], pts[3]] if typ == "saree" else [pts[6], pts[5], pts[4], pts[3]]
            if typ == "saree":                             # the border along the hem and the pleats
                ctx.save()
                ctx.new_path()
                G.smooth(ctx, pts, tension=0.35)
                ctx.clip()
                hy = pts[5][1]
                ctx.new_path()
                ctx.rectangle(-5000, hy - H * 0.045, 10000, H * 0.2)
                fill(ctx, C.col["border"], keep=False)
                G.line(ctx, [(-5000, hy - H * 0.045), (5000, hy - H * 0.045)], lw * 0.7, G.shade(C.col["border"], 0.6))
                G.line(ctx, [(-5000, hy - H * 0.028), (5000, hy - H * 0.028)], lw * 0.5, G.rgb("#f2c14e"))
                if DRESS_V6:
                    _saree_skirt_v6(ctx, P, C, pts, main, lw, H)
                for k in ((-1, 0, 1) if not DRESS_V6 else ()):
                    x0 = P["waist"] * 0.2 + k * P["hip"] * 0.18
                    G.line(ctx, [(x0, H * 0.06), (x0 + k * P["hip"] * 0.15 + C.st.get("cloth", 0) * P["hip"] * 0.1, hy - H * 0.05)],
                           lw * 0.6, G.shade(main, 0.65))
                ctx.restore()
            else:
                G.line(ctx, [(-P["hip"] * 0.4, H * 0.02), (-P["hip"] * 0.7, pts[3][1] - H * 0.03)], lw * 0.6, G.shade(main, 0.7))
                G.line(ctx, [(P["hip"] * 0.4, H * 0.02), (P["hip"] * 0.7, pts[3][1] - H * 0.03)], lw * 0.6, G.shade(main, 0.7))
                ctx.save()
                ctx.new_path()
                G.smooth(ctx, pts, tension=0.35)
                ctx.clip()
                ctx.new_path()
                ctx.rectangle(-5000, pts[4][1] - H * 0.03, 10000, H * 0.2)
                fill(ctx, C.col.get("trim", (1, 1, 1)), keep=False)
                ctx.restore()
        parts.append(Part("root", sk_sil, sk_paint))

    kurta_len = H * (0.09 if (P["belly"] >= 0.05 and os.getenv("TVTOON_SHAPE_V2", "1") != "0") else 0.17)
    if REAL_FACE and typ == "kurta_dhoti" and cos.get("sleeve") == "none":
        kurta_len = -P["pelvis_up"] * 0.4             # a sleeveless vest (ganji) ends at the hips, not the knees
    hem = {"shirt_trousers": P["pelvis_up"] * 0.55, "tshirt_shorts": P["pelvis_up"] * 0.5, "kurta_dhoti": P["pelvis_up"] + kurta_len,
           "saree": (-P["torso"] * 0.24 if not spec["face"].get("wrinkles") and not DRESS_V6 else P["pelvis_up"] * 0.3),
           "frock": P["pelvis_up"] * 0.15}[typ]
    top_col = {"shirt_trousers": "shirt", "tshirt_shorts": "tshirt", "kurta_dhoti": "kurta", "saree": "blouse",
               "frock": "frock"}[typ]

    def t_pts(C):
        pts = torso_pts(P, spec, C, hem)
        if typ == "kurta_dhoti":                       # the kurta flares to the knees (a big belly: it hangs straight)
            fl = (1.07 if P["belly"] < 0.05 else 1.02) if SHAPE_V2 else 1.18   # (a bell 1.18 read as a box)
            for i_ in ((0, 1, -1, -2) if STYLE_V4 else (0, -1)):
                pts[i_] = (pts[i_][0] * fl, pts[i_][1])
            if os.getenv("TVTOON_KURTA_FALL", "1") != "0" and not cos.get("bare"):
                # (owner, 19 Dec 2026: "komor er jaiga ... baire bar kore ... gacher guri") a kurta falls from the
                # shoulders: below the chest it is never wider than 0.9 of the shoulders and never bulges out at the
                # hips - it narrows a little to the waist and then hangs nearly straight to the hem
                shw = P["shoulder"]
                for i_, (px_, py_) in enumerate(pts):
                    if py_ > -0.55 * T:
                        lim = shw * 0.88
                        if abs(px_) > lim:
                            pts[i_] = (math.copysign(lim, px_), py_)
        return pts

    def t_sil(ctx, C):
        ctx.new_path()
        G.smooth(ctx, t_pts(C), tension=0.45)
        if typ == "saree" and not spec["face"].get("wrinkles") and _midriff(spec):   # a small bare midriff
            ctx.new_sub_path()
            G.smooth(ctx, [(-P["waist"] * 0.98, -T * 0.24), (P["waist"] * 0.98, -T * 0.24), (P["waist"] * 1.02, -T * 0.06),
                           (-P["waist"] * 1.02, -T * 0.06)], tension=0.2)

    bare = bool(cos.get("bare"))                         # (15 Dec 2026) a bare chest (Hanuman, Shiva, a wrestler)

    def t_paint(ctx, C):
        main = C.col["skin"] if bare else C.col[top_col]
        if typ == "saree" and not spec["face"].get("wrinkles") and _midriff(spec):
            ctx.new_path()
            G.smooth(ctx, [(-P["waist"] * 0.98, -T * 0.24), (P["waist"] * 0.98, -T * 0.24), (P["waist"] * 1.02, -T * 0.06),
                           (-P["waist"] * 1.02, -T * 0.06)], tension=0.2)
            fill(ctx, C.col["skin"], keep=False)
            ctx.new_path()
            G.smooth(ctx, t_pts(C), tension=0.45)
            fill(ctx, main, keep=False)
        shadow_side(ctx, lambda c: G.smooth(c, t_pts(C), tension=0.45), G.shade(main, 0.84), -P["shoulder"] * 0.18, 0)
        if SHAPE_V2 and typ in ("shirt_trousers", "kurta_dhoti", "tshirt_shorts", "frock") and not _ref(spec):
            # cloth folds: from under each arm towards the waist, and a soft crease at the waist (cloth, not a box)
            fc = G.shade(main, 0.72)
            for sgn in (-1, 1):
                G.line(ctx, [(sgn * P["chest"] * 0.80, -T * 0.70), (sgn * P["waist"] * 0.62, -T * 0.48),
                             (sgn * P["waist"] * 0.70, -T * 0.30)], lw * 0.55, fc)
                G.line(ctx, [(sgn * P["waist"] * 0.25, -T * 0.20), (sgn * P["waist"] * 0.55, -T * 0.16)], lw * 0.45, fc)
        ctx.save()
        bt_ = C.body_turn if STRONG_34 and abs(C.body_turn) > 0.05 and not C.st.get("back") else 0.0
        if bt_:                                          # (15 Dec 2026) a three-quarter body: the front of the
            ctx.new_path()                               # clothes (collar, placket, buttons, pocket) turns with it
            G.smooth(ctx, t_pts(C), tension=0.45)
            ctx.clip()
            ctx.translate(bt_ * P["chest"] * 0.26, 0)
            ctx.scale(1 - 0.18 * abs(bt_), 1)
        nw = P["head_w"] * (0.24 if _ref(spec) else 0.17)   # (ref: the collar sits round the wider neck)
        band_collar = DRESS_V6 and typ == "kurta_dhoti" and cos.get("sleeve") != "none" and not bare
        if bare:
            _muscles(ctx, P, C, main, lw, float((spec.get("body") or {}).get("muscle", 0.6)))
        if band_collar:
            _kurta_v6(ctx, P, C, main, nw, hem, lw)
        if typ in ("shirt_trousers", "kurta_dhoti") and not bare:     # collar / placket / pocket / buttons
            if not band_collar:
                G.line(ctx, [(-nw * 1.6, -T * 1.0), (0, -T * 0.82), (nw * 1.6, -T * 1.0)], lw * 0.9, LINE, smooth_it=False)
            if typ == "shirt_trousers":
                for s in (-1, 1):                          # a shirt collar: two points down from the neck
                    ctx.new_path()
                    ctx.move_to(s * nw * 0.2, -T * 1.0)
                    ctx.line_to(s * nw * 1.7, -T * 1.04)
                    if _ref(spec):                          # (a real shirt collar: long points lying on the chest)
                        ctx.line_to(s * nw * 1.65, -T * 0.82)
                        ctx.line_to(s * nw * 0.12, -T * 0.84)
                    else:
                        ctx.line_to(s * nw * 1.45, -T * 0.90)
                        ctx.line_to(s * nw * 0.15, -T * 0.86)
                    ctx.close_path()
                    fill(ctx, G.shade(main, 1.18))
                    stroke(ctx, LINE, lw * 0.8)
                G.line(ctx, [(0, -T * 0.84), (0, hem - H * 0.01)], lw * 0.7, G.shade(main, 0.6))
                if FACE_V5:                                # the soft shadow the collar throws on the shirt
                    ctx.new_path()
                    G.ellipse(ctx, 0, -T * 0.86, nw * 1.7, T * 0.05)
                    ctx.set_source_rgba(0.05, 0.03, 0.08, 0.16)
                    ctx.fill()
                    _stitch(ctx, [(nw * 0.55, -T * 0.82), (nw * 0.55, hem - H * 0.015)], lw, main)
                for k in range(4):
                    ctx.new_path()
                    G.ellipse(ctx, nw * 0.25, -T * (0.76 - 0.2 * k), lw * 0.9, lw * 0.9)
                    fill(ctx, (0.95, 0.95, 0.9))
                    stroke(ctx, LINE, lw * 0.4)
                    if FACE_V5:
                        _button_shine(ctx, nw * 0.25, -T * (0.76 - 0.2 * k), lw * 0.9)
                ctx.new_path()
                ctx.rectangle(P["chest"] * 0.25, -T * 0.72, P["chest"] * 0.38, T * 0.13)
                stroke(ctx, G.shade(main, 0.6), lw * 0.7)
                if FACE_V5:                                # the pocket's stitching and its fold
                    _stitch(ctx, [(P["chest"] * 0.28, -T * 0.69), (P["chest"] * 0.60, -T * 0.69)], lw, main)
            elif not band_collar:
                G.line(ctx, [(0, -T * 0.82), (0, -T * 0.45)], lw * 0.7, G.shade(main, 0.7))
                if FACE_V5:
                    _stitch(ctx, [(nw * 0.5, -T * 0.82), (nw * 0.5, -T * 0.45), (-nw * 0.5, -T * 0.45),
                                  (-nw * 0.5, -T * 0.82)], lw, main)
                for k in range(3):
                    ctx.new_path()
                    G.ellipse(ctx, nw * 0.2, -T * (0.76 - 0.12 * k), lw * 0.8, lw * 0.8)
                    fill(ctx, G.rgb("#c9a227"), keep=False)
                    if FACE_V5:
                        _button_shine(ctx, nw * 0.2, -T * (0.76 - 0.12 * k), lw * 0.8)
        if typ == "tshirt_shorts":
            G.line(ctx, [(-nw * 1.7, -T * 1.0), (0, -T * 0.9), (nw * 1.7, -T * 1.0)], lw * 0.9, LINE)
            ctx.save()
            ctx.new_path()
            G.smooth(ctx, t_pts(C), tension=0.45)
            ctx.clip()
            ctx.new_path()
            ctx.rectangle(-5000, -T * 0.55, 10000, T * 0.12)
            fill(ctx, C.col.get("stripe", (1, 1, 1)), keep=False)
            ctx.restore()
        if typ == "frock":
            for s in (-1, 1):                              # the round white collar
                ctx.new_path()
                G.ellipse(ctx, s * nw * 1.5, -T * 0.93, nw * 1.7, T * 0.09, ang=-s * 0.3)
                fill(ctx, C.col.get("trim", (1, 1, 1)))
                stroke(ctx, LINE, lw * 0.8)
            for k in range(3):
                ctx.new_path()
                G.ellipse(ctx, 0, -T * (0.72 - 0.16 * k), lw, lw)
                fill(ctx, C.col.get("trim", (1, 1, 1)))
                stroke(ctx, LINE, lw * 0.4)
        ctx.restore()
        if typ == "saree" and DRESS_V6:
            _pallu_v6(ctx, P, C, lw, lambda c: G.smooth(c, t_pts(C), tension=0.45))
        elif typ == "saree":                               # the pallu: a band from the right hip over the left shoulder
            sh = P["shoulder"]

            def band(c):
                G.smooth(c, [(sh * 0.95, -T * 0.08), (sh * 0.6, H * 0.01), (-sh * 0.05, -T * 0.6), (-sh * 1.05, -T * 1.02),
                             (-sh * 0.62, -T * 1.07), (sh * 0.25, -T * 0.66)], tension=0.4)
            ctx.new_path()
            band(ctx)
            fill(ctx, C.col["saree"])
            stroke(ctx, LINE, lw * 0.9)
            ctx.save()
            ctx.new_path()
            band(ctx)
            ctx.clip()
            G.line(ctx, [(sh * 1.05, -T * 0.13), (sh * 0.3, -T * 0.69), (-sh * 0.6, -T * 1.1)], H * 0.022, C.col["border"])
            G.line(ctx, [(sh * 0.5, -T * 0.22), (-sh * 0.4, -T * 0.86)], lw * 0.6, G.shade(C.col["saree"], 0.7))
            ctx.restore()
        acc = spec.get("accessories", [])
        sh = P["shoulder"]
        if "sacred_thread" in acc:                          # the poite: a thin thread over the left shoulder
            G.line(ctx, [(-sh * 0.7, -T * 0.98), (0, -T * 0.55), (sh * 0.72, -T * 0.05)], lw * 0.9, (0.97, 0.95, 0.86))
        if "rudraksha" in acc:                              # a string of rudraksha beads round the neck
            for i in range(11):
                a = math.pi * (0.15 + 0.7 * i / 10)
                bx, by = math.cos(a) * sh * 0.42, -T * 1.0 + math.sin(a) * T * 0.36
                ctx.new_path()
                G.ellipse(ctx, bx, by, lw * 1.6, lw * 1.6)
                fill(ctx, G.rgb("#5a2e1a"))
                stroke(ctx, LINE, lw * 0.4)
        if "shawl" in acc:                                  # a shawl over both shoulders
            ctx.new_path()
            if os.getenv("TVTOON_SHAPE_V2", "1") != "0":   # draped over the sloping shoulders, a V in front
                nw_ = P["head_w"] * 0.17
                G.smooth(ctx, [(-sh * 1.04, -T * 0.82), (-sh * 0.70, -T * 0.97), (-nw_ * 1.7, -T * 1.045),
                               (nw_ * 1.7, -T * 1.045), (sh * 0.70, -T * 0.97), (sh * 1.04, -T * 0.82),
                               (sh * 0.80, -T * 0.50), (sh * 0.40, -T * 0.64), (0, -T * 0.74), (-sh * 0.40, -T * 0.64),
                               (-sh * 0.80, -T * 0.50)], tension=0.3)
            else:
                G.smooth(ctx, [(-sh * 1.05, -T * 0.95), (-sh * 0.5, -T * 1.06), (sh * 0.5, -T * 1.06), (sh * 1.05, -T * 0.95),
                               (sh * 0.9, -T * 0.45), (sh * 0.5, -T * 0.78), (-sh * 0.5, -T * 0.78), (-sh * 0.9, -T * 0.45)], tension=0.35)
            fill(ctx, C.col.get("shawl", G.rgb("#7a5230")))
            stroke(ctx, LINE, lw * 0.9)
        if "gamchha_waist" in acc:                          # a gamchha tied round the waist, the knot in front
            gc = C.col.get("gamchha_waist", C.col.get("gamchha", G.rgb("#2e9a6a")))
            yb = -T * 0.10
            wx = P["waist"] * 1.12
            ctx.new_path()
            G.smooth(ctx, [(-wx, yb - T * 0.05), (wx, yb - T * 0.05), (wx * 1.02, yb + T * 0.04), (-wx * 1.02, yb + T * 0.04)],
                     tension=0.15)
            fill(ctx, gc)
            stroke(ctx, LINE, lw * 0.8)
            ctx.new_path()                                   # the knot and its two hanging ends
            G.ellipse(ctx, 0, yb, P["waist"] * 0.16, T * 0.055)
            fill(ctx, G.shade(gc, 0.9))
            stroke(ctx, LINE, lw * 0.8)
            for s_ in (-1, 1):
                ctx.new_path()
                G.smooth(ctx, [(s_ * P["waist"] * 0.05, yb + T * 0.03), (s_ * P["waist"] * 0.2, yb + T * 0.03),
                               (s_ * P["waist"] * 0.26, yb + T * 0.2), (s_ * P["waist"] * 0.1, yb + T * 0.22)], tension=0.2)
                fill(ctx, gc)
                stroke(ctx, LINE, lw * 0.7)
        if "gamchha_neck" in acc:                           # a gamchha round the neck, both ends down the chest
            gc = C.col.get("gamchha_neck", G.rgb("#b8312f"))
            nw_ = P["head_w"] * 0.17
            for s_ in (-1, 1):
                ctx.save()
                ctx.new_path()
                G.smooth(ctx, [(s_ * nw_ * 1.2, -T * 1.03), (s_ * nw_ * 2.6, -T * 1.0), (s_ * sh * 0.52, -T * 0.62),
                               (s_ * sh * 0.48, -T * 0.40), (s_ * sh * 0.22, -T * 0.40), (s_ * sh * 0.24, -T * 0.66),
                               (s_ * nw_ * 0.9, -T * 0.94)], tension=0.25)
                fill(ctx, gc)
                ctx.clip()
                _checks(ctx, -sh, -T * 1.1, sh, -T * 0.35, gc, T * 0.05, lw * 0.6)
                ctx.restore()
                ctx.new_path()
                G.smooth(ctx, [(s_ * nw_ * 1.2, -T * 1.03), (s_ * nw_ * 2.6, -T * 1.0), (s_ * sh * 0.52, -T * 0.62),
                               (s_ * sh * 0.48, -T * 0.40), (s_ * sh * 0.22, -T * 0.40), (s_ * sh * 0.24, -T * 0.66),
                               (s_ * nw_ * 0.9, -T * 0.94)], tension=0.25)
                stroke(ctx, LINE, lw * 0.8)
        if DRESS_V6:
            _accessories_v6(ctx, P, C, spec, acc, main, hem, lw, typ)
        if "torn" in acc:                                   # rags: a few tears and patches
            for k in range(3):
                x_ = (-0.4 + 0.4 * k) * sh
                G.line(ctx, [(x_, -T * (0.2 + 0.2 * k)), (x_ + sh * 0.08, -T * (0.12 + 0.2 * k)), (x_ - sh * 0.05, -T * (0.05 + 0.2 * k))],
                       lw * 0.8, G.shade(main, 0.6))
    parts.append(Part("spine", t_sil, t_paint))
    return neck, parts


def _tail_part(spec, P):
    """(15 Dec 2026, owner: "tar boro lej thakbe") Hanuman's long tail: out of the back of the hips, down, then
    sweeping up behind him like a flag with a curl at the tip; it sways slowly and follows his turn"""
    H, hip = P["H"], P["hip"]
    col = G.rgb(spec["colours"].get("tail", spec["colours"].get("skin", "#c0632a")))

    def pts(C):
        back = -1.0 if C.body_turn >= 0 else 1.0
        tt = C.st.get("t", 0.0)
        out = []
        base = [(0.45, -0.02), (1.5, 0.05), (2.5, -0.06), (3.0, -0.26), (2.7, -0.46), (3.0, -0.62), (3.45, -0.62),
                (3.4, -0.52)]
        for i, (bx, by) in enumerate(base):
            sway = math.sin(tt * 1.2 + i * 0.55) * hip * 0.16 * (i / len(base))
            out.append((back * (bx * hip + sway), by * H - P["pelvis_up"] * 0.2 + math.cos(tt * 0.9 + i) * H * 0.006 * i))
        return out

    def sil(ctx, C):
        ctx.new_path()
        ctx.rectangle(0, 0, 0.01, 0.01)

    def paint(ctx, C):
        p = pts(C)
        n = len(p) - 1
        w0 = max(P["arm_r"] * 1.3, P["hip"] * 0.4)
        for k in range(n):                                   # the outline, then the fur colour, tapering
            G.line(ctx, [p[k], p[k + 1]], w0 * (1.0 - 0.55 * k / n) + P["lw"] * 1.6, LINE)
        for k in range(n):
            G.line(ctx, [p[k], p[k + 1]], w0 * (1.0 - 0.55 * k / n), col)
        G.line(ctx, p[-3:], w0 * 0.55, G.shade(col, 0.75))     # a darker tuft at the tip
    return Part("root", sil, paint, outline=False)


def _more_arms_part(spec, P):
    """(owner, 15 Dec 2026 20:39: "sob kichu sesh korun") a god's extra arms from the iconography - Durga's ten,
    Vishnu's four - fanned out behind the two arms of the body, each hand with its own object, swaying a little"""
    n = int(spec.get("arms", 2))
    objs = list(spec.get("arm_objects") or [])
    T, sh, r = P["torso"], P["shoulder"], P["arm_r"]
    skin = G.rgb(spec["colours"].get("skin", "#c98b5e"))
    gold = G.rgb(spec["colours"].get("crown", "#e0b030"))
    per = max(1, (n - 2) // 2)

    def sil(ctx, C):
        ctx.new_path()
        ctx.rectangle(0, 0, 0.01, 0.01)

    def paint(ctx, C):
        from tvtoon import attributes as AT
        tt = C.st.get("t", 0.0)
        k_obj = 0
        for s_ in (-1, 1):
            for i in range(per):
                f = (i + 0.5) / per                              # fanned from high to low
                a = math.radians(-70 + 110 * f) + 0.05 * math.sin(tt * 1.1 + i + s_)
                sx, sy = s_ * sh * 0.78, -T * 0.9
                ex = sx + s_ * math.cos(a) * P["uarm"] * 1.0
                ey = sy + math.sin(a) * P["uarm"] * 1.0
                b = a - math.radians(55)                         # the forearm raised
                hx = ex + s_ * math.cos(b) * P["farm"]
                hy = ey + math.sin(b) * P["farm"]
                for w_, c_ in ((r * 2.0 + P["lw"] * 1.6, LINE), (r * 2.0, skin)):
                    G.line(ctx, [(sx, sy), (ex, ey)], w_, c_)
                for w_, c_ in ((r * 1.7 + P["lw"] * 1.6, LINE), (r * 1.7, skin)):
                    G.line(ctx, [(ex, ey), (hx, hy)], w_, c_)
                G.line(ctx, [(ex + (hx - ex) * 0.8, ey + (hy - ey) * 0.8 - r * 0.2),
                             (ex + (hx - ex) * 0.8, ey + (hy - ey) * 0.8 + r * 0.2)], r * 1.9, gold)   # a bangle
                ctx.new_path()
                G.ellipse(ctx, hx, hy, r * 1.05, r * 1.05)
                fill(ctx, skin)
                stroke(ctx, LINE, P["lw"] * 0.8)
                if objs:
                    ctx.save()
                    ctx.translate(hx, hy)
                    ctx.rotate(s_ * 0.15)
                    AT.draw_object(ctx, objs[k_obj % len(objs)], P["H"] * 0.3, P["lw"], tt)
                    ctx.restore()
                    k_obj += 1
    return Part("spine", sil, paint, outline=False)


def _more_heads_part(spec, P):
    """Ravana's ten heads: nine more crowned heads in a row behind the main one, a little smaller"""
    n = int(spec.get("heads_n", 1))
    T, hw, hh = P["torso"], P["head_w"], P["head_h"]
    skin = G.rgb(spec["colours"].get("skin", "#c98b5e"))
    gold = G.rgb(spec["colours"].get("crown", "#e0b030"))
    hair = G.rgb(spec["colours"].get("hair", "#1d1512"))
    mo = G.rgb(spec["colours"].get("moustache", "#1a1410"))

    def sil(ctx, C):
        ctx.new_path()
        ctx.rectangle(0, 0, 0.01, 0.01)

    def paint(ctx, C):
        cy = -T - P["neck"] * 1.4 - hh * 0.42
        order = []
        for k in range(1, n):
            side = -1 if k % 2 else 1
            order.append((side, (k + 1) // 2))
        for side, j in sorted(order, key=lambda o: -o[1]):       # the far ones first
            x = side * hw * 0.78 * j
            y = cy + hh * 0.04 * j
            k_ = 0.86 - 0.03 * j
            ctx.new_path()
            G.ellipse(ctx, x, y - hh * 0.2 * k_, hw * 0.5 * k_, hh * 0.3 * k_)
            fill(ctx, hair)
            ctx.new_path()
            G.ellipse(ctx, x, y, hw * 0.46 * k_, hh * 0.5 * k_)
            fill(ctx, skin)
            stroke(ctx, LINE, P["lw"] * 0.8)
            for e in (-1, 1):
                ctx.new_path()
                G.ellipse(ctx, x + e * hw * 0.17 * k_, y - hh * 0.06 * k_, hw * 0.06 * k_, hh * 0.045 * k_)
                fill(ctx, (0.98, 0.98, 0.96))
                ctx.new_path()
                G.ellipse(ctx, x + e * hw * 0.17 * k_, y - hh * 0.06 * k_, hw * 0.03 * k_, hh * 0.03 * k_)
                fill(ctx, LINE, keep=False)
            G.line(ctx, [(x - hw * 0.2 * k_, y + hh * 0.17 * k_), (x, y + hh * 0.13 * k_), (x + hw * 0.2 * k_, y + hh * 0.17 * k_)],
                   P["lw"] * 2.2, mo)
            pts = [(x - hw * 0.44 * k_, y - hh * 0.38 * k_), (x - hw * 0.3 * k_, y - hh * 0.78 * k_), (x - hw * 0.12 * k_, y - hh * 0.55 * k_),
                   (x, y - hh * 0.9 * k_), (x + hw * 0.12 * k_, y - hh * 0.55 * k_), (x + hw * 0.3 * k_, y - hh * 0.78 * k_),
                   (x + hw * 0.44 * k_, y - hh * 0.38 * k_)]
            ctx.new_path()
            ctx.move_to(*pts[0])
            for p_ in pts[1:]:
                ctx.line_to(*p_)
            ctx.close_path()
            fill(ctx, gold)
            stroke(ctx, LINE, P["lw"] * 0.7)
    return Part("spine", sil, paint, outline=False)


def back_cloth(spec, P):
    """saree pallu hanging behind the shoulder (drawn behind everything); a tail; a god's extra arms / heads"""
    if os.getenv("TVTOON_DIVINE_FORMS", "1") != "0" and (int(spec.get("arms", 2)) > 2 or int(spec.get("heads_n", 1)) > 1) \
            and not spec.get("_forms_done"):
        rest = back_cloth(dict(spec, _forms_done=True), P)
        extra = []
        if int(spec.get("heads_n", 1)) > 1:
            extra.append(_more_heads_part(spec, P))
        if int(spec.get("arms", 2)) > 2:
            extra.append(_more_arms_part(spec, P))
        return extra + rest
    if "tail" in (spec.get("accessories") or []) and os.getenv("TVTOON_TAIL", "1") != "0":
        rest = back_cloth(dict(spec, accessories=[a for a in spec["accessories"] if a != "tail"]), P)
        return [_tail_part(spec, P)] + rest
    if spec["costume"]["type"] != "saree":
        return []
    T, H = P["torso"], P["H"]

    def sil(ctx, C):
        sw_ = C.st.get("cloth", 0.0) * P["hip"] * 0.4
        sh = P["shoulder"]
        ctx.new_path()
        G.smooth(ctx, [(-sh * 1.08, -T * 1.0), (-sh * 0.6, -T * 1.02), (-sh * 0.55 + sw_, -T * 0.1), (-sh * 0.9 + sw_ * 1.4, T * 0.35),
                       (-sh * 1.45 + sw_ * 1.5, T * 0.38), (-sh * 1.3 + sw_, -T * 0.3)], tension=0.4)

    def paint(ctx, C):
        ctx.save()
        sil(ctx, C)
        ctx.clip()
        sw_ = C.st.get("cloth", 0.0) * P["hip"] * 0.4
        ctx.new_path()
        ctx.rectangle(-5000, T * 0.26 + sw_ * 0.1, 10000, H)
        fill(ctx, C.col["border"], keep=False)
        ctx.restore()
    return [Part("spine", sil, paint)]


# ----------------------------------------------------------------------------------------------- limbs

HANDS = {   # finger lists: (angle deg from the hand axis, length factor, curl 0..1); thumb first. 5 entries = 5 fingers
    "relax": [(-48, 0.55, 0.3), (-10, 0.78, 0.35), (0, 0.85, 0.35), (9, 0.80, 0.35), (18, 0.66, 0.35)],
    "open": [(-62, 0.62, 0.0), (-20, 0.85, 0.0), (-6, 0.95, 0.0), (8, 0.9, 0.0), (22, 0.72, 0.0)],
    "point": [(-55, 0.5, 0.6), (0, 1.0, 0.0), (8, 0.55, 1.0), (14, 0.5, 1.0), (20, 0.45, 1.0)],
    "fist": [(-40, 0.48, 0.7), (-8, 0.5, 1.0), (0, 0.5, 1.0), (8, 0.5, 1.0), (16, 0.45, 1.0)],
    "flat": [(-25, 0.5, 0.0), (-3, 0.9, 0.0), (0, 0.95, 0.0), (3, 0.9, 0.0), (6, 0.75, 0.0)],
    # (2 Dec 2026) the shapes the words need
    "cup": [(-55, 0.6, 0.25), (-18, 0.85, 0.35), (-5, 0.92, 0.38), (8, 0.88, 0.38), (20, 0.7, 0.35)],
    "pinch": [(-28, 0.55, 0.45), (-12, 0.72, 0.55), (0, 0.9, 0.12), (9, 0.85, 0.18), (18, 0.7, 0.22)],
    "count1": [(-55, 0.5, 0.6), (0, 1.0, 0.0), (8, 0.55, 1.0), (14, 0.5, 1.0), (20, 0.45, 1.0)],
    "count2": [(-55, 0.5, 0.6), (-7, 1.0, 0.0), (7, 1.0, 0.0), (14, 0.5, 1.0), (20, 0.45, 1.0)],
    "count3": [(-55, 0.5, 0.6), (-11, 1.0, 0.0), (0, 1.0, 0.0), (11, 0.95, 0.0), (20, 0.45, 1.0)],
    "claw": [(-58, 0.6, 0.5), (-22, 0.85, 0.55), (-7, 0.95, 0.55), (9, 0.9, 0.55), (24, 0.72, 0.5)],
    "thumbs_up": [(-150, 0.8, 0.0), (-8, 0.5, 1.0), (0, 0.5, 1.0), (8, 0.5, 1.0), (16, 0.45, 1.0)],
    "spread": [(-75, 0.62, 0.0), (-28, 0.85, 0.0), (-9, 0.95, 0.0), (11, 0.9, 0.0), (30, 0.72, 0.0)],
}


def fingers(shape):
    """a hand shape -> its five (angle, length, curl). A shape is a name, or ("mix", a, b, w): between two shapes"""
    if isinstance(shape, (tuple, list)) and len(shape) == 4 and shape[0] == "mix":
        fa, fb, w = fingers(shape[1]), fingers(shape[2]), max(0.0, min(1.0, float(shape[3])))
        return [tuple(x + (y - x) * w for x, y in zip(p, q)) for p, q in zip(fa, fb)]
    return HANDS.get(shape, HANDS["relax"]) if isinstance(shape, str) else HANDS["relax"]


def shape_name(shape):
    """the main shape of a hand (for the details: knuckles on a fist ...)"""
    if isinstance(shape, (tuple, list)) and len(shape) == 4 and shape[0] == "mix":
        return shape[1] if float(shape[3]) < 0.5 else shape[2]
    return shape if shape in HANDS else "relax"


def hand_shape(ctx, P, shape, inner):
    """a hand on its bone (+y toward the fingertips). inner = +1/-1: the side of the thumb"""
    L = P["hand"]
    pw = P["arm_r"] * 1.05
    palm_l = L * 0.48
    fr = P["arm_r"] * 0.30
    ctx.new_path()
    G.ellipse(ctx, 0, palm_l * 0.55, pw, palm_l * 0.62)
    for i, (a, ln, curl) in enumerate(fingers(shape)):
        base_x = inner * pw * 0.75 if i == 0 else (-pw * 0.62 + (i - 1) * pw * 0.41) * -inner
        base_y = palm_l * (0.45 if i == 0 else 0.95)
        ang = math.radians(a) * inner
        flen = L * 0.52 * ln * (1 - 0.55 * curl)
        ctx.new_sub_path()
        ctx.save()
        ctx.translate(base_x, base_y)
        ctx.rotate(ang)
        if os.environ.get("TVTOON_FINGERS") == "0" or curl < 0.08:
            G.capsule(ctx, flen, fr * (1.15 if i == 0 else 1.0), fr * 0.92)
        else:                                             # (2 Dec 2026) a finger with a knuckle: it BENDS as it curls
            p_ = flen * 0.56
            G.capsule(ctx, p_ + fr * 0.4, fr * (1.15 if i == 0 else 1.0), fr * 0.96)
            ctx.new_sub_path()
            ctx.translate(0, p_)
            ctx.rotate(-math.copysign(1.0, ang if ang else -inner) * 0.55 * curl)
            G.capsule(ctx, flen - p_, fr * 0.96, fr * 0.9)
        ctx.restore()


def hand_detail(ctx, P, shape_, inner, skin, lw):
    shape = shape_name(shape_)
    _hand_detail(ctx, P, shape_, shape, inner, skin, lw)


def _hand_detail(ctx, P, shape_, shape, inner, skin, lw):
    """what makes a cartoon hand read as a HAND (23 Nov 2026): a soft shade on the palm's outer edge, the lines
    between the fingers, the thumb's crease, knuckles on a fist, light nails on open fingertips"""
    L = P["hand"]
    pw = P["arm_r"] * 1.05
    palm_l = L * 0.48
    dark = G.shade(skin, 0.58)
    ctx.save()                                            # the palm's outer edge in shade (light from the thumb side)
    ctx.new_path()
    G.ellipse(ctx, -inner * pw * 0.45, palm_l * 0.6, pw * 0.55, palm_l * 0.55)
    ctx.set_source_rgba(*G.shade(skin, 0.8), 0.55)
    ctx.fill()
    ctx.restore()
    geo = []
    for i, (a, ln, curl) in enumerate(fingers(shape_)):
        bx = inner * pw * 0.75 if i == 0 else (-pw * 0.62 + (i - 1) * pw * 0.41) * -inner
        by = palm_l * (0.45 if i == 0 else 0.95)
        ang = math.radians(a) * inner
        geo.append((bx, by, ang, L * 0.52 * ln * (1 - 0.55 * curl), curl))
    if shape == "fist":                                   # knuckles
        for i in range(1, 5):
            bx, by, ang, fl, _c = geo[i]
            ctx.new_path()
            ctx.arc(bx, by + fl * 0.55, pw * 0.16, 0.15 * math.pi, 0.85 * math.pi)
            ctx.set_source_rgb(*dark)
            ctx.set_line_width(lw * 0.5)
            ctx.stroke()
    else:
        for i in range(1, 4):                             # the gaps between the fingers
            b1, b2 = geo[i], geo[i + 1]
            if b1[4] > 0.8 and b2[4] > 0.8:
                continue
            mx, my = (b1[0] + b2[0]) / 2, (b1[1] + b2[1]) / 2 - palm_l * 0.05
            ang = (b1[2] + b2[2]) / 2
            ln_ = min(b1[3], b2[3]) * 0.8
            G.line(ctx, [(mx, my), (mx - math.sin(ang) * ln_, my + math.cos(ang) * ln_)], lw * 0.5, dark, smooth_it=False)
        if shape in ("open", "flat", "point"):            # light nails on the fingertips
            for i, (bx, by, ang, fl, curl) in enumerate(geo):
                if curl > 0.5:
                    continue
                tx, ty = bx - math.sin(ang) * fl * 0.88, by + math.cos(ang) * fl * 0.88
                ctx.new_path()
                G.ellipse(ctx, tx, ty, pw * 0.09, pw * 0.11, ang=ang)
                ctx.set_source_rgba(1.0, 0.93, 0.88, 0.85)
                ctx.fill()
    bx, by, ang, fl, _c = geo[0]                          # the thumb's crease
    G.line(ctx, [(bx * 0.55, by + palm_l * 0.05), (bx * 0.85, by + palm_l * 0.35)], lw * 0.55, dark, smooth_it=False)


def arm_parts(spec, P, side):
    """one arm group: upper arm, forearm, hand (+ sleeves). side 'a' (screen-left) or 'b'"""
    cos = spec["costume"]
    sleeve = cos.get("sleeve", "short")            # none / short / half / full / puff
    scol = {"shirt_trousers": "shirt", "tshirt_shorts": "tshirt", "kurta_dhoti": "kurta", "saree": "blouse",
            "frock": "frock"}[cos["type"]]
    r = P["arm_r"]
    if os.getenv("TVTOON_LOOSE_CLOTH", "1") != "0" and not spec.get("animal"):
        # (owner, 19 Dec 2026: "soru soru paa haat gulor upor halka kapor ... body shape normal manush er moto") a
        # sleeve hangs loose round the arm, and a grown arm is not a stick
        r = r * (1.22 if sleeve in ("short", "half", "full", "puff") else 1.10)
    inner = 1 if side == "a" else -1
    lw = P["lw"]

    def ua_sil(ctx, C):
        ctx.new_path()
        G.capsule(ctx, P["uarm"], r * 1.12, r * 0.95, MUSCLE * r * 0.9)
        if sleeve == "puff":
            G.ellipse(ctx, 0, P["uarm"] * 0.12, r * 1.6, P["uarm"] * 0.25)

    def ua_paint(ctx, C):
        skin = C.col["skin"]
        if sleeve in ("none",):
            if not RIG_V2:
                shadow_side(ctx, lambda c: G.capsule(c, P["uarm"], r * 1.12, r * 0.95, MUSCLE * r * 0.9), G.shade(skin, 0.86), inner * r * 0.45, 0)
            if "armlets" in spec.get("accessories", []):   # a golden armlet (bajuband) high on the arm
                gold = G.rgb(spec["colours"].get("crown", "#e0b030"))
                y_ = P["uarm"] * 0.24
                G.line(ctx, [(-r * 1.1, y_), (0, y_ + r * 0.12), (r * 1.1, y_)], r * 0.32, G.shade(gold, 0.7))
                G.line(ctx, [(-r * 1.08, y_), (0, y_ + r * 0.12), (r * 1.08, y_)], r * 0.22, gold)
                ctx.new_path()
                G.ellipse(ctx, 0, y_ + r * 0.1, r * 0.2, r * 0.2)
                fill(ctx, G.rgb("#c62828"))
            return
        cover = {"short": 0.55, "half": 0.92, "full": 1.2, "puff": 0.0}[sleeve]
        col = C.col[scol]
        if sleeve == "puff":
            ctx.new_path()
            G.capsule(ctx, P["uarm"], r * 1.12, r * 0.95, MUSCLE * r * 0.9)
            fill(ctx, skin, keep=False)
            ctx.new_path()
            G.ellipse(ctx, 0, P["uarm"] * 0.12, r * 1.6, P["uarm"] * 0.25)
            fill(ctx, col)
            stroke(ctx, LINE, lw * 0.8)
            return
        ctx.save()
        ctx.new_path()
        G.capsule(ctx, P["uarm"], r * 1.12, r * 0.95, MUSCLE * r * 0.9)
        ctx.clip()
        ctx.new_path()
        ctx.rectangle(-r * 3, -r * 3, r * 6, r * 3 + P["uarm"] * cover)
        fill(ctx, col, keep=False)
        if not RIG_V2:
            ctx.new_path()
            ctx.rectangle(-r * 3 if inner > 0 else r * 0.45, -r * 3, r * 2.55, P["uarm"] + r * 4)
            ctx.set_source_rgba(0, 0, 0, 0.12)
            ctx.fill()
        ctx.restore()
        if cover < 1.0 and DRESS_V6:
            _cuff(ctx, r * 1.15, P["uarm"] * cover, r, col, C, cos, lw)
        elif cover < 1.0:
            G.line(ctx, [(-r * 1.15, P["uarm"] * cover), (0, P["uarm"] * cover + r * 0.15), (r * 1.15, P["uarm"] * cover)], lw * 0.9, LINE)

    def fa_sil(ctx, C):
        ctx.new_path()
        G.capsule(ctx, P["farm"], r * 0.95, r * 0.78, MUSCLE * r)

    def fa_paint(ctx, C):
        skin = C.col["skin"]
        if sleeve == "full":
            ctx.save()
            ctx.new_path()
            G.capsule(ctx, P["farm"], r * 0.95, r * 0.78, MUSCLE * r)
            ctx.clip()
            ctx.new_path()
            ctx.rectangle(-r * 3, -r * 3, r * 6, r * 3 + P["farm"] * 0.92)
            fill(ctx, C.col[scol], keep=False)
            ctx.restore()
            if DRESS_V6:
                _cuff(ctx, r * 0.95, P["farm"] * 0.92, r, C.col[scol], C, cos, lw)
            elif not RIG_V2:
                G.line(ctx, [(-r * 0.95, P["farm"] * 0.92), (r * 0.95, P["farm"] * 0.92)], lw * 0.9, LINE)
        elif not RIG_V2:
            shadow_side(ctx, lambda c: G.capsule(c, P["farm"], r * 0.95, r * 0.78, MUSCLE * r), G.shade(skin, 0.86), inner * r * 0.4, 0)
        if "wristbands" in spec.get("accessories", []):   # golden bands at the wrists
            gold = G.rgb(spec["colours"].get("crown", "#e0b030"))
            y_ = P["farm"] * 0.86
            G.line(ctx, [(-r * 0.86, y_), (0, y_ + r * 0.1), (r * 0.86, y_)], r * 0.34, G.shade(gold, 0.7))
            G.line(ctx, [(-r * 0.84, y_), (0, y_ + r * 0.1), (r * 0.84, y_)], r * 0.24, gold)
        if "bangles" in spec.get("accessories", []):
            for k in (0, 1):
                y = P["farm"] * (0.8 + 0.08 * k)
                G.line(ctx, [(-r * 0.82, y), (0, y + r * 0.12), (r * 0.82, y)], lw * 1.4, G.rgb("#c8102e" if k else "#f2f2f2"))

    def h_sil(ctx, C):
        shp = C.st.get("hands", {}).get(side, "relax")
        hand_shape(ctx, P, shp, inner * C.st.get("hand_flip", {}).get(side, 1))

    def h_paint(ctx, C):
        shp = C.st.get("hands", {}).get(side, "relax")
        hand_detail(ctx, P, shp, inner * C.st.get("hand_flip", {}).get(side, 1), C.col["skin"], lw)
    return [Part("uarm_" + side, ua_sil, ua_paint), Part("farm_" + side, fa_sil, fa_paint), Part("hand_" + side, h_sil, h_paint)]


def leg_parts(spec, P, side):
    cos = spec["costume"]
    typ = cos["type"]
    r = P["leg_r"]
    lw = P["lw"]
    inner = 1 if side == "a" else -1
    hidden = typ == "saree"                        # legs under a saree: only the feet show
    gcol = {"shirt_trousers": "trousers", "tshirt_shorts": "shorts", "kurta_dhoti": "dhoti"}.get(typ)
    if cos.get("lower") == "langot":               # (15 Dec 2026) a short langot: bare, strong legs below it
        gcol = None
    if os.getenv("TVTOON_LOOSE_CLOTH", "1") != "0" and not spec.get("animal"):
        r = r * (1.28 if gcol == "trousers" else 1.12)   # (19 Dec 2026) trousers hang loose; no stick legs
    parts = []
    if not hidden:
        def th_sil(ctx, C):
            ctx.new_path()
            G.capsule(ctx, P["thigh"] * C.st.get("len", {}).get("thigh_" + side, 1.0), r * 1.1, r * 0.92, MUSCLE * r * 0.7)

        def th_paint(ctx, C):
            ln = P["thigh"] * C.st.get("len", {}).get("thigh_" + side, 1.0)
            if typ == "frock":
                return
            col = C.col[gcol] if gcol else C.col["skin"]
            ctx.save()
            ctx.new_path()
            G.capsule(ctx, ln, r * 1.1, r * 0.92, MUSCLE * r * 0.7)
            ctx.clip()
            if typ == "tshirt_shorts":
                ctx.new_path()
                ctx.rectangle(-r * 3, -r * 3, r * 6, r * 3 + ln * 0.62)
                fill(ctx, col, keep=False)
            else:
                ctx.new_path()
                ctx.rectangle(-r * 3, -r * 3, r * 6, ln + r * 6)
                fill(ctx, col, keep=False)
            ctx.new_path()
            ctx.rectangle(-r * 3 if inner < 0 else r * 0.4, -r * 3, r * 2.6, ln + r * 6)
            ctx.set_source_rgba(0, 0, 0, 0.10)
            ctx.fill()
            ctx.restore()
            if typ == "tshirt_shorts":
                G.line(ctx, [(-r * 1.1, ln * 0.62), (r * 1.1, ln * 0.62)], lw * 0.9, LINE)
        parts.append(Part("thigh_" + side, th_sil, th_paint))

        def sh_sil(ctx, C):
            ctx.new_path()
            wide = DHOTI_W if (typ == "kurta_dhoti" and gcol) else 1.0
            G.capsule(ctx, P["shin"] * C.st.get("len", {}).get("shin_" + side, 1.0), r * 0.92 * wide, r * 0.72 * (1.15 if typ == "shirt_trousers" else 1.0), MUSCLE * r * 0.8)

        def sh_paint(ctx, C):
            if gcol and typ != "tshirt_shorts":
                ctx.save()
                wide = DHOTI_W if typ == "kurta_dhoti" else 1.0
                ctx.new_path()
                G.capsule(ctx, P["shin"] * C.st.get("len", {}).get("shin_" + side, 1.0), r * 0.92 * wide,
                          r * 0.72 * (1.15 if typ == "shirt_trousers" else 1.0), MUSCLE * r * 0.8)
                ctx.clip()
                cover = 0.97 if typ == "shirt_trousers" else 0.70
                ctx.new_path()
                ctx.rectangle(-r * 3, -r * 3, r * 6, r * 3 + P["shin"] * cover)
                fill(ctx, C.col[gcol], keep=False)
                ctx.new_path()
                ctx.rectangle(-r * 3 if inner < 0 else r * 0.35, -r * 3, r * 2.6, P["shin"] * 2)
                ctx.set_source_rgba(0, 0, 0, 0.10)
                ctx.fill()
                ctx.restore()
                G.line(ctx, [(-r * 1.15, P["shin"] * cover), (r * 1.15, P["shin"] * cover)], lw * 0.9, LINE)
                if typ == "kurta_dhoti":
                    G.line(ctx, [(r * 0.2, P["shin"] * 0.1), (-r * 0.3, P["shin"] * 0.6)], lw * 0.6, G.shade(C.col[gcol], 0.7))
        parts.append(Part("shin_" + side, sh_sil, sh_paint))

    def f_pts(C):
        fl = P["H"] * 0.075 * spec["body"].get("foot", 1.0)
        fh = P["foot_h"] * 1.4
        d = C.st.get("face_dir", 0.0)                 # walking direction: the foot turns into profile
        if abs(d) > 0.25:
            s = 1 if d > 0 else -1
            return [(-s * fl * 0.25, -fh * 0.4), (s * fl * 0.35, -fh * 0.2), (s * fl * 0.78, fh * 0.35), (s * fl * 0.75, fh * 0.75),
                    (-s * fl * 0.3, fh * 0.75), (-s * fl * 0.38, fh * 0.2)]
        w = fl * 0.42
        return [(-w * 0.55, -fh * 0.3), (w * 0.55, -fh * 0.3), (w * 0.62 - inner * w * 0.15, fh * 0.5),
                (w * 0.45 - inner * w * 0.2, fh * 0.8), (-w * 0.45 - inner * w * 0.2, fh * 0.8), (-w * 0.62 - inner * w * 0.15, fh * 0.5)]

    def f_sil(ctx, C):
        ctx.new_path()
        if C.st.get("kneel", 0.0) > 0.5:                 # kneeling: only the soles show behind the knees, toes down
            fl = P["H"] * 0.075 * spec["body"].get("foot", 1.0)
            G.ellipse(ctx, -inner * fl * 0.12, -fl * 0.38, fl * 0.26, fl * 0.44, inner * 0.25)
            return
        G.smooth(ctx, f_pts(C), tension=0.45)

    def f_paint(ctx, C):
        if C.st.get("kneel", 0.0) > 0.5:
            fl = P["H"] * 0.075 * spec["body"].get("foot", 1.0)
            G.line(ctx, [(-inner * fl * 0.12 - fl * 0.12, -fl * 0.62), (-inner * fl * 0.12 + fl * 0.12, -fl * 0.62)],
                   P["lw"] * 0.6, G.shade(C.col["skin"], 0.7))
            return
        shoe = spec["body"].get("shoe", "sandal")
        pts = f_pts(C)
        if shoe == "sandal":
            ctx.save()
            ctx.new_path()
            G.smooth(ctx, pts, tension=0.45)
            ctx.clip()
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            ctx.new_path()
            ctx.rectangle(min(xs) - 5, max(ys) - P["foot_h"] * 0.35, max(xs) - min(xs) + 10, P["foot_h"])
            fill(ctx, C.col.get("shoe", G.rgb("#5a3a22")), keep=False)
            ctx.new_path()
            ctx.rectangle(min(xs) - 5, (min(ys) + max(ys)) / 2 - P["foot_h"] * 0.12, max(xs) - min(xs) + 10, P["foot_h"] * 0.32)
            fill(ctx, C.col.get("shoe", G.rgb("#5a3a22")), keep=False)
            ctx.restore()
        elif shoe == "shoe":
            ctx.new_path()
            G.smooth(ctx, pts, tension=0.45)
            fill(ctx, C.col.get("shoe", G.rgb("#3a2a22")), keep=False)
    parts.append(Part("foot_" + side, f_sil, f_paint))
    return parts


# ----------------------------------------------------------------------------------------------- puppet

class Puppet:
    def __init__(self, spec):
        try:                                        # the style the trending target videos taught us (char_tune.py)
            from . import char_tune
            spec = char_tune.tune(spec)
        except Exception:
            pass
        self.spec = spec
        self.P = proportions(spec)
        self.sk = R.Skeleton(self.P)
        self.head = head_part(spec, self.P)
        self.hair_back, self.hair_front = hair_parts(spec, self.P)
        self.neck, self.body = body_parts(spec, self.P)
        self.back_cloth = back_cloth(spec, self.P)
        self.arms = {s: arm_parts(spec, self.P, s) for s in ("a", "b")}
        self.legs = {s: leg_parts(spec, self.P, s) for s in ("a", "b")}

    def groups(self, st, behind=()):
        turn = st.get("turn", 0.0)
        near = "a" if turn > 0.2 else "b" if turn < -0.2 else None
        far = None if near is None else ("b" if near == "a" else "a")
        over = st.get("arms_over_head", set())
        g = [("back_cloth", self.back_cloth), ("hair_back", self.hair_back)]
        front_arms = st.get("front_arms", set())
        if far and far not in front_arms:
            g.append(("arm_" + far, self.arms[far]))
            g += [("leg_" + far, self.legs[far]), ("leg_" + near, self.legs[near])]
        else:
            g += [("leg_a", self.legs["a"]), ("leg_b", self.legs["b"])]
        for s in behind:                            # (an arm hanging at the side grows out from under the clothes)
            if s not in over and ("arm_" + s) not in [n for n, _ in g]:
                g.append(("arm_" + s, self.arms[s]))
        g.append(("body", [self.neck] + self.body))
        for s in (["a", "b"] if not far else [near] + ([far] if far in front_arms else [])):
            if s not in over and s not in behind:
                g.append(("arm_" + s, self.arms[s]))
        g.append(("head", [self.head]))
        g.append(("hair_front", self.hair_front))
        for s in over:
            g.append(("arm_" + s, self.arms[s]))
        return g

    def draw(self, ctx, st, x, y, scale=1.0, flip=1.0, only=None, solver=None):
        """draw the character with its feet at ground y=y. st = the pose/face state. Returns the world matrices."""
        P = self.P
        if st.get("side") and not only:                 # the TRUE SIDE VIEW (walk, ride, sit sideways, talk face to face)
            from tvtoon import profile as PR
            return PR.draw(self, ctx, st, x, y, scale)
        W = self.sk.solve(st, x, y - P["leg"] * scale, scale)
        if solver is not None:
            W = solver(self, st, W, x, y, scale)
        C = Ctx(self.spec, P, self.sk, W, st, ctx)
        lw = P["lw"]
        m0 = ctx.get_matrix()                           # the camera
        torso_ = next((p for p in self.body if p.bone == "spine"), None)
        behind = set()
        if _ref(self.spec) and os.getenv("TVTOON_ARM_BEHIND", "1") != "0":
            # (owner's reference, 14 Dec 2026: the arms looked like tubes stuck on at the shoulder) an arm whose hand
            # is out at the side of the body is drawn BEHIND the body: the vest's armhole / the sleeve's seam covers
            # its top, as on a real person; an arm reaching across the chest stays in front
            try:
                sx_ = W["spine"].transform_point(0, 0)[0]
                for s_ in ("a", "b"):
                    hx_ = W["hand_" + s_].transform_point(0, 0)[0]
                    ux_ = W["uarm_" + s_].transform_point(0, P["uarm"])[0]
                    lim_ = P["shoulder"] * scale * 0.70
                    if abs(hx_ - sx_) > lim_ and abs(ux_ - sx_) > lim_ * 0.8:
                        behind.add(s_)
            except Exception:
                behind = set()
        for name, parts in self.groups(st, behind):
            if only and name not in only:
                continue
            for p in parts:                         # pass 1: the outline of the whole group
                if not p.outline:
                    continue
                ctx.save()
                ctx.set_matrix(W[p.bone].multiply(m0))
                p.sil(ctx, C)
                ctx.set_source_rgb(*LINE)
                # (owner, 19 Dec 2026: "aro detailing e nikhut vabe") a finer, professional outer line (the 3.3 bold
                # line read as a child's marker drawing); TVTOON_OUTLINE = its weight
                ctx.set_line_width(lw * float(os.getenv("TVTOON_OUTLINE", "2.1" if REF_INK else "2.0")))
                ctx.set_line_join(cairo.LINE_JOIN_ROUND)
                ctx.stroke()
                ctx.restore()
            for p in parts:                         # pass 2: fills and details
                ctx.save()
                ctx.set_matrix(W[p.bone].multiply(m0))
                p.sil(ctx, C)
                base = self._base(name, p)
                ctx.set_source_rgb(*C.col.get(base, G.rgb("#ff00ff")) if isinstance(base, str) else base)
                ctx.fill()
                if REF_INK and isinstance(base, str):   # (18 Dec 2026) hand-drawn cloth marks / arm hair
                    try:
                        _ink_marks(ctx, p, base, C, self.spec, lw)
                    except Exception:
                        pass
                if p.paint and not (st.get("back") and p.bone == "spine"):   # (no buttons / collar on the back)
                    p.paint(ctx, C)
                elif p.paint and st.get("back"):
                    ctx.new_path()                      # the back: a seam down the middle and the collar line
                    G.line(ctx, [(0, -P["torso"] * 0.98), (0, -P["torso"] * 0.25)], lw * 0.6,
                           G.shade(C.col.get(base, (0.5, 0.5, 0.5)) if isinstance(base, str) else base, 0.7))
                ctx.restore()
                if POLISH and p.outline:            # pass 3: soft volume light over every part (owner 29 Nov: polished)
                    ctx.save()
                    ctx.set_matrix(W[p.bone].multiply(m0))
                    p.sil(ctx, C)
                    ctx.set_matrix(m0)
                    ctx.clip()
                    hh_ = P["H"] * scale
                    g_ = cairo.LinearGradient(x - hh_ * 0.32 * flip, y - hh_ * 1.02, x + hh_ * 0.30 * flip, y - hh_ * 0.05)
                    lc_ = SCENE_LIGHT or (1, 0.97, 0.9, 0.16)
                    g_.add_color_stop_rgba(0.0, lc_[0], lc_[1], lc_[2], lc_[3])
                    g_.add_color_stop_rgba(0.42, 1, 1, 1, 0.0)
                    g_.add_color_stop_rgba(0.62, 0.05, 0.03, 0.1, 0.0)
                    g_.add_color_stop_rgba(1.0, 0.05, 0.03, 0.1, 0.16)
                    ctx.set_source(g_)
                    ctx.paint()
                    ctx.restore()
            if STYLE_V3 and name.startswith("arm_") and torso_ is not None and "uarm_" + name[4:] in W:
                self._blend_shoulder(ctx, C, W, m0, torso_, name[4:])
        if POLISH and not only:                         # a soft contact shadow under the feet (they stand ON the ground)
            ctx.save()
            ctx.set_matrix(m0)
            ctx.translate(x, y + P["H"] * scale * 0.01)
            ctx.scale(1.0, 0.16)
            rg = cairo.RadialGradient(0, 0, 0, 0, 0, P["H"] * scale * 0.28)
            rg.add_color_stop_rgba(0, 0, 0, 0, 0.22)
            rg.add_color_stop_rgba(1, 0, 0, 0, 0.0)
            ctx.set_source(rg)
            ctx.arc(0, 0, P["H"] * scale * 0.28, 0, 6.2832)
            ctx.fill()
            ctx.restore()
        return W

    def _blend_shoulder(self, ctx, C, W, m0, torso_, side):
        """(owner, 5 Dec 2026: "cut part er upor ekta layer din jeno bojha na jai") the top of the arm grows out of the
        body: inside the torso's outline the seam line at the shoulder is painted over in the sleeve's / skin's colour
        (the arm keeps its outline everywhere outside the body)"""
        P = self.P
        cos = self.spec["costume"]
        sleeve = cos.get("sleeve", "short")
        scol = {"shirt_trousers": "shirt", "tshirt_shorts": "tshirt", "kurta_dhoti": "kurta", "saree": "blouse",
                "frock": "frock"}.get(cos["type"], "skin")
        col = C.col.get("skin" if sleeve == "none" else scol, C.col.get("skin"))
        ctx.save()
        ctx.set_matrix(W["spine"].multiply(m0))
        torso_.sil(ctx, C)
        ctx.clip()
        ctx.new_path()
        ctx.set_matrix(W["uarm_" + side].multiply(m0))
        r = P["arm_r"]
        G.ellipse(ctx, 0, r * 0.15, r * 0.95, r * 0.95)
        ctx.set_source_rgb(*col)
        ctx.fill()
        ctx.restore()

    def _base(self, gname, p):
        typ = self.spec["costume"]["type"]
        if gname in ("hair_back", "hair_front"):
            return "hair"
        if gname == "back_cloth":
            return "saree" if typ == "saree" else "skin"
        b = p.bone
        if b in ("head", "neck") or b.startswith("hand") or b.startswith("farm"):
            return "skin"
        if b.startswith("uarm"):
            return "skin"
        if b.startswith("foot"):
            return "skin"
        if b.startswith("thigh") or b.startswith("shin"):
            return {"shirt_trousers": "trousers", "kurta_dhoti": "skin", "tshirt_shorts": "skin"}.get(typ, "skin")
        if b == "root":
            return {"shirt_trousers": "trousers", "tshirt_shorts": "shorts", "kurta_dhoti": "dhoti", "saree": "saree",
                    "frock": "frock"}[typ]
        if b == "spine":
            return {"shirt_trousers": "shirt", "tshirt_shorts": "tshirt", "kurta_dhoti": "kurta", "saree": "blouse",
                    "frock": "frock"}[typ]
        return "skin"


def make(spec):
    """a puppet for any character: people (Puppet) or animals, birds and magic friends (animals.Animal)"""
    if spec.get("animal"):
        from tvtoon import animals as AM
        return AM.Animal(spec)
    return Puppet(spec)
