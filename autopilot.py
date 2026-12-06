"""AUTOPILOT (owner, 30 Nov 2026: "make the bot automation more powerful - all ten"). Same file in both bots.

  heal (CLI)            1. SELF-HEALING: when a run stops with an error, this step (the workflow's 'if: failure()')
                           reads the error, explains it in plain Bengali and - only if NOTHING was posted in that run,
                           it was a normal story run and it is the first try - starts the same run once more.
  (tvtoon/inspect_ai)   2. the AI inspector watches every finished cartoon part (in tvtoon - same in both repos).
  (extras.listen_check) 3. the pronunciation doctor (Gemini listens to every voice; a clearly mispronounced word ->
                           the line is made again).
  guard_upload()        4. the POLICY OFFICER: right before every upload Gemini checks the title, description, tags
                           and the THUMBNAIL PICTURE against YouTube / Facebook rules and fixes what it can (a
                           misleading title, a 'true story' claim, engagement bait, a too-gory thumbnail is toned
                           down). It also notes that something was posted (for the self-healing).
  save_timeline() +
  retention_lessons()   5. WHERE VIEWERS LEAVE, LINE BY LINE: YouTube's retention curve is laid over the video's own
                           line timeline; the lines where many people leave are classified (a long description, a slow
                           talk ...) and become lessons in the brain (brain.json "drop_lessons").
  second_chance()       6. a video far below our usual numbers after 3 days gets ONE new title + description.
  find_gaps()           7. CONTENT GAPS: weekly, what people search a lot but where few strong videos exist.
  week_plan()           8. every Sunday the next 7 days' plan on Telegram; the owner can change it in plain words (10).
  continuity_check()    9. a series part / a Kuyashapur story / a recurring cartoon character is checked against what
                           earlier stories established (names, relations, who is dead, manner) - wrong lines fixed.
  read_order()         10. PLAIN-WORD ORDERS on Telegram ("kal raate shoshan er golpo chai", "cartoon e gopal beshi
                           dao") - understood by Gemini, confirmed in Bengali, used by the next story.
Switches (repo variables, =0 off): SELF_HEAL, POLICY_OFFICER, LINE_RETENTION, SECOND_CHANCE, GAP_FINDER, WEEK_PLAN,
CONTINUITY, PLAIN_ORDERS. Never touches keys; never posts by itself (except the self-healing re-run of the bot)."""
import datetime as dt
import json
import os
import re
import sys

import requests

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
LITE = ["gemini-flash-lite-latest", "gemini-flash-latest"]


def _off(name):
    return os.environ.get(name) == "0"


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save(path, data):
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def ask(prompt, key=None, models=None, parts=None, temp=0.2, log=print):
    """one Gemini JSON answer (the light models by default) or None"""
    key = key or os.environ.get("GEMINI_API_KEY")
    if not key or os.environ.get("MOCK") == "1":
        return None
    body = {"contents": [{"parts": (parts or []) + [{"text": prompt}]}],
            "generationConfig": {"temperature": temp, "responseMimeType": "application/json"}}
    for m in (models or LITE):
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{m}:generateContent", headers={"x-goog-api-key": key},
                              json=body, timeout=180)
            if not r.ok:
                continue
            txt = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"] if not p.get("thought"))
            m_ = re.search(r"[\{\[].*[\}\]]", txt, re.S)
            if m_:
                return json.loads(m_.group(0))
        except Exception as e:
            log("  autopilot:", str(e)[:80])
    return None


# =========================================================================================== 1. self-healing
TEST_MODES = {"voice_demo", "pilot", "anim_test", "story_test", "art_test", "full_test", "char_sheet", "library_sync",
              "hybrid_test", "rig_test", "pose_art", "engine_audit", "asset_qa", "render_test", "test", "demo"}


