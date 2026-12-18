"""NEVER THE SAME TWICE - a strict rule (owner, 18 Dec 2026: "same animation, same character, same background, same
element, same janbahon kokhono kono video te du bar use hobe na, character eo same look du bar hobe na golpe, ek dhaach
kora jabe na eta kora niyom thakbe").

One ledger for both bots' videos, assets/uniqueness_ledger.json, keeps a fingerprint of everything a video showed:
  looks     every character's LOOK (garment colours, costume, hair, accessories) - the same person may come back
            (a series, a recurring townsman) but never in a look already shown: his clothes get a new colour set
            (same face, same body - he is still recognised) until the look is new. Ghost forms too.
  vehicles  every vehicle's kind + colour - a vehicle already shown in that colour gets a new colour.
  places    every scene's drawn place + its variant (the world's own random layout) + camera angle - a place
            already drawn that way gets the next unused variant (trees, huts, bushes, pond moved / mirrored,
            another stretch of the place, another colour grade - world.py / scene._wcam / _grade).
  anim      every scene's staging (place kind + shot style + the order of its actions) - a repeat gets another
            shot style (camera language) and another camera stretch of the place.
  sets      set_studio.py's set pictures + element drawings (perceptual hashes) - a repeat is drawn again.
apply_ep(ep) runs on the cartoon plan before anything is drawn (both bots, main.py) and writes the new fingerprints
at once. UNIQUE=0 turns it off (repo variable)."""
import colorsys
import copy
import datetime as dt
import hashlib
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEDGER = os.path.join(ROOT, "assets", "uniqueness_ledger.json")
KEEP = 4000
SKIP_COL = ("skin", "lip", "eye", "teeth", "tongue", "nail", "tilak", "sindoor", "blush", "hair", "beard",
            "moustache", "brow", "stubble")
STYLES = ["calm", "tense", "intimate", "epic", "reverent", "comic"]
VEH_COLS = ["#c0392b", "#2e86c1", "#27ae60", "#f39c12", "#8e44ad", "#16a085", "#d35400", "#2c3e50", "#e67e22", "#1abc9c",
            "#7f8c8d", "#b03a2e", "#5b2c6f", "#117864", "#a04000", "#1f618d", "#b7950b", "#6e2c00"]


def on():
    return os.environ.get("UNIQUE", "1") != "0"


def load(path=LEDGER):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            for k in ("looks", "vehicles", "places", "anim", "sets"):
                d.setdefault(k, {})
            return d
    except Exception:
        pass
    return {"looks": {}, "vehicles": {}, "places": {}, "anim": {}, "sets": {}}


def save(led, path=LEDGER):
    for k in ("looks", "vehicles", "places", "anim", "sets"):
        d = led.get(k) or {}
        if len(d) > KEEP:
            led[k] = dict(sorted(d.items(), key=lambda kv: str(kv[1]))[-KEEP:])
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(led, f, ensure_ascii=False, indent=0)
    except Exception:
        pass


def _h(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:14]


def look_sig(spec):
    cols = {k: str(v).lower() for k, v in (spec.get("colours") or {}).items() if k not in SKIP_COL}
    return _h([spec.get("costume"), cols, sorted(map(str, spec.get("accessories") or [])),
               (spec.get("hair") or {}).get("style") if isinstance(spec.get("hair"), dict) else spec.get("hair")])


def _shift(hexc, dh, dv):
    try:
        r, g, b = (int(hexc[i:i + 2], 16) / 255.0 for i in (1, 3, 5))
    except Exception:
        return hexc
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if s < 0.12:                                   # white / grey / black cloth: a light tint instead of a hue turn
        s = min(0.35, s + 0.18)
        h = (dh * 3.1) % 1.0
    else:
        h = (h + dh) % 1.0
    v = max(0.18, min(0.97, v + dv))
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))


def vary(spec, k):
    """the k-th new colour set of the same person's clothes (golden-angle hue turns, a little lighter / darker)"""
    if k <= 0:
        return {}
    dh = (k * 0.381966) % 1.0
    dv = (-0.08, 0.06, -0.03, 0.09, -0.11)[k % 5]
    cols = {c: _shift(v, dh, dv) for c, v in (spec.get("colours") or {}).items()
            if c not in SKIP_COL and isinstance(v, str) and v.startswith("#") and c != "hair"}
    return {"colours": cols} if cols else {}


def _merge(patch, extra):
    out = copy.deepcopy(patch or {})
    for k, v in (extra or {}).items():
        if isinstance(v, dict):
            out.setdefault(k, {}).update(v)
        else:
            out[k] = v
    return out


