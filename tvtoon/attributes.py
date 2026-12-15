"""THE GODS' OWN ATTRIBUTES (owner, 15 Dec 2026 20:15: "hanuman ji er description apni net theke niye ... Kono god
character apnar moto banaben na, seta net theke songroho kore sei onujayi accurate banaben").

Every god / epic hero carries what the standard iconography gives him (sources: Wikipedia "Hindu iconography" and
"Hanuman"; The Met, "Recognizing the Gods"; mahavidya.ca "Iconography of Hanuman"; the Hanuman Chalisa):
  Hanuman   the golden GADA (mace) - now resting on his shoulder, now held upright in his hand (owner's words)
  Bhima     a gada                   Rama, Arjuna   a bow (Rama: with a quiver)
  Krishna   the flute                Shiva          the trishul (a damaru tied to it)
  Balarama  the plough (hala)        Lakshmi        a red lotus     Saraswati, Narada   the veena
  Kartik    the spear (vel)          Durga, Parvati the trishul
A character spec says "carry": "<object>" (+ "carry_mode": "alternate" / "shoulder" / "hand"). The pose: the hand on
the far side from where the character looks holds it (the talking hand stays free); on the shoulder the arm bends and
the object leans back over the shoulder; in the hand it stands upright beside the body. TVTOON_ATTRIBUTES=0 off."""
import math
import os

D = math.radians
GOLD = (0.88, 0.69, 0.19)
GOLD_D = (0.62, 0.45, 0.1)
LINE = (0.12, 0.09, 0.07)
SHOULDER_OK = {"gada", "plough", "trishul", "vel"}


def on():
    return os.environ.get("TVTOON_ATTRIBUTES", "1") != "0"


def _w(u, a, b):
    if u <= a:
        return 0.0
    if u >= b:
        return 1.0
    v = (u - a) / (b - a)
    return v * v * (3 - 2 * v)


def mode_at(spec, t):
    """-> (side-independent) weight of the shoulder pose 0..1"""
    obj = spec.get("carry")
    m = spec.get("carry_mode", "alternate" if obj in SHOULDER_OK else "hand")
    if m == "shoulder":
        return 1.0
    if m == "hand":
        return 0.0
    u = t % 16.0                                            # 9 s on the shoulder, 7 s in the hand, eased between
    return _w(u, 0.0, 0.8) * (1.0 - _w(u, 9.0, 9.8))


def apply(pf, st, t, scene, x):
    """the carrying arm's pose (called from Perf.state after the touches)"""
    spec = pf.pp.spec
    if not on() or not spec.get("carry") or st.get("side") or st.get("ik_world"):
        return
    front = 1.0 if st.get("turn", 0.0) >= 0 else -1.0
    side = "a" if front > 0 else "b"                        # the arm away from where he looks (screen-left if he faces right)
    st["carry_side"] = side
    w = mode_at(spec, t)
    st["carry_w"] = w
    if w <= 0.01 or spec.get("carry") not in SHOULDER_OK:
        st.setdefault("hands", {})[side] = "fist"
        return
    try:
        sc = scene.cscale(pf.cid)
        H = pf.pp.P["H"] * sc
        gy = scene.gy(pf.cid)
    except Exception:
        return
    st.setdefault("ik_world", {})[side] = (x - front * 0.13 * H, gy - 0.71 * H, w)   # the fist in front of the shoulder
    st.setdefault("hands", {})[side] = "fist"


# ------------------------------------------------------------------------------------------------ the drawings
def _ln(ctx, pts, w, col):
    ctx.new_path()
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.set_line_cap(1)
    ctx.set_line_width(w)
    ctx.set_source_rgb(*col)
    ctx.stroke()