# (owner, 6 Dec 2026: "bot self repair er jonno pro level er intelligence") the second try does not simply repeat the
# failed run: the part that broke is found (the traceback's own files + Gemini reading the error against this list)
# and ONLY that optional extra is switched off for the second try - the story, the voices and the posting stay.
# Safety checks (the QC gate, the monetisation gate, the policy officer) are NEVER switched off.
HEAL_SWITCHES = {
    "OWNER_INTRO": ("owner_intro", "the owner's intro video at the start"),
    "INTRO_HOOK": ("hook_start", "the 10-second hook before the intro"),
    "OWNER_INTRO_MUSIC": ("music_bed", "soft music under the owner's intro"),
    "OWNER_CLONE": ("owner_clone", "the owner's tone colour on the opening / goodbye lines"),
    "THUMB_STORY": ("thumb_story", "story-aware thumbnail blueprint"),
    "THUMB_DIRECTOR": ("thumb_director", "the thumbnail art director's designs"),
    "THUMB_PLACE_BIG": ("place_word", "the big gold town name on the thumbnail"),
    "TVTOON_DEPTH": ("depthpar", "2.5D depth parallax of the painted sets"),
    "TVTOON_AMBIENT": ("ambient", "birds / pond rings / butterflies"),
    "TVTOON_SHADE3D": ("shade3d", "rounded lit characters"),
    "TVTOON_LIVE_BG": ("livebg", "swaying leaves / rippling water"),
    "TVTOON_AI_DIRECTOR": ("director_ai", "the AI scene director"),
    "TVTOON_INSPECT": ("inspect_ai", "Gemini watching the finished cartoon parts"),
    "TVTOON_FLIGHT": ("flight", "flying scenes"),
    "C25D_DEPTH": ("depth25d", "the horror 2.5D depth map"),
    "VOICE_DIRECTOR": ("voice_director", "the voice director's remakes"),
    "CREW": ("studio_crew", "the script crew passes"),
    "HOUSE": ("studio_house", "the production house departments"),
    "BRAIN": ("brain", "the long memory"),
    "COMPOSER": ("composer", "our own raga tunes"),
    "STORYBOARD": ("storyboard", "the storyboard to Telegram"),
    "CREDITS": ("credits", "the 5-second credits clip"),
    "TEASER_STRIKING": ("growth", "Reels opening on the most striking frame"),
    "TTS_DROP_RETRY": ("TTS_DROP_RETRY", "recording a voice batch once more instead of cutting"),
}
NEVER_OFF = {"QC_GATE", "MONETIZE_GATE", "POLICY_OFFICER", "CENSOR"}


def heal_plan(trace, log_tail=""):
    """-> (switches to turn off for the second try, Bengali note). Files in the traceback first, then Gemini."""
    out = []
    frames = re.findall(r'File "([^"]+)", line \d+, in (\w+)', trace or "")
    for path, fn in reversed(frames[-8:]):                 # the deepest of OUR frames that names an extra
        low = (path + " " + fn).lower()
        if "site-packages" in low or "/usr/lib" in low:
            continue
        for sw, (needle, _what) in HEAL_SWITCHES.items():
            if needle.lower() in low and sw not in out:
                out.append(sw)
        if out:
            break
    note = ""
    if os.environ.get("GEMINI_API_KEY") and (trace or log_tail):
        menu = "\n".join(f"{k}: {v[1]}" for k, v in HEAL_SWITCHES.items())
        j = ask("You are a senior engineer repairing an automatic video bot. It failed; below is the end of the error "
                "and of its log. These OPTIONAL extras can be switched off for ONE second try (the story, the voices, "
                "the video and the posting always stay):\n" + menu + "\nChoose the extras (0-3) whose failure most "
                "likely caused this stop - only when the error really points to them; choose none for a passing "
                "problem (network, busy server, quota). Answer ONLY JSON: {\"off\": [\"NAME\"], \"bn\": \"one simple "
                "Bengali sentence (Bengali script) for the owner: what broke and what the second try does\"}\nERROR:\n"
                + (trace or "")[-2500:] + "\nLOG:\n" + (log_tail or "")[-2000:])
        if isinstance(j, dict):
            for sw in j.get("off") or []:
                sw = str(sw).strip().upper()
                if sw in HEAL_SWITCHES and sw not in NEVER_OFF and sw not in out:
                    out.append(sw)
            note = str(j.get("bn") or "").strip()[:300]
    return out[:3], note


