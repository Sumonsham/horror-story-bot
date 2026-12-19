"""THE GROWTH ENGINES (owner, 16 Dec 2026 09:22, a picture of a creator-tool menu: "Duto bot ei ei engine gulo add
kore din. Youtube and facebook duto tei jeno kaaj kore"). Same file in both repos.

Every item of that menu is an engine of the bot. Many already existed (see ENGINES - each points at its own file);
this file adds the missing ones and runs them on BOTH platforms:

  1. Keyword generator  - YouTube's and Google's own search suggestions for the video's subject (free, no key),
                           kept a day in assets/keywords.json.
  2. Tags generator     - the bot's tags + the searched phrases that really fit the title, deduplicated, inside
                           YouTube's 500-letter limit.
  3. SEO analysis       - every upload (wraps post_to_youtube / post_to_facebook, BEFORE the policy officer):
                           YouTube: title length / keyword near the start, the description's first 150 letters,
                           3 hashtags (YouTube shows the first 3; more than 15 = all ignored), tags; Facebook: the
                           first 125 letters of the caption, at most 5 hashtags. Only SAFE mends are made (tags,
                           hashtags, a keyword line) - the title is never rewritten here. Score + notes in
                           assets/seo_log.json and the daily report.
  4. Thumbnail click score - a local 0-10 look at the thumbnail (contrast, colour, one clear subject, big letters),
                           next to the Gemini score the thumbnail desk already gives.
  5. Competitor analysis - weekly: the most watched videos of our kind on YouTube in the last 7 days (Data API
                           search with our own login): their length, the hour they went live, title length, the
                           words that repeat -> craft notes only (never their stories). Facebook gives no API to see
                           other pages: our own numbers only (said honestly).
  6. Audience insights  - weekly: YouTube Analytics age / gender / country / device / subscribed share; Facebook page
                           insights when the token allows -> assets/audience.json + notes.
  7. Optimal video length + Increase watch time - from our own episode reports (growth_report): the length range
                           whose videos are watched longest (>= 3 videos a range) -> a length note for the writer.
  8. Trending topics / Video ideas / Shorts ideas / Viral content ideas - a daily idea board from the searched
                           phrases + the competitors' repeating words (Gemini writes 5 video + 5 Shorts ideas of OUR
                           OWN, never a copy) -> assets/idea_board.json + the long memory.

Notes go to brain.json "engine_notes" (brain.rule puts them into every story brief). Switches (=0 off):
GROWTH_ENGINES (all), SEO_ENGINE, KEYWORDS, COMPETITORS, AUDIENCE, LENGTH_ENGINE, IDEA_BOARD.
"""
import datetime as dt
import json
import os
import re
import statistics as stx
import urllib.parse

ENGINES = {
    "Channel Growth": "growth_report.py (episode reports) + brain.py (long memory) + this file's notes",
    "Keyword Generator": "growth_engines.keywords",
    "Trending Video Ideas": "growth_engines idea board + discovery.py / kahani_style.pick / trends",
    "YouTube School": "craft_school.py (story + cinema schools) + studio_house policy watch",
    "Thumbnail Ideas": "thumb_story.py concepts + platform_thumbs.py",
    "SEO Analysis": "growth_engines.seo_youtube / seo_facebook on every upload",
    "Video Ideas": "growth_engines idea board + studio_house pitch room",
    "Title Generator": "platform_thumbs.py (5 titles) + monetize_gate title check",
    "Tags Generator": "growth_engines.tags_for",
    "Content Extractor": "trend_studio.py (watches a much-watched video for its craft)",
    "Competitor Analysis": "growth_engines.competitors (weekly)",
    "Trending Topics": "kahani_style / discovery / brain trends",
    "Gaming Videos": "not our channels' subject - left out",
    "Thumbnail Click Score": "growth_engines.thumb_click_score + thumb_story.check + thumb tester (real click rate)",
    "Teleprompter": "owner_intro intro_script (his own intro words)",
    "Script Writer": "the bots' writers (main.py) + studio_crew script department",
    "Shorts Ideas": "growth_engines idea board + reel_script.py",
    "How to Start a Channel": "the channels exist - craft_school keeps learning",
    "Audience Insights": "growth_engines.audience (weekly)",
    "Increase Watch Time": "autopilot drop lessons + growth_engines length note",
    "Optimal Video Length": "growth_engines.length_note",
    "Viral Content Ideas": "growth_engines idea board",
}

NICHE = {"horror": ["ভূতের গল্প", "bhuter golpo", "bengali horror story", "সত্যিকারের ভূতের গল্প অডিও"],
         "cartoon": ["bangla cartoon golpo", "বাংলা কার্টুন গল্প", "bengali moral story cartoon", "thakurmar jhuli cartoon"]}
