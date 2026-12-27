"""The vector characters learn from every trending target video (owner, 26-27 Dec 2026: "victor unnoto korte hobe,
prottek trending video ready kore"). target_gap.py asks Gemini how OUR drawn people differ from the target's (head size,
eyes, nose, mouth, line weight, shoulders, legs, colour richness) and stores small multipliers in
assets/char_style.json - each video moves them at most 40 % of the way, inside narrow limits, so the cast improves
step by step and never swings. Puppet.__init__ applies them to a COPY of the spec (the library stays untouched).
TVTOON_CHAR_TUNE=0 = off."""
import colorsys
import copy
import json
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(HERE, "assets", "char_style.json")
LIMITS = {"head_scale": (0.88, 1.14), "eye_size": (0.85, 1.30), "nose_size": (0.85, 1.20), "mouth_w": (0.85, 1.20),
          "line_scale": (0.75, 1.35), "shoulder": (0.88, 1.15), "leg": (0.95, 1.08), "saturation": (0.90, 1.30)}
STEP = 0.4
# categorical DESIGN choices - only options our drawing code already has (checked in puppet.py)
CHOICES = {"head_shape": ("round", "oval", "egg", "square", "heart", "long", "pear"),
           "eye_style": ("almond", "round", "narrow"),
           "nose": ("button", "round", "long", "pointed", "broad"),
           "hair_men": ("crop", "side_part", "curly", "spiky"),
           "hair_women": ("braid_long", "bun_black", "pigtails", "open_long"),
           "sleeve_men": ("short", "half", "full")}
LIMITS["brow_thick"] = (0.8, 1.45)
FIXED = ("deity", "vahana", "arms", "heads_n", "tail", "ghost_form", "animal")     # gods, ghosts, animals keep their form
_CACHE = {}


def on():
    return os.getenv("TVTOON_CHAR_TUNE", "1") != "0"


def current():
    try:
        m = os.path.getmtime(PATH)
        if _CACHE.get("m") != m:
            d = json.load(open(PATH, encoding="utf-8")).get("now") or {}
            _CACHE.update(m=m, d={k: float(v) for k, v in d.items() if k in LIMITS})
        return _CACHE.get("d") or {}
    except Exception:
        return {}


def clamp(k, v):
    lo, hi = LIMITS[k]
    return max(lo, min(hi, float(v)))