def heal(here="."):
    """the failure step: explain, and start the run once more when that is safe. Writes fail_reason.txt."""
    reason = ""
    try:
        reason = open(os.path.join(here, "fail_reason.txt"), encoding="utf-8").read().strip()
    except Exception:
        pass
    trace = ""
    try:
        trace = open(os.path.join(here, "fail_trace.txt"), encoding="utf-8").read()[-2500:]
    except Exception:
        pass
    if trace and os.environ.get("GEMINI_API_KEY"):
        j = ask("A Python bot that makes and posts videos stopped with this error (the end of its traceback):\n"
                + trace + "\nExplain in ONE or TWO simple Bengali sentences (Bengali script) for a non-technical owner "
                "what went wrong and whether it is likely a passing problem (a busy server, the network) or something "
                "that needs a fix. Answer ONLY JSON: {\"bn\": \"...\", \"passing\": true/false}")
        if isinstance(j, dict) and str(j.get("bn", "")).strip():
            reason = str(j["bn"]).strip()[:400] + ((" (" + reason[:150] + ")") if reason else "")
    mode = (os.environ.get("INPUT_MODE") or "").strip()
    posted = os.path.exists(os.path.join(here, "uploaded.flag"))
    why_not = None
    if _off("SELF_HEAL"):
        why_not = "নিজে-মেরামত বন্ধ (SELF_HEAL=0)"
    elif str(os.environ.get("INPUT_HEAL") or "").startswith("1"):
        why_not = "এটা ইতিমধ্যেই দ্বিতীয় চেষ্টা ছিল - আর চালানো হলো না"
    elif posted:
        why_not = "এই run-এ ভিডিও আগেই পোস্ট হয়ে গিয়েছিল - দুবার পোস্ট এড়াতে আবার চালানো হলো না"
    elif os.path.exists(os.path.join(here, "policy_block.flag")):
        why_not = "মনিটাইজেশন-নিয়মের পরীক্ষায় ভিডিও আটকেছে - একই ভিডিও আবার বানালেও আটকাবে, তাই আবার চালানো হলো না"
    elif mode in TEST_MODES or '"test_only": "1"' in (os.environ.get("INPUTS_JSON") or "").replace("'", '"'):
        why_not = "এটা পরীক্ষার run - আবার চালানো হলো না"
    elif os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch":
        why_not = "এটা GitHub-এর নিজের ঘড়ির run - পরের নির্ধারিত run নিজেই চেষ্টা করবে"
    action = ""
    if not why_not:
        repo, tok, wf = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GH_DISPATCH_TOKEN"), os.environ.get("WORKFLOW_FILE")
        try:                                          # every input of the failed run, as it was
            inputs = {k: str(v) for k, v in (json.loads(os.environ.get("INPUTS_JSON") or "{}") or {}).items()
                      if v not in (None, "")}
        except Exception:
            inputs = {}
        if mode:
            inputs["mode"] = mode
        log_tail = ""
        try:
            log_tail = open(os.path.join(here, "run_log_tail.txt"), encoding="utf-8").read()[-3000:]
        except Exception:
            pass
        try:
            offs, note_ = heal_plan(trace, log_tail)
        except Exception:
            offs, note_ = [], ""
        inputs["heal"] = "1" + (":" + ",".join(offs) if offs else "")
        ok = False
        if repo and tok and wf:
            try:
                r = requests.post(f"https://api.github.com/repos/{repo}/actions/workflows/{wf}/dispatches", timeout=30,
                                  headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"},
                                  json={"ref": "main", "inputs": inputs})
                ok = r.status_code in (200, 204)
            except Exception:
                ok = False
        fix_ = ((" যে অংশটা ভেঙেছিল সেটা এবার বাদ: " + ", ".join(HEAL_SWITCHES[o][1] for o in offs) + "।")
                if offs else "") + ((" " + note_) if note_ else "")
        action = ("🔧 নিজে-মেরামত: একই run আরেকবার শুরু করা হলো (একবারই) - ঠিক হলে ভিডিও নিজে থেকেই যাবে।" + fix_ if ok else
                  "🔧 আবার চালানো শুরু করা গেল না (GitHub অনুমতি) - পরের নির্ধারিত run চেষ্টা করবে।")
    else:
        action = "🔧 " + why_not
    with open(os.path.join(here, "fail_reason.txt"), "w", encoding="utf-8") as f:
        f.write((reason or "run মাঝপথে থেমে গেছে") + "\n" + action)
    print(action)


def note_trace(here, exc_text):
    """main.py's except block: the end of the traceback for heal()"""
    try:
        with open(os.path.join(here, "fail_trace.txt"), "w", encoding="utf-8") as f:
            f.write(str(exc_text)[-4000:])
    except Exception:
        pass


# ===================================================================================== 4. the policy officer
POLICY_ASK = """You are the policy officer of a {what} channel on YouTube and Facebook ({lang}). Before upload, check
this video's title, description, tags and (attached) thumbnail against YouTube's and Facebook's rules: misleading
title or thumbnail (promising what the video does not hold), claims that an invented story is a TRUE event ('সত্য
ঘটনা', 'real incident', 'sacchi ghatna'), engagement bait ('comment 1', 'share or bad luck', 'write your name'),
graphic violence / gore / shocking images in the thumbnail, sexual content, anything not suitable for {aud}.
{kids}
TITLE: {title}
DESCRIPTION: {desc}
TAGS: {tags}
Answer ONLY JSON: {{"title_ok": true/false, "title": "a fixed title in the same language and style (only if not ok,
max 95 characters)", "remove": ["exact phrases of the DESCRIPTION that break a rule"], "thumb": "ok" or "tone_down"
(only for real gore / blood / shocking violence), "note_bn": "one short Bengali sentence of what was fixed, or ''"}}"""