STOP = set("the a an of in to and or for with is on at by from this that new full hd video story part episode "
           "গল্প ভিডিও পর্ব নতুন একটি এক এবং ও আর কি কী এই সেই | - — : , . ! ?".split())


def on(name=None):
    if os.environ.get("GROWTH_ENGINES") == "0":
        return False
    return not name or os.environ.get(name) != "0"


def _load(p, d):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return d


def _save(p, v):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, indent=1)


def _words(text):
    return [w for w in re.findall(r"[\wঀ-৿ऀ-ॿ]+", str(text).lower()) if w not in STOP and len(w) > 1]


# (owner, 19 Dec 2026: the 7 PM cartoon about Sadhak Bamakhepa was BLOCKED for tags 'bhuter cartoon' / 'horror
# cartoon bangla' that the channel's general search words had added) a search phrase or tag that CLAIMS a genre, a
# series, a song / film or a language is kept only when the story itself shows it
CLAIMS = {
    "bhut": ("ভূত", "ভুত", "ghost", "bhut", "bhoot", "প্রেত", "পেত্নী", "আত্মা", "horror", "হরর", "भूत"),
    "bhoot": ("ভূত", "ভুত", "ghost", "bhut", "bhoot", "প্রেত", "পেত্নী", "আত্মা", "horror", "হরর", "भूत"),
    "ghost": ("ভূত", "ভুত", "ghost", "bhut", "bhoot", "প্রেত", "পেত্নী", "আত্মা", "horror", "हॉरर", "भूत"),
    "horror": ("ভূত", "ভুত", "ghost", "horror", "হরর", "ভয়", "প্রেত", "भूत", "डरावनी"),
    "ভূত": ("ভূত", "ভুত", "প্রেত", "পেত্নী"), "হরর": ("ভূত", "হরর", "প্রেত"),
    "gopal": ("গোপাল", "gopal"), "গোপাল": ("গোপাল", "gopal"),
    "thakurmar": ("ঠাকুরমার ঝুলি", "thakurmar"), "ঠাকুরমার": ("ঠাকুরমার ঝুলি", "thakurmar"),
    "movie": ("movie", "সিনেমা", "ছবি", "film"), "song": ("song", "গান", "গীত"), "gaan": ("গান", "gaan"),
    "hindi": ("hindi", "हिंदी", "हिन्दी"), "comedy": ("মজা", "হাসি", "comedy", "funny"),
    "funny": ("মজা", "হাসি", "comedy", "funny"), "rupkothar": ("রাজকন্যা", "রাজপুত্র", "রূপকথা", "পরী", "রাক্ষস"),
    "episode": ("পর্ব", "episode", "part"),
}


def relevant(phrases, *texts):
    """the phrases whose genre / series / film / language claims the story shows; -> (kept, dropped)"""
    hay = " ".join(str(t or "") for t in texts).lower()
    kept, dropped = [], []
    for ph in phrases or []:
        low = str(ph).lower().strip("# ")
        bad = False
        for w in re.findall(r"[\wঀ-৿ऀ-ॿ]+", low):
            for claim, ev in CLAIMS.items():
                if w.startswith(claim) and not any(e.lower() in hay for e in ev):
                    bad = True
        (dropped if bad else kept).append(ph)
    return kept, dropped


# ------------------------------------------------------------------------------------------ 1. keyword generator
def _suggest(q, client="youtube", hl="bn"):
    import requests
    url = ("https://suggestqueries.google.com/complete/search?client=" + ("youtube&ds=yt" if client == "youtube" else "firefox")
           + f"&hl={hl}&q=" + urllib.parse.quote(q))
    r = requests.get(url, timeout=12, headers={"User-Agent": "Mozilla/5.0"})
    if not r.ok:
        return []
    t = r.text
    if client == "youtube":                                   # JSONP: window.google.ac.h([...])
        t = t[t.find("(") + 1: t.rfind(")")]
        try:
            return [x[0] for x in json.loads(t)[1]]
        except Exception:
            return []
    try:
        return list(json.loads(t)[1])
    except Exception:
        return []


def keywords(subject, assets_dir, lang="bn", log=print, fetch=None):
    """search phrases people really type for this subject (YouTube + Google suggestions), cached a day"""
    if not on("KEYWORDS") or not subject:
        return []
    path = os.path.join(assets_dir, "keywords.json")
    db = _load(path, {})
    key = f"{dt.date.today().isoformat()}|{subject[:60]}"
    if key in db:
        return db[key]
    fetch = fetch or _suggest
    seeds = [subject] + [" ".join(_words(subject)[:2])]
    out, seen = [], set()
    for s in seeds:
        for cl in ("youtube", "google"):
            try:
                for q in fetch(s, cl, lang)[:10]:
                    k = q.strip().lower()
                    if k and k not in seen:
                        seen.add(k)
                        out.append(q.strip())
            except Exception as e:
                log("  keywords:", str(e)[:60])
    out = out[:20]
    db = {k: v for k, v in db.items() if k[:10] >= (dt.date.today() - dt.timedelta(days=3)).isoformat()}
    db[key] = out
    _save(path, db)
    return out


