"""CHAIRS, TABLES AND A CUP OF TEA - real size, really used (owner, 15 Dec 2026 20:46: "logic wise jeta choto hoyar
kotha character theke seta choto hobe. Jemon table, chair ... character ese chair e bose table theke cha khabe thik
setai korte hobe").

Sizes come from the character who uses them (a 1.70 m man): a chair's seat at his knee height with its back up to
his shoulder blades, a table top at 0.44 of his height (75 cm), 0.55 of his height wide, a glass of tea 6 cm.
  * a part whose words name a chair ("চেয়ারে বসল", "chair", "कुर्सी") seats its sitters on CHAIRS (not a mora)
  * a part whose words name a table ("টেবিল", "table", "मेज़") - or a sitter who drinks - gets a TABLE beside the
    sitter, toward the one he talks to, with a glass of tea (on a saucer) on it
  * "চা খেল / চায়ে চুমুক দিল / sipped tea / चाय पी" = he reaches to the glass, picks it up, brings it to his mouth,
    sips, puts it back on the table and lets go (the glass changes owner only at the moment of contact)
TVTOON_FURNITURE=0 turns it off."""
import math
import os
import re

CHAIR_RX = re.compile(r"চেয়ার|চেয়ারে|কেদারা|chair|कुर्सी", re.I)
TABLE_RX = re.compile(r"টেবিল|টেবিলে|(?<![a-z])table(?![a-z])|मेज़|मेज|टेबल", re.I)
DRINK_RX = re.compile(r"চা খে|চা খা|চায়ে চুমুক|চুমুক দি|চা পান|চায়ের কাপে চুমুক|sip|drank (?:his |her |the )?tea|"
                      r"drinks? (?:his |her |the )?tea|चाय पी|चुस्की", re.I)
WOOD, WOOD_D, LINE = (0.55, 0.36, 0.2), (0.38, 0.24, 0.12), (0.12, 0.09, 0.07)


def on():
    return os.environ.get("TVTOON_FURNITURE", "1") != "0"


def plan(spec, part_text):
    """mark the part: chairs / a table / tea"""
    if not on():
        return
    tx = str(part_text or "")
    if CHAIR_RX.search(tx):
        spec["chairs"] = True
    if TABLE_RX.search(tx) or DRINK_RX.search(tx):
        spec["table"] = True


def _H(scene, cid):
    return scene.perf[cid].pp.P["H"] * scene.cscale(cid)


def setup(scene):
    """after the scene's plan: where the tables stand, who drinks when"""
    scene.tables, scene.drinks = [], []
    if not on():
        return
    sitters = [(cid, pf) for cid, pf in scene.perf.items() if pf.sits and not getattr(pf, "extra", False)]
    if scene.spec.get("table") and sitters:
        cid, pf = sitters[0]
        x = pf.x_at(pf.sits[0][0] + 0.5)
        others = [pf2.x_at(1.0) for c2, pf2 in scene.perf.items() if c2 != cid and not getattr(pf2, "extra", False)]
        side = 1.0 if not others or min(others, key=lambda o: abs(o - x)) >= x else -1.0
        H = _H(scene, cid)
        scene.tables.append({"who": cid, "x": x + side * 0.5 * H, "side": side, "H": H})
    for b in scene.spec.get("drinks") or []:
        if b.get("who") in scene.perf:
            scene.drinks.append(dict(b))
    for b in getattr(scene, "_ix_beats", []) or []:       # the story's "চা খেল" (actions.py ix_drink)
        if b.get("kind") == "drink" and b.get("who") in scene.perf:
            scene.drinks.append(dict(b))


def _table_of(scene, cid):
    return next((tb for tb in getattr(scene, "tables", []) if tb["who"] == cid), None)


def cup_rest(scene, tb):
    """the glass's place on the table top (world)"""
    gy = scene.gy(tb["who"])
    H = tb["H"]
    return tb["x"] - tb["side"] * 0.16 * H, gy - 0.44 * H - 0.012 * H