def _tone_down(path):
    """a gentler copy of the thumbnail: the reds less saturated, a little darker"""
    from PIL import Image
    import numpy as np
    im = Image.open(path).convert("RGB")
    hsv = np.array(im.convert("HSV")).astype("float32")
    h, s_ = hsv[..., 0], hsv[..., 1]
    red = (h < 14) | (h > 240)
    hsv[..., 1] = np.where(red, s_ * 0.4, s_ * 0.85)
    out = Image.fromarray(hsv.clip(0, 255).astype("uint8"), "HSV").convert("RGB")
    p = re.sub(r"(\.\w+)$", r"_safe\1", path)
    out.save(p, quality=92)
    return p


def officer(title, desc, tags, thumb, what, lang, kids=False, log=print, telegram=None, rules=""):
    """-> (title, desc, thumb) checked and fixed"""
    if _off("POLICY_OFFICER") or os.environ.get("MOCK") == "1" or not os.environ.get("GEMINI_API_KEY"):
        return title, desc, thumb
    parts = []
    try:
        if thumb and os.path.exists(thumb) and os.path.getsize(thumb) < 6 * 1024 * 1024:
            import base64
            mt = "image/png" if str(thumb).lower().endswith(".png") else "image/jpeg"
            parts = [{"inline_data": {"mime_type": mt, "data": base64.b64encode(open(thumb, "rb").read()).decode()}}]
    except Exception:
        parts = []
    j = ask(POLICY_ASK.format(what=what, lang=lang, aud="children and families" if kids else "a general audience",
                              kids="This video is MADE FOR KIDS: nothing frightening, no comment requests at all." if kids else "",
                              title=title, desc=str(desc)[:3500], tags=", ".join(map(str, tags or []))[:500])
            + (("\n" + rules) if rules else ""),
            parts=parts, log=log)
    if not isinstance(j, dict):
        return title, desc, thumb
    fixed = []
    nt = str(j.get("title") or "").strip()
    if j.get("title_ok") is False and 8 <= len(nt) <= 100 and (
            bool(re.search(r"[ঀ-৿]", nt)) == bool(re.search(r"[ঀ-৿]", str(title)))):
        fixed.append(f"title: {str(title)[:60]} -> {nt[:60]}")
        title = nt
    for ph in (j.get("remove") or [])[:6]:
        ph = str(ph).strip()
        if len(ph) >= 6 and ph in str(desc):
            desc = re.sub(r"[ \t]{2,}", " ", re.sub(r"([।.!?])\s*[।.]", r"\1", str(desc).replace(ph, ""))).replace("\n\n\n", "\n\n")
            fixed.append(f"removed: {ph[:40]}")
    if str(j.get("thumb", "")).lower().startswith("tone") and thumb and os.path.exists(thumb):
        try:
            thumb = _tone_down(thumb)
            fixed.append("thumbnail toned down")
        except Exception:
            pass
    if fixed:
        log("  policy officer: " + "; ".join(fixed))
        try:
            import studio_house as _SH
            _SH.house_log(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets"), "নীতি-অফিসার",
                          "; ".join(fixed)[:200])
        except Exception:
            pass
        if telegram and str(j.get("note_bn", "")).strip():
            try:
                telegram("👮 নীতি-অফিসার আপলোডের আগে ঠিক করল: " + str(j["note_bn"]).strip()[:200])
            except Exception:
                pass
    return title, desc, thumb


def guard_upload(fn, here, what, lang_of=None, kids_of=None, telegram=None, log=print):
    """wraps post_to_youtube / post_to_facebook: the policy officer first, then the upload; a successful upload leaves
    'uploaded.flag' (the self-healing never re-runs a run that already posted)."""
    def wrapped(video, thumb, title, description, *a, **k):
        try:
            tags = a[0] if a and isinstance(a[0], (list, tuple)) else k.get("tags")
            lang = (a[1] if len(a) > 1 else k.get("lang")) or (lang_of() if lang_of else "bn")
            try:                                      # (the rules the policy watcher verified)
                import studio_house as _SH
                rules_ = _SH.policy_rules_text(os.path.join(here, "assets"))
            except Exception:
                rules_ = ""
            title, description, thumb = officer(title, description, tags, thumb, what,
                                                "Bengali" if lang == "bn" else "Hindi",
                                                kids=bool(kids_of and kids_of(title)), log=log, telegram=telegram,
                                                rules=rules_)
        except Exception as e:
            log("  policy officer skipped:", str(e)[:100])
        res = fn(video, thumb, title, description, *a, **k)
        if res:
            try:
                open(os.path.join(here, "uploaded.flag"), "a").write(f"{dt.datetime.now().isoformat()} {res}\n")
            except Exception:
                pass
        return res
    wrapped.__wrapped__ = fn
    return wrapped


