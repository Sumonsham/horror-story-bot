"""THE VIDEO DOCTOR (owner, 28-29 Nov 2026: "the bot must watch its own videos and learn by itself where it goes
wrong - why views and followers do not come, what the video did wrong, whether the story's lines went wrong - and
correct it in the next story").

Once a day (both bots, same file):
  1. EVIDENCE - the bot's own numbers of its last videos, as the platforms report them (history.json "stats": YouTube
     views, average % watched, the point where most viewers leave; Facebook 3-second views, average seconds watched,
     likes, comments), next to what each video WAS (kind, title, length, slot, opening, thumbnail words) and what
     went wrong inside it (the voice check's faults, a quality-gate stop, scenes made the backup way);
  2. DIAGNOSIS - Gemini (a text model: not the voice limit) reads the table like a channel strategist and answers in
     JSON: what is wrong and why (with the numbers), 3-6 concrete rules for the NEXT story / title / thumbnail /
     opening, which kinds to make more / less often, and any monetisation-policy risk (repetitive or mass-produced
     looking uploads, misleading titles, made-for-kids marking, AI-content labels);
  3. ACTION - the rules go into every next story's writing brief (rule()), the kinds into the category choice
     (kind_weight()), and the Bengali diagnosis to the owner on Telegram. Rules expire after 7 days unless the next
     diagnosis keeps them; nothing is ever invented - with too little data the doctor says so and changes nothing.

Never touches keys, uploads or schedules."""
import datetime as dt
import json
import os
import re

import requests

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def evidence(history, n=20):
    """the table the doctor reads: one row per recent posted video (only what the platforms really reported)"""
    rows = []
    for h in [x for x in history if x.get("youtube") or x.get("facebook")][-n:]:
        st = h.get("stats") or {}
        rows.append({k: v for k, v in {
            "date": str(h.get("date", ""))[:16], "slot": h.get("slot"), "kind": h.get("category"),
            "title": str(h.get("title", ""))[:90], "minutes": h.get("minutes") or (round(st["length_s"] / 60, 1) if st.get("length_s") else None),
            "theme": str(h.get("theme", ""))[:60],
            "opening": h.get("hook_style") or h.get("opening"), "thumb": h.get("thumbnail_text"),
            "series_part": h.get("part"),
            "views_all": st.get("views"), "yt_views": st.get("yt_views"), "yt_avg_s": st.get("yt_avg_s"), "yt_avg_pct": st.get("yt_avg_pct"),
            "yt_drop_at_pct": st.get("yt_drop_at"), "fb_views": st.get("fb_views"),
            "fb_avg_s": round(st["avg_watch_ms"] / 1000) if isinstance(st.get("avg_watch_ms"), (int, float)) else None,
            "likes": st.get("likes"), "comments": st.get("comments"),
            "faults": h.get("faults") or h.get("voice_faults") or h.get("qc_problems"),
        }.items() if v not in (None, "", [], {})})
    return rows


def _ask(prompt, key, models):
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"}}
    for m in models:
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{m}:generateContent", headers={"x-goog-api-key": key},
                              json=body, timeout=180)
            if not r.ok:
                continue
            parts = r.json()["candidates"][0]["content"]["parts"]
            txt = "".join(p.get("text", "") for p in parts if not p.get("thought"))
            m_ = re.search(r"\{.*\}", txt, re.S)
            if m_:
                return json.loads(m_.group(0))
        except Exception:
            continue
    return None


PROMPT = """You are the growth strategist of a small {what} channel (YouTube + a Facebook page), language {lang}.
Below are the REAL numbers of its last videos (as the platforms report them) and what each video was. Channel now:
{counts}. Kinds of story this bot can make: {kinds}.
Find out, from THESE numbers only, why views and followers are not growing and what to change. Be concrete and
honest; where the data is too thin, say so instead of guessing. Think about: which kinds / titles / openings / lengths
/ slots do better or worse, where viewers leave (yt_drop_at_pct, avg %), whether the titles all look alike, whether a
fault inside a video (faults) could have hurt it, and any risk for monetisation: YouTube's 'inauthentic / mass-produced
or repetitive content', misleading titles or thumbnails, wrong 'made for kids' marking, the AI-content label; Facebook's
'unoriginal / low-effort content' and engagement-bait rules.
Answer ONLY JSON:
{{"diagnosis_bn": ["3-6 short lines in simple Bengali for the owner, each with the number it is based on"],
  "rules": ["3-6 imperative English rules for the NEXT story, title, thumbnail and opening - specific, checkable"],
  "more_kinds": ["kind keys to make more often (from the list)"], "fewer_kinds": ["kind keys to make less often"],
  "policy_risks_bn": ["0-3 short Bengali lines about monetisation-policy risks seen, or nothing"],
  "data_enough": true/false}}
VIDEOS:
{rows}"""


