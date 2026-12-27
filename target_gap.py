"""target_gap.py (same file in both repos) - every film is compared with the TARGET: the trending YouTube video of its
kind (owner, 26 Dec 2026: "prottek golpe nijeke unnoto theke aro unnoto korbe ... trending youtube video ... sei target
video ta dekhe sob change korte hobe").
Gemini WATCHES the target (the public video, by its link) and looks at 12 frames of OUR film, then scores both on
character design / movement / background / story logic and says what to change. The answer becomes:
  - switches of our drawing engine (only from a fixed list, never QC / policy gates), set for the NEXT video run
    when the owner's repo variable is not set (apply_next),
  - notes: characters / movement / background -> the next film's drawing prompts (env TARGET_*_NOTE, SET_PROMPT_NOTE),
    story craft -> brain.json target_notes -> every story brief (brain.rule).
Craft only: never the target's plot, names or lines. TARGET_GAP=0 = off. Nothing here posts or blocks a video."""
import base64, datetime as dt, json, os, re, subprocess
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
LESSONS = os.path.join(HERE, "assets", "target_lessons.json")
TARGETS = os.path.join(HERE, "assets", "target_video.json")
MODELS = ["gemini-2.5-flash", "gemini-2.5-flash-lite"]
BASE = "https://generativelanguage.googleapis.com/v1beta"

# the ONLY switches the comparison may change (name -> what it does; value is "0" or "1" unless said)
SWITCHES = {
    "TVTOON_CALM": "0 = people move more (breath, sway, arms); 1 = calm",
    "TVTOON_IDLE_ACT": "1 = nobody stands still: small looks / nods / glances while others talk",
    "TVTOON_CINE_TALK": "1 = talk filmed over the shoulder, people turned to each other",
    "TVTOON_SHOT_STYLE": "1 = camera moves by the scene's mood (tense push-in, epic wide)",
    "TVTOON_DRONE": "1 = a high opening shot over a new place",
    "TVTOON_AI_DIRECTOR": "1 = Gemini adds body acts / hand gestures the word lists missed",
    "TVTOON_TALK_HANDS": "1 = hands gesture while talking",
    "TVTOON_PENCIL": "1 = pencil-sketch finish on the place, 0 = clean flat colour",
    "TVTOON_VIVID": "1 = richer colours in the places",
    "TVTOON_AMBIENT": "1 = birds / bats / butterflies / pond rings",
    "TVTOON_MIST": "1 = drifting ground mist at night",
    "TVTOON_LIFT": "brightness lift of dark places, 1.0 (none) to 1.25",
    "TVTOON_SHADE3D": "1 = rounded 3D-lit characters, 0 = flat TV colours",
    "TVTOON_FLAT_TV": "1 = flat cel look for the characters, 0 = shaded",
    "TVTOON_FINGERS": "1 = jointed, living fingers",
    "TVTOON_REAL_FACE": "1 = natural eyes / nose / brows",
    "TVTOON_STYLE_V3": "1 = clean faces",
}
LOCKED = re.compile(r"QC_|GATE|POLICY|CENSOR|MONETI", re.I)