# ============================================================================ 5. where viewers leave, line by line
def save_timeline(assets_dir, video_id, segs):
    """segs = [(start s, length s, is_narrator, text)] of the finished video"""
    if not video_id or not segs:
        return
    rows = [[round(float(s[0]), 1), round(float(s[1]), 1), bool(s[2]), str(s[3])[:90]] for s in segs if len(s) >= 4]
    _save(os.path.join(assets_dir, "line_timelines", f"{video_id}.json"), rows)


def _curve(video_id, yt_header):
    r = requests.get("https://youtubeanalytics.googleapis.com/v2/reports", headers=yt_header, timeout=30, params={
        "ids": "channel==MINE", "startDate": "2020-01-01", "endDate": dt.date.today().isoformat(),
        "metrics": "audienceWatchRatio", "dimensions": "elapsedVideoTimeRatio", "filters": f"video=={video_id}"})
    return [(float(a), float(b)) for a, b in (r.json().get("rows") or [])] if r.ok else []


def retention_lessons(history, assets_dir, yt_header, what, key=None, models=None, log=print):
    """daily: videos 3-14 days old with a saved line timeline -> the lines where most viewers leave -> lessons"""
    if _off("LINE_RETENTION") or not yt_header:
        return None
    bpath = os.path.join(assets_dir, "brain.json")
    mem = _load(bpath, {})
    done = set(mem.get("drop_done") or [])
    now = dt.datetime.now(dt.timezone.utc)
    rows_all = []
    for h in history[-40:]:
        vid = h.get("youtube")
        if not vid or vid in done:
            continue
        try:
            age = (now - dt.datetime.fromisoformat(str(h["date"])).replace(tzinfo=dt.timezone.utc)).days
        except Exception:
            continue
        tl = _load(os.path.join(assets_dir, "line_timelines", f"{vid}.json"), None)
        if not (3 <= age <= 14) or not tl:
            continue
        try:
            cv = _curve(vid, yt_header)
        except Exception:
            cv = []
        done.add(vid)
        if len(cv) < 20:
            continue
        total = tl[-1][0] + tl[-1][1]
        drops = []
        for (r0, w0), (r1, w1) in zip(cv, cv[1:]):
            if r0 < 0.05:
                continue                                  # (the first seconds: every video loses people there)
            drops.append((w0 - w1, (r0 + r1) / 2))
        for dv, r in sorted(drops, reverse=True)[:3]:
            t = r * total
            ln = next((x for x in tl if x[0] <= t < x[0] + x[1] + 0.8), None)
            if ln and dv > 0.01:
                rows_all.append({"video": str(h.get("title", ""))[:50], "at_min": round(t / 60, 1),
                                 "lost_pct": round(dv * 100, 1), "narrator": ln[2], "line": ln[3]})
        if len(rows_all) >= 12:
            break
    mem["drop_done"] = sorted(done)[-300:]
    if len(rows_all) < 3:
        _save(bpath, mem)
        return None
    j = ask("These are the exact lines of our " + what + " videos at which the most viewers LEFT (from YouTube's "
            "retention curve):\n" + json.dumps(rows_all, ensure_ascii=False) + "\nWhat kind of moment makes them leave "
            "(a long description, a slow conversation, a repeated fact, a sudden jump, a weak scare...)? Give 2-4 short "
            "imperative English rules for future scripts. Answer ONLY JSON: {\"rules\": [\"...\"], \"bn\": \"one Bengali "
            "sentence for the owner\"}", key, models, log=log)
    if isinstance(j, dict) and j.get("rules"):
        mem["drop_lessons"] = [str(x)[:200] for x in j["rules"]][:4]
        mem["drop_day"] = dt.datetime.now(IST).date().isoformat()
        _save(bpath, mem)
        log(f"  line retention: {len(rows_all)} leaving points -> {len(mem['drop_lessons'])} lesson(s)")
        return [f"📉 দর্শক কোথায় চলে যান (লাইন ধরে): {str(j.get('bn', ''))[:220]}"]
    _save(bpath, mem)
    return None