def run(history, coach_path, what, lang, kinds, key, models, counts="", log=print, force=False):
    """once a day: diagnose and store the doctor's rules in coach.json -> (Bengali lines for Telegram) or None"""
    try:
        coach = json.load(open(coach_path, encoding="utf-8")) if os.path.exists(coach_path) else {}
    except Exception:
        coach = {}
    today = dt.datetime.now(IST).date().isoformat()
    doc = coach.get("doctor") or {}
    if doc.get("day") == today and not force:
        return None
    rows = evidence(history)
    if len(rows) < 4 or not key:
        log("  video doctor: too few videos with numbers yet - nothing changed")
        return None
    ans = _ask(PROMPT.format(what=what, lang=lang, counts=counts or "unknown", kinds=", ".join(kinds),
                             rows=json.dumps(rows, ensure_ascii=False)), key, models)
    if not isinstance(ans, dict):
        log("  video doctor: no answer from Gemini today")
        return None
    kinds_ok = set(kinds)
    doc = {"day": today, "rows": len(rows),
           "rules": [str(r)[:220] for r in (ans.get("rules") or [])][:6] if ans.get("data_enough", True) else [],
           "more": [k for k in (ans.get("more_kinds") or []) if k in kinds_ok][:4],
           "fewer": [k for k in (ans.get("fewer_kinds") or []) if k in kinds_ok][:4],
           "diagnosis_bn": [str(x)[:200] for x in (ans.get("diagnosis_bn") or [])][:6],
           "policy_bn": [str(x)[:200] for x in (ans.get("policy_risks_bn") or [])][:3],
           "data_enough": bool(ans.get("data_enough", True))}
    coach["doctor"] = doc
    try:
        with open(coach_path, "w", encoding="utf-8") as f:
            json.dump(coach, f, ensure_ascii=False, indent=1)
    except Exception as e:
        log("  video doctor: not saved:", str(e)[:100])
    log(f"  video doctor: {len(doc['rules'])} rule(s) for the next stories; more {doc['more']}, fewer {doc['fewer']}")
    lines = ["🩺 ভিডিও-ডাক্তার (নিজের ভিডিওর সংখ্যা দেখে):"] + [f"• {x}" for x in doc["diagnosis_bn"]]
    if doc["policy_bn"]:
        lines += ["⚠️ মনিটাইজেশন-নিয়ম:"] + [f"• {x}" for x in doc["policy_bn"]]
    if doc["more"] or doc["fewer"]:
        lines.append(f"📊 সংখ্যা বলছে - বেশি চলে: {', '.join(doc['more']) or '-'}; কম চলে: {', '.join(doc['fewer']) or '-'}")
    if doc["rules"]:
        lines.append(f"✍️ পরের গল্পে {len(doc['rules'])}টা নিয়ম নিজে থেকেই মানা হবে।")
    return lines


def rule(coach_path):
    """the doctor's rules for the next story's brief ('' when there are none or they are older than 7 days)"""
    try:
        doc = (json.load(open(coach_path, encoding="utf-8")) or {}).get("doctor") or {}
        day = dt.date.fromisoformat(doc.get("day", "1970-01-01"))
    except Exception:
        return ""
    if not doc.get("rules") or (dt.datetime.now(IST).date() - day).days > 7:
        return ""
    return ("\nWHAT OUR OWN NUMBERS TAUGHT US (the video doctor, from this channel's real views and watch time - "
            "follow these): " + " ".join(f"({k + 1}) {r}" for k, r in enumerate(doc["rules"])) + "\n")


def kind_weight(coach_path, kind):
    """1.0 normal; 1.5 for a kind the numbers favour, 0.5 for one they do not (used where the bot picks kinds by
    weight; a fixed weekly programme is not changed)"""
    try:
        doc = (json.load(open(coach_path, encoding="utf-8")) or {}).get("doctor") or {}
    except Exception:
        return 1.0
    return 1.5 if kind in (doc.get("more") or []) else 0.5 if kind in (doc.get("fewer") or []) else 1.0
