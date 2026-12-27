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


def tune(spec, style=None):
    """a tuned COPY of one character's spec (animals, ghosts and gods' fixed forms keep their own look)"""
    st = current() if style is None else style
    if not on() or not st or spec.get("animal") or spec.get("ghost_form"):
        return spec
    s = copy.deepcopy(spec)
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
    if "line_scale" in st:
        s["line_scale"] = float(s.get("line_scale", 1.0)) * st["line_scale"]
    if "saturation" in st and isinstance(s.get("colours"), dict):
        s["colours"] = {k: (_sat(v, st["saturation"]) if k not in ("skin", "hair", "lip", "iris", "eye", "shoe", "beard") and isinstance(v, str) and v.startswith("#") and len(v) == 7 else v)
                        for k, v in s["colours"].items()}
    return s