ASK = """You are a veteran animation director. The FIRST video is the TARGET - a trending YouTube video of our kind
({kind}): "{title}". Then come {n} frames of OUR newest film ({ours}). Compare them honestly, only what you SEE and
HEAR in the target (do not invent).
Score BOTH 0-10 on: characters (drawing, faces, bodies, clothes, appeal), movement (acting, walking, gestures,
camera), background (the places: beauty, detail, life), story_logic (hook, pacing, clarity, a clear payoff).
Then say what OUR next film must change to reach the target - concrete drawing / acting / camera / place
instructions (not a plot). Allowed switches (name: meaning): {switches}
"character_style" = how much to CHANGE our drawn people to match the target's (multipliers of what our frames show,
1.0 = leave as is; head_scale = head size, eye_size, nose_size, mouth_w = mouth width, line_scale = outline weight,
shoulder = shoulder width, leg = leg length, saturation = colour richness); keep each within 0.85-1.3 and change only what
you really SEE is different.
"character_design" = the face / hair / clothes DESIGN the target's ordinary people mostly use (pick ONE option from each
list, or leave a key out when you cannot see it or it already matches ours). "character_style" may also carry brow_thick
(eyebrow thickness multiplier).
Return ONLY JSON:
{{"target": {{"characters": n, "movement": n, "background": n, "story_logic": n}},
  "ours": {{"characters": n, "movement": n, "background": n, "story_logic": n}},
  "switches": [{{"name": "...", "value": "0|1|number", "why": "..."}}],
  "character_style": {{"head_scale": 1.0, "eye_size": 1.0, "nose_size": 1.0, "mouth_w": 1.0, "line_scale": 1.0,
                      "shoulder": 1.0, "leg": 1.0, "saturation": 1.0}},
  "character_design": {{"head_shape": "round|oval|egg|square|heart|long|pear", "eye_style": "almond|round|narrow",
                       "nose": "button|round|long|pointed|broad", "hair_men": "crop|side_part|curly|spiky",
                       "hair_women": "braid_long|bun_black|pigtails|open_long", "sleeve_men": "short|half|full"}},
  "character_note": "how OUR characters' faces / bodies / clothes should look to match the target's appeal (max 300 letters, English)",
  "movement_note": "what the people should DO / how the camera should move (max 300 letters, English)",
  "background_note": "what our places should show (max 300 letters, English)",
  "story_note": "storytelling craft only - hook, pacing, logic, payoff - never the target's plot, names or lines (max 300 letters, English)",
  "summary_bn": "2-3 simple Bengali sentences for the owner: where the target is better and what will change"}}
"""


def on():
    return os.environ.get("TARGET_GAP", "1") != "0"


def _load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def _save(p, d):
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def pick_target(kind, bp=None, log=print):
    """the target video of today for this kind: the cartoon's trend-studio video when there is one, else the
    most watched of the week (cached for the day)"""
    if isinstance(bp, dict) and (bp.get("_src") or {}).get("id"):
        s = bp["_src"]
        return {"id": s["id"], "title": s.get("title", ""), "views": s.get("views")}
    day = dt.date.today().isoformat()
    db = _load(TARGETS, {})
    if db.get(kind, {}).get("day") == day:
        return db[kind]
    try:
        import extras
        q = {"horror": ["bangla horror cartoon", "bhuter golpo cartoon bengali", "bengali ghost story animation"],
             "cartoon": ["bangla golpo cartoon", "bengali kids cartoon story", "thakurmar jhuli cartoon"]}.get(kind, [])
        rows = extras.yt_trending(kind, "bn", max_n=6, queries=q)
    except Exception as e:
        log("  target video search failed:", str(e)[:80])
        rows = []
    if not rows:
        return None
    used = {v.get("id") for v in db.get("_used", [])}
    v = next((r for r in rows if r["id"] not in used), rows[0])
    db[kind] = {"day": day, "id": v["id"], "title": v.get("title", "")[:140], "views": v.get("views")}
    db["_used"] = (db.get("_used", []) + [{"id": v["id"]}])[-30:]
    _save(TARGETS, db)
    return db[kind]


def _frames(video, work, n=12):
    out = []
    try:
        d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                                 capture_output=True, text=True, timeout=60).stdout.strip())
    except Exception:
        return out
    for k in range(n):
        t, f = d * (0.04 + 0.92 * k / (n - 1)), os.path.join(work, f"target_cmp_{k:02d}.jpg")
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1", "-vf",
                            "scale=640:-2", "-q:v", "5", f], capture_output=True, timeout=120)
        if r.returncode == 0 and os.path.exists(f):
            out.append(f)
    return out


def compare(video, kind, target, work, ours="", log=print):
    key = os.environ.get("GEMINI_API_KEY")
    if not on() or os.environ.get("MOCK") == "1" or not key or not target or not os.path.exists(video):
        return None
    fr = _frames(video, work)
    if len(fr) < 6:
        return None
    sw = "; ".join(f"{k}: {v}" for k, v in SWITCHES.items())
    parts = [{"fileData": {"fileUri": f"https://www.youtube.com/watch?v={target['id']}"},
              "videoMetadata": {"startOffset": "20s", "endOffset": "200s"}}]
    for f in fr:
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(open(f, "rb").read()).decode()}})
    parts.append({"text": ASK.format(kind=kind, title=target.get("title", "")[:120], n=len(fr), ours=ours[:200], switches=sw)})
    keys = [k for k in [key] + [os.environ.get(f"GEMINI_API_KEY_{i}") for i in range(2, 7)] if k]
    for k in keys:
        for m in MODELS:
            try:
                r = requests.post(f"{BASE}/models/{m}:generateContent", headers={"x-goog-api-key": k},
                                  json={"contents": [{"parts": parts}],
                                        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}},
                                  timeout=420)
                if not r.ok:
                    log(f"  target comparison: {m} answered {r.status_code}")
                    continue
                txt = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"] if not p.get("thought"))
                j = json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
                return _store(j, kind, target, log)
            except Exception as e:
                log("  target comparison:", str(e)[:100])
    return None


