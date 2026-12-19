"""CHARACTER STUDIO - our characters get BETTER every time (owner, 18 Dec 2026: "prottek time character unnoti
kortei hobe ... r character je gulo thakbe na sei gulo add korben. age, dhothon onujayi").

Runs in the night asset run right after the Character Asset Builder (prep.make_assets), for every story:
  1. MATCH     - every character of OUR story is matched with the model video's character sheet (yt_model.py) by
                 role words, gender and age, so each one gets the sheet's build, height, skin, hair, face, clothes and
                 colours as its look (the story's own words always win where they say something).
  2. NEW       - a character the library does not have is built by the Asset Builder from that full look (prep.py).
  3. IMPROVE   - a character the library ALREADY has keeps its identity (the same face shape, body and colouring, so a
                 recurring person is still recognised) and gets an improved version: the look's clothes, colours,
                 hair, accessories and build applied to a copy (AssetBuilder._apply_look); age and build words move the
                 body (an old man stoops and greys, a stout man is wider ...).
  4. JUDGE     - both versions are drawn side by side (front + side); Gemini looks at the two pictures against the
                 look text and the reference style ("a polished Bengali TV cartoon character") and scores each 1-10;
                 the new version is kept ONLY when it scores higher. Without Gemini nothing is changed (no blind change).
  5. KEEP      - the library keeps every version ("versions": spec + score + date), so a worse change is never final
                 and the owner can go back.
CHAR_STUDIO=0 turns it off."""
import base64
import copy
import datetime as dt
import json
import os
import re

from tvtoon import characters as CH

JUDGE = """Two drawings of the SAME cartoon character for a Bengali TV cartoon: picture 1 = the current version,
picture 2 = the new version. The character should look like: {look}
Score each 1-10 for: matches the description (age, build, clothes, colours), looks like a polished professional
Bengali TV cartoon character (clean, appealing, readable, natural proportions), still the same recognisable person.
Answer ONLY JSON: {{"score_1": 0, "score_2": 0, "why": "one line"}}"""

ROLE_SYN = {"driver": ("driver", "চালক", "গাড়োয়ান", "gariwala", "cart"), "seller": ("seller", "দোকানি", "shop", "vendor"),
            "old": ("old", "বুড়ো", "বৃদ্ধ", "দাদু", "elder", "grand"), "wife": ("wife", "বউ", "স্ত্রী"),
            "ghost": ("ghost", "ভূত", "পেত্নী", "spirit"), "child": ("child", "boy", "girl", "ছেলে", "মেয়ে", "বাচ্চা")}


def on():
    return os.environ.get("CHAR_STUDIO", "1") != "0"


def _words(x):
    return set(re.findall(r"[a-z\u0980-\u09ff]+", str(x or "").lower()))


def match(ch, sheet):
    """the sheet row that fits this story character best (or None)"""
    best, score = None, 0.0
    cw = _words(" ".join(str(ch.get(k, "")) for k in ("name", "role", "kind", "look", "description")))
    g = str(ch.get("gender", "")).lower()[:1]
    for row in sheet or []:
        s = 0.0
        rw = _words(row.get("role"))
        s += 2.0 * len(cw & rw)
        for syns in ROLE_SYN.values():
            if any(w in " ".join(cw) for w in syns) and any(w in " ".join(rw) for w in syns):
                s += 2.0
        if g and str(row.get("gender", "")).lower()[:1] == g:
            s += 1.0
        try:
            if ch.get("age") and row.get("age") and abs(int(ch["age"]) - int(row["age"])) <= 12:
                s += 1.0
        except (TypeError, ValueError):
            pass
        if s > score:
            best, score = row, s
    return best if score >= 2.0 else None


def enrich(story, sheet):
    """each story character's look gets the matched sheet row's full description (its own words stay first)"""
    n = 0
    for ch in story.get("characters") or []:
        if not isinstance(ch, dict):
            continue
        row = match(ch, sheet)
        if row:
            own = str(ch.get("look") or "")
            ch["look"] = (own + " | " if own else "") + str(row.get("look") or "")
            if not ch.get("age") and row.get("age"):
                ch["age"] = row["age"]
            n += 1
    return n


def _png(cid, path):
    import cv2
    import numpy as np
    from tvtoon import scene as SC
    rows = []
    for facing in (None, "right"):
        c = {"id": cid, "x": 400}
        if facing:
            c["facing"] = facing
        sp = {"location": "village_courtyard", "life": False, "size": [800, 520], "look": "flat",
              "world": {"hours": [[0, 11.0]]}, "cast": [c], "beats": [{"pause": 2, "shot": "full"}]}
        rows.append(np.asarray(SC.Scene(sp).render_frame(1.0))[..., :3])
    cv2.imwrite(path, np.hstack(rows))
    return path


