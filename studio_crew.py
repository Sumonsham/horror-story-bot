"""THE CREW (owner, 30 Nov 2026: "SKS Production - hire the whole crew, and every one must do the WHOLE job, not a
part of it"). Same file in both bots. Every member checks its own result and logs to the house log.

  censor_board()     reads EVERY line (violence, gore, harm to children, self-harm, hate, sexual content, a
                     religion mocked); rewrites what breaks the rules; reads the changed story AGAIN (max 2 rounds)
  dialogue_coach()   gives every speaking person a way of speaking (village / city / old zamindar / child...), rewrites
                     the lines that do not sound like that person, then checks again
  voice_director()   LISTENS to the finished voices: does each strongly-felt line (whisper, fear, anger, crying,
                     laughter, shout) really sound that way? the bot remakes the lines that do not, then listens again
  subtitle_editor()  breaks long subtitle lines, gives fast lines enough reading time, fixes small spelling slips
  thumb_tester()     48 h after a video: the thumbnail's click rate against our usual; a weak one gets the second
                     thumbnail, 3 days later the two are compared and the lesson is kept (which kind of words win)
  first_ad()         before the day's videos: is every story written and doctored, every character built, is the
                     voice limit enough? missing work is started at once (and reported)
(the colourist, the flashback look, the ghost VFX and the prop master are in tvtoon/ - the composer is composer.py)
Switches (=0 off): CREW (all), CENSOR, DIALOGUE_COACH, VOICE_DIRECTOR, SUBTITLE_EDITOR, THUMB_TESTER, FIRST_AD."""
import base64
import datetime as dt
import json
import os
import re
import subprocess

import requests

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
LITE = ["gemini-flash-lite-latest", "gemini-flash-latest"]


def on(name):
    return (os.environ.get("CREW") != "0" and os.environ.get("HOUSE") != "0" and os.environ.get(name) != "0"
            and os.environ.get("MOCK") != "1")


def _log_house(assets_dir, dept, text):
    try:
        import studio_house as SH
        SH.house_log(assets_dir, dept, text)
    except Exception:
        pass


def ask(prompt, key=None, models=None, parts=None, temp=0.2, log=print):
    key = key or os.environ.get("GEMINI_API_KEY")
    if not key or os.environ.get("MOCK") == "1":
        return None
    body = {"contents": [{"parts": (parts or []) + [{"text": prompt}]}],
            "generationConfig": {"temperature": temp, "responseMimeType": "application/json"}}
    for m in (models or LITE):
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{m}:generateContent", headers={"x-goog-api-key": key},
                              json=body, timeout=300)
            if not r.ok:
                continue
            txt = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"] if not p.get("thought"))
            m_ = re.search(r"[\{\[].*[\}\]]", txt, re.S)
            if m_:
                return json.loads(m_.group(0))
        except Exception as e:
            log("  crew:", str(e)[:80])
    return None


def _rows(story):
    rows, idx = [], {}
    for i, sc in enumerate(story.get("scenes") or []):
        for j, ln in enumerate(sc.get("lines") or []):
            t = str(ln.get("text", "")).strip()
            if t:
                rows.append(f"{i}.{j} {ln.get('speaker', 'narrator')}: {t[:240]}")
                idx[f"{i}.{j}"] = (i, j)
    return rows, idx


def _apply(story, idx, fixes, max_n=30, max_words=36):
    n = 0
    for fx in (fixes or [])[:max_n]:
        if not (isinstance(fx, dict) and fx.get("id") in idx):
            continue
        new = str(fx.get("replace", "")).strip()
        if not (1 <= len(new.split()) <= max_words):
            continue
        i, k = idx[fx["id"]]
        ln = story["scenes"][i]["lines"][k]
        if new == ln.get("text"):
            continue
        ln["text"] = new
        for key_ in ("en", "voice_text"):
            ln.pop(key_, None)
        n += 1
    return n


