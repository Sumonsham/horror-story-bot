"""THE DIRECTOR'S LAST LOOK (owner, 14 Dec 2026: "Nijey video dekhe tar por analysis kore post korun" - after a 2 PM
horror video whose pictures did not follow the story: painted giant people behind the cartoon cast, cast standing on a
table, rain inside a hall, white rings in the air).

Before anything is posted, the finished video is WATCHED: 16 frames spread over the whole film (each with its time,
the scene's place and the line being said at that moment) go to Gemini with the story's own summary. For every frame
it answers: does the picture show THIS story's moment (place, time, people, mood)? It names every visible fault
(painted people behind our cast, someone standing on furniture, a person cut off, rain indoors, rings in the air,
empty or broken picture, a wrong-looking person, no fear in a horror moment) and gives the film a score out of 10.

  * every fault is logged, written to work/video_review.json and sent to the owner on Telegram in Bengali;
  * the owner's rule (14 Dec 2026: "Vul kichu thakle next post e seta thik kore next video banaben"): the film is
    POSTED; its faults become LESSONS (assets/video_lessons.json) that the NEXT video run applies before it draws
    anything (apply_next): painted people behind the cast -> stricter background check, rain / rings -> weather and
    water effects off, people cut off -> safe framing, a wrong place -> the faults go into the next set prompts, a
    bright horror -> no lift of the darks. Only a truly broken film (score <= VIDEO_REVIEW_MIN, default 1) is held;
  * no key / no answer = the review is skipped and said so (never a fake pass). VIDEO_REVIEW=0 turns it off."""
import base64
import json
import os
import re
import subprocess

import requests

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
MODELS = ["gemini-flash-latest", "gemini-flash-lite-latest"]

ASK = """You are the director of a Bengali {kind} series, giving the FINISHED episode its last look before it is posted.
The story: {summary}
Below are {n} frames from the whole film, in order. Before each frame: its time, the place of that scene and what is
being said at that moment.
Judge strictly but fairly, like a human viewer:
* does each frame show THIS story's moment (the right kind of place, time of day, the people of the scene, the mood)?
* faults to name (only when clearly visible): "story" (the picture shows something else than the moment),
  "background" (a painted person / giant figure / hands behind our drawn cartoon people), "scale" (our people
  standing on a table / furniture, or tiny / huge for the place), "frame" (a person cut off by the edge so that only a
  body without head is seen), "weather" (rain inside a room, rings / circles floating in the air), "broken" (an
  empty, black, frozen or garbled picture), "cast" (a person clearly drawn against the story - woman as man, adult as
  child), "mood" ({mood_rule}).
Answer ONLY JSON:
{{"score": 1-10 (10 = a professional episode that tells this story well),
  "frames": [{{"t": seconds, "fits_story": true/false, "faults": [{{"kind": "...", "how_bad": 1-3, "what": "short
  English"}}]}}],
  "summary_bn": "2-3 short Bengali sentences for the owner: what is good, what is wrong"}}"""


def on():
    return os.environ.get("VIDEO_REVIEW", "1") != "0"


def _dur(path):
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                           capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip())
    except Exception:
        return 0.0


def _frame(path, t, out):
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1", "-vf",
                        "scale=640:-2", "-q:v", "5", out], capture_output=True, timeout=120)
    return r.returncode == 0 and os.path.exists(out)


