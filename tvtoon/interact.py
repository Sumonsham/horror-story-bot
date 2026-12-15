"""INTERACTIONS - people touch things and each other (owner, 15 Dec 2026 19:06, after the 'AI 2D Cartoon Production
Studio' blueprint, the Rive and Rigby2D references: "Sob gulo kore sample din").

A scene's spec may carry "interact": [...] beats (the story / the director writes them); each is acted with real
contact - the hands are driven by IK to the point they touch, an object belongs to the world or to a hand and changes
owner only at the moment of contact (never floating, never moving before the hand is there):
  {"kind": "give", "from": A, "to": B, "obj": "bag", "t": 4.0}        hand to hand: A offers, B reaches, takes, both settle
  {"kind": "pickup", "who": A, "obj": "bag", "x": 1700, "t": 2.0}     bend knees + back, reach the ground, grip, lift
  {"kind": "put", "who": A, "obj": "bag", "x": 1700, "t": 9.0}        bend, set it down, let go, stand
  {"kind": "push", "who": A, "to": B, "t": 3.0}                       both palms on B's chest; B is shoved back, stumbles
  {"kind": "hug", "a": A, "b": B, "t": 6.0, "sec": 3.0}               they step in and put their arms round each other
  {"kind": "kneel", "who": A, "t": 2.0, "sec": 4.0, "pray": True}     down on the knees (hands joined, eyes shut)
  {"kind": "cry", "who": A, "t": 1.0, "sec": 4.0}                     tears + sobbing shoulders + broken breath
  {"kind": "laugh", "who": A, "t": 1.0, "sec": 2.5}                   the whole body laughs in pulses
  {"kind": "ask", "who": A, "t": 1.0}                                 the brows go up on the question word
  {"kind": "doubt", "who": A, "t": 1.0, "sec": 3.0}                   one brow up, one down (suspicion / confusion)
Objects lying in the world are drawn on the ground; objects in a hand are drawn in that hand (props.py drawings).
Every contact is measured (the hand's real position vs the grip point) into scene.ix_qa - the contact QA.
TVTOON_INTERACT=0 turns it off."""
import math
import os

from tvtoon import geom as G

D = math.radians


def on():
    return os.environ.get("TVTOON_INTERACT", "1") != "0"


def _ramp(u, a, b):
    """0 before a, 1 after b, eased between"""
    if u <= a:
        return 0.0
    if u >= b:
        return 1.0
    return G.ease((u - a) / (b - a))