def _phase(u):
    """-> (reach weight, lift 0..1, owner 'hand' or 'table')"""
    reach = min(1.0, max(0.0, u / 0.6)) * (1.0 - min(1.0, max(0.0, (u - 3.3) / 0.5)))
    if u < 0.6 or u > 3.3:
        return reach, 0.0, "table"
    lift = min(1.0, (u - 0.6) / 0.7) * (1.0 - min(1.0, max(0.0, (u - 2.6) / 0.7)))
    return reach, lift * lift * (3 - 2 * lift), "hand"


def apply(pf, st, t, scene, x):
    """the drinking arm: to the glass, to the mouth, back (called from Perf.state)"""
    if not on():
        return
    for b in getattr(scene, "drinks", []) or []:
        if b["who"] != pf.cid:
            continue
        u = t - b["t"]
        if u < 0 or u > 3.9:
            continue
        tb = _table_of(scene, pf.cid)
        H = pf.pp.P["H"] * scene.cscale(pf.cid)
        gy = scene.gy(pf.cid)
        side_s = (tb["side"] if tb else 1.0)
        side = "b" if side_s > 0 else "a"
        w, lift, _own = _phase(u)
        if w <= 0:
            continue
        sit = pf.sit_amount(t)[0] if hasattr(pf, "sit_amount") else 0.0
        if tb:
            cx, cy = cup_rest(scene, tb)
        else:                                                   # (19 Dec 2026) no table (a car, a road): the cup is
            cx, cy = x + side_s * 0.12 * H, gy - (0.48 + 0.12 * sit) * H   # held at the chest between the sips
        mouth_y = gy - (0.86 - 0.24 * sit) * H                 # (seated, the mouth is lower)
        mx = x + side_s * 0.07 * H
        tx = cx + (mx - cx) * lift
        ty = cy - 0.03 * H + (mouth_y + 0.03 * H - (cy - 0.03 * H)) * lift
        st.setdefault("ik_world", {})[side] = (tx, ty, w)
        st.setdefault("hands", {})[side] = "fist"
        if lift > 0.6:                                          # the sip: the head tips back a little, eyes half shut
            st.setdefault("rot", {})["head"] = st["rot"].get("head", 0.0) - math.radians(6) * lift
            st.setdefault("face", {})["lid"] = min(st["face"].get("lid", 1.0), 1.0 - 0.5 * lift)
        b["_side"] = side


# ------------------------------------------------------------------------------------------------ drawings
def _rect(ctx, x, y, w, h, col, lw):
    ctx.new_path()
    ctx.rectangle(x, y, w, h)
    ctx.set_source_rgb(*col)
    ctx.fill_preserve()
    ctx.set_line_width(lw)
    ctx.set_source_rgb(*LINE)
    ctx.stroke()


def draw_chair(ctx, x, gy, H, seat_h, lw):
    """a wooden chair seen from the front: its back behind the sitter (drawn before him)"""
    w = 0.30 * H
    sy = gy - seat_h
    for px in (x - w * 0.42, x + w * 0.42):                    # the back posts up to the shoulder blades
        _rect(ctx, px - 0.012 * H, sy - 0.33 * H, 0.024 * H, 0.33 * H, WOOD_D, lw)
    for k in range(3):                                         # the slats
        _rect(ctx, x - w * 0.42, sy - (0.30 - 0.09 * k) * H, w * 0.84, 0.022 * H, WOOD, lw * 0.8)
    for px in (x - w * 0.38, x + w * 0.38):                    # the back legs (a little higher: farther)
        _rect(ctx, px - 0.01 * H, sy, 0.02 * H, seat_h - 0.03 * H, WOOD_D, lw)
    _rect(ctx, x - w / 2, sy - 0.02 * H, w, 0.035 * H, WOOD, lw)   # the seat
    for px in (x - w * 0.46, x + w * 0.46):                    # the front legs
        _rect(ctx, px - 0.012 * H, sy + 0.015 * H, 0.024 * H, seat_h - 0.015 * H, WOOD, lw)