# =========================================================================================== 6. second chance
def second_chance(history, assets_dir, yt_header, fb_token, what, lang, key=None, models=None, log=print, max_n=1):
    """a video 3-7 days old far below our median gets ONE fresh, honest title + description (YouTube + Facebook)"""
    if _off("SECOND_CHANCE") or not (yt_header or fb_token):
        return None
    now = dt.datetime.now(dt.timezone.utc)
    vids = [h for h in history[-60:] if (h.get("youtube") or h.get("facebook")) and not h.get("kind") and h.get("stats")]
    views = sorted(int((h["stats"] or {}).get("views") or 0) for h in vids)
    if len(views) < 8:
        return None
    med = views[len(views) // 2]
    out = []
    spath = os.path.join(assets_dir, "second_chance.json")
    done = _load(spath, {})
    done = done if isinstance(done, dict) else {}
    for h in vids:
        try:
            age = (now - dt.datetime.fromisoformat(str(h["date"])).replace(tzinfo=dt.timezone.utc)).days
        except Exception:
            continue
        v = int((h["stats"] or {}).get("views") or 0)
        vk = str(h.get("youtube") or h.get("facebook"))
        if vk in done or h.get("second_chance") or not (3 <= age <= 7) or v >= med * 0.45 or len(out) >= max_n:
            continue
        j = ask(f"A {what} video in {lang} is getting far fewer views than our usual ({v} vs ~{med}). Title: "
                f"{h.get('title')}\nStory: {str(h.get('summary') or h.get('theme') or '')[:500]}\nWrite ONE new, more "
                "inviting but completely HONEST title (never 'true story' / 'সত্য ঘটনা', no clickbait the video does not "
                "hold, no emoji spam, max 90 characters, same language) and a first description paragraph of 2 "
                "sentences. Answer ONLY JSON: {\"title\": \"...\", \"first\": \"...\"}", key, models, log=log)
        if not isinstance(j, dict) or not (10 <= len(str(j.get("title", ""))) <= 100):
            continue
        nt, first = str(j["title"]).strip(), str(j.get("first") or "").strip()
        ok = False
        try:
            if yt_header and h.get("youtube"):
                g = requests.get("https://www.googleapis.com/youtube/v3/videos", headers=yt_header, timeout=30,
                                 params={"part": "snippet", "id": h["youtube"]}).json()
                sn = (g.get("items") or [{}])[0].get("snippet")
                if sn:
                    sn["title"] = nt
                    if first:
                        sn["description"] = first + "\n\n" + str(sn.get("description") or "")
                    sn.pop("thumbnails", None)
                    sn.pop("localized", None)
                    r = requests.put("https://www.googleapis.com/youtube/v3/videos", headers=yt_header, timeout=30,
                                     params={"part": "snippet"}, json={"id": h["youtube"], "snippet": sn})
                    ok = r.ok
            if fb_token and h.get("facebook"):
                r = requests.post(f"https://graph.facebook.com/v21.0/{h['facebook']}", timeout=30,
                                  data={"access_token": fb_token, "title": nt})
                ok = ok or r.ok
        except Exception as e:
            log("  second chance failed:", str(e)[:100])
        h["second_chance"] = done[vk] = {"day": dt.datetime.now(IST).date().isoformat(), "old": str(h.get("title"))[:100],
                                         "new": nt, "views_then": v, "ok": ok}
        _save(spath, done)
        if ok:
            out.append(f"🔄 দ্বিতীয় সুযোগ: «{str(h.get('title'))[:45]}» কম চলছিল ({v} বার) - নতুন নাম: «{nt[:60]}»")
    return out or None


# ============================================================================================ 7. content gaps
def find_gaps(assets_dir, seeds, lang, yt_header, key=None, models=None, log=print):
    """weekly (Wednesday): phrases people search (Google / YouTube suggestions) with few strong recent videos"""
    if _off("GAP_FINDER") or not yt_header or dt.datetime.now(IST).weekday() != 2:
        return None
    bpath = os.path.join(assets_dir, "brain.json")
    mem = _load(bpath, {})
    today = dt.datetime.now(IST).date().isoformat()
    if mem.get("gap_day") == today:
        return None
    phrases = sorted(((q, e) for q, e in (mem.get("google") or {}).items() if e.get("days", 0) >= 2),
                     key=lambda kv: -kv[1]["days"])[:5]
    phrases = [q for q, _e in phrases] or list(seeds)[:3]
    gaps = []
    after = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=60)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for q in phrases[:5]:
        try:
            r = requests.get("https://www.googleapis.com/youtube/v3/search", headers=yt_header, timeout=30, params={
                "part": "snippet", "q": q, "type": "video", "order": "viewCount", "publishedAfter": after,
                "regionCode": "IN", "relevanceLanguage": lang, "maxResults": 10})
            ids = [i["id"]["videoId"] for i in (r.json().get("items") or []) if (i.get("id") or {}).get("videoId")] if r.ok else []
            v = requests.get("https://www.googleapis.com/youtube/v3/videos", headers=yt_header, timeout=30,
                             params={"part": "statistics", "id": ",".join(ids)}).json() if ids else {}
            top = sorted((int((it.get("statistics") or {}).get("viewCount") or 0) for it in v.get("items") or []), reverse=True)
            strong = sum(1 for x in top if x >= 50000)
            if strong <= 2:
                gaps.append({"q": q, "strong": strong, "best": top[0] if top else 0, "day": today, "offered": 0})
        except Exception as e:
            log("  gap search:", str(e)[:80])
    mem["gap_day"] = today
    if gaps:
        have = {g["q"] for g in mem.get("gaps") or []}
        mem["gaps"] = ((mem.get("gaps") or []) + [g for g in gaps if g["q"] not in have])[-20:]
    _save(bpath, mem)
    if gaps:
        log(f"  content gaps: {', '.join(g['q'] for g in gaps)}")
        return [f"🕳️ ফাঁকা বিষয় (লোকে খোঁজে, ভালো ভিডিও কম): " + "; ".join(g["q"] for g in gaps[:3])]
    return None