def _ell(ctx, x, y, rx, ry, col, lw):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(max(rx, 1e-3), max(ry, 1e-3))
    ctx.new_path()
    ctx.arc(0, 0, 1, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgb(*col)
    ctx.fill_preserve()
    ctx.set_line_width(lw)
    ctx.set_source_rgb(*LINE)
    ctx.stroke()


def draw_object(ctx, obj, L, lw, t=0.0):
    """the object along +y from the grip (0, 0) - the grip near one end, the business end at y = -L*0.8 (up)"""
    if _extra(ctx, obj, L, lw, t):
        return
    if obj == "gada":                                       # a golden mace: shaft, ribbed round head, a knob on top
        _ln(ctx, [(0, L * 0.18), (0, -L * 0.62)], L * 0.06 + lw, LINE)
        _ln(ctx, [(0, L * 0.18), (0, -L * 0.62)], L * 0.06, GOLD_D)
        for y_ in (-L * 0.2, 0.05 * L):
            _ln(ctx, [(-L * 0.045, y_), (L * 0.045, y_)], L * 0.035, GOLD)
        _ell(ctx, 0, -L * 0.8, L * 0.17, L * 0.19, GOLD, lw)
        for k in (-1, 0, 1):
            ctx.new_path()
            ctx.move_to(k * L * 0.09, -L * 0.96)
            ctx.curve_to(k * L * 0.15, -L * 0.86, k * L * 0.15, -L * 0.74, k * L * 0.09, -L * 0.63)
            ctx.set_line_width(lw * 0.8)
            ctx.set_source_rgb(*GOLD_D)
            ctx.stroke()
        _ell(ctx, 0, -L * 0.62, L * 0.07, L * 0.035, GOLD, lw)
        _ell(ctx, 0, -L * 1.0, L * 0.04, L * 0.05, GOLD, lw)
        _ell(ctx, -L * 0.06, -L * 0.86, L * 0.04, L * 0.05, (1.0, 0.93, 0.6), 0.01)   # the shine
    elif obj == "trishul":
        _ln(ctx, [(0, L * 0.3), (0, -L * 0.75)], L * 0.035 + lw, LINE)
        _ln(ctx, [(0, L * 0.3), (0, -L * 0.75)], L * 0.035, (0.75, 0.75, 0.78))
        for k in (-1, 0, 1):                                # the three prongs
            ctx.new_path()
            ctx.move_to(k * L * 0.02, -L * 0.75)
            ctx.curve_to(k * L * 0.15, -L * 0.8, k * L * 0.14, -L * 0.92, k * L * 0.08 if k else 0, -L * 1.02)
            ctx.set_line_width(L * 0.03)
            ctx.set_source_rgb(0.75, 0.75, 0.78)
            ctx.stroke()
        _ln(ctx, [(-L * 0.12, -L * 0.75), (L * 0.12, -L * 0.75)], L * 0.03, (0.75, 0.75, 0.78))
        _ell(ctx, L * 0.05, -L * 0.6, L * 0.05, L * 0.035, (0.82, 0.62, 0.38), lw)   # the damaru tied to it
        _ell(ctx, L * 0.05, -L * 0.53, L * 0.05, L * 0.035, (0.82, 0.62, 0.38), lw)
    elif obj == "vel":
        _ln(ctx, [(0, L * 0.3), (0, -L * 0.8)], L * 0.03 + lw, LINE)
        _ln(ctx, [(0, L * 0.3), (0, -L * 0.8)], L * 0.03, (0.62, 0.45, 0.25))
        ctx.new_path()
        ctx.move_to(0, -L * 1.08)
        ctx.curve_to(L * 0.1, -L * 0.98, L * 0.08, -L * 0.85, 0, -L * 0.8)
        ctx.curve_to(-L * 0.08, -L * 0.85, -L * 0.1, -L * 0.98, 0, -L * 1.08)
        ctx.set_source_rgb(*GOLD)
        ctx.fill_preserve()
        ctx.set_line_width(lw)
        ctx.set_source_rgb(*LINE)
        ctx.stroke()
    elif obj == "plough":                                   # Balarama's hala: a shaft and the bent share
        _ln(ctx, [(0, L * 0.25), (0, -L * 0.8)], L * 0.04 + lw, LINE)
        _ln(ctx, [(0, L * 0.25), (0, -L * 0.8)], L * 0.04, (0.58, 0.4, 0.22))
        _ln(ctx, [(0, -L * 0.8), (L * 0.18, -L * 0.92), (L * 0.3, -L * 0.86)], L * 0.06 + lw, LINE)
        _ln(ctx, [(0, -L * 0.8), (L * 0.18, -L * 0.92), (L * 0.3, -L * 0.86)], L * 0.06, (0.75, 0.75, 0.78))
    elif obj == "bow":                                      # a tall bow held by its middle, the string straight
        ctx.new_path()
        ctx.move_to(0, -L * 0.62)
        ctx.curve_to(-L * 0.25, -L * 0.3, -L * 0.25, L * 0.3, 0, L * 0.62)
        ctx.set_line_width(L * 0.04 + lw)
        ctx.set_source_rgb(*LINE)
        ctx.stroke_preserve()
        ctx.set_line_width(L * 0.04)
        ctx.set_source_rgb(0.55, 0.32, 0.15)
        ctx.stroke()
        _ln(ctx, [(0, -L * 0.62), (0, L * 0.62)], lw * 0.6, (0.9, 0.88, 0.8))
    elif obj == "flute":
        _ln(ctx, [(-L * 0.05, -L * 0.15), (L * 0.05, -L * 0.62)], L * 0.035 + lw, LINE)
        _ln(ctx, [(-L * 0.05, -L * 0.15), (L * 0.05, -L * 0.62)], L * 0.035, (0.62, 0.42, 0.18))
        for k in range(4):
            y_ = -L * (0.3 + 0.07 * k)
            _ell(ctx, -L * 0.05 + (L * 0.1) * (0.3 + 0.07 * k - 0.15) / 0.47, y_, L * 0.008, L * 0.008, LINE, 0.01)
    elif obj == "lotus":                                    # a red lotus on its stem
        _ln(ctx, [(0, L * 0.05), (0, -L * 0.28)], L * 0.02, (0.25, 0.5, 0.25))
        for k in range(-2, 3):
            ctx.save()
            ctx.translate(0, -L * 0.3)
            ctx.rotate(k * 0.42)
            _ell(ctx, 0, -L * 0.09, L * 0.045, L * 0.1, (0.92, 0.36, 0.45), lw * 0.6)
            ctx.restore()
        _ell(ctx, 0, -L * 0.3, L * 0.04, L * 0.025, (0.98, 0.8, 0.3), lw * 0.5)
    elif obj == "veena":                                    # held across the body: a long neck, a gourd at each end
        ctx.save()
        ctx.rotate(-0.75)
        _ln(ctx, [(0, L * 0.45), (0, -L * 0.6)], L * 0.06 + lw, LINE)
        _ln(ctx, [(0, L * 0.45), (0, -L * 0.6)], L * 0.06, (0.55, 0.3, 0.14))
        for k in range(6):                                  # the frets
            y_ = -L * 0.45 + k * L * 0.14
            _ln(ctx, [(-L * 0.035, y_), (L * 0.035, y_)], lw * 0.5, (0.9, 0.8, 0.4))
        _ell(ctx, 0, L * 0.5, L * 0.17, L * 0.15, (0.62, 0.36, 0.16), lw)
        _ell(ctx, 0, -L * 0.62, L * 0.12, L * 0.11, (0.62, 0.36, 0.16), lw)
        for k in (-1, 0, 1):
            _ln(ctx, [(k * L * 0.012, L * 0.42), (k * L * 0.012, -L * 0.55)], lw * 0.3, (0.95, 0.9, 0.7))
        ctx.restore()


def _extra(ctx, obj, L, lw, t):
    if obj == "chakra":                                     # Vishnu's discus, spinning on a raised finger
        ctx.save()
        ctx.translate(0, -L * 0.25)
        ctx.rotate(t * 3.0)
        _ell(ctx, 0, 0, L * 0.2, L * 0.2, GOLD, lw)
        for k in range(12):
            a = k * math.pi / 6
            _ln(ctx, [(L * 0.2 * math.cos(a), L * 0.2 * math.sin(a)), (L * 0.27 * math.cos(a), L * 0.27 * math.sin(a))],
                lw * 1.6, GOLD_D)
        _ell(ctx, 0, 0, L * 0.06, L * 0.06, (0.95, 0.9, 0.6), lw)
        ctx.restore()
        return True
    if obj == "conch":                                      # Vishnu's shankha
        ctx.new_path()
        ctx.move_to(0, -L * 0.05)
        ctx.curve_to(-L * 0.16, -L * 0.1, -L * 0.14, -L * 0.36, 0, -L * 0.42)
        ctx.curve_to(L * 0.1, -L * 0.34, L * 0.12, -L * 0.12, 0, -L * 0.05)
        ctx.set_source_rgb(0.97, 0.95, 0.9)
        ctx.fill_preserve()
        ctx.set_line_width(lw)
        ctx.set_source_rgb(*LINE)
        ctx.stroke()
        for k in range(3):
            _ln(ctx, [(-L * 0.08, -L * (0.14 + 0.08 * k)), (L * 0.06, -L * (0.12 + 0.08 * k))], lw * 0.5, (0.75, 0.7, 0.62))
        return True
    if obj == "khadga":                                     # a curved sword
        _ln(ctx, [(0, L * 0.1), (0, -L * 0.1)], L * 0.05, GOLD)
        _ln(ctx, [(-L * 0.08, -L * 0.1), (L * 0.08, -L * 0.1)], L * 0.03, GOLD_D)
        ctx.new_path()
        ctx.move_to(-L * 0.03, -L * 0.1)
        ctx.curve_to(-L * 0.05, -L * 0.5, L * 0.12, -L * 0.8, L * 0.2, -L * 0.95)
        ctx.curve_to(L * 0.12, -L * 0.6, L * 0.06, -L * 0.4, L * 0.03, -L * 0.1)
        ctx.close_path()
        ctx.set_source_rgb(0.8, 0.82, 0.85)
        ctx.fill_preserve()
        ctx.set_line_width(lw)
        ctx.set_source_rgb(*LINE)
        ctx.stroke()
        return True
    if obj == "vajra":                                      # Indra's thunderbolt: a grip with pronged ends
        _ln(ctx, [(0, L * 0.12), (0, -L * 0.12)], L * 0.05, GOLD)
        for sgn in (-1, 1):
            for k in (-1, 0, 1):
                ctx.new_path()
                ctx.move_to(0, sgn * L * 0.12)
                ctx.curve_to(k * L * 0.12, sgn * L * 0.2, k * L * 0.1, sgn * L * 0.3, 0, sgn * L * 0.34)
                ctx.set_line_width(L * 0.025)
                ctx.set_source_rgb(*GOLD)
                ctx.stroke()
        return True
    return False


def length_k(obj):
    """the object's length as a share of the character's height (sizes from the usual pictures)"""
    return {"gada": 0.48, "trishul": 0.9, "vel": 0.85, "plough": 0.8, "bow": 0.72, "veena": 0.5, "khadga": 0.45,
            "chakra": 0.4, "vajra": 0.4}.get(obj, 0.36)


def draw(ctx, scene, cid, Wd, m_cam, t, st=None):
    """the god's own object in the carrying hand (called by the scene after the body is drawn)"""
    import cairo
    pf = scene.perf.get(cid)
    if pf is None or not on():
        return
    spec = pf.pp.spec
    obj = spec.get("carry")
    if not obj or not isinstance(Wd, dict):
        return
    side = (st or {}).get("carry_side") or "a"
    side = ((st or {}).get("ik_swapped") or {}).get(side, side)
    m = Wd.get("hand_" + side)
    if not isinstance(m, cairo.Matrix):
        return
    P = pf.pp.P
    ctx.save()
    ctx.set_matrix(m.multiply(m_cam))
    ctx.translate(0, P.get("hand", P["head_h"] * 0.4) * 0.6)
    gx, gy = ctx.user_to_device(0, 0)
    sx, _sy = ctx.user_to_device_distance(P["H"], 0)
    sx2, sy2 = ctx.user_to_device_distance(0, P["H"])
    Hd = math.hypot(sx2, sy2) or math.hypot(sx, _sy)
    ctx.identity_matrix()
    w = float((st or {}).get("carry_w", 0.0)) if obj in SHOULDER_OK else 0.0
    front = 1.0 if (st or {}).get("turn", 0.0) >= 0 else -1.0
    ang = -front * D(8 + 32 * w)                          # upright in the hand, leaning back over the shoulder
    if obj == "bow":
        ang = -front * D(4)
    ctx.translate(gx, gy)
    ctx.rotate(ang)
    L = Hd * length_k(obj)
    if w > 0.5 and obj in SHOULDER_OK:
        ctx.translate(0, L * 0.12)                         # (on the shoulder the grip is lower on the shaft)
    draw_object(ctx, obj, L, max(1.2, Hd * 0.004), t)
    ctx.restore()