# ------------------------------------------------------------------------------------------ 2. tags generator
def tags_for(title, tags, kw, limit=480):
    """the bot's own tags first, then the searched phrases that share a word with the title; deduplicated; YouTube
    counts the letters of all tags together (500 max)"""
    tw = set(_words(title))
    out, seen = [], set()
    for t in list(tags or []) + [k for k in kw or [] if tw & set(_words(k))]:
        t = re.sub(r"[<>\"#]", "", str(t)).strip()[:90]
        if not t or t.lower() in seen:
            continue
        if sum(len(x) + 1 for x in out) + len(t) > limit:
            continue
        seen.add(t.lower())
        out.append(t)
    return out


def _hashtag(phrase):
    h = re.sub(r"[^\wঀ-৿ऀ-ॿ]", "", str(phrase).replace(" ", ""))
    return "#" + h if 2 <= len(h) <= 30 else None


# ------------------------------------------------------------------------------------------ 3. SEO analysis
def seo_youtube(title, description, tags, kw):
    """-> (description, tags, report). The title is only judged (the writer, the hook desk and the policy officer own
    it); the description gets at most 3 hashtags if it has none, a 'search words' line, tags the searched phrases"""
    notes, score = [], 100
    t = str(title or "")
    if len(t) > 100:
        notes.append("title over 100 letters (YouTube cuts it)")
        score -= 20
    elif len(t) > 70:
        notes.append("title over 70 letters: the end is hidden in search")
        score -= 8
    main = (kw or [None])[0]
    tw = _words(t)
    if kw and not any(w in tw[:6] for w in _words(main or "")):
        notes.append("the searched words are not near the start of the title")
        score -= 10
    d = str(description or "")
    if kw and not any(w in _words(d[:150]) for w in _words(main or "")):
        notes.append("the first 150 letters of the description do not name what people search")
        score -= 8
    tags_n = tags_for(t, tags, kw)
    if len(tags_n) < 5:
        notes.append("few tags")
        score -= 6
    hs = re.findall(r"#[\wঀ-৿ऀ-ॿ]+", d)
    add = []
    if not hs:
        add = [h for h in (_hashtag(k) for k in [main] + list(kw or [])[1:6] if k) if h][:3]
        score -= 5
    if len(hs) > 10:                                          # (19 Dec 2026, the owner's YouSEO checklist: 1-10
        keep = set(hs[:10])                                   # hashtags; above 15 YouTube ignores all of them)
        seen = set()

        def _cut(m):
            h = m.group(0)
            if h in keep and h not in seen:
                seen.add(h)
                return h
            return ""
        d = re.sub(r"#[\wঀ-৿ऀ-ॿ]+", _cut, d)
        notes.append("more than 10 hashtags - cut to 10")
    extra = ""
    if kw and "🔎" not in d:
        extra = "\n\n🔎 " + " • ".join(kw[:5])
    if add:
        extra += "\n" + " ".join(add)
    d2 = (d + extra)[:4900]
    return d2, tags_n, {"platform": "youtube", "score": max(0, score), "notes": notes, "added_hashtags": add,
                        "tags": len(tags_n), "keywords": list(kw or [])[:5]}


def seo_facebook(title, description, kw):
    """Facebook: the first 125 letters are what people see before 'see more'; at most 5 hashtags"""
    notes, score = [], 100
    d = str(description or "")
    hs = re.findall(r"#[\wঀ-৿ऀ-ॿ]+", d)
    if len(hs) > 5:
        keep = set(hs[:5])
        seen = set()

        def _cut(m):
            h = m.group(0)
            if h in keep and h not in seen:
                seen.add(h)
                return h
            return ""
        d = re.sub(r"#[\wঀ-৿ऀ-ॿ]+", _cut, d)
        notes.append("more than 5 hashtags - cut to 5")
    elif not hs and kw:
        add = [h for h in (_hashtag(k) for k in list(kw)[:3]) if h][:3]
        if add:
            d = d.rstrip() + "\n\n" + " ".join(add)
            score -= 5
    head = d[:125]
    if title and not set(_words(title)[:3]) & set(_words(head)):
        notes.append("the first 125 letters do not carry the title's words")
        score -= 10
    return d, {"platform": "facebook", "score": max(0, score), "notes": notes}