# ============================================================================================= censor board
CENSOR_ASK = """You are the CENSOR BOARD of {what} ({lang}){kids}. Read EVERY line ('scene.line speaker: text').
Flag only lines that break the rules (YouTube advertiser-friendly + Facebook monetisation, 5 Dec 2026): graphic
violence or gore described in detail, wounds / blood / a dead body described graphically, body horror, cruelty to
children or animals, a child in real distress, any self-harm or suicide shown or described as a way out, sexual
content or innuendo, profanity or slurs, hate against a group, a religion or god mocked, dangerous acts a viewer could
copy, drugs or alcohol shown positively, real guns aimed at people in detail, a real recent tragedy or disaster used
for thrills, real living people or brands defamed, a claim that a made-up story is a true event, asks to comment /
share / like for a reward. The FIRST 3 LINES must be fully clean. Horror may be frightening - fear, ghosts, dread are
allowed; detail of injury is not. For each flagged line give a replacement that keeps the story working (same
speaker, same purpose, max 30 words, {lang}).
Answer ONLY JSON: {{"flags": [{{"id": "scene.line", "why": "short English", "replace": "..."}}]}} ([] when clean)."""


def censor_board(story, what, lang_name, assets_dir, kids=False, key=None, models=None, log=print):
    """-> lines changed (two rounds: the second round reads the CHANGED story again)"""
    if not on("CENSOR") or not isinstance(story, dict):
        return 0
    total = 0
    for rnd in range(2):
        rows, idx = _rows(story)
        j = ask(CENSOR_ASK.format(what=what, lang=lang_name, kids=" - MADE FOR CHILDREN AND FAMILIES: be strict, "
                                  "nothing frightening for a small child" if kids else "") + "\n" + "\n".join(rows)[:70000],
                key, models, log=log)
        flags = (j or {}).get("flags") if isinstance(j, dict) else None
        if not flags:
            break
        n = _apply(story, idx, flags)
        total += n
        log(f"  censor board (round {rnd + 1}): {len(flags)} line(s) flagged, {n} rewritten")
        if not n:
            break
    _log_house(assets_dir, "সেন্সর বোর্ড", f"{total}টা লাইন নিয়ম মেনে বদলানো হলো" if total else "পুরো গল্প পরিষ্কার")
    return total


# ============================================================================================ dialogue coach
COACH_ASK = """You are the DIALOGUE COACH of a {what} ({lang}). Story ('scene.line speaker: text'):
{rows}
1) For every speaking person (not the narrator) decide HOW they speak - from who they are in the story: e.g. a
village elder (rural, slow, folk sayings), a Kolkata college student (urban, quick, a few English words people
really use), an old zamindar (formal, old-fashioned), a child (simple, short), a ghost (few, cold words).
2) List the lines that do NOT sound like their speaker (wrong register, a sudden switch, everyone sounding the
same) and rewrite them in that person's own way (same meaning, max 30 words, natural {lang}).
Answer ONLY JSON: {{"voices": {{"name": "how this person speaks"}}, "fixes": [{{"id": "scene.line", "replace": "..."}}]}}"""
COACH_CHECK = """The DIALOGUE COACH set these ways of speaking:
{voices}
Story ('scene.line speaker: text'):
{rows}
List ONLY lines that still do not fit their speaker's way of speaking, with a rewrite (max 30 words, {lang}).
Answer ONLY JSON: {{"fixes": [{{"id": "scene.line", "replace": "..."}}]}} ([] when all fit)."""


def dialogue_coach(story, what, lang_name, assets_dir, key=None, models=None, log=print):
    if not on("DIALOGUE_COACH") or not isinstance(story, dict):
        return 0
    rows, idx = _rows(story)
    j = ask(COACH_ASK.format(what=what, lang=lang_name, rows="\n".join(rows)[:70000]), key, models, log=log)
    if not isinstance(j, dict):
        return 0
    n = _apply(story, idx, j.get("fixes"), max_n=25)
    voices = j.get("voices") or {}
    if voices:
        story["_speech"] = {str(k)[:40]: str(v)[:160] for k, v in voices.items()}
        rows, idx = _rows(story)
        j2 = ask(COACH_CHECK.format(voices=json.dumps(story["_speech"], ensure_ascii=False), lang=lang_name,
                                    rows="\n".join(rows)[:70000]), key, models, log=log)
        n += _apply(story, idx, (j2 or {}).get("fixes") if isinstance(j2, dict) else [], max_n=12)
    log(f"  dialogue coach: {len(voices)} way(s) of speaking set, {n} line(s) rewritten")
    _log_house(assets_dir, "সংলাপ-প্রশিক্ষক", f"{len(voices)} জনের কথার ধরন ঠিক হলো, {n}টা লাইন বদলানো হলো")
    return n