def _store(j, kind, target, log):
    sw = []
    for x in j.get("switches") or []:
        n, v = str((x or {}).get("name", "")), str((x or {}).get("value", ""))
        if n in SWITCHES and not LOCKED.search(n) and re.fullmatch(r"[0-9.]{1,4}", v):
            sw.append({"name": n, "value": v, "why": str(x.get("why", ""))[:120]})
    row = {"at": dt.datetime.utcnow().isoformat(timespec="minutes"), "kind": kind,
           "target": {"id": target.get("id"), "title": target.get("title", "")[:100]},
           "target_scores": j.get("target") or {}, "our_scores": j.get("ours") or {}, "switches": sw[:8],
           "notes": {k: str(j.get(k + "_note", ""))[:320] for k in ("character", "movement", "background", "story")},
           "summary_bn": str(j.get("summary_bn", ""))[:500]}
    try:                                             # the drawn people learn the target's look, step by step
        from tvtoon import char_tune
        cs = j.get("character_style")
        if isinstance(cs, dict) and char_tune.on():
            row["char_style"] = char_tune.update(cs, why=row["notes"]["character"], target=target.get("title", ""))
        cd = j.get("character_design")
        if isinstance(cd, dict) and char_tune.on():
            row["char_design"] = char_tune.update_design(cd)
    except Exception as e:
        log("  character style update skipped:", str(e)[:100])
    db = _load(LESSONS, [])
    db.append(row)
    _save(LESSONS, db[-14:])
    sn = row["notes"]["story"]
    if sn:                                           # story craft -> every story brief
        bp = os.path.join(HERE, "assets", "brain.json")
        mem = _load(bp, {})
        mem["target_notes"] = (mem.get("target_notes", []) + [sn])[-3:]
        _save(bp, mem)
    log(f"  target comparison: ours {row['our_scores']} vs target {row['target_scores']} -> {len(sw)} switch(es), notes saved")
    return row


def apply_next(kind, log=print):
    """before the next video is drawn: the latest comparison's switches (where no repo variable is set) and notes"""
    if not on() or os.environ.get("TARGET_GAP_APPLY") == "0":
        return
    db = [d for d in _load(LESSONS, []) if d.get("kind") == kind]
    if not db:
        return
    last, done = db[-1], []
    for x in last.get("switches") or []:
        if os.environ.get(x["name"]) in (None, "") and x["name"] in SWITCHES and not LOCKED.search(x["name"]):
            os.environ[x["name"]] = x["value"]
            done.append(f"{x['name']}={x['value']}")
    n = last.get("notes") or {}
    if n.get("background"):
        os.environ["SET_PROMPT_NOTE"] = (os.environ.get("SET_PROMPT_NOTE", "") + " TARGET-VIDEO LOOK: " + n["background"])[:900]
    for k, env in (("character", "TARGET_CHAR_NOTE"), ("movement", "TARGET_MOVE_NOTE")):
        if n.get(k):
            os.environ[env] = n[k]
    log(f"  target video lessons ({last['target'].get('title', '')[:50]}): " + (", ".join(done) or "no switch change"))


def telegram_line(row):
    if not row:
        return ""
    t, o = row.get("target_scores") or {}, row.get("our_scores") or {}
    f = lambda d: "/".join(str(d.get(k, "?")) for k in ("characters", "movement", "background", "story_logic"))
    return (f"🎯 লক্ষ্য-ভিডিও: {row['target'].get('title', '')[:60]}\nচরিত্র/নড়াচড়া/ব্যাকগ্রাউন্ড/গল্প - লক্ষ্য {f(t)}, আমাদের {f(o)}\n"
            + row.get("summary_bn", ""))