# ------------------------------------------------------------------- 3b. the YouSEO-style checklist (owner, 19 Dec 2026)
# The owner showed YouSEO's 'SEO Analysis' (score %, an optimisation checklist HIGH / MED / LOW, fixes). Every upload
# to YouTube and Facebook gets the same checklist; what can be mended is mended BEFORE the upload, the rest is reported.
def _probe_height(video):
    try:
        import subprocess
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=height,width",
                            "-of", "csv=p=0", str(video)], capture_output=True, text=True, timeout=30)
        w, h = [int(x) for x in r.stdout.strip().split(",")[:2]]
        return w, h
    except Exception:
        return None


def fix_thumb(thumb, tall=False):
    """a thumbnail YouTube / Facebook take in HD: >= 1280x720 (720x1280 tall), JPEG under 2 MB. Returns (path, note)"""
    try:
        from PIL import Image
        if not thumb or not os.path.exists(str(thumb)):
            return thumb, "no thumbnail"
        im = Image.open(thumb)
        w, h = im.size
        tw, th = (720, 1280) if (tall or h > w) else (1280, 720)
        note = ""
        if w < tw or h < th:
            im = im.convert("RGB").resize((tw, th), Image.LANCZOS)
            note = f"thumbnail {w}x{h} -> {tw}x{th}"
        if note or os.path.getsize(thumb) > 2_000_000:
            out = os.path.splitext(str(thumb))[0] + "_hd.jpg"
            q = 92
            im.convert("RGB").save(out, "JPEG", quality=q)
            while os.path.getsize(out) > 1_950_000 and q > 60:
                q -= 8
                im.convert("RGB").save(out, "JPEG", quality=q)
            return out, (note or "thumbnail made smaller than 2 MB")
        return thumb, ""
    except Exception as e:
        return thumb, f"thumbnail not checked ({str(e)[:40]})"


def checklist(platform, video, thumb, title, description, tags, kw=None):
    """[(item, level, ok, how_to_fix)] + score % - YouSEO's checklist for one upload"""
    t, d = str(title or ""), str(description or "")
    hs = re.findall(r"#[\wঀ-৿ऀ-ॿ]+", d)
    main = (kw or [None])[0]
    rows = []
    if platform == "youtube":
        rows.append(("Description optimized", "HIGH", 1 <= len(hs) <= 10 and len(d) >= 200 and
                     (not main or any(w in _words(d[:150]) for w in _words(main))),
                     "1-10 hashtags (the first 3 show above the title), the searched words in the first 150 letters"))
        chap = re.findall(r"(?m)^\s*(\d{1,2}:\d{2}(?::\d{2})?)\s+\S", d)
        rows.append(("Timestamp chapters", "MED", bool(chap) and chap[0] in ("0:00", "00:00") and len(chap) >= 3,
                     "chapters from 0:00 (at least 3, 10 s each) - Key Moments on Google"))
    else:
        rows.append(("Description optimized", "HIGH", 1 <= len(hs) <= 5 and
                     bool(set(_words(t)[:3]) & set(_words(d[:125]))),
                     "the first 125 letters carry the title's words, 1-5 hashtags"))
    ok_thumb = False
    try:
        from PIL import Image
        if thumb and os.path.exists(str(thumb)):
            w_, h_ = Image.open(thumb).size
            ok_thumb = min(w_, h_) >= 720 and os.path.getsize(thumb) <= 2_000_000
    except Exception:
        pass
    rows.append(("Custom HD thumbnail", "HIGH", ok_thumb, "our own thumbnail, >= 1280x720, under 2 MB"))
    rows.append(("Title optimized", "HIGH", 20 <= len(t) <= 100 and
                 (not main or any(w in _words(t)[:6] for w in _words(main))),
                 "20-100 letters, what people search near the start"))
    wh = _probe_height(video)
    rows.append(("HD video quality", "MED", bool(wh) and min(wh) >= 720, "at least 720p"))
    if platform == "youtube":
        rows.append(("Tags added", "LOW", len(tags or []) >= 5 and len(",".join(tags or [])) <= 500,
                     "5+ tags, all together under 500 letters"))
    wt = {"HIGH": 3, "MED": 2, "LOW": 1}
    tot = sum(wt[r[1]] for r in rows)
    got = sum(wt[r[1]] for r in rows if r[2])
    return rows, round(100 * got / max(1, tot))


def audit_line(platform, rows, score):
    bad = [f"{r[0]} ({r[1]})" for r in rows if not r[2]]
    return (f"SEO checklist ({platform}): {score}% - {sum(1 for r in rows if r[2])}/{len(rows)} passed"
            + (" - to fix: " + "; ".join(bad) if bad else ""))