def update_design(suggest, path=PATH):
    """a design choice changes only when TWO comparisons in a row ask for the same option (no flip-flopping)"""
    try:
        db = json.load(open(path, encoding="utf-8"))
    except Exception:
        db = {}
    des, pend = dict(db.get("design") or {}), dict(db.get("pending") or {})
    for k, v in (suggest or {}).items():
        v = str(v)
        if k not in CHOICES or v not in CHOICES[k]:
            continue
        if des.get(k) == v:
            pend.pop(k, None)
        elif pend.get(k) == v:
            des[k] = v
            pend.pop(k, None)
        else:
            pend[k] = v
    db["design"], db["pending"] = des, pend
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump(db, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception:
        pass
    return des


def design():
    try:
        current()
        return dict(json.load(open(PATH, encoding="utf-8")).get("design") or {})
    except Exception:
        return {}


def update(suggest, why="", target="", path=PATH):
    """move the stored style toward Gemini's suggestion (multipliers; 1.0 = no change wanted). Returns the new state"""
    try:
        db = json.load(open(path, encoding="utf-8"))
    except Exception:
        db = {}
    now = {k: float(v) for k, v in (db.get("now") or {}).items() if k in LIMITS}
    moved = {}
    for k, v in (suggest or {}).items():
        if k not in LIMITS:
            continue
        try:
            want = clamp(k, now.get(k, 1.0) * float(v))        # the suggestion is relative to what the frames showed
        except Exception:
            continue
        new = clamp(k, now.get(k, 1.0) + (want - now.get(k, 1.0)) * STEP)
        if abs(new - now.get(k, 1.0)) >= 0.004:
            moved[k] = round(new, 3)
        now[k] = new
    db["now"] = {k: round(v, 3) for k, v in now.items()}
    h = db.setdefault("history", [])
    if moved:
        h.append({"target": str(target)[:80], "moved": moved, "why": str(why)[:200]})
    db["history"] = h[-30:]
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        json.dump(db, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception:
        pass
    return db["now"]


def _sat(hexs, k):
    try:
        h = hexs.lstrip("#")
        r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        hh, ll, ss = colorsys.rgb_to_hls(r, g, b)
        r, g, b = colorsys.hls_to_rgb(hh, ll, min(1.0, ss * k))
        return "#%02x%02x%02x" % (int(r * 255 + .5), int(g * 255 + .5), int(b * 255 + .5))
    except Exception:
        return hexs


def _design(s, des):
    """the target video's design choices, for ordinary grown-up / young characters only (recurring cast with a fixed
    look - gods, series heroes - never reach here: they carry FIXED keys or `look_locked`)"""
    if not des or s.get("look_locked") or s.get("cast") == "kids":      # the hand-designed recurring cast keeps its face
        return
    f, h, hair, cos = s.get("face"), s.get("head"), s.get("hair"), s.get("costume")
    male = s.get("gender") != "female" and not any(w in str(s.get("category", "")) for w in ("female", "girl", "woman"))
    child = isinstance(f, dict) and f.get("child")
    if isinstance(h, dict) and "head_shape" in des and not child:
        h["shape"] = des["head_shape"]
    if isinstance(f, dict):
        if "eye_style" in des and not child:
            f["eye_style"] = des["eye_style"]
        if "nose" in des:
            f["nose"] = des["nose"]
    if isinstance(hair, dict) and not child and hair.get("style") not in ("bald", "bald_sides", "shaved", "tiki", "jata", "bun_white"):
        want = des.get("hair_men" if male else "hair_women")
        if want:
            hair["style"] = want
    if isinstance(cos, dict) and male and "sleeve_men" in des and cos.get("type") in ("shirt_trousers", "kurta_dhoti", "kurta"):
        cos["sleeve"] = des["sleeve_men"]


def tune(spec, style=None):
    """a tuned COPY of one character's spec (animals, ghosts and gods' fixed forms keep their own look)"""
    st = current() if style is None else style
    des = design() if style is None else (style.get("_design") or {})
    if not on() or not (st or des) or any(spec.get(k) for k in FIXED):
        return spec
    s = copy.deepcopy(spec)
    st = {k: v for k, v in st.items() if k in LIMITS}
    _design(s, des)
    f, b = s.get("face"), s.get("body")
    if isinstance(f, dict):
        for k, key, dflt in (("eye_size", "eye_size", 0.075), ("nose_size", "nose_size", 1.0), ("mouth_w", "mouth_w", 1.0)):
            if k in st:
                f[key] = float(f.get(key, dflt)) * st[k]
    if isinstance(b, dict):
        if "shoulder" in st and "shoulder" in b:
            b["shoulder"] = float(b["shoulder"]) * st["shoulder"]
        if "leg" in st and "leg" in b:
            b["leg"] = float(b["leg"]) * st["leg"]
    if "head_scale" in st and s.get("heads") and not (s.get("face") or {}).get("child"):
        s["heads"] = float(s["heads"]) / st["head_scale"]       # a bigger head = fewer heads in the body
    if "brow_thick" in st and isinstance(f, dict):
        f["brow_thick"] = float(f.get("brow_thick", 1.0)) * st["brow_thick"]
    if "line_scale" in st:
        s["line_scale"] = float(s.get("line_scale", 1.0)) * st["line_scale"]
    if "saturation" in st and isinstance(s.get("colours"), dict):
        s["colours"] = {k: (_sat(v, st["saturation"]) if k not in ("skin", "hair", "lip", "iris", "eye", "shoe", "beard") and isinstance(v, str) and v.startswith("#") and len(v) == 7 else v)
                        for k, v in s["colours"].items()}
    return s