def draw_throne(ctx, x, gy, H, seat_h, lw):
    """(18 Dec 2026) the raja's own throne at his size: a gilded high back with an arch, red velvet, lion-head arm rests,
    a cushion, a footstool - he sits ON it"""
    gold, red, dk = (0.79, 0.63, 0.20), (0.56, 0.12, 0.14), (0.45, 0.33, 0.08)
    w = 0.52 * H
    sy = gy - seat_h
    top = sy - 0.62 * H
    ctx.new_path()                                              # the tall back with its arch
    ctx.move_to(x - w * 0.5, sy)
    ctx.line_to(x - w * 0.5, top + 0.16 * H)
    ctx.curve_to(x - w * 0.5, top - 0.06 * H, x + w * 0.5, top - 0.06 * H, x + w * 0.5, top + 0.16 * H)
    ctx.line_to(x + w * 0.5, sy)
    ctx.close_path()
    ctx.set_source_rgb(*gold)
    ctx.fill_preserve()
    ctx.set_line_width(lw * 1.2)
    ctx.set_source_rgb(*LINE)
    ctx.stroke()
    ctx.new_path()                                              # the velvet panel
    ctx.move_to(x - w * 0.38, sy)
    ctx.line_to(x - w * 0.38, top + 0.2 * H)
    ctx.curve_to(x - w * 0.38, top + 0.04 * H, x + w * 0.38, top + 0.04 * H, x + w * 0.38, top + 0.2 * H)
    ctx.line_to(x + w * 0.38, sy)
    ctx.close_path()
    ctx.set_source_rgb(*red)
    ctx.fill_preserve()
    ctx.set_line_width(lw)
    ctx.set_source_rgb(*LINE)
    ctx.stroke()
    for sx in (-1, 1):                                          # arm rests with a lion's head
        _rect(ctx, x + sx * w * 0.5 - 0.03 * H, sy - 0.20 * H, 0.06 * H, 0.22 * H, gold, lw)
        ctx.new_path()
        ctx.arc(x + sx * w * 0.5, sy - 0.22 * H, 0.045 * H, 0, 2 * math.pi)
        ctx.set_source_rgb(*gold)
        ctx.fill_preserve()
        ctx.set_line_width(lw)
        ctx.set_source_rgb(*LINE)
        ctx.stroke()
    _rect(ctx, x - w * 0.5, sy - 0.015 * H, w, 0.07 * H, gold, lw)        # seat
    _rect(ctx, x - w * 0.44, sy - 0.04 * H, w * 0.88, 0.04 * H, (0.66, 0.16, 0.23), lw * 0.8)   # cushion
    _rect(ctx, x - w * 0.5, sy + 0.05 * H, 0.05 * H, seat_h - 0.05 * H, dk, lw)
    _rect(ctx, x + w * 0.5 - 0.05 * H, sy + 0.05 * H, 0.05 * H, seat_h - 0.05 * H, dk, lw)


def draw_table(ctx, tb, gy, lw, night=0.0):
    H, x = tb["H"], tb["x"]
    w = 0.55 * H
    top = gy - 0.44 * H
    k = 1.0 - 0.4 * night
    wood, wood_d = tuple(c * k for c in WOOD), tuple(c * k for c in WOOD_D)
    for px in (x - w * 0.42, x + w * 0.42):                    # back legs
        _rect(ctx, px - 0.012 * H, top + 0.02 * H, 0.024 * H, 0.42 * H - 0.03 * H, wood_d, lw)
    _rect(ctx, x - w / 2, top, w, 0.03 * H, wood, lw)         # the top
    _rect(ctx, x - w * 0.47, top + 0.03 * H, w * 0.94, 0.05 * H, wood_d, lw)   # the apron
    for px in (x - w * 0.47, x + w * 0.47):                    # front legs
        _rect(ctx, px - 0.016 * H, top + 0.03 * H, 0.032 * H, 0.41 * H, wood, lw)