def setup(scene):
    scene.ix = []
    scene.ix_owner = {}          # obj -> list of (t, owner) where owner = ("world", x) or ("hand", cid, side)
    scene.ix_qa = []
    if not on():
        return
    for b in list(scene.spec.get("interact") or []) + list(getattr(scene, "_ix_beats", []) or []):
        b = dict(b)
        k = b.get("kind")
        t0 = float(b.get("t", 0.0))
        if k == "give" and b.get("from") in scene.perf and b.get("to") in scene.perf:
            b["sec"] = float(b.get("sec", 2.4))
            o = b.get("obj", "bag")
            scene.ix_owner.setdefault(o, []).append((-1e9, ("hand", b["from"], None)))
            scene.ix_owner[o].append((t0 + 1.15, ("hand", b["to"], None)))
        elif k in ("pickup", "put") and b.get("who") in scene.perf:
            b["sec"] = float(b.get("sec", 2.6))
            o = b.get("obj", "bag")
            x = float(b.get("x", scene.perf[b["who"]].x_at(t0) + 150))
            b["x"] = x
            if k == "pickup":
                scene.ix_owner.setdefault(o, []).append((-1e9, ("world", x)))
                scene.ix_owner[o].append((t0 + 1.1, ("hand", b["who"], None)))
            else:
                scene.ix_owner.setdefault(o, [])
                if not scene.ix_owner[o]:
                    scene.ix_owner[o].append((-1e9, ("hand", b["who"], None)))
                scene.ix_owner[o].append((t0 + 1.2, ("world", x)))
        elif k == "push" and b.get("who") in scene.perf and b.get("to") in scene.perf:
            b["sec"] = float(b.get("sec", 1.6))
            pa, pb = scene.perf[b["who"]], scene.perf[b["to"]]
            xa, xb = pa.x_at(t0), pb.x_at(t0)
            d = 1.0 if xb > xa else -1.0
            back = float(b.get("dist", 300))
            pb.moves.append((t0 + 0.45, t0 + 1.0, xb, xb + d * back, "shoved"))
            pb.emotions.append((t0 + 0.3, t0 + 3.0, "surprised"))
            pa.emotions.append((t0 - 0.4, t0 + 1.4, "angry"))
            b["d"] = d
        elif k == "hug" and b.get("a") in scene.perf and b.get("b") in scene.perf:
            b["sec"] = float(b.get("sec", 3.0))
            pa, pb = scene.perf[b["a"]], scene.perf[b["b"]]
            xa, xb = pa.x_at(t0), pb.x_at(t0)
            mid = (xa + xb) / 2
            gap = 0.16 * pa.pp.P["H"] * scene.cscale(b["a"])
            d = 1.0 if xb > xa else -1.0
            pa.moves.append((t0 - 0.9, t0, xa, mid - d * gap, "walk"))
            pb.moves.append((t0 - 0.9, t0, xb, mid + d * gap, "walk"))
            for p_ in (pa, pb):
                p_.emotions.append((t0, t0 + b["sec"], b.get("emotion", "happy")))
        elif k == "kneel" and b.get("who") in scene.perf:
            b["sec"] = float(b.get("sec", 4.0))
            if b.get("pray", True):
                scene.perf[b["who"]].gestures.append((t0 + 0.6, t0 + b["sec"] - 0.3, "namaste", None, None))
        elif k in ("cry", "laugh", "doubt", "ask") and b.get("who") in scene.perf:
            b["sec"] = float(b.get("sec", {"cry": 4.0, "laugh": 2.6, "doubt": 3.0, "ask": 1.0}[k]))
            emo = {"cry": "crying", "laugh": "laughing", "doubt": "suspicious", "ask": None}[k]
            if emo:
                scene.perf[b["who"]].emotions.append((t0, t0 + b["sec"], emo))
        else:
            continue
        b["t"] = t0
        scene.ix.append(b)


def owner_at(scene, obj, t):
    cur = None
    for t0, own in getattr(scene, "ix_owner", {}).get(obj, []):
        if t >= t0:
            cur = own
    return cur


def _chest(scene, cid, t, k=0.62):
    pf = scene.perf[cid]
    return pf.x_at(t), scene.gy(cid) - k * pf.pp.P["H"] * scene.cscale(cid)