def review(video, story, moments, work, kind="horror", log=print, n=16):
    """moments(t) -> (place, line) at second t of the film. -> report dict or None (skipped)"""
    key = os.environ.get("GEMINI_API_KEY")
    if not on() or os.environ.get("MOCK") == "1" or not key or not os.path.exists(video):
        return None
    d = _dur(video)
    if d < 20:
        return None
    parts, times = [], []
    for k in range(n):
        t = d * (0.03 + 0.94 * k / max(1, n - 1))
        f = os.path.join(work, f"review_{k:02d}.jpg")
        if not _frame(video, t, f):
            continue
        place, line = ("", "")
        try:
            place, line = moments(t)
        except Exception:
            pass
        parts.append({"text": f"Frame at {t:.0f} s - place: {str(place)[:160]} - said: {str(line)[:160]}"})
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(open(f, "rb").read()).decode()}})
        times.append(t)
    if len(times) < 6:
        return None
    summ = str(story.get("summary") or story.get("logline") or story.get("title") or "")[:900]
    mood_rule = ("a horror moment that looks bright, cheerful and not frightening at all" if kind == "horror"
                 else "a sad or dark picture in a happy children's moment")
    parts.append({"text": ASK.format(kind=kind, summary=summ, n=len(times), mood_rule=mood_rule)})
    for m in (os.environ.get("VIDEO_REVIEW_MODELS") or ",".join(MODELS)).split(","):
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{m.strip()}:generateContent", headers={"x-goog-api-key": key},
                              json={"contents": [{"parts": parts}],
                                    "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"}},
                              timeout=300)
            if not r.ok:
                log(f"  director's last look: {m} answered {r.status_code}")
                continue
            txt = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"] if not p.get("thought"))
            j = json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
        except Exception as e:
            log("  director's last look:", str(e)[:100])
            continue
        fr = [f for f in (j.get("frames") or []) if isinstance(f, dict)]
        severe = [f for f in fr if (f.get("fits_story") is False) or
                  any(int((x or {}).get("how_bad") or 1) >= 3 for x in (f.get("faults") or []))]
        score = float(j.get("score") or 0)
        rep = {"score": score, "frames": fr, "severe_share": round(len(severe) / max(1, len(fr)), 2),
               "summary_bn": str(j.get("summary_bn") or "")[:600], "model": m.strip()}
        lim = float(os.environ.get("VIDEO_REVIEW_MIN") or 1)
        rep["pass"] = not (score and score <= lim)
        try:
            with open(os.path.join(work, "video_review.json"), "w", encoding="utf-8") as f_:
                json.dump(rep, f_, ensure_ascii=False, indent=1)
        except Exception:
            pass
        faults = {}
        for f in fr:
            for x in f.get("faults") or []:
                if isinstance(x, dict) and x.get("kind"):
                    faults[x["kind"]] = faults.get(x["kind"], 0) + 1
        rep["faults"] = faults
        log(f"  director's last look: {score:.0f}/10, frames not fitting the story {rep['severe_share']:.0%}, "
            f"faults {faults} -> {'post (lessons for the next video)' if rep['pass'] else 'NOT posted'}")
        save_lessons(rep, kind)
        ratchet(rep, kind, log)
        return rep
    log("  director's last look: no answer - skipped (not a pass)")
    return None


def moments_from(scene_parts, part_times, subs_by_part=None):
    """a moments(t) function from the bot's scene list and the part start times"""
    def f(t):
        i = 0
        for k, st in enumerate(part_times or []):
            if st <= t:
                i = k
        sp = scene_parts[min(i, len(scene_parts) - 1)] if scene_parts else {}
        line = ""
        lines = [ln for ln in (sp.get("lines") or []) if str(ln.get("text", "")).strip()]
        subs = (subs_by_part or {}).get(i) or []
        rel = t - (part_times[i] if part_times else 0)
        for k, s in enumerate(subs):
            if s[0] <= rel and k < len(lines):
                line = lines[k].get("text", "")
        if not line and lines:
            line = lines[0].get("text", "")
        return sp.get("place", ""), line
    return f


# ------------------------------------------------------------------------------- lessons for the next video
LESSONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "video_lessons.json")


