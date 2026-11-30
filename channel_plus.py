"""CHANNEL PLUS (owner, 30 Nov 2026: "sob gulo korun" - the new features no other channel has). Same file in both bots.

  weather_rule()      horror: today's real Kolkata weather (Open-Meteo, free, no key) -> the night of the story has the
                      same rain / storm / fog / cold, and the narrator may open with "tonight, outside your window too...";
  diary_short()       horror: on Mondays and Fridays the daily written Short is the latest story's TRUE storyteller's
                      diary note (folklore, not invented) with a link to the full story;
  viewer_ideas_*()    both: once a week the comments of our last videos (YouTube + Facebook) are read; Gemini finds
                      the places / fears / story wishes viewers wrote about; one becomes a later story and the narrator
                      says "by your request" (never a name, never a person's private detail);
  season_rule()       cartoon: the Bengal season of today (clothes, weather, food, the fields) in the story;
  word_line()         cartoon: "today's word" - one English word from the story with its meaning, said by a character
                      at the end (it is voiced, lip-synced and subtitled like every line);
  character_day()     cartoon: every main character has its own day in the year - that day the character Short is
                      "today is X's day";
  monthly_report()    both: on the 1st of the month one Telegram page for the owner - views, watch time, the YouTube
                      Partner Programme target, the best and weakest 3 videos, what the bot changed by itself.
Switches (repo variables): WEATHER_STORY=0, DIARY_SHORT=0, VIEWER_IDEAS=0, SEASON=0, WORD_OF_DAY=0, CHAR_DAY=0,
MONTHLY=0. Free sources only; every call is wrapped - a failure only means the feature sits out that day."""
import datetime as dt
import hashlib
import json
import os
import re

import requests

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"


def _now():
    return dt.datetime.now(IST)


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
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def _ask(prompt, key, models, log=print):
    for m in models or []:
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{m}:generateContent", headers={"x-goog-api-key": key}, timeout=120,
                              json={"contents": [{"parts": [{"text": prompt}]}],
                                    "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"}})
            if not r.ok:
                continue
            txt = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"] if not p.get("thought"))
            m_ = re.search(r"[\{\[].*[\}\]]", txt, re.S)
            if m_:
                return json.loads(m_.group(0))
        except Exception as e:
            log("  channel plus:", str(e)[:80])
    return None


# ------------------------------------------------------------------------------------------ 1. weather (horror)
WMO = {  # Open-Meteo weather code -> (kind, English for the writer, Bengali for the narrator)
    "storm": ("a thunderstorm - lightning, thunder, wind and rain", "ঝড়-বৃষ্টি আর বাজ"),
    "rain": ("steady rain and wet roads", "বৃষ্টি"),
    "fog": ("thick fog", "ঘন কুয়াশা"),
    "cold": ("a cold winter night (shawls, breath you can see, people indoors early)", "কনকনে ঠান্ডা"),
    "hot": ("a hot, still, sticky night (no wind, the fan creaks)", "গুমোট গরম"),
}


def weather_today(lat=22.5726, lon=88.3639):
    """today's weather kind in Kolkata (or None): storm / rain / fog / cold / hot"""
    r = requests.get("https://api.open-meteo.com/v1/forecast", timeout=20, params={
        "latitude": lat, "longitude": lon, "timezone": "Asia/Kolkata", "forecast_days": 1,
        "daily": "weather_code,precipitation_sum,temperature_2m_min,temperature_2m_max"})
    d = (r.json() if r.ok else {}).get("daily") or {}
    code = int((d.get("weather_code") or [0])[0] or 0)
    rain = float((d.get("precipitation_sum") or [0])[0] or 0)
    tmin = float((d.get("temperature_2m_min") or [25])[0] or 25)
    tmax = float((d.get("temperature_2m_max") or [30])[0] or 30)
    if code >= 95:
        return "storm"
    if code in (61, 63, 65, 80, 81, 82) or rain >= 4:
        return "rain"
    if code in (45, 48):
        return "fog"
    if tmin <= 15:
        return "cold"
    if tmax >= 37:
        return "hot"
    return None


def weather_rule(log=print):
    """the writer's rule for tonight's weather ('' on a plain day)"""
    if _off("WEATHER_STORY"):
        return ""
    try:
        kind = weather_today()
    except Exception as e:
        log("  weather skipped:", str(e)[:80])
        return ""
    if not kind:
        return ""
    en, bn = WMO[kind]
    log(f"  today's weather in Kolkata: {kind} - the story's night has it too")
    return (f"\nTODAY'S REAL WEATHER (Kolkata, today): {en}. Let the story's night have the same weather - it shapes "
            "the mood, the sounds and what people do (never a weather report). The narrator MAY open with ONE quiet "
            f"line that ties it to the listener's own night, e.g. 'আজ আপনার জানলার বাইরেও যেমন {bn}...' (only if it "
            "fits; never a second time).\n")