# ============================================================================================== 8. week plan
def week_plan(rows, title_bn, assets_dir, force=False):
    """Sundays: rows = [(date, 'সোম ২টো', 'kind label', 'note')] -> Bengali lines (once a Sunday)"""
    if _off("WEEK_PLAN"):
        return None
    now = dt.datetime.now(IST)
    path = os.path.join(assets_dir, "brain.json")
    mem = _load(path, {})
    if not force and (now.weekday() != 6 or mem.get(f"plan_{title_bn}") == now.date().isoformat()):
        return None
    lines = [f"🗓️ {title_bn} - আগামী ৭ দিনের পরিকল্পনা:"]
    for _d, when, kind, note in rows:
        lines.append(f"• {when}: {kind}" + (f" - {note}" if note else ""))
    lines.append("বদলাতে চাইলে সাধারণ কথায় লিখুন, যেমন: «budhbar 8tar golpo rail station er hobe» বা "
                 "«cartoon e somobar gopal dao»।")
    mem[f"plan_{title_bn}"] = now.date().isoformat()
    _save(path, mem)
    return lines


# ===================================================================================== 9. continuity checker
CONT_ASK = """You are the continuity editor of a {what} series. What EARLIER stories established (people, relations,
ages, who is dead or gone, places, each recurring person's manner):
{bible}
The NEW story, line by line ('scene.line speaker: text'):
{rows}
Find ONLY real contradictions with what was established (a dead person alive again without a reason, a wrong
relation or name, a wrong age, a recurring person acting completely against his manner, a place described
differently). For each give ONE replacement line (same speaker, same purpose, max 30 words, in {lang}).
Answer ONLY JSON: {{"fixes": [{{"id": "scene.line", "replace": "..."}}]}} - [] when all is consistent."""


def continuity_check(story, bible, what, lang_name, key=None, models=None, log=print, max_fix=8):
    """fixes the story's lines in place; returns how many lines changed"""
    if _off("CONTINUITY") or not bible or not isinstance(story, dict):
        return 0
    rows, idx = [], {}
    for i, sc in enumerate(story.get("scenes") or []):
        for j, ln in enumerate(sc.get("lines") or []):
            t = str(ln.get("text", "")).strip()
            if t:
                rows.append(f"{i}.{j} {ln.get('speaker', 'narrator')}: {t[:220]}")
                idx[f"{i}.{j}"] = (i, j)
    j = ask(CONT_ASK.format(what=what, bible=str(bible)[:6000], rows="\n".join(rows)[:60000], lang=lang_name), key,
            models, log=log)
    n = 0
    for fx in ((j or {}).get("fixes") or [])[:max_fix] if isinstance(j, dict) else []:
        if isinstance(fx, dict) and fx.get("id") in idx and 2 <= len(str(fx.get("replace", "")).split()) <= 34:
            i, k = idx[fx["id"]]
            ln = story["scenes"][i]["lines"][k]
            ln["text"] = str(fx["replace"]).strip()
            for key_ in ("en", "voice_text"):
                ln.pop(key_, None)
            n += 1
    if n:
        log(f"  continuity: {n} line(s) fixed to match the earlier stories")
    return n


def bible_add(assets_dir, story, what, key=None, models=None, log=print):
    """after a story: what it established about its recurring people / town (kept short, last 40 facts)"""
    if _off("CONTINUITY") or not isinstance(story, dict):
        return
    path = os.path.join(assets_dir, "continuity_bible.json")
    b = _load(path, {})
    b = b if isinstance(b, dict) else {}
    txt = " ".join(str(ln.get("speaker", "")) + ": " + str(ln.get("text", "")) for sc in story.get("scenes") or []
                   for ln in sc.get("lines") or [])[:9000]
    j = ask(f"A {what} story was just told:\nTITLE: {story.get('title')}\n{txt}\nList at most 6 short FACTS it "
            "established that later stories must not contradict (recurring people: names, relations, age, who died or "
            "left, their manner; the town's places). English. Answer ONLY JSON: {\"facts\": [\"...\"]}", key, models, log=log)
    facts = [str(x)[:160] for x in ((j or {}).get("facts") or [])] if isinstance(j, dict) else []
    if facts:
        b["facts"] = ((b.get("facts") or []) + [f"({str(story.get('title', ''))[:40]}) {x}" for x in facts])[-40:]
        _save(path, b)