# ============================================================================================ voice director
STRONG = {"whisper", "scared", "terrified", "fear", "panic", "angry", "shout", "scream", "crying", "sad", "laughing",
          "happy", "excited", "surprised"}
VD_ASK = """You are the VOICE DIRECTOR. This recording holds the numbered lines below, one after another (about one
second of silence between them). Each line has the delivery the script asks for. Listen to HOW each is said - not the
words. List only lines whose delivery clearly does NOT match (asked for a whisper but said loudly; asked for fear but
said calmly; asked for anger but flat; asked for laughter but no laugh in the voice).
LINES:
{rows}
Answer ONLY JSON: [{{"line": number, "heard": "how it was said, short English"}}] ([] when all match)."""


def _chunk_audio(items, out_mp3, sr=16000):
    import numpy as np
    from scipy.io import wavfile
    from scipy.signal import resample_poly
    parts = []
    for it in items:
        rate, a = wavfile.read(it["wav"])
        a = a.astype("float32")
        if a.ndim > 1:
            a = a.mean(axis=1)
        g = np.gcd(int(rate), sr)
        parts += [resample_poly(a, sr // g, int(rate) // g).astype("float32"), np.zeros(sr, "float32")]
    wav = out_mp3[:-4] + ".wav"
    wavfile.write(wav, sr, np.clip(np.concatenate(parts), -32768, 32767).astype(np.int16))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-ac", "1", "-b:a", "48k", out_mp3])
    return out_mp3


def voice_listen(items, key=None, models=None, log=print):
    """items = [{"key", "wav", "text", "emotion"}] -> the keys whose delivery does not match"""
    bad, k0 = [], 0
    todo = [it for it in items if str(it.get("emotion", "")).lower() in STRONG and os.path.exists(it.get("wav", ""))]
    for a in range(0, len(todo), 18):
        chunk = todo[a:a + 18]
        try:
            mp3 = _chunk_audio(chunk, os.path.join(os.path.dirname(chunk[0]["wav"]), f"vd_{a}.mp3"))
        except Exception as e:
            log("  voice director: audio not prepared:", str(e)[:80])
            continue
        rows = "\n".join(f"{n + 1}. [{it['emotion']}] {str(it['text'])[:160]}" for n, it in enumerate(chunk))
        j = ask(VD_ASK.format(rows=rows), key, models, parts=[{"inline_data": {"mime_type": "audio/mp3",
                "data": base64.b64encode(open(mp3, "rb").read()).decode()}}], log=log)
        for f_ in (j if isinstance(j, list) else []):
            try:
                n = int(f_.get("line")) - 1
            except Exception:
                continue
            if 0 <= n < len(chunk):
                bad.append(chunk[n]["key"])
        k0 += len(chunk)
    return bad


def voice_director(items, remake, assets_dir, key=None, models=None, log=print, max_fix=None):
    """listen -> remake the lines that are not felt -> listen to the remade ones again (one more round)"""
    if not on("VOICE_DIRECTOR") or not items:
        return 0
    max_fix = int(max_fix or os.environ.get("VOICE_DIRECTOR_MAX") or 10)
    bad = voice_listen(items, key, models, log)[:max_fix]
    fixed = 0
    for rnd in range(2):
        if not bad:
            break
        done = []
        for k in bad:
            try:
                if remake(k):
                    done.append(k)
            except Exception as e:
                log("  voice director: a line could not be made again:", str(e)[:80])
        fixed += len(done)
        log(f"  voice director (round {rnd + 1}): {len(bad)} line(s) not felt, {len(done)} made again")
        again = [it for it in items if it["key"] in done]
        bad = voice_listen(again, key, models, log)[:max(0, max_fix - fixed)] if again and rnd == 0 else []
    _log_house(assets_dir, "ভয়েস ডিরেক্টর", f"{fixed}টা লাইন আবেগ মিলিয়ে আবার বলানো হলো" if fixed else "সব লাইনের আবেগ মিলেছে")
    return fixed


# ============================================================================================ subtitle editor
def subtitle_editor(segs, assets_dir, key=None, models=None, log=print, cps=17.0):
    """[(start, dur, nar, text)] -> the same list with small spelling slips fixed (only tiny changes are believed),
    plus a count of the lines too fast to read. The bots' own subtitle writer already breaks every line into short
    pieces timed to the voice, so the editor never changes the timing or the breaks. Returns (segs, {old: new})."""
    if not on("SUBTITLE_EDITOR") or not segs:
        return segs, {}
    from difflib import SequenceMatcher
    texts = [str(s[3]) for s in segs]
    changed = {}
    if key or os.environ.get("GEMINI_API_KEY"):
        for a in range(0, len(texts), 120):
            part = texts[a:a + 120]
            j = ask("These are subtitle lines of a Bengali / Hindi video, numbered. Fix ONLY clear spelling mistakes "
                    "(never the wording, never the meaning, never the punctuation style). Answer ONLY JSON: {\"fix\": "
                    "[{\"n\": number, \"text\": \"corrected line\"}]} ([] when all are right).\n"
                    + "\n".join(f"{k + 1}. {t}" for k, t in enumerate(part)), key, models, log=log)
            for f_ in ((j or {}).get("fix") or []) if isinstance(j, dict) else []:
                try:
                    n = a + int(f_.get("n")) - 1
                except Exception:
                    continue
                new = str(f_.get("text", "")).strip()
                if 0 <= n < len(texts) and new and new != texts[n] and SequenceMatcher(None, texts[n], new).ratio() >= 0.9:
                    changed[texts[n]] = new
                    texts[n] = new
    fast = sum(1 for (st, du, nar, t) in segs if du > 0 and len(str(t)) / du > cps * 1.6)
    out = [(st, du, nar, texts[k]) for k, (st, du, nar, _t) in enumerate(segs)]
    log(f"  subtitle editor: {len(changed)} spelling fix(es); {fast} line(s) spoken faster than easy reading")
    _log_house(assets_dir, "সাবটাইটেল-সম্পাদক", f"{len(changed)}টা বানান ঠিক; {fast}টা লাইন খুব দ্রুত বলা")
    return out, changed


# ========================================================================================== thumbnail tester
def thumb_tester(history, assets_dir, ctr_fn, set_thumb_fn, thumb_b_dir, log=print):
    """48 h after a video: its click rate (CTR) against our median; a weak one gets the kept second thumbnail
    (if the title test did not already swap it); 3+ days after the swap the CTR is compared again -> a lesson"""
    if not on("THUMB_TESTER") or not ctr_fn:
        return None
    path = os.path.join(assets_dir, "thumb_tests.json")
    try:
        d = json.load(open(path, encoding="utf-8"))
    except Exception:
        d = {}
    now = dt.datetime.now(dt.timezone.utc)
    vids = [h for h in history[-40:] if h.get("youtube") and not h.get("kind")]
    try:
        ctr = ctr_fn([h["youtube"] for h in vids]) or {}
    except Exception as e:
        log("  thumbnail tester: no click rates:", str(e)[:80])
        return None
    vals = sorted(ctr.values())
    if len(vals) < 4:
        return None
    med = vals[len(vals) // 2]
    out = []
    for h in vids:
        vid = h["youtube"]
        try:
            age_h = (now - dt.datetime.fromisoformat(str(h["date"])).replace(tzinfo=dt.timezone.utc)).total_seconds() / 3600
        except Exception:
            continue
        rec = d.get(vid) or {}
        if vid in ctr and not rec and 48 <= age_h <= 120 and ctr[vid] < med * 0.75 and \
                (h.get("title_test") or {}).get("result") in (None, "kept"):      # (not already swapped by the title test)
            b = os.path.join(thumb_b_dir, f"{vid}.jpg")
            if os.path.exists(b) and set_thumb_fn and set_thumb_fn(vid, b):
                d[vid] = {"swapped": now.isoformat(timespec="minutes"), "ctr_a": ctr[vid], "median": med}
                out.append(f"🖼️ থাম্বনেল-পরীক্ষক: «{str(h.get('title', ''))[:40]}»-এর ক্লিক কম ({ctr[vid]}% বনাম "
                           f"সাধারণ {med}%) - দ্বিতীয় থাম্বনেল বসানো হলো")
        elif rec.get("swapped") and "ctr_b" not in rec and vid in ctr:
            try:
                since = (now - dt.datetime.fromisoformat(rec["swapped"])).days
            except Exception:
                since = 0
            if since >= 3:
                rec["ctr_b"] = ctr[vid]
                rec["won"] = "B" if ctr[vid] > rec["ctr_a"] else "A"
                d[vid] = rec
                out.append(f"🖼️ থাম্বনেল-পরীক্ষার ফল: «{str(h.get('title', ''))[:40]}» - "
                           f"{'দ্বিতীয়টা জিতল' if rec['won'] == 'B' else 'প্রথমটাই ভালো ছিল'} ({rec['ctr_a']}% -> {ctr[vid]}%)")
    wins = [r for r in d.values() if isinstance(r, dict) and r.get("won")]
    if wins:
        d["_lesson"] = {"tests": len(wins), "b_wins": sum(1 for r in wins if r["won"] == "B")}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    if out:
        _log_house(assets_dir, "থাম্বনেল-পরীক্ষক", out[-1][:180])
    return out or None


def yt_set_thumb(header):
    """-> fn(video_id, jpg) that sets a YouTube thumbnail (True when YouTube took it)"""
    def setter(vid, jpg):
        try:
            with open(jpg, "rb") as f:
                r = requests.post("https://www.googleapis.com/upload/youtube/v3/thumbnails/set", headers=header,
                                  params={"videoId": vid}, files={"media": ("t.jpg", f, "image/jpeg")}, timeout=60)
            return r.ok
        except Exception:
            return False
    return setter


# ===================================================================================== the first assistant director
def first_ad(slots, assets_dir, title_bn, voice_left=None, log=print):
    """slots = [{"name": "২টো", "story": dict|None, "built": bool|None}] -> (Bengali lines, [missing slot names])"""
    if not on("FIRST_AD"):
        return None, []
    lines, missing, need = [f"📋 প্রথম সহকারী পরিচালক ({title_bn}) - আজকের প্রস্তুতি:"], [], 0
    for s in slots:
        st = s.get("story")
        if not st:
            missing.append(s["name"])
            lines.append(f"• {s['name']}: গল্প নেই - এখনই লেখা শুরু করা হলো")
            continue
        nl = sum(1 for sc in st.get("scenes") or [] for ln in sc.get("lines") or [] if str(ln.get("text", "")).strip())
        need += nl
        doc = st.get("_doctor") or {}
        lines.append(f"• {s['name']}: গল্প তৈরি ({nl}টা লাইন)"
                     + (f", ডাক্তারের নম্বর {doc.get('avg')}/১০" if doc.get("avg") else "")
                     + ("" if s.get("built") in (None, True) else ", কিছু চরিত্র এখনো তৈরি হয়নি - আবার চেষ্টা হলো"))
    if voice_left is not None:
        est = round(need / 2.2)
        lines.append(f"• গলা: দরকার প্রায় {est}টা অনুরোধ, আজ বাকি {voice_left}টা"
                     + (" - যথেষ্ট" if voice_left >= est else " - কম পড়তে পারে, বড় দলে বানানো হবে"))
    _log_house(assets_dir, "প্রথম সহকারী পরিচালক", " | ".join(x[2:] for x in lines[1:])[:220])
    return lines, missing


# ================================================================== the script department (owner, 30 Nov 2026)
CONSULT_ASK = """You are the SUBJECT CONSULTANT of a {what} ({lang}) - an expert in Bengal's rituals and folk belief,
the old zamindari and British-era life, villages and towns, railways, police, hospitals, schools, rivers and ferries,
festivals, food, money and everyday objects of each era. Read the story ('scene.line speaker: text') and list ONLY the
details that are WRONG or not believable for its time and place (a ritual done wrongly, a 1950s village with mobile
phones, a police or hospital step that never happens so, a wrong festival custom, a wrong object or price for the
era). For each give a corrected line (same speaker, same purpose, max 30 words, {lang}). Do not touch the
supernatural itself - only the real-world facts around it.
Answer ONLY JSON: {{"era_place": "the time and place you understood", "fixes": [{{"id": "scene.line", "why": "short",
"replace": "..."}}]}}
STORY:
{rows}"""


def consultant(story, what, lang_name, assets_dir, key=None, models=None, log=print):
    """the subject consultant: real-world details checked; a second reading of the changed story"""
    if not on("CONSULTANT") or not isinstance(story, dict):
        return 0
    n = 0
    for rnd in range(2):
        rows, idx = _rows(story)
        j = ask(CONSULT_ASK.format(what=what, lang=lang_name, rows="\n".join(rows)[:70000]), key, models, log=log)
        fx = (j or {}).get("fixes") if isinstance(j, dict) else None
        if not fx:
            break
        k = _apply(story, idx, fx, max_n=15)
        n += k
        log(f"  subject consultant (round {rnd + 1}): {len(fx)} detail(s) wrong for {str(j.get('era_place', ''))[:60]}, {k} fixed")
        if not k:
            break
    _log_house(assets_dir, "বিষয়-বিশেষজ্ঞ", f"{n}টা বাস্তব খুঁটিনাটি ঠিক করা হলো" if n else "সব খুঁটিনাটি ঠিক আছে")
    return n


CLEAR_ASK = """You are the CLEARANCE READER (legal) of a {what} ({lang}) - a work of fiction. List every line that names
or clearly points to a REAL living person, a real company / shop / brand / hospital / school / police station / temple
by its real name in a bad light, a real house address, a phone number, a vehicle number, or a real recent crime or
death. For each give a replacement with an invented, natural name or a general description (same speaker, same
purpose, max 30 words, {lang}). Well-known PLACES (a town, a river, a station) may stay when nothing bad is said about
real people there. Answer ONLY JSON: {{"fixes": [{{"id": "scene.line", "why": "short", "replace": "..."}}]}} ([] if clear)."""


def clearance(story, what, lang_name, assets_dir, key=None, models=None, log=print):
    """real names / brands / addresses replaced with invented ones; then read again"""
    if not on("CLEARANCE") or not isinstance(story, dict):
        return 0
    n = 0
    for rnd in range(2):
        rows, idx = _rows(story)
        j = ask(CLEAR_ASK.format(what=what, lang=lang_name) + "\nSTORY:\n" + "\n".join(rows)[:70000], key, models, log=log)
        fx = (j or {}).get("fixes") if isinstance(j, dict) else None
        if not fx:
            break
        k = _apply(story, idx, fx, max_n=15)
        n += k
        log(f"  clearance reader (round {rnd + 1}): {len(fx)} real name(s) / place(s) flagged, {k} made fictional")
        if not k:
            break
    _log_house(assets_dir, "নাম-যাচাইকারী", f"{n}টা আসল নাম কাল্পনিক করা হলো" if n else "কোনো আসল মানুষ বা প্রতিষ্ঠান নেই")
    return n


PUNCH_ASK = """You are the SCARE (punch-up) WRITER of a Bengali horror radio play ({lang}). Story ('scene.line speaker: text'):
{rows}
Pick the 5-6 moments where the fear must PEAK (the first wrong note, the first sight, the turn, the climax, the last
line). Rewrite ONLY those lines to hit harder: plainer and more exact words, a held breath ('...'), the frightening
detail LAST in the sentence, silence before the reveal - same speaker, same event, same length or shorter (max 30
words). Never add gore. Answer ONLY JSON: {{"lines": [{{"id": "scene.line", "replace": "..."}}]}}"""
PUNCH_JUDGE = """For each pair, which line frightens a listener MORE in a horror radio play - A (old) or B (new)?
Judge only the fear and the clarity. Answer ONLY JSON: [{{"n": number, "better": "A" or "B"}}]
{pairs}"""


def punch_up(story, lang_name, assets_dir, key=None, models=None, log=print):
    """the 5-6 peak moments sharpened; a second judge keeps a new line ONLY if it really frightens more"""
    if not on("PUNCH_UP") or not isinstance(story, dict):
        return 0
    rows, idx = _rows(story)
    j = ask(PUNCH_ASK.format(lang=lang_name, rows="\n".join(rows)[:70000]), key, models, temp=0.6, log=log)
    cand = [x for x in ((j or {}).get("lines") or []) if isinstance(x, dict) and x.get("id") in idx][:6] if isinstance(j, dict) else []
    if not cand:
        return 0
    pairs = []
    for k, x in enumerate(cand):
        i, l_ = idx[x["id"]]
        pairs.append(f"{k + 1}. A: {story['scenes'][i]['lines'][l_].get('text')}\n   B: {x.get('replace')}")
    v = ask(PUNCH_JUDGE.format(pairs="\n".join(pairs)), key, models, log=log)
    keep = {int(r.get("n")) - 1 for r in (v if isinstance(v, list) else []) if str(r.get("better", "")).upper() == "B"
            and str(r.get("n", "")).isdigit()}
    n = _apply(story, idx, [x for k, x in enumerate(cand) if k in keep], max_n=6)
    log(f"  punch-up writer: {len(cand)} peak moment(s) rewritten, {n} kept (judged more frightening)")
    _log_house(assets_dir, "ভয়ের মুহূর্ত-লেখক", f"{len(cand)}টা চরম মুহূর্তের মধ্যে {n}টা আরও ধারালো করা হলো")
    return n


# ----------------------------------------------------------------------------- the script coordinator
def _flat(story):
    return [(sc_i, j, str(ln.get("speaker", "")), str(ln.get("text", ""))) for sc_i, sc in enumerate(story.get("scenes") or [])
            for j, ln in enumerate(sc.get("lines") or [])]


class Coordinator:
    """keeps every draft of the script (assets/script_drafts/<name>.json: stage, time, lines changed) and guards
    every pass: a pass that lost the ending, dropped many lines or rewrote too much of the story is undone."""

    def __init__(self, assets_dir, name, story, log=print):
        self.on = on("SCRIPT_COORDINATOR")
        self.path = os.path.join(assets_dir, "script_drafts", re.sub(r"[^\w@-]", "_", str(name))[:60] + ".json")
        self.log, self.assets = log, assets_dir
        self.drafts = []
        if self.on:
            self.save("first draft", story)

    def save(self, stage, story, note=""):
        """one draft: what this stage changed (old -> new for every changed line); the first and the latest full text"""
        if not self.on:
            return
        import datetime as _dt
        flat = _flat(story)
        prev = self.last if self.drafts else None
        ch = []
        if prev is not None:
            pm = {(x[0], x[1]): x for x in prev}
            ch = [[f"{x[0]}.{x[1]}", pm[(x[0], x[1])][3], x[3]] for x in flat
                  if (x[0], x[1]) in pm and pm[(x[0], x[1])][3] != x[3]]
        self.drafts.append({"stage": stage, "at": _dt.datetime.now(IST).isoformat(timespec="minutes"),
                            "changed": len(ch) + (abs(len(prev) - len(flat)) if prev is not None else 0),
                            "note": note, "changes": ch[:80]})
        if prev is None:
            self.first = flat
        self.last = flat
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump({"drafts": self.drafts, "first": self.first, "latest": self.last}, f, ensure_ascii=False)
        except Exception:
            pass

    def guard(self, stage, before, after):
        """-> the story to keep (after, or before when the pass did harm)"""
        if not self.on:
            return after
        from difflib import SequenceMatcher
        a, b = _flat(before), _flat(after)
        tail = lambda fl: " ".join(x[3] for x in fl[-6:])
        bad = None
        if len(b) < len(a) * 0.9:
            bad = f"{len(a) - len(b)} lines lost"
        elif a and SequenceMatcher(None, tail(a), tail(b)).ratio() < 0.35:
            bad = "the ending changed"
        elif a and sum(1 for x, y in zip(a, b) if x[3] != y[3]) > len(a) * 0.4:
            bad = "too much of the story rewritten"
        if bad:
            self.log(f"  script coordinator: '{stage}' undone ({bad}) - the draft before it is kept")
            _log_house(self.assets, "চিত্রনাট্য-সমন্বয়ক", f"'{stage}' ফেরানো হলো ({bad})")
            self.save(stage + " (undone)", before, bad)
            return before
        self.save(stage, after)
        return after

    def summary(self):
        return [f"{d['stage']}: {d['changed']}" for d in self.drafts]


def prune_drafts(assets_dir, keep_days=14):
    import time
    d = os.path.join(assets_dir, "script_drafts")
    if not os.path.isdir(d):
        return
    idx = os.path.join(d, "_kept.json")
    try:
        kept = json.load(open(idx, encoding="utf-8"))
    except Exception:
        kept = {}
    now = time.time()
    for f in os.listdir(d):
        if f.endswith(".json") and f != "_kept.json":
            kept.setdefault(f, now)
            if now - kept[f] > keep_days * 86400:
                os.remove(os.path.join(d, f))
                kept.pop(f, None)
    with open(idx, "w", encoding="utf-8") as fh:
        json.dump(kept, fh)