# --------------------------------------------------------------------------------------- 2. diary Short (horror)
def diary_short(history, lang="bn"):
    """Mondays and Fridays: the latest story's TRUE storyteller's diary note as the day's written Short, or None"""
    if _off("DIARY_SHORT") or _now().weekday() not in (0, 4):
        return None
    for h in reversed(history[-12:]):
        note = str(h.get("diary") or "").strip()
        if not note or not (h.get("youtube") or h.get("facebook")) or h.get("kind"):
            continue
        sents = [x.strip() for x in re.split(r"(?<=[।!?])\s+", note) if len(x.strip()) > 8][:3]
        if len(sents) < 2:
            continue
        name = re.sub(r"\s*\|.*$", "", str(h.get("title", ""))).strip()[:40]
        return {"title": "📔 কথকের ডায়েরি: " + name, "lines": sents + ["গল্পটা পুরো শুনুন চ্যানেলে..."],
                "picture": "an old open diary with a pen and a lantern on a wooden table at night in a Bengal house, fog",
                "link_id": h.get("youtube")}
    return None


# --------------------------------------------------------------------------- 3. viewer ideas from comments (both)
IDEAS_ASK = """These are recent viewer comments (YouTube and Facebook) under the videos of a {what} channel.
Find what VIEWERS ASK FOR or bring up that could become a NEW original story: a place type (a village pond, a hostel,
a railway gate...), a fear, a folk belief, a kind of story, a situation. Ignore praise, spam, links, abuse, anything
personal (no names, no addresses, no phone numbers, nothing about a real living person) and anything unsafe.
Answer ONLY JSON: {{"ideas": [{{"idea": "one English line - the story wish, no names", "count": how many comments ask
for it}}]}} (at most 5, most asked first; [] if nothing useful).
COMMENTS:
{rows}"""


AUTHORS = []          # (the commenters' channel ids - only hashed counts are kept, by studio_house.fans_count)


def _yt_comments(vid, hdr):
    r = requests.get("https://www.googleapis.com/youtube/v3/commentThreads", headers=hdr, timeout=30, params={
        "part": "snippet", "videoId": vid, "maxResults": 50, "order": "relevance", "textFormat": "plainText"})
    items = (r.json().get("items") or []) if r.ok else []
    for it in items:
        a_ = ((it["snippet"]["topLevelComment"]["snippet"].get("authorChannelId") or {}).get("value"))
        if a_:
            AUTHORS.append(a_)
    return [str(it["snippet"]["topLevelComment"]["snippet"].get("textDisplay", ""))[:300] for it in items]


def _fb_comments(post_id, token):
    r = requests.get(f"https://graph.facebook.com/v21.0/{post_id}/comments", timeout=30,
                     params={"access_token": token, "fields": "message", "limit": 50})
    return [str(c.get("message", ""))[:300] for c in (r.json().get("data") or [])] if r.ok else []


def viewer_ideas_collect(history, assets_dir, what, key, models, yt_header=None, fb_token=None, log=print):
    """once a week (Saturday): read the comments of our last 2 weeks' videos and store the viewers' story wishes"""
    path = os.path.join(assets_dir, "viewer_ideas.json")
    d = _load(path, {})
    d = d if isinstance(d, dict) else {}
    today = _now().date().isoformat()
    if _off("VIEWER_IDEAS") or _now().weekday() != 5 or d.get("read_day") == today or not key:
        return None
    rows = []
    for h in [x for x in history[-16:] if x.get("youtube") or x.get("facebook")]:
        try:
            if yt_header and h.get("youtube"):
                rows += _yt_comments(h["youtube"], yt_header)
            if fb_token and h.get("facebook"):
                rows += _fb_comments(h["facebook"], fb_token)
        except Exception:
            continue
    rows = [x for x in dict.fromkeys(r.strip() for r in rows) if len(x) >= 8][:300]
    d["read_day"] = today
    try:                                              # (the fan-relations desk: how many listeners come back)
        import studio_house as _SH
        _SH.fans_count(assets_dir, AUTHORS)
    except Exception:
        pass
    if len(rows) < 5:
        _save(path, d)
        log(f"  viewer ideas: only {len(rows)} comments - nothing to learn yet")
        return None
    ans = _ask(IDEAS_ASK.format(what=what, rows="\n".join(f"- {r}" for r in rows)), key, models, log)
    ideas = [i for i in ((ans or {}).get("ideas") or []) if isinstance(i, dict) and str(i.get("idea", "")).strip()]
    have = {x["idea"] for x in d.get("ideas") or []}
    for i in ideas[:5]:
        t = str(i["idea"]).strip()[:200]
        if t not in have:
            d.setdefault("ideas", []).append({"idea": t, "count": int(i.get("count") or 1), "day": today, "used": False})
    d["ideas"] = (d.get("ideas") or [])[-60:]
    _save(path, d)
    log(f"  viewer ideas: {len(rows)} comments read, {len(ideas)} story wish(es) noted")
    return [f"💬 দর্শকদের কমেন্ট থেকে {len(ideas)}টা গল্পের ইচ্ছে জমা হলো - পরের গল্পগুলোতে আসবে।"] if ideas else None