def apply(pf, st, t, scene, x):
    """the pose of THIS person at t from the scene's interactions (called at the end of Perf.state)"""
    if not getattr(scene, "ix", None):
        return
    cid = pf.cid
    sc = scene.cscale(cid)
    P = pf.pp.P
    H = P["H"] * sc
    gy = scene.gy(cid)
    rot = st["rot"]
    for b in scene.ix:
        k, t0, sec = b["kind"], b["t"], b["sec"]
        u = t - t0
        if u < -1.2 or u > sec + 0.6:
            continue
        if k == "give" and cid in (b["from"], b["to"]):
            xa, xb = scene.perf[b["from"]].x_at(t), scene.perf[b["to"]].x_at(t)
            mx = (xa + xb) / 2
            ha_ = scene.perf[b["from"]].pp.P["H"] * scene.cscale(b["from"])
            hb_ = scene.perf[b["to"]].pp.P["H"] * scene.cscale(b["to"])
            my = gy - 0.5 * min(ha_, hb_)                       # (the hand-over happens at the smaller one's waist)
            if cid == b["from"]:                       # offer: out from 0 to 0.7 s, held, back after the hand-over
                w = min(_ramp(u, 0.0, 0.7), 1.0 - _ramp(u, 1.5, 2.2))
                tx = mx - (0.02 * H if xb > xa else -0.02 * H)
            else:                                      # take: reach from 0.5 s, the grip at 1.15 s, draw it in
                w = min(_ramp(u, 0.45, 1.1), 1.0 - _ramp(u, 1.6, 2.4))
                tx = mx + (0.02 * H if xb > xa else -0.02 * H)
            if w > 0:
                side = "b" if xb > xa and cid == b["from"] or xa > xb and cid == b["to"] else "a"
                _ik(st, side, tx, my, w)
                b.setdefault("_side", {})[cid] = side
        elif k in ("pickup", "put") and cid == b["who"]:
            w = min(_ramp(u, 0.0, 0.8), 1.0 - _ramp(u, 1.5, 2.4))   # bend down, hold, stand up
            if w > 0:
                rot["spine"] = rot.get("spine", 0.0) + D(32) * w     # the back bends forward ...
                rot["head"] = rot.get("head", 0.0) - D(10) * w        # ... the head stays on the object
                st["squash"] = st.get("squash", 0.0) - 0.16 * w        # ... and the knees bend
                side = "b" if b["x"] > x else "a"
                grip_y = gy - P["head_h"] * 1.3 * sc * 0.95 - P.get("hand", P["head_h"] * 0.4) * 0.75 * sc
                _ik(st, side, b["x"], grip_y, w)
                b.setdefault("_side", {})[cid] = side
            if k == "pickup" and u > 1.1:                 # after the grip the object is carried in that hand
                b.setdefault("_side", {})[cid] = b.get("_side", {}).get(cid, "b" if b["x"] > x else "a")
        elif k == "push":
            if cid == b["who"]:
                w = min(_ramp(u, 0.0, 0.45), 1.0 - _ramp(u, 0.75, 1.3))
                if w > 0:
                    bx, by = _chest(scene, b["to"], min(t, t0 + 0.45))
                    for side, dy in (("a", -0.04 * H), ("b", 0.03 * H)):
                        _ik(st, side, bx - b["d"] * 0.1 * H, by + dy, w)
                    rot["spine"] = rot.get("spine", 0.0) + b["d"] * D(8) * w
            elif cid == b["to"]:
                w = min(_ramp(u, 0.4, 0.6), 1.0 - _ramp(u, 1.0, 1.6))
                if w > 0:                                 # shoved: the upper body thrown back, arms flung out
                    rot["spine"] = rot.get("spine", 0.0) - b["d"] * D(14) * w
                    rot["head"] = rot.get("head", 0.0) - b["d"] * D(8) * w
                    st["face"]["wide"] = max(st["face"].get("wide", 0.0), w)
        elif k == "hug" and cid in (b["a"], b["b"]):
            other = b["b"] if cid == b["a"] else b["a"]
            w = min(_ramp(u, -0.25, 0.45), 1.0 - _ramp(u, sec - 0.5, sec))
            if w > 0:
                ox = scene.perf[other].x_at(t)
                oh = scene.perf[other].pp.P["H"] * scene.cscale(other)
                ogy = scene.gy(other)
                d = 1.0 if ox > x else -1.0
                _ik(st, "b" if d > 0 else "a", ox + d * 0.1 * oh, ogy - 0.74 * oh, w)     # the arm round the back
                _ik(st, "a" if d > 0 else "b", ox - d * 0.02 * oh, ogy - 0.6 * oh, w)     # the other one at the side
                rot["head"] = rot.get("head", 0.0) + d * D(10) * w
                st["face"]["lid"] = min(st["face"].get("lid", 1.0), 1.0 - 0.6 * w)
        elif k == "kneel" and cid == b["who"]:
            w = min(_ramp(u, 0.0, 0.7), 1.0 - _ramp(u, sec - 0.6, sec))
            if w > 0:
                st["kneel"] = w
                for s_ in ("a", "b"):
                    st["len"]["shin_" + s_] = 1.0 - 0.86 * w
                st["root"] = (st.get("root", (0.0, 0.0))[0], st.get("root", (0.0, 0.0))[1] + P["shin"] * 0.88 * w)
                rot["spine"] = rot.get("spine", 0.0) + D(5) * w
                if b.get("pray", True):
                    st["face"]["lid"] = min(st["face"].get("lid", 1.0), 1.0 - 0.95 * _ramp(u, 0.9, 1.4))
                    rot["head"] = rot.get("head", 0.0) + D(8) * w
        elif k == "cry" and cid == b["who"] and 0 <= u <= sec:
            sob = max(0.0, math.sin(2 * math.pi * u / 1.1)) ** 3     # the shoulders jerk with each sob
            st["root"] = (st.get("root", (0.0, 0.0))[0], st.get("root", (0.0, 0.0))[1] - 0.006 * P["H"] * sob)
            rot["head"] = rot.get("head", 0.0) + D(6) + D(3) * sob
            st["face"]["tears"] = min(1.0, u / 0.8)
        elif k == "laugh" and cid == b["who"] and 0 <= u <= sec:
            pulse = abs(math.sin(2 * math.pi * u / 0.42))           # ha - ha - ha: breath pulses through the body
            rot["spine"] = rot.get("spine", 0.0) - D(5) * pulse
            rot["head"] = rot.get("head", 0.0) - D(9) * pulse
            st["root"] = (st.get("root", (0.0, 0.0))[0], st.get("root", (0.0, 0.0))[1] + 0.004 * P["H"] * pulse)
        elif k == "ask" and cid == b["who"] and 0 <= u <= sec:
            w = min(_ramp(u, 0.0, 0.15), 1.0 - _ramp(u, sec - 0.3, sec))
            st["face"]["brow"] = "surprised" if w > 0.5 else st["face"].get("brow", "normal")
            rot["head"] = rot.get("head", 0.0) - D(5) * w           # the chin comes up a little on a question
        elif k == "doubt" and cid == b["who"] and 0 <= u <= sec:
            st["face"]["brow_asym"] = 0.9 * min(_ramp(u, 0.0, 0.3), 1.0 - _ramp(u, sec - 0.3, sec))
            rot["head"] = rot.get("head", 0.0) + D(7)