def apply_ep(ep, key="", log=print, path=LEDGER):
    """make the planned episode new in every respect; returns the report; never raises"""
    rep = {"looks": 0, "vehicles": 0, "places": 0, "anim": 0}
    if not on() or not isinstance(ep, dict):
        return rep
    try:
        from tvtoon import characters as CH
        from tvtoon import scene as SC
        led = load(path)
        stamp = f"{dt.datetime.now(dt.timezone.utc).isoformat(timespec='minutes')} {key}"
        new = {"looks": {}, "vehicles": {}, "places": {}, "anim": {}}
        chosen = {}                                # (actor, the story's own patch) -> the patch used in this video
        for sc in ep.get("scenes") or []:
            for c in sc.get("cast") or []:
                cid = str(c.get("id") or "")
                if not cid or c.get("extra") or c.get("vahana"):
                    continue
                own = c.get("patch") or {}
                ck = (cid, _h(own))
                if ck not in chosen:
                    try:
                        base = SC._patch_spec(CH.get(cid), own) if own else CH.get(cid)
                    except Exception:
                        continue
                    k, sig = 0, look_sig(base)
                    while (sig in led["looks"] or sig in {v[1] for v in chosen.values()}) and k < 40:
                        k += 1
                        sig = look_sig(SC._patch_spec(base, vary(base, k)))
                    chosen[ck] = (_merge(own, vary(base, k)) if k else own, sig)
                    new["looks"][sig] = stamp
                    if k:
                        rep["looks"] += 1
                patch, _sig = chosen[ck]
                if patch:
                    c["patch"] = patch
            used_v = set(led["vehicles"]) | set(new["vehicles"])
            for v in sc.get("vehicles") or []:
                kind = str(v.get("kind") or "")
                col = str(v.get("colour") or "").lower()
                sig = _h([kind, col])
                if sig in used_v or not col:
                    for j, cc in enumerate(VEH_COLS[int(_h([key, kind])[:2], 16) % len(VEH_COLS):] + VEH_COLS):
                        if _h([kind, cc]) not in used_v:
                            v["colour"], sig = cc, _h([kind, cc])
                            rep["vehicles"] += 1
                            break
                new["vehicles"][sig] = stamp
                used_v.add(sig)
            w = sc.setdefault("world", {}) if isinstance(sc.get("world"), dict) or sc.get("world") is None else {}
            place = [sc.get("location"), w.get("room"), w.get("kind")]
            var = int(w.get("variant") or 0)
            sig = _h(place + [var])
            used_p = set(led["places"]) | set(new["places"])
            n = 0
            while sig in used_p and n < 200:
                var += 1
                n += 1
                sig = _h(place + [var])
            if n:
                w["variant"] = var
                rep["places"] += 1
            new["places"][sig] = stamp
            acts = [sorted(k for k in b if k not in ("at", "audio", "say", "text", "who", "sec", "pause"))
                    for b in sc.get("beats") or [] if isinstance(b, dict)][:24]
            style = sc.get("shot_style") or "calm"
            sig = _h([sc.get("location"), style, acts])
            used_a = set(led["anim"]) | set(new["anim"])
            if sig in used_a:
                for st in STYLES[STYLES.index(style) + 1 if style in STYLES else 0:] + STYLES:
                    if _h([sc.get("location"), st, acts]) not in used_a:
                        sc["shot_style"], sig = st, _h([sc.get("location"), st, acts])
                        break
                w["variant"] = int(w.get("variant") or 0) + 7      # and another camera stretch / layout
                rep["anim"] += 1
            new["anim"][sig] = stamp
        for k_, d in new.items():
            led[k_].update(d)
        save(led, path)
        log(f"  never twice: {rep['looks']} look(s) re-coloured, {rep['vehicles']} vehicle colour(s), "
            f"{rep['places']} place layout(s), {rep['anim']} staging(s) changed - ledger {sum(len(led[k]) for k in new)} entries")
    except Exception as e:
        log("  never-twice check skipped:", str(e)[:150])
    return rep


def set_seen(img_hash, path=LEDGER):
    return img_hash in load(path).get("sets", {})


def set_add(hashes, key="", path=LEDGER):
    led = load(path)
    for h in hashes:
        led["sets"][h] = key
    save(led, path)


def dhash(img_bgr):
    """a perceptual hash of a picture (64 bits as hex)"""
    import cv2
    g = cv2.cvtColor(cv2.resize(img_bgr, (9, 8), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    bits = (g[:, 1:] > g[:, :-1]).flatten()
    return "%016x" % int("".join("1" if b else "0" for b in bits), 2)