def viewer_idea_rule(assets_dir, lang="bn"):
    """the next unused viewer wish for the writer ('' when none); marked used"""
    if _off("VIEWER_IDEAS"):
        return ""
    path = os.path.join(assets_dir, "viewer_ideas.json")
    d = _load(path, {})
    todo = [i for i in (d.get("ideas") or []) if not i.get("used")] if isinstance(d, dict) else []
    if not todo:
        return ""
    i = max(todo, key=lambda x: (int(x.get("count") or 1), x.get("day", "")))
    i["used"], i["used_day"] = True, _now().date().isoformat()
    _save(path, d)
    said = "আপনাদের অনুরোধে আজকের গল্প" if lang == "bn" else "आपकी फ़रमाइश पर आज की कहानी"
    return (f"\nOUR VIEWERS ASKED FOR THIS (from their comments): {i['idea']}. Build today's ORIGINAL story on this wish "
            f"(our own people, place and plot). Early in the story the narrator says once, warmly: '{said}...' - never "
            "a viewer's name, never a real person.\n")


# ------------------------------------------------------------------------------------------- 4. season (cartoon)
SEASONS = [  # (months, Bengali season, English description for the writer)
    ((4, 5), "গ্রীষ্ম", "Bengali summer (Grishmo): hot afternoons, mangoes and jackfruit, hand fans, a sudden Kalbaishakhi storm"),
    ((6, 7), "বর্ষা", "the monsoon (Borsha): rain, umbrellas, muddy paths, paper boats, ponds full, frogs at night"),
    ((8, 9), "শরৎ", "autumn (Shorot): white clouds, kash flowers in the fields, the Puja season coming"),
    ((10, 11), "হেমন্ত", "late autumn (Hemonto): the paddy harvest, Nabanna, misty mornings, the first chill"),
    ((12, 1), "শীত", "winter (Sheet): shawls and monkey caps, pithe-puli and nolen gur, morning fog, the sun warm at noon"),
    ((2, 3), "বসন্ত", "spring (Bosonto): palash and shimul in bloom, the koel calls, Dol / Holi colours"),
]


def season_rule():
    if _off("SEASON"):
        return ""
    m = _now().month
    for months, bn, en in SEASONS:
        if m in months:
            return (f"\nTHE SEASON NOW (Bengal, {bn}): {en}. Let the story's world have this season naturally - the "
                    "weather, the clothes, the food, what people do - in the pictures and in one or two lines (not a "
                    "lecture).\n")
    return ""


# ------------------------------------------------------------------------------------- 5. word of the day (cartoon)
WORD_ASK = """A {lang} cartoon story for all ages (main character: {hero}). Story:
{story}
Choose ONE useful, simple ENGLISH word that fits this story (something a child can learn and use: e.g. honest, brave,
share, clever, patience). Write ONE short line (max 22 words) in {lang} that {hero} says at the very end, warmly, like
'আজকের শব্দ: Honest - মানে সৎ। ...' with the English word in English letters, its {lang} meaning, and a tiny use from
the story. Answer ONLY JSON: {{"word": "Honest", "meaning": "সৎ", "line": "..."}}"""


def word_line(title, scenes, hero, lang_name, key, models, log=print):
    """(word, line dict) to add at the end of the story, or None"""
    if _off("WORD_OF_DAY") or not key:
        return None
    txt = " ".join(str(ln.get("text", "")) for s in scenes for ln in s.get("lines") or [])[:2500]
    ans = _ask(WORD_ASK.format(lang=lang_name, hero=hero, story=f"{title}: {txt}"), key, models, log)
    if not isinstance(ans, dict) or not str(ans.get("line", "")).strip() or not re.search(r"[A-Za-z]{3,}", str(ans.get("word", ""))):
        return None
    line = str(ans["line"]).strip()[:220]
    if not re.search(r"[ঀ-৿ऀ-ॿ]", line):
        return None
    return str(ans["word"]).strip()[:30], {"speaker": hero, "text": line, "emotion": "happy"}