def search_title(title):
    """(19 Dec 2026, from our numbers: our long videos got 0-40 YouTube views; the most watched ones of our kind
    end their titles with the words people search, e.g. '... | Bengali Horror Story') - the bot's search words
    (TITLE_SEARCH_SUFFIX, set by each bot) are added at the end when the title has none of them and it stays <= 100"""
    suf = os.environ.get("TITLE_SEARCH_SUFFIX", "").strip()
    t = str(title or "").strip()
    if not suf or os.environ.get("TITLE_SEARCH") == "0":
        return title
    parts = [w.strip() for w in suf.split("|") if w.strip()]
    if any(w.lower() in t.lower() for w in parts):
        return title
    for k in range(len(parts), 0, -1):
        cand = t + " | " + " | ".join(parts[:k])
        if len(cand) <= 100:
            return cand
    return title

def _log_seo(here, rep):
    try:
        p = os.path.join(here, "assets", "seo_log.json")
        db = _load(p, [])
        db.append(dict(rep, at=dt.datetime.now().isoformat(timespec="minutes")))
        _save(p, db[-60:])
    except Exception:
        pass


def wrap_youtube(fn, here, log=print):
    """post_to_youtube(video, thumb, title, description, tags, lang, ...) -> the SEO engine first"""
    def wrapped(video, thumb, title, description, *a, **k):
        if on("SEO_ENGINE"):
            try:
                a = list(a)
                tags = a[0] if a else k.get("tags") or []
                lang = (a[1] if len(a) > 1 else k.get("lang")) or "bn"
                kw = keywords(" ".join(_words(title)[:4]), os.path.join(here, "assets"), lang=lang, log=log)
                kw, d1 = relevant(kw, title, description)
                tags, d2 = relevant(tags, title, description)
                if d1 or d2:
                    log("  SEO: words this story does not show left out: " + ", ".join(map(str, d1 + d2))[:200])
                title = search_title(title)
                description, tags_n, rep = seo_youtube(title, description, tags, kw)
                rep["title"] = str(title)[:80]
                thumb, tn_ = fix_thumb(thumb)
                rep["thumb_click"] = thumb_click_score(thumb)
                if a:
                    a[0] = tags_n
                else:
                    k["tags"] = tags_n
                rows_, rep["checklist_score"] = checklist("youtube", video, thumb, title, description, tags_n, kw)
                rep["checklist"] = [[r[0], r[1], r[2]] for r in rows_]
                if tn_:
                    rep.setdefault("notes", []).append(tn_)
                log("  " + audit_line("YouTube", rows_, rep["checklist_score"]))
                _log_seo(here, rep)
                log(f"  SEO (YouTube): {rep['score']}/100, {rep['tags']} tags, thumbnail click score "
                    f"{rep['thumb_click']}" + (" - " + "; ".join(rep["notes"][:3]) if rep["notes"] else ""))
            except Exception as e:
                log("  SEO engine skipped:", str(e)[:100])
        return fn(video, thumb, title, description, *a, **k)
    wrapped.__wrapped__ = fn
    return wrapped


def wrap_facebook(fn, here, log=print):
    def wrapped(video, thumb, title, description, *a, **k):
        if on("SEO_ENGINE"):
            try:
                kw = keywords(" ".join(_words(title)[:4]), os.path.join(here, "assets"), log=log)
                kw, _d = relevant(kw, title, description)
                description, rep = seo_facebook(title, description, kw)
                rep["title"] = str(title)[:80]
                thumb, tn_ = fix_thumb(thumb)
                rows_, rep["checklist_score"] = checklist("facebook", video, thumb, title, description, [], kw)
                rep["checklist"] = [[r[0], r[1], r[2]] for r in rows_]
                if tn_:
                    rep.setdefault("notes", []).append(tn_)
                log("  " + audit_line("Facebook", rows_, rep["checklist_score"]))
                _log_seo(here, rep)
                log(f"  SEO (Facebook): {rep['score']}/100" + (" - " + "; ".join(rep["notes"][:2]) if rep["notes"] else ""))
            except Exception as e:
                log("  SEO engine (Facebook) skipped:", str(e)[:100])
        return fn(video, thumb, title, description, *a, **k)
    wrapped.__wrapped__ = fn
    return wrapped