def bible_text(assets_dir):
    b = _load(os.path.join(assets_dir, "continuity_bible.json"), {})
    return "\n".join(f"- {x}" for x in (b.get("facts") or [])) if isinstance(b, dict) else ""


# ======================================================================================= 10. plain-word orders
ORDER_ASK = """The owner of two story bots wrote this message on Telegram (often Bengali in ENGLISH letters):
"{text}"
Today is {today} ({weekday}). The bots: "horror" (Bengali horror stories at 2 PM and 8 PM) and "cartoon" (family cartoons
at 7 AM, 1 PM and 7 PM; words like cartoon/kartun/gopal/birbal mean the cartoon bot).
Is it an ORDER about what the bots should make or do (not a story text, not a thumbnail caption, not a greeting)?
Answer ONLY JSON: {{"order": true/false, "bot": "horror" or "cartoon", "kind": "topic" (a story subject / place /
kind wished) or "character" (more of a character) or "pause" or "resume" or "other", "date": "YYYY-MM-DD or ''
(the day meant; '' = the next story)", "slot": 14 / 20 / 7 / 13 / 19 or 0 (0 = any), "what": "the subject /
character / kind in short English", "confirm_bn": "a short Bengali confirmation of exactly what will happen"}}"""


def read_order(text, key=None, models=None, log=print):
    """a plain-word order -> dict, or None when it is not an order"""
    if _off("PLAIN_ORDERS"):
        return None
    t = str(text or "").strip()
    if not (4 <= len(t) <= 220) or t.startswith("/"):
        return None
    if not re.search(r"(?i)chai|chay|dao|dau|dio|diyo|koro|korun|korbe|hobe|hok|bondho|bandh|chalu|beshi|kom|"
                     r"চাই|দাও|দিন|করো|করুন|হবে|বন্ধ|চালু|বেশি|কম", t):
        return None
    now = dt.datetime.now(IST)
    j = ask(ORDER_ASK.format(text=t.replace('"', "'"), today=now.date().isoformat(), weekday=now.strftime("%A")),
            key, models, log=log)
    if not isinstance(j, dict) or not j.get("order") or j.get("kind") not in ("topic", "character", "pause", "resume"):
        return None
    try:
        slot = int(j.get("slot") or 0)
    except (TypeError, ValueError):
        slot = 0
    return {"bot": "cartoon" if str(j.get("bot")).startswith("cart") else "horror", "kind": j["kind"],
            "date": str(j.get("date") or "")[:10], "slot": slot, "what": str(j.get("what") or "")[:160],
            "confirm_bn": str(j.get("confirm_bn") or "")[:300], "text": t[:220],
            "at": now.isoformat(timespec="minutes")}


def orders_for(orders, date_iso, slot, bot, used=()):
    """the orders that apply to this story (that date & slot, or 'the next story'), oldest first. used = the 'at'
    stamps of orders a story already followed (the bot's own assets/orders_used.json - control.json is read-only)"""
    out = []
    today = dt.datetime.now(IST).date().isoformat()
    for o in orders or []:
        if o.get("bot") != bot or o.get("at") in used or o.get("kind") not in ("topic", "character"):
            continue
        if o.get("date") and o["date"] < today:
            continue                                      # (its day is over)
        if o.get("date") and o["date"] != date_iso:
            continue
        if o.get("slot") and int(o["slot"]) != int(slot or 0):
            continue
        out.append(o)
    return out


def orders_used(assets_dir):
    return set(_load(os.path.join(assets_dir, "orders_used.json"), []) or [])


def mark_used(assets_dir, orders):
    used = orders_used(assets_dir) | {o.get("at") for o in orders if o.get("at")}
    _save(os.path.join(assets_dir, "orders_used.json"), sorted(used)[-200:])


def fetch_orders(raw_url=None, repo_dir="."):
    """the owner's plain-word orders: from control.json (horror: the bot-state branch; cartoon: the horror repo's
    public bot-state file)"""
    try:
        if raw_url:
            r = requests.get(raw_url, timeout=20)
            return (r.json().get("orders") or []) if r.ok else []
        sys.path.insert(0, repo_dir)
        import control
        return control.get(repo_dir).get("orders") or []
    except Exception:
        return []


def order_rule(orders, lang="bn"):
    if not orders:
        return ""
    return ("\nTHE OWNER'S OWN ORDER FOR THIS STORY (follow it first): " + " | ".join(
        (f"make the story about: {o['what']}" if o["kind"] == "topic" else f"give {o['what']} a bigger part")
        for o in orders) + "\n")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "heal":
        heal(sys.argv[2] if len(sys.argv) > 2 else ".")