def _vision(prompt, paths):
    import requests
    keys = list(dict.fromkeys(os.environ.get(k) for k in ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3", "GEMINI_API_KEY_4", "GEMINI_API_KEY_5", "GEMINI_API_KEY_6") if os.environ.get(k)))
    if not keys or os.environ.get("MOCK") == "1":
        return None
    parts = [{"text": prompt}]
    for p in paths:
        with open(p, "rb") as f:
            parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(f.read()).decode()}})
    for key, model in [(k_, m_) for k_ in keys for m_ in ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash")]:
        try:                                         # (19 Dec 2026) every key in turn
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                              headers={"x-goog-api-key": key}, timeout=120,
                              json={"contents": [{"parts": parts}],
                                    "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"}})
            if r.ok:
                txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                m = re.search(r"\{.*\}", txt, re.S)
                return json.loads(m.group(0)) if m else None
        except Exception:
            continue
    return None


def improve(cid, look, out_dir, bot="horror", log=print, judge=None):
    """one library character -> (kept_new: bool, report); identity kept, look improved, judged, every version kept"""
    from tvtoon import prep as PR
    rep = {"id": cid, "kept": "old"}
    lib = PR._read_lib()
    rec = (lib.get("characters") or {}).get(cid)
    base = CH.SPECS.get(cid)
    if not base or not str(look or "").strip():
        rep["why"] = "no character / no look"
        return False, rep
    try:
        b = {"name": cid, "name_local": base.get("name_bn") or cid, "gender": base.get("gender", "male"),
             "age": base.get("age"), "kind": "human", "look": str(look), "doing": []}
        new = PR.AssetBuilder(bot, log=lambda *a: None)._apply_look(copy.deepcopy(base), b, f" {look} ".lower())
        for k in ("face", "skin", "head_shape", "jaw", "eyes", "nose"):     # the same recognisable person
            if k in base:
                new[k] = copy.deepcopy(base[k])
        if new == base:
            rep["why"] = "nothing to improve from this look"
            return False, rep
        tmp = cid + "__cand"
        CH.SPECS[tmp] = new
        os.makedirs(out_dir, exist_ok=True)
        p_old, p_new = _png(cid, os.path.join(out_dir, f"{cid}_v_old.jpg")), _png(tmp, os.path.join(out_dir, f"{cid}_v_new.jpg"))
        js = (judge or _vision)(JUDGE.format(look=str(look)[:900]), [p_old, p_new])
        CH.SPECS.pop(tmp, None)
        if not isinstance(js, dict):
            rep["why"] = "no judge (Gemini) - nothing changed"
            return False, rep
        s1, s2 = float(js.get("score_1") or 0), float(js.get("score_2") or 0)
        rep.update(score_old=s1, score_new=s2, why=str(js.get("why", ""))[:160])
        if s2 <= s1:
            return False, rep
        CH.SPECS[cid] = new
        if rec is not None:                                     # every version kept in the library
            vers = rec.setdefault("versions", [])
            vers.append({"spec": copy.deepcopy(rec.get("spec") or base), "score": s1,
                         "until": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")})
            rec["versions"] = vers[-8:]
            rec["spec"] = new
            rec["score"] = s2
            with open(PR.LIB_FILE, "w", encoding="utf-8") as f:
                json.dump(lib, f, ensure_ascii=False, indent=1)
        rep["kept"] = "new"
        log(f"  [Character Studio] {cid} improved ({s1:.1f} -> {s2:.1f}): {rep['why']}")
        return True, rep
    except Exception as e:
        rep["why"] = f"failed: {str(e)[:120]}"
        return False, rep


def run(story, report, out_dir, bot="horror", log=print):
    """after the night's builder: improve every library character of this story from its (enriched) look"""
    if not on():
        return []
    out = []
    looks = {str(c.get("name")): str(c.get("look") or "") for c in story.get("characters") or [] if isinstance(c, dict)}
    for row in (report or {}).get("characters") or []:
        cid = row.get("actor")
        if not row.get("in_library") or not cid or not str(cid).startswith("lib_"):
            continue                                            # the engine's sample cast is never rewritten here
        ok, rep = improve(str(cid).split("__")[0], looks.get(row.get("name"), ""), out_dir, bot, log)
        out.append(rep)
    return out