# ------------------------------------------------------------------------------------------ 4. thumbnail click score
def thumb_click_score(path):
    """0-10 from the picture itself: contrast, colour, one clear subject (edges in the middle), big light letters"""
    try:
        import cv2
        import numpy as np
        im = cv2.imread(str(path))
        if im is None:
            return None
        im = cv2.resize(im, (640, 360))
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
        hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
        contrast = min(1.0, float(g.std()) / 60.0)
        colour = min(1.0, float(hsv[..., 1].mean()) / 140.0)
        e = cv2.Canny(im, 80, 180)
        mid = e[60:300, 140:500].mean() / 255.0
        allm = max(1e-6, e.mean() / 255.0)
        focus = min(1.0, mid / allm / 1.6)
        bright = (g > 225).mean()
        letters = min(1.0, bright / 0.05)
        clutter = 1.0 - min(1.0, allm / 0.22)
        s = 10 * (0.28 * contrast + 0.18 * colour + 0.22 * focus + 0.17 * letters + 0.15 * clutter)
        return round(float(s), 1)
    except Exception:
        return None


# ------------------------------------------------------------------------------------------ 5. competitor analysis
def _iso_dur(s):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", str(s or ""))
    if not m:
        return None
    h, mi, se = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + se


def competitors(bot, assets_dir, yt_header, log=print, force=False):
    """weekly: the most watched videos of our kind (last 7 days) -> craft numbers (never their stories)"""
    if not on("COMPETITORS") or not yt_header:
        return None
    import requests
    path = os.path.join(assets_dir, "competitors.json")
    db = _load(path, {})
    if not force and db.get("day", "") > (dt.date.today() - dt.timedelta(days=6)).isoformat():
        return None
    after = (dt.datetime.utcnow() - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = []
    for q in NICHE.get(bot, NICHE["horror"])[:3]:
        r = requests.get("https://www.googleapis.com/youtube/v3/search", headers=yt_header, timeout=30, params={
            "part": "id", "q": q, "type": "video", "order": "viewCount", "publishedAfter": after,
            "relevanceLanguage": "bn", "maxResults": 15})
        if r.ok:
            ids += [i["id"]["videoId"] for i in r.json().get("items", []) if i.get("id", {}).get("videoId")]
    ids = list(dict.fromkeys(ids))[:40]
    if not ids:
        return None
    r = requests.get("https://www.googleapis.com/youtube/v3/videos", headers=yt_header, timeout=30, params={
        "part": "snippet,contentDetails,statistics", "id": ",".join(ids)})
    vids = []
    for v in (r.json().get("items", []) if r.ok else []):
        sn, st = v.get("snippet", {}), v.get("statistics", {})
        d = _iso_dur(v.get("contentDetails", {}).get("duration"))
        if not d or d < 61:                                     # full videos only (the Shorts are another game)
            continue
        try:
            pub = dt.datetime.fromisoformat(sn["publishedAt"].replace("Z", "+00:00")) + dt.timedelta(hours=5, minutes=30)
        except Exception:
            pub = None
        vids.append({"title": sn.get("title", "")[:100], "views": int(st.get("viewCount", 0) or 0), "len_s": d,
                     "hour_ist": pub.hour if pub else None, "title_len": len(sn.get("title", "")),
                     "channel": sn.get("channelTitle", "")[:40]})
    vids.sort(key=lambda x: -x["views"])
    top = vids[:12]
    if len(top) < 4:
        return None
    words = {}
    for v in top:
        for w in set(_words(v["title"])):
            words[w] = words.get(w, 0) + 1
    rep = {"day": dt.date.today().isoformat(), "n": len(top),
           "median_len_min": round(stx.median(v["len_s"] for v in top) / 60, 1),
           "median_title_len": int(stx.median(v["title_len"] for v in top)),
           "hours_ist": sorted({v["hour_ist"] for v in top if v["hour_ist"] is not None}),
           "words": [w for w, c in sorted(words.items(), key=lambda x: -x[1]) if c >= 3][:8],
           "top": top[:6]}
    _save(path, rep)
    log(f"  competitors: {len(top)} most watched videos of our kind this week, median {rep['median_len_min']} min")
    return rep


# ------------------------------------------------------------------------------------------ 6. audience insights
def audience(assets_dir, yt_header, fb_token=None, log=print, force=False):
    """weekly: who watches (YouTube Analytics; Facebook page insights when allowed)"""
    if not on("AUDIENCE"):
        return None
    import requests
    path = os.path.join(assets_dir, "audience.json")
    db = _load(path, {})
    if not force and db.get("day", "") > (dt.date.today() - dt.timedelta(days=6)).isoformat():
        return None
    out = {"day": dt.date.today().isoformat(), "youtube": {}, "facebook": {}}
    end, start = dt.date.today().isoformat(), (dt.date.today() - dt.timedelta(days=28)).isoformat()

    def q(**kw):
        p = {"ids": "channel==MINE", "startDate": start, "endDate": end}
        p.update(kw)
        r = requests.get("https://youtubeanalytics.googleapis.com/v2/reports", headers=yt_header, timeout=30, params=p)
        return (r.json().get("rows") or []) if r.ok else []
    if yt_header:
        try:
            ag = q(dimensions="ageGroup,gender", metrics="viewerPercentage", sort="-viewerPercentage")
            out["youtube"]["age_gender"] = [[a, g, round(float(v), 1)] for a, g, v in ag[:6]]
            co = q(dimensions="country", metrics="views", sort="-views", maxResults=5)
            out["youtube"]["countries"] = [[c, int(v)] for c, v in co]
            de = q(dimensions="deviceType", metrics="views", sort="-views")
            out["youtube"]["devices"] = [[d, int(v)] for d, v in de]
            su = q(dimensions="subscribedStatus", metrics="views")
            out["youtube"]["subscribed"] = [[s, int(v)] for s, v in su]
        except Exception as e:
            log("  audience (YouTube):", str(e)[:80])
    if fb_token:
        try:
            r = requests.get("https://graph.facebook.com/v21.0/me/insights", timeout=30, params={
                "metric": "page_follows,page_impressions_unique", "period": "days_28", "access_token": fb_token})
            if r.ok:
                out["facebook"] = {m["name"]: (m.get("values") or [{}])[-1].get("value") for m in r.json().get("data", [])}
        except Exception as e:
            log("  audience (Facebook):", str(e)[:80])
    if out["youtube"] or out["facebook"]:
        _save(path, out)
        return out
    return None


# ------------------------------------------------------------------------------------------ 7. optimal length
def length_note(assets_dir):
    """from our own episode reports: the length range watched longest (>= 3 videos a range) -> (note, bn) or None"""
    db = _load(os.path.join(assets_dir, "episode_metrics.json"), {})
    rows = [(e.get("length_s"), (e.get("youtube") or {}).get("avg_s"))
            for e in db.values()]
    rows = [(float(a), float(b)) for a, b in rows if a and b]
    if len(rows) < 6:
        return None
    bins = {}
    for ln, ad in rows:
        k = int(ln // 180) * 3                                 # 3-minute ranges
        bins.setdefault(k, []).append(ad)
    good = [(stx.median(v), k, len(v)) for k, v in bins.items() if len(v) >= 3]
    if len(good) < 2:
        return None
    best = max(good)
    note = (f"Our videos of {best[1]}-{best[1] + 3} minutes are watched longest (median {best[0] / 60:.1f} min watched, "
            f"{best[2]} videos): aim the story's length there, and keep every minute moving.")
    bn = f"সবচেয়ে বেশি সময় দেখা হয় {best[1]}-{best[1] + 3} মিনিটের ভিডিও (গড়ে {best[0] / 60:.1f} মিনিট)"
    return note, bn


# ------------------------------------------------------------------------------------------ 8. idea board
def _gemini(prompt):
    import requests
    for key in [os.environ.get(k) for k in ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3")]:
        if not key:
            continue
        for model in ("gemini-2.5-flash", "gemini-2.0-flash"):
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                  params={"key": key}, timeout=90, json={
                                      "contents": [{"parts": [{"text": prompt}]}],
                                      "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9}})
                if r.ok:
                    return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            except Exception:
                continue
    return None


def idea_board(bot, assets_dir, log=print, ask=None):
    """daily: 5 video + 5 Shorts ideas of OUR OWN from what people search and what is watched this week"""
    if not on("IDEA_BOARD"):
        return None
    path = os.path.join(assets_dir, "idea_board.json")
    db = _load(path, {})
    today = dt.date.today().isoformat()
    if db.get("day") == today:
        return db
    kw = []
    for s in NICHE.get(bot, NICHE["horror"])[:2]:
        kw += keywords(s, assets_dir, log=log)[:8]
    comp = _load(os.path.join(assets_dir, "competitors.json"), {})
    what = "Bengali horror stories (fiction, for grown-ups)" if bot == "horror" else "Bengali family cartoon stories (all ages)"
    prompt = (f"You plan videos for a YouTube + Facebook channel of {what}. What people type in search this week: "
              f"{json.dumps(kw[:16], ensure_ascii=False)}. Words that repeat in this week's most watched titles of our kind: "
              f"{json.dumps(comp.get('words', []), ensure_ascii=False)}. Write 5 FULL VIDEO ideas and 5 SHORTS ideas "
              "that are entirely OUR OWN (never another video's story, names or lines; no real tragedy, no real person "
              "in a bad light, no 'true story' claim, no bait). Each: a Bengali title (under 60 letters), one line why "
              "people would watch, the search phrase it answers. JSON: {\"videos\": [{\"title\": \"\", \"why\": \"\", "
              "\"search\": \"\"}], \"shorts\": [...]}")
    res = (ask or _gemini)(prompt)
    if not isinstance(res, dict) or not res.get("videos"):
        return None
    board = {"day": today, "videos": res.get("videos", [])[:5], "shorts": res.get("shorts", [])[:5], "keywords": kw[:16]}
    _save(path, board)
    log(f"  idea board: {len(board['videos'])} video + {len(board['shorts'])} Shorts ideas")
    return board


# ------------------------------------------------------------------------------------------ the daily monitor
def daily(bot, history, assets_dir, yt_header=None, fb_token=None, log=print):
    """-> Bengali lines for the owner's daily report (or None); notes into brain.json engine_notes"""
    if not on():
        return None
    out, notes = [], []
    try:
        seo = _load(os.path.join(assets_dir, "seo_log.json"), [])
        recent = [r for r in seo if r.get("at", "") >= (dt.date.today() - dt.timedelta(days=1)).isoformat()]
        for r in recent[-2:]:
            out.append(f"🔍 SEO ({r['platform']}): '{r.get('title', '')[:32]}' {r['score']}/100"
                       + (f", থাম্বনেইল ক্লিক স্কোর {r['thumb_click']}/10" if r.get("thumb_click") is not None else "")
                       + (f", চেকলিস্ট {r['checklist_score']}% ({sum(1 for c in r.get('checklist') or [] if c[2])}/"
                          f"{len(r.get('checklist') or [])} পাস"
                          + ("; বাকি: " + ", ".join(c[0] for c in r['checklist'] if not c[2]) if any(not c[2] for c in r.get('checklist') or []) else "")
                          + ")" if r.get("checklist_score") is not None else ""))
    except Exception:
        pass
    try:
        c = competitors(bot, assets_dir, yt_header, log=log)
        if c:
            out.append(f"🎯 এই সপ্তাহের সবচেয়ে বেশি দেখা {c['n']}টা একই ধরনের ভিডিও: গড় দৈর্ঘ্য {c['median_len_min']} মিনিট, "
                       f"শিরোনাম ~{c['median_title_len']} অক্ষর" + (f", বারবার আসা শব্দ: {', '.join(c['words'][:5])}" if c['words'] else ""))
        c = c or _load(os.path.join(assets_dir, "competitors.json"), {})
        if c.get("n"):
            notes.append(f"This week the most watched videos of our kind run ~{c['median_len_min']} min with titles of "
                         f"~{c['median_title_len']} letters" + (f"; words viewers respond to: {', '.join(c['words'][:6])}"
                                                               if c.get("words") else "") + " (craft only - never their stories).")
    except Exception as e:
        log("  competitors skipped:", str(e)[:80])
    try:
        a = audience(assets_dir, yt_header, fb_token, log=log)
        a = a or _load(os.path.join(assets_dir, "audience.json"), {})
        ag = (a.get("youtube") or {}).get("age_gender") or []
        if ag:
            top = ag[0]
            notes.append(f"Our biggest YouTube audience: {top[1]} viewers aged {top[0].replace('age', '')} ({top[2]}%) - "
                         "write so they feel spoken to, without leaving the others out.")
            if a.get("day") == dt.date.today().isoformat():
                out.append(f"👥 দর্শক: সবচেয়ে বেশি {top[0].replace('age', '')} বছর ({'পুরুষ' if top[1] == 'male' else 'মহিলা'}) {top[2]}%"
                           + (f", দেশ: {', '.join(c_ for c_, _ in (a['youtube'].get('countries') or [])[:3])}"
                              if (a.get('youtube') or {}).get('countries') else ""))
    except Exception as e:
        log("  audience skipped:", str(e)[:80])
    try:
        if on("LENGTH_ENGINE"):
            ln = length_note(assets_dir)
            if ln:
                notes.append(ln[0])
                out.append("⏱️ " + ln[1])
    except Exception:
        pass
    try:
        b = idea_board(bot, assets_dir, log=log)
        if b and b.get("videos"):
            out.append("💡 আজকের ভিডিও আইডিয়া: " + " | ".join(v.get("title", "")[:40] for v in b["videos"][:3]))
            notes.append("Today's idea board (our own ideas from what people search): "
                         + "; ".join(f"'{v.get('title', '')}' ({v.get('search', '')})" for v in b["videos"][:3])
                         + " - use one only if it fits today's story kind.")
    except Exception as e:
        log("  idea board skipped:", str(e)[:80])
    try:
        bp = os.path.join(assets_dir, "brain.json")
        mem = _load(bp, {})
        mem["engine_notes"] = notes[:4]
        _save(bp, mem)
    except Exception:
        pass
    return out or None