# ------------------------------------------------------------------------------------ 6. character's day (cartoon)
def character_day(names, day=None):
    """the main character whose own day it is today (or None). Every character keeps the same day every year; the
    days are spread over the year in the order of the names (sorted, so adding one only moves nobody else much)."""
    if _off("CHAR_DAY"):
        return None
    names = sorted({str(n) for n in names if n})
    if not names:
        return None
    day = day or _now().date()
    doy = day.timetuple().tm_yday
    for n in names:
        h = int(hashlib.md5(n.encode("utf-8")).hexdigest()[:6], 16) % 365 + 1
        if h == doy:
            return n
    return None


# ------------------------------------------------------------------------------------------ 7. monthly report (both)
def monthly_report(history, assets_dir, title_bn, counts=None, log=print, force=False):
    """on the 1st of the month: one page for the owner (Bengali lines) or None"""
    if _off("MONTHLY"):
        return None
    now = _now()
    path = os.path.join(assets_dir, "monthly_report.json")
    d = _load(path, {})
    d = d if isinstance(d, dict) else {}
    key_ = now.strftime("%Y-%m")
    if not force and (now.day != 1 or d.get("last") == key_):
        return None
    first = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    start = (first - dt.timedelta(days=1)).replace(day=1)

    def when(h):
        try:
            t = dt.datetime.fromisoformat(str(h.get("date"))[:25])
            return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).astimezone(IST)
        except Exception:
            return None
    month = [h for h in history if (h.get("youtube") or h.get("facebook")) and not h.get("kind")
             and when(h) and start <= when(h) < first]
    if not month:
        return None
    v = lambda h: int((h.get("stats") or {}).get("views") or 0) + int((h.get("stats") or {}).get("fb_views") or 0)
    tot = sum(v(h) for h in month)
    secs = sum(int((h.get("stats") or {}).get("yt_views") or 0) * int((h.get("stats") or {}).get("yt_avg_s") or 0)
               for h in month)
    by = sorted(month, key=v, reverse=True)
    name = lambda h: re.sub(r"\s*\|.*$", "", str(h.get("title", ""))).strip()[:50]
    bn = lambda n: f"{n:,}".translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
    mon = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর",
           "ডিসেম্বর"][start.month - 1]
    lines = [f"📅 {title_bn} - {mon} {str(start.year).translate(str.maketrans('0123456789', '০১২৩৪৫৬৭৮৯'))}-এর রিপোর্ট কার্ড",
             f"• ভিডিও: {bn(len(month))}টা, মোট দেখা: {bn(tot)} বার (YouTube + Facebook)",
             f"• YouTube-এ দেখার সময়: প্রায় {bn(round(secs / 3600))} ঘণ্টা"]
    c = counts or {}
    subs, hours = c.get("yt_subs") or c.get("subscribers"), c.get("yt_hours") or c.get("watch_hours")
    if subs or hours:
        lines.append(f"• YouTube Partner Programme: সাবস্ক্রাইবার {bn(int(subs or 0))}/১,০০০"
                     + (f", ১২ মাসে দেখার সময় {bn(int(hours))}/৪,০০০ ঘণ্টা" if hours else ""))
    lines.append("🏆 সেরা ৩টে: " + " | ".join(f"«{name(h)}» {bn(v(h))}" for h in by[:3]))
    if len(by) > 4:
        lines.append("🔻 দুর্বল ৩টে: " + " | ".join(f"«{name(h)}» {bn(v(h))}" for h in by[-3:]))
    doc = (_load(os.path.join(assets_dir, "coach.json"), {}) or {}).get("doctor") or {}
    if doc.get("rules"):
        lines.append(f"🤖 বট নিজে যা বদলেছে: ভিডিও-ডাক্তারের {bn(len(doc['rules']))}টা নিয়ম এখন প্রতিটা গল্পে মানা হচ্ছে"
                     + (f"; বেশি চলছে: {', '.join(doc.get('more') or [])}" if doc.get("more") else ""))
    brain = _load(os.path.join(assets_dir, "brain.json"), {}) or {}
    if brain.get("playbook"):
        lines.append(f"🧠 জনপ্রিয় ভিডিও দেখে শেখা গল্প বলার কায়দা: {bn(len(brain['playbook']))}টা নিয়ম")
    d["last"] = key_
    _save(path, d)
    return lines