def _ik(st, side, tx, ty, w):
    st.setdefault("ik_world", {})[side] = (tx, ty, max(0.0, min(1.0, w)))


def _hand_side(scene, obj, cid, t):
    for b in scene.ix:
        sd = (b.get("_side") or {}).get(cid)
        if sd and b.get("obj", "bag") == obj and t >= b["t"] - 1.2:
            last = sd
    try:
        return last
    except NameError:
        return "a"


def draw_held(ctx, scene, cid, Wd, m_cam, t):
    """objects that belong to this person's hand now, drawn in that hand (+ the contact QA)"""
    if not getattr(scene, "ix_owner", None) or not isinstance(Wd, dict):
        return
    from tvtoon import props as PRP
    pf = scene.perf[cid]
    for obj in scene.ix_owner:
        own = owner_at(scene, obj, t)
        if not own or own[0] != "hand" or own[1] != cid:
            continue
        side = _hand_side(scene, obj, cid, t)
        m = Wd.get("hand_" + side)
        if m is None:
            continue
        ctx.save()
        ctx.set_matrix(m.multiply(m_cam))
        ctx.translate(0, pf.pp.P.get("hand", pf.pp.P["head_h"] * 0.4) * 0.75)
        try:
            PRP.draw(ctx, obj, pf.pp.P["head_h"] * 1.3, t, night=scene.spec.get("look") in ("horror", "cinematic"))
        except Exception:
            pass
        ctx.restore()
    for b in scene.ix:                                  # the contact QA: where the hand really is vs the grip point
        if b["kind"] in ("give", "pickup", "put") and cid in (b.get("from"), b.get("to"), b.get("who")):
            u = t - b["t"]
            if abs(u - 1.1) < 0.05:
                side = (b.get("_side") or {}).get(cid)
                tgt = (b.get("_tgt") or {}).get(cid)
                if side and "wrist_" + side not in Wd and Wd.get("farm_" + side) is not None:
                    hx, hy = Wd["hand_" + side].transform_point(0, 0)
                    scene.ix_qa.append({"t": round(t, 2), "who": cid, "kind": b["kind"], "hand": (round(hx), round(hy))})


def draw_ground(ctx, scene, t):
    """objects lying in the world (before they are picked up / after they are put down)"""
    if not getattr(scene, "ix_owner", None):
        return
    from tvtoon import props as PRP
    for obj in scene.ix_owner:
        own = owner_at(scene, obj, t)
        if own and own[0] == "world":
            cid = next((b["who"] for b in scene.ix if b.get("obj", "bag") == obj and b.get("who")), None)
            gy = scene.gy(cid) if cid else 960.0
            s = (scene.perf[cid].pp.P["head_h"] * 1.3 * scene.cscale(cid)) if cid else 150.0
            ctx.save()
            ctx.translate(own[1], gy - s * 0.95)        # (drawn hanging from its grip: the grip is up, it rests on the ground)
            try:
                PRP.draw(ctx, obj, s, t, night=scene.spec.get("look") in ("horror", "cinematic"))
            except Exception:
                pass
            ctx.restore()