def save_lessons(rep, kind):
    try:
        import datetime as _dt
        db = json.load(open(LESSONS, encoding="utf-8")) if os.path.exists(LESSONS) else []
        notes = [str(x.get("what", ""))[:120] for f in rep.get("frames") or [] for x in (f.get("faults") or [])
                 if isinstance(x, dict) and int(x.get("how_bad") or 1) >= 2][:8]
        db.append({"at": _dt.datetime.utcnow().isoformat(timespec="minutes"), "kind": kind, "score": rep.get("score"),
                   "faults": rep.get("faults") or {}, "notes": notes})
        with open(LESSONS, "w", encoding="utf-8") as f:
            json.dump(db[-12:], f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def apply_next(kind="horror", log=print):
    """before the next video is drawn: switch on the cures for the faults the last films showed (an owner's repo
    variable always wins - only switches that are not set are changed). -> the set-prompt note"""
    if not on() or os.environ.get("VIDEO_LESSONS") == "0":
        return ""
    try:
        db = [d for d in json.load(open(LESSONS, encoding="utf-8")) if d.get("kind") == kind][-2:]
    except Exception:
        return ""
    if not db:
        return ""
    tot = {}
    for d in db:
        for k, v in (d.get("faults") or {}).items():
            tot[k] = tot.get(k, 0) + int(v)
    done = []

    def put(k, v):
        if os.environ.get(k) in (None, ""):
            os.environ[k] = v
            done.append(f"{k}={v}")
    if tot.get("background", 0) >= 2 or tot.get("story", 0) >= 3:
        put("INSPECT_BG_STRICT", "1")
    if tot.get("weather", 0) >= 2:
        put("TVTOON_RAIN", "0")
        put("TVTOON_AMBIENT", "0")
    if tot.get("frame", 0) >= 3 or tot.get("scale", 0) >= 3:
        put("TVTOON_SAFE_FRAMES", "1")
    if kind == "horror" and tot.get("mood", 0) >= 2:
        put("TVTOON_LIFT", "1.0")
    notes = [n for d in db for n in d.get("notes") or []][:6]
    note = ""
    if tot.get("story", 0) + tot.get("background", 0) + tot.get("scale", 0) >= 2 and notes:
        note = (" AVOID what went wrong in the last film's pictures: " + "; ".join(notes) + ".")[:500]
    log(f"  lessons from the last film(s) {tot}: " + (", ".join(done) if done else "nothing to switch")
        + (" + set-prompt note" if note else ""))
    os.environ.setdefault("SET_PROMPT_NOTE", note)
    return note


# ------------------------------------------------------- the quality ratchet (owner, 19 Dec 2026)
# "prottek video te tar agey video er theke aro improvement hobe sob kichur": every film is compared with the films
# before it of the same bot. Worse than the last one = the faults are named on Telegram as THE task for the next run
# (and the lessons above switch on their cures); the ledger is read by the daily check that fixes the code.
QLEDGER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "quality_ledger.json")


def ratchet(rep, kind, log=print):
    try:
        import datetime as _dt
        db = json.load(open(QLEDGER, encoding="utf-8")) if os.path.exists(QLEDGER) else []
        prev = [d for d in db if d.get("kind") == kind]
        best = max([float(d.get("score") or 0) for d in prev[-10:]] or [0.0])
        last = float(prev[-1].get("score") or 0) if prev else None
        sc = float(rep.get("score") or 0)
        row = {"at": _dt.datetime.utcnow().isoformat(timespec="minutes"), "kind": kind, "score": sc,
               "severe": rep.get("severe_share"), "faults": rep.get("faults") or {},
               "vs_last": None if last is None else round(sc - last, 1), "best10": best}
        db.append(row)
        with open(QLEDGER, "w", encoding="utf-8") as f:
            json.dump(db[-120:], f, ensure_ascii=False, indent=1)
        if last is None:
            msg = f"📈 মানের খাতা শুরু: এই ভিডিও {sc:.0f}/10"
        elif sc > last:
            msg = f"📈 মান বেড়েছে: আগের ভিডিও {last:.0f}/10 -> এটা {sc:.0f}/10"
        elif sc == last:
            msg = f"➖ মান একই: {sc:.0f}/10 (আগেরটাও {last:.0f}) - পরের ভিডিওতে বাড়াতে হবে"
        else:
            top = sorted((rep.get("faults") or {}).items(), key=lambda kv: -kv[1])[:3]
            msg = (f"📉 মান কমেছে: আগের ভিডিও {last:.0f}/10 -> এটা {sc:.0f}/10। পরের ভিডিওর কাজ: "
                   + (", ".join(f"{k} ({v})" for k, v in top) or "দেখে ঠিক করা"))
        rep["ratchet_bn"] = msg
        log("  " + msg)
        return msg
    except Exception as e:
        log("  quality ratchet skipped:", str(e)[:80])
        return None