def draw_cup(ctx, x, y, H, lw, saucer=True, tea=0.7):
    """a glass of tea standing at (x, y bottom)"""
    if saucer:
        ctx.new_path()
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(0.045 * H, 0.009 * H)
        ctx.arc(0, 0, 1, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgb(0.95, 0.95, 0.93)
        ctx.fill_preserve()
        ctx.set_line_width(lw * 0.6)
        ctx.set_source_rgb(*LINE)
        ctx.stroke()
    h, wt, wb = 0.06 * H, 0.022 * H, 0.017 * H
    ctx.new_path()
    ctx.move_to(x - wt, y - h)
    ctx.line_to(x + wt, y - h)
    ctx.line_to(x + wb, y)
    ctx.line_to(x - wb, y)
    ctx.close_path()
    ctx.set_source_rgba(0.85, 0.93, 1.0, 0.55)
    ctx.fill_preserve()
    ctx.set_line_width(lw * 0.7)
    ctx.set_source_rgb(*LINE)
    ctx.stroke()
    lv = y - h * tea
    ctx.new_path()
    ctx.move_to(x - wb - (wt - wb) * tea, lv)
    ctx.line_to(x + wb + (wt - wb) * tea, lv)
    ctx.line_to(x + wb * 0.92, y - 0.004 * H)
    ctx.line_to(x - wb * 0.92, y - 0.004 * H)
    ctx.close_path()
    ctx.set_source_rgb(0.72, 0.42, 0.18)
    ctx.fill()


def _steam(ctx, x, y, H, t):
    for k in range(3):
        u = (t * 0.5 + k / 3.0) % 1.0
        ctx.new_path()
        ctx.arc(x + math.sin(t * 2 + k) * 0.01 * H, y - u * 0.08 * H, 0.006 * H + 0.01 * H * u, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 1, 1, 0.35 * (1 - u))
        ctx.fill()


def cup_owner(scene, cid, t):
    for b in getattr(scene, "drinks", []) or []:
        if b["who"] == cid and 0.0 <= t - b["t"] <= 3.9:
            return "hand" if not _table_of(scene, cid) else _phase(t - b["t"])[2]
    return "table"


def draw_back(ctx, scene, cid, t, gy, lw):
    """the chair (before the sitter)"""
    pf = scene.perf[cid]
    if on() and scene.spec.get("throne_sit") == cid and pf.sits:
        s0 = pf.sits[0]
        if t < s0[0] - 1.2 or t > s0[1] + 0.3:
            return False
        draw_throne(ctx, pf.x_at(max(t, s0[0])), gy, _H(scene, cid), s0[2] * scene.cscale(cid), lw)
        return True
    if not (on() and scene.spec.get("chairs") and pf.sits):
        return False
    s0 = pf.sits[0]
    if t < s0[0] - 1.2 or t > s0[1] + 0.3:
        return False
    H = _H(scene, cid)
    draw_chair(ctx, pf.x_at(max(t, s0[0])), gy, H, s0[2] * scene.cscale(cid), lw)
    return True


def draw_front(ctx, scene, cid, Wd, m_cam, t, gy, lw, night=0.0, st=None):
    """the table with its glass (after the sitter), or the glass in his hand"""
    tb = _table_of(scene, cid)
    if not on():
        return
    H = _H(scene, cid)
    own = cup_owner(scene, cid, t)
    if tb:
        draw_table(ctx, tb, gy, lw, night)
        if own == "table":
            cx, cy = cup_rest(scene, tb)
            draw_cup(ctx, cx, cy, H, lw)
            _steam(ctx, cx, cy - 0.06 * H, H, t)
    if own == "hand" and isinstance(Wd, dict):
        b = next((d for d in scene.drinks if d["who"] == cid and 0 <= t - d["t"] <= 3.9), None)
        sd_ = (b or {}).get("_side") or "b"
        m = Wd.get("hand_" + (((st or {}).get("ik_swapped") or {}).get(sd_, sd_)))
        if m is not None:
            hx, hy = m.multiply(m_cam).transform_point(0, scene.perf[cid].pp.P.get("hand", 20) * 0.55)
            ctx.save()
            ctx.identity_matrix()
            sc = math.hypot(*m_cam.transform_distance(1.0, 0.0))
            draw_cup(ctx, hx, hy + 0.03 * H * sc, H * sc, lw * sc, saucer=False)
            ctx.restore()
