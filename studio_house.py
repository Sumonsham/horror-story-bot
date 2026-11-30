"""THE PRODUCTION HOUSE (owner, 30 Nov 2026: "a complete production house - director, assistant director, producer,
lyricist, art director ... every department"). Same file in both bots. Every department writes what it did into
assets/house_log.json; the PRODUCER reads it.

  producer      call_sheet()        one page a day: what is being made, what the departments fixed, what is stuck
  pitch room    pitch_room()        3 pitches for every new story; the best is chosen, the rest kept (pitch_bank)
  showrunner    season_rule()       a season plan each month (a big mystery told in 4 weekly steps)
  test audience audience_panel()    5 listeners (a child, a teenager, a mother, a grandfather, a genre fan) score it
  art director  (tvtoon/bot.py)     the colour script: warm start -> cold middle -> dark climax -> dawn
  costume       COSTUME_RULE        clothes for the time, the place and the occasion
  storyboard    storyboard()        one picture per scene on one page, to the owner before the video is made
  action        ACTION_RULE         chases, falls, struggles written as clear physical beats the animator acts
  music         leitmotifs()        every recurring character / ghost has its own short sound, every time
  lyricist      LYRIC_RULE          the cartoon's own rhymes (Fridays) - spoken in rhythm, not sung
  casting       cast_preload/_save  a recurring character keeps the same voice in every story (cartoon; the horror
                                    bot already had series_voice_memory)
  title         title_event()       the story's title in big letters when the narrator says it, the mood's colours
  credits       credits_clip()      5 seconds at the end: the house, the departments, CC0 sounds, "made with AI"
  archive       archive_page()      the website's searchable library of every story (horror site)
  marketing     teaser_text()       a "tonight at 8" post on the Telegram channel with the storyboard picture
  accountant    accountant()        the day's use of the free limits (voices, uploads, searches) - only counted
  legal         note_sound() +      every sound's licence in a ledger; weekly the videos' status on YouTube
                legal_check()       (a rejected / blocked video is reported at once)
  fan relations fans_rule()         once a month the narrator thanks the regular listeners (never a name)
  directors     directors_meeting() Sundays: each department sets ONE improvement rule from the week's numbers
  policy watch  policy_watch()      weekly: YouTube / Facebook monetisation and policy news (Google Search) ->
                                    the PRODUCER opens the sources itself and checks the facts -> only verified
                                    changes become rules for the writer and the policy officer; the owner is told
Switches (repo variables, =0 off): HOUSE (all), PITCH_ROOM, SHOWRUNNER, TEST_AUDIENCE, COLOR_SCRIPT, STORYBOARD,
LEITMOTIF, CREDITS, TITLE_CARD, ARCHIVE, MARKETING, ACCOUNTANT, LEGAL, FANS, DIRECTORS, POLICY_WATCH."""
import datetime as dt
import hashlib
import html
import json
import os
import re

import requests

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
LITE = ["gemini-flash-lite-latest", "gemini-flash-latest"]


def on(name):
    return os.environ.get("HOUSE") != "0" and os.environ.get(name) != "0" and os.environ.get("MOCK") != "1"


def _now():
    return dt.datetime.now(IST)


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


def ask(prompt, key=None, models=None, search=False, temp=0.3, log=print, raw=False):
    """Gemini: a JSON answer (or with search=True: (json, [source urls]) using Google Search grounding)"""
    key = key or os.environ.get("GEMINI_API_KEY")
    if not key or os.environ.get("MOCK") == "1":
        return (None, []) if search else None
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": temp}}
    if search:
        body["tools"] = [{"google_search": {}}]
    else:
        body["generationConfig"]["responseMimeType"] = "application/json"
    for m in (models or LITE):
        try:
            r = requests.post(f"{GEMINI_BASE}/models/{m}:generateContent", headers={"x-goog-api-key": key},
                              json=body, timeout=240)
            if not r.ok:
                continue
            cand = r.json()["candidates"][0]
            txt = "".join(p.get("text", "") for p in cand["content"]["parts"] if not p.get("thought"))
            srcs = [c.get("web", {}).get("uri") for c in (cand.get("groundingMetadata") or {}).get("groundingChunks") or []
                    if c.get("web", {}).get("uri")]
            m_ = re.search(r"[\{\[].*[\}\]]", txt, re.S)
            j = json.loads(m_.group(0)) if m_ else None
            if j is not None:
                return (j, srcs) if search else j
        except Exception as e:
            log("  production house:", str(e)[:80])
    return (None, []) if search else None


# ================================================================================ the house log + the PRODUCER
def house_log(assets_dir, dept, text):
    path = os.path.join(assets_dir, "house_log.json")
    d = _load(path, [])
    d = d if isinstance(d, list) else []
    d.append({"t": _now().isoformat(timespec="minutes"), "dept": dept, "text": str(text)[:240]})
    _save(path, d[-400:])


def call_sheet(assets_dir, title_bn, today_rows=()):
    """the producer's daily page (Bengali lines) from what every department logged in the last 24 hours"""
    if not on("PRODUCER"):
        return None
    d = _load(os.path.join(assets_dir, "house_log.json"), [])
    since = (_now() - dt.timedelta(hours=24)).isoformat(timespec="minutes")
    recent = [x for x in d if isinstance(x, dict) and x.get("t", "") >= since]
    lines = [f"🎬 প্রযোজকের কল-শিট - {title_bn}"]
    if today_rows:
        lines.append("আজ তৈরি হচ্ছে: " + " | ".join(today_rows))
    by = {}
    for x in recent:
        by.setdefault(x["dept"], []).append(x["text"])
    for dept, items in list(by.items())[:12]:
        lines.append(f"• {dept}: {items[-1][:140]}" + (f" (+{len(items) - 1})" if len(items) > 1 else ""))
    if len(lines) == 1 or (len(lines) == 2 and today_rows):
        lines.append("• গত ২৪ ঘণ্টায় কোনো বিভাগের বিশেষ খবর নেই - সব নিয়মমতো চলছে।")
    return lines


# ================================================================================================ pitch room
PITCH_ASK = """You are the PITCH ROOM of a {what} production house ({lang}). The brief for the next story:
{brief}
Write THREE different, original story pitches for it (each 2-3 English sentences: the hero, the place, the hook, the
twist). Then, as the producer and the story doctor together, choose the strongest for our audience (gripping from
the first minute, one clear spine, a fair twist, never seen on our channel before) and say why in one line.
Answer ONLY JSON: {{"pitches": ["...", "...", "..."], "best": 0/1/2, "why": "..."}}"""


def pitch_room(assets_dir, brief, what, lang_name, key=None, models=None, log=print):
    """-> the writer's rule with the chosen pitch ('' when off / no answer); the other two go to the pitch bank"""
    if not on("PITCH_ROOM"):
        return ""
    bank_p = os.path.join(assets_dir, "pitch_bank.json")
    bank = _load(bank_p, [])
    bank = bank if isinstance(bank, list) else []
    j = ask(PITCH_ASK.format(what=what, lang=lang_name, brief=str(brief)[:2500]), key, models, log=log)
    ps = [str(p).strip() for p in ((j or {}).get("pitches") or []) if str(p).strip()] if isinstance(j, dict) else []
    if len(ps) < 2:
        return ""
    try:
        best = max(0, min(len(ps) - 1, int(j.get("best") or 0)))
    except (TypeError, ValueError):
        best = 0
    for k, p in enumerate(ps):
        if k != best:
            bank.append({"pitch": p[:400], "day": _now().date().isoformat(), "used": False, "what": what})
    _save(bank_p, bank[-60:])
    house_log(assets_dir, "পিচ-রুম", f"৩টে প্রস্তাব থেকে বাছা হলো: {ps[best][:100]}")
    log(f"  pitch room: chose pitch {best + 1} of {len(ps)} - {str(j.get('why', ''))[:100]}")
    return ("\nTHE PITCH ROOM CHOSE THIS STORY (build exactly this, in your own scenes and words): " + ps[best][:500] + "\n")


# ================================================================================================ showrunner
def season_rule(assets_dir, what, lang_name, key=None, models=None, log=print):
    """a season plan each month; the writer gets this week's step (only for stories of our own world)"""
    if not on("SHOWRUNNER"):
        return ""
    path = os.path.join(assets_dir, "season_plan.json")
    sp = _load(path, {})
    month = _now().strftime("%Y-%m")
    if sp.get("month") != month:
        j = ask(f"You are the SHOWRUNNER of a {what} channel ({lang_name}). Plan this month's SEASON: ONE big mystery "
                "(or, for a family cartoon, one warm big theme) told across the month in 4 weekly steps - each week one "
                "new clue or turn, the last week the reveal. It runs IN THE BACKGROUND of our normal stories (one short "
                "mention per story, never taking over). Answer ONLY JSON: {\"title\": \"season name\", \"steps\": "
                "[\"week 1 ...\", \"week 2 ...\", \"week 3 ...\", \"week 4 (the reveal) ...\"]}", key, models, log=log)
        if isinstance(j, dict) and len(j.get("steps") or []) >= 4:
            sp = {"month": month, "title": str(j.get("title", ""))[:80], "steps": [str(x)[:300] for x in j["steps"][:4]]}
            _save(path, sp)
            house_log(assets_dir, "শো-রানার", f"এই মাসের সিজন: {sp['title']}")
    if sp.get("month") != month:
        return ""
    wk = min(3, (_now().day - 1) // 7)
    return (f"\nTHIS MONTH'S SEASON ('{sp.get('title')}', week {wk + 1} of 4): {sp['steps'][wk]} - weave in ONE short, "
            "natural mention of it (a rumour, an object, a remark), never letting it take over this story.\n")


# =============================================================================================== test audience
PANEL_ASK = """FIVE test listeners hear this {what} ({lang}) before it is published: a 9-year-old child, a 16-year-old,
a busy mother, a grandfather, and a die-hard fan of the genre. Story, line by line ('scene.line speaker: text'):
{rows}
Each scores 1-10 how gripped they were and names the line id where they got bored or confused (or ''). Then give
better versions (same speaker, same plot, max 30 words, {lang}) for at most 8 of the lines they named.
Answer ONLY JSON: {{"scores": {{"child": n, "teen": n, "mother": n, "grandfather": n, "fan": n}},
"bored_at": {{"child": "id", ...}}, "fixes": [{{"id": "scene.line", "replace": "..."}}]}}"""


def audience_panel(story, what, lang_name, assets_dir, key=None, models=None, log=print, skip=()):
    """scores + mends the lines where the test audience got bored; returns the average score or None"""
    if not on("TEST_AUDIENCE") or not isinstance(story, dict):
        return None
    rows, idx = [], {}
    for i, sc in enumerate(story.get("scenes") or []):
        for j, ln in enumerate(sc.get("lines") or []):
            t = str(ln.get("text", "")).strip()
            if t:
                rows.append(f"{i}.{j} {ln.get('speaker', 'narrator')}: {t[:200]}")
                idx[f"{i}.{j}"] = (i, j)
    j = ask(PANEL_ASK.format(what=what, lang=lang_name, rows="\n".join(rows)[:60000]), key, models, log=log)
    if not isinstance(j, dict) or not isinstance(j.get("scores"), dict):
        return None
    sc_ = {k: float(v) for k, v in j["scores"].items() if isinstance(v, (int, float))}
    avg = round(sum(sc_.values()) / max(1, len(sc_)), 1)
    n = 0
    if min(sc_.values() or [10]) < 7:
        for fx in (j.get("fixes") or [])[:8]:
            if isinstance(fx, dict) and fx.get("id") in idx and 2 <= len(str(fx.get("replace", "")).split()) <= 34:
                i, k = idx[fx["id"]]
                if (i, k) in skip:
                    continue
                ln = story["scenes"][i]["lines"][k]
                ln["text"] = str(fx["replace"]).strip()
                for key_ in ("en", "voice_text"):
                    ln.pop(key_, None)
                n += 1
    house_log(assets_dir, "দর্শক-প্যানেল", f"গড় {avg}/১০ " + ", ".join(f"{k} {v:g}" for k, v in sc_.items())
              + (f"; {n}টা একঘেয়ে লাইন বদলানো হলো" if n else ""))
    log(f"  test audience: {sc_} (avg {avg}) - {n} line(s) mended")
    return avg


# ======================================================================================= costume / action / lyric
COSTUME_RULE = ("\nCOSTUME DESIGNER: in every character's look write the clothes this person would really wear for "
                "THIS story's time, place, season and occasion (a wedding, a puja, a funeral, an old zamindar era, a "
                "city office, school uniform...) - colours and one detail - and change them when the occasion "
                "changes.\n")
ACTION_RULE = ("\nACTION DIRECTOR: every physical action is written as a clear, simple beat the animator can act, "
               "with these plain verbs: walks in, runs, runs away, chases, stops, steps back, falls, gets up, sits "
               "down, stands up, jumps, turns away, looks back, grabs, points, holds up the lantern, covers the nose, "
               "kneels, bows, hugs, pushes. One action per beat, in order; never 'a fight happens' - say who does "
               "what.\n")
LYRIC_RULE = ("\nLYRICIST (Fridays): the story ends with OUR OWN short rhyme - 4 lines, said in rhythm by the hero "
              "(a spoken rhyme, not a song), simple, catchy and about this story's lesson.\n")


# ====================================================== mixed-script text (the Bengali font has no Latin letters)
def _fonts(font_path, size):
    from PIL import ImageFont
    import glob
    try:
        bn = ImageFont.truetype(font_path, size)
    except Exception:
        bn = ImageFont.load_default()
    lat_p = next(iter(glob.glob("/usr/share/fonts/**/DejaVuSans-Bold.ttf", recursive=True)
                      + glob.glob("/usr/share/fonts/**/DejaVuSans.ttf", recursive=True)
                      + glob.glob("/usr/share/fonts/**/LiberationSans-Bold.ttf", recursive=True)), None)
    try:
        lat = ImageFont.truetype(lat_p, int(size * 0.92)) if lat_p else bn
    except Exception:
        lat = bn
    return bn, lat


def _runs(text):
    text = re.sub(r"[\U0001F000-\U0001FFFF\u2600-\u27BF\uFE0F]", "", str(text)).strip()   # (no emoji)
    return [(m.group(0), bool(re.match(r"[\u0980-\u09FF]", m.group(0)))) for m in
            re.finditer(r"[\u0980-\u09FF\s।,]+|[^\u0980-\u09FF]+", text)]


def mixed_width(d, text, fonts):
    return sum(d.textlength(t, font=fonts[0] if bn else fonts[1]) for t, bn in _runs(text))


def mixed_text(d, xy, text, fonts, fill):
    x, y = xy
    for t, bn in _runs(text):
        f = fonts[0] if bn else fonts[1]
        d.text((x, y), t, font=f, fill=fill)
        x += d.textlength(t, font=f)


# ================================================================================================= storyboard
def storyboard(stills, out_png, title, font_path=None):
    """one page of all the scene pictures (numbered) -> out_png or None"""
    if not on("STORYBOARD") or not stills:
        return None
    from PIL import Image, ImageDraw, ImageFont
    ims = [p for p in stills if p and os.path.exists(p)][:24]
    if not ims:
        return None
    cols = 4
    tw, th = 320, 180
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 10) + 10, rows * (th + 34) + 70), (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    f, fs = _fonts(font_path, 30), _fonts(font_path, 20)
    mixed_text(d, (14, 16), str(title)[:60], f, (255, 210, 90))
    for k, p in enumerate(ims):
        im = Image.open(p).convert("RGB")
        im.thumbnail((tw, th))
        x, y = 10 + (k % cols) * (tw + 10), 64 + (k // cols) * (th + 34)
        sheet.paste(im, (x, y))
        mixed_text(d, (x + 4, y + th + 4), f"দৃশ্য {k + 1}".translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")), fs,
                   (230, 230, 230))
    sheet.save(out_png, quality=88)
    return out_png


# ============================================================================================= music: leitmotifs
MOTIFS = ["soft eerie music box melody", "low cello drone", "distant temple bell", "eerie flute melody",
          "slow harmonium chord", "dark sitar drone", "glass wind chimes", "soft ghostly choir", "low tanpura drone",
          "single piano note reverb", "bansuri flute soft", "gentle santoor melody"]


def leitmotifs(story, assets_dir, narrator_words=("narrator", "storyteller"), mood="horror"):
    """every RECURRING character (seen in 2+ stories) gets its own short sound the first time it speaks in a story"""
    if not on("LEITMOTIF") or not isinstance(story, dict):
        return 0
    path = os.path.join(assets_dir, "leitmotifs.json")
    reg = _load(path, {})
    reg = reg if isinstance(reg, dict) else {}
    seen, n = set(), 0
    names = []
    for sc in story.get("scenes") or []:
        for ln in sc.get("lines") or []:
            sp = str(ln.get("speaker", "")).strip()
            if not sp or sp.lower().startswith(narrator_words):
                continue
            k = sp.lower()
            if k not in names:
                names.append(k)
            if k in seen:
                continue
            seen.add(k)
            e = reg.get(k)
            if e and e.get("stories", 0) >= 1:            # (seen in an earlier story: a recurring character)
                snd = (f"motif:{k}|{mood}" if os.environ.get("COMPOSER") != "0" else e["motif"])   # (our own tune)
                sfx = [x for x in (ln.get("sfx") or []) if isinstance(x, dict)]
                if not any(str(x.get("sound", "")).split("|")[0] == snd.split("|")[0] for x in sfx):
                    ln["sfx"] = sfx + [{"sound": snd, "when": "before"}]
                    n += 1
    for k in names:
        e = reg.get(k) or {"motif": MOTIFS[int(hashlib.md5(k.encode()).hexdigest()[:4], 16) % len(MOTIFS)], "stories": 0}
        e["stories"] = int(e.get("stories", 0)) + 1
        reg[k] = e
    _save(path, dict(list(reg.items())[-400:]))
    if n:
        house_log(assets_dir, "সংগীত পরিচালক", f"{n} জন ফিরে আসা চরিত্রের নিজের সুর বাজল")
    return n


# ================================================================================ casting (the cartoon bot)
def cast_preload(assets_dir, cast_chars, gemini_map, taken, female_voices):
    """a recurring character keeps the voice it had before (if it is still free and the right gender)"""
    if not on("CASTING"):
        return
    reg = _load(os.path.join(assets_dir, "voice_registry.json"), {})
    for c in cast_chars:
        k = str(c.get("name", "")).lower().strip()
        v = reg.get(k) if isinstance(reg, dict) else None
        if not v or v in taken:
            continue
        if (v in female_voices) != str(c.get("gender", "")).startswith("f"):
            continue
        gemini_map[k] = v
        taken.add(v)


def cast_save(assets_dir, gemini_map):
    if not on("CASTING"):
        return
    path = os.path.join(assets_dir, "voice_registry.json")
    reg = _load(path, {})
    reg = reg if isinstance(reg, dict) else {}
    for k, v in (gemini_map or {}).items():
        reg.setdefault(k, v)
    _save(path, dict(list(reg.items())[-500:]))


# ====================================================================================== title + credits
def _ass_t(t):
    t = max(0.0, float(t))
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def title_event(ass_path, title, segs, font_family, mood="horror"):
    """adds the story's title in big letters to the subtitles file, when the narrator says it"""
    if not on("TITLE_CARD") or not title or not os.path.exists(ass_path):
        return False
    name = re.sub(r"\s*\|.*$", "", str(title)).strip()[:48]
    key = re.sub(r"[^\wঀ-৿]", "", name)[:10]
    t0 = next((s[0] for s in segs if key and key in re.sub(r"[^\wঀ-৿]", "", str(s[3]))), None)
    if t0 is None:
        return False
    col = {"horror": r"\c&H2A2AE8&\3c&H000000&", "cartoon": r"\c&H35C8FF&\3c&H5A2A00&"}.get(mood, r"\c&HFFFFFF&")
    ev = (f"Dialogue: 5,{_ass_t(t0 + 0.2)},{_ass_t(t0 + 4.6)},Default,,0,0,0,,"
          f"{{\\an5\\fn{font_family}\\fs92\\bord5\\shad3{col}\\fad(700,700)\\t(0,4400,\\fscx108\\fscy108)}}{name}\n")
    with open(ass_path, "a", encoding="utf-8") as f:
        f.write(ev)
    return True


def credits_lines(kind, sounds_n=0):
    house = os.environ.get("PRODUCTION_NAME") or "SKS Production"          # (the owner's name for the studio, 30 Nov 2026)
    return [f"🎬 {house}", "গল্প: লেখক-দল · পিচ-রুম · গল্পের ডাক্তার", "দর্শক-প্যানেল · সম্পাদক · ধারাবাহিকতা",
            "গলা: Gemini · ছবি ও অ্যানিমেশন: নিজস্ব ভেক্টর স্টুডিও",
            f"শব্দ: freesound.org (CC0){' · ' + str(sounds_n) + 'টি' if sounds_n else ''}",
            "এই ভিডিও AI-এর সাহায্যে তৈরি"]


def credits_clip(out_mp4, out_wav, W, H, fps, sr, font_path, lines, sec=5.0):
    """a 5-second end card (dark, the lines rising) + its silent audio, encoded like the story's clips"""
    if not on("CREDITS"):
        return False
    import subprocess
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from scipy.io import wavfile
    im = Image.new("RGB", (W, H), (52, 40, 78))           # (not black: the quality gate rejects 4 s of black)
    d = ImageDraw.Draw(im)
    big, small = _fonts(font_path, int(H * 0.07)), _fonts(font_path, int(H * 0.042))
    y = H * 0.2
    for k, ln in enumerate(lines):
        f = big if k == 0 else small
        w = mixed_width(d, ln, f)
        mixed_text(d, ((W - w) / 2, y), ln, f, (255, 205, 90) if k == 0 else (225, 225, 225))
        y += (H * 0.11) if k == 0 else (H * 0.075)
    png = out_mp4.replace(".mp4", ".png")
    im.save(png)
    wavfile.write(out_wav, sr, np.zeros(int(sr * sec), dtype=np.int16))
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(fps), "-i", png, "-i", out_wav,
                        "-t", f"{sec:.2f}", "-vf", f"scale={W}:{H},format=yuv420p", "-r", str(fps),
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "160k",
                        "-ar", str(sr), "-ac", "2", out_mp4], capture_output=True)
    return r.returncode == 0 and os.path.exists(out_mp4)


# ================================================================================================== archive
def archive_page(history, docs_dir, title_bn, kinds=None):
    """docs/library.html: every story, searchable (title, kind, date, links)"""
    if not on("ARCHIVE") or not os.path.isdir(docs_dir):
        return False
    rows = []
    for h in reversed(history):
        if h.get("kind") or not (h.get("youtube") or h.get("facebook")) or not h.get("title"):
            continue
        k = (kinds or {}).get(h.get("category"), {}).get("bn", "") if kinds else ""
        yt = f"https://youtu.be/{h['youtube']}" if h.get("youtube") else ""
        fb = f"https://www.facebook.com/watch/?v={h['facebook']}" if h.get("facebook") else ""
        rows.append({"t": re.sub(r"\s*\|.*$", "", str(h["title"]))[:100], "k": k, "d": str(h.get("date", ""))[:10],
                     "yt": yt, "fb": fb, "town": "কুয়াশাপুর" if (h.get("fresh") or {}).get("universe") else ""})
    data = json.dumps(rows[:2000], ensure_ascii=False).replace("</", "<\\/")
    page = f"""<!doctype html><html lang="bn"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title_bn)} - গল্পের লাইব্রেরি</title>
<style>:root{{--bg:#111;--fg:#eee;--mut:#999;--acc:#ffcf4a}}@media (prefers-color-scheme:light){{:root{{--bg:#fafafa;--fg:#111;--mut:#555;--acc:#a8323e}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font-family:'Noto Sans Bengali',system-ui,sans-serif}}main{{max-width:900px;margin:auto;padding:16px}}
h1{{color:var(--acc);font-size:1.6rem}}input{{width:100%;padding:12px;font-size:1rem;border-radius:10px;border:1px solid var(--mut);background:transparent;color:var(--fg);box-sizing:border-box}}
li{{list-style:none;padding:10px 0;border-bottom:1px solid #8883}}small{{color:var(--mut)}}a{{color:var(--acc);margin-right:12px}}ul{{padding:0}}</style></head>
<body><main><h1>📚 {html.escape(title_bn)} - গল্পের লাইব্রেরি</h1><p><small>সব গল্প এক জায়গায় - নাম, ধরন বা "কুয়াশাপুর" লিখে খুঁজুন।</small></p>
<input id="q" placeholder="খুঁজুন..." oninput="draw()"><p><small id="n"></small></p><ul id="l"></ul></main>
<script>const R={data};function e(s){{return String(s).replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]))}}
function draw(){{const q=document.getElementById('q').value.trim().toLowerCase();const r=R.filter(x=>!q||(x.t+' '+x.k+' '+x.town+' '+x.d).toLowerCase().includes(q));
document.getElementById('n').textContent=r.length+'টি গল্প';document.getElementById('l').innerHTML=r.slice(0,400).map(x=>'<li><b>'+e(x.t)+'</b><br><small>'+e(x.d)+' · '+e(x.k)+(x.town?' · '+e(x.town):'')+'</small><br>'+(x.yt?'<a href="'+e(x.yt)+'">YouTube</a>':'')+(x.fb?'<a href="'+e(x.fb)+'">Facebook</a>':'')+'</li>').join('')}}draw()</script></body></html>"""
    with open(os.path.join(docs_dir, "library.html"), "w", encoding="utf-8") as f:
        f.write(page)
    return True


# ================================================================================================= marketing
def teaser_text(title, when_bn, hook=""):
    if not on("MARKETING"):
        return None
    name = re.sub(r"\s*\|.*$", "", str(title)).strip()[:60]
    return f"🕯️ {when_bn}: «{name}»" + (f"\n{str(hook)[:160]}" if hook else "") + "\nদেখা হবে চ্যানেলে।"


# ================================================================================================ accountant
def accountant(assets_dir, history, tts_usage_path, title_bn):
    """the free limits used today - only COUNTED (no key or limit logic is touched)"""
    if not on("ACCOUNTANT"):
        return None
    u = _load(tts_usage_path, {}) if tts_usage_path else {}
    today = _now().date().isoformat()
    ups = sum(1 for h in history if str(h.get("date", ""))[:10] == today and h.get("youtube"))
    shorts = sum(1 for h in history if str(h.get("date", ""))[:10] == today and h.get("yt_short"))
    yt_units = ups * 1600 + shorts * 1600
    lines = [f"🧾 হিসাবরক্ষক ({title_bn}): আজ YouTube-এ {ups}টা ভিডিও + {shorts}টা Short "
             f"(প্রায় {yt_units:,} / ১০,০০০ ইউনিট)"]
    if isinstance(u, dict) and u.get("used") is not None:
        lines.append(f"   গলা: আজকের দিনে {u.get('used')}টা অনুরোধ খরচ হয়েছে (Google-এর দিন শুরু হয় দুপুর ১:৩০-এ)")
    return lines


# ===================================================================================================== legal
SOUNDS_USED = []


def note_sound(fs_id, name):
    if fs_id not in [s[0] for s in SOUNDS_USED]:
        SOUNDS_USED.append((fs_id, str(name)[:60]))


def legal_save(assets_dir, video_id):
    """the licences of this video's sounds (all freesound CC0) in assets/licenses.json"""
    if not on("LEGAL") or not SOUNDS_USED:
        return
    path = os.path.join(assets_dir, "licenses.json")
    d = _load(path, {})
    d = d if isinstance(d, dict) else {}
    d[str(video_id or _now().isoformat(timespec="minutes"))] = [
        {"freesound": i, "name": n, "license": "CC0 1.0", "url": f"https://freesound.org/s/{i}/"} for i, n in SOUNDS_USED]
    _save(path, dict(list(d.items())[-300:]))


def legal_check(history, assets_dir, yt_header, log=print):
    """weekly (Monday): the status of our last videos on YouTube - a rejected / blocked / deleted one is reported"""
    if not on("LEGAL") or not yt_header or _now().weekday() != 0:
        return None
    path = os.path.join(assets_dir, "legal_check.json")
    d = _load(path, {})
    if d.get("day") == _now().date().isoformat():
        return None
    ids = [h["youtube"] for h in history[-40:] if h.get("youtube")][-40:]
    bad = []
    try:
        r = requests.get("https://www.googleapis.com/youtube/v3/videos", headers=yt_header, timeout=30,
                         params={"part": "status,contentDetails", "id": ",".join(ids)})
        found = {}
        for it in (r.json().get("items") or []) if r.ok else []:
            st = it.get("status") or {}
            found[it["id"]] = 1
            rr = (it.get("contentDetails") or {}).get("regionRestriction") or {}
            if st.get("uploadStatus") in ("rejected", "failed", "deleted") or rr.get("blocked"):
                bad.append(f"{it['id']}: {st.get('rejectionReason') or st.get('uploadStatus') or 'blocked in some countries'}")
        if r.ok:
            bad += [f"{v}: আর পাওয়া যাচ্ছে না (মুছে গেছে?)" for v in ids if v not in found]
    except Exception as e:
        log("  legal check:", str(e)[:80])
        return None
    _save(path, {"day": _now().date().isoformat(), "bad": bad})
    house_log(assets_dir, "আইন-বিভাগ", f"{len(ids)}টা ভিডিওর অবস্থা দেখা হলো - {len(bad)}টায় সমস্যা")
    return ([f"⚖️ আইন-বিভাগ: {len(bad)}টা ভিডিওতে সমস্যা - " + "; ".join(bad[:4])] if bad else None)


# =================================================================================================== fans
def fans_rule(assets_dir):
    """the first story of a month: the narrator thanks the regular listeners (no names)"""
    if not on("FANS"):
        return ""
    path = os.path.join(assets_dir, "fans.json")
    d = _load(path, {})
    month = _now().strftime("%Y-%m")
    if d.get("thanked") == month:
        return ""
    d["thanked"] = month
    _save(path, d)
    reg = int(d.get("regulars") or 0)
    return ("\nFAN RELATIONS (once a month): near the end, the narrator thanks, in ONE warm line, the regular listeners "
            "who come back every day" + (f" (we have about {reg} of them)" if reg >= 5 else "") + " - never a name.\n")


def fans_count(assets_dir, author_ids):
    """how many commenters came back (hashed channel ids, kept 60 days)"""
    path = os.path.join(assets_dir, "fans.json")
    d = _load(path, {})
    seen = d.get("seen") or {}
    today = _now().date().isoformat()
    for a in author_ids:
        hsh = hashlib.sha256(str(a).encode()).hexdigest()[:16]
        days = set(seen.get(hsh) or [])
        days.add(today)
        seen[hsh] = sorted(days)[-30:]
    old = (_now() - dt.timedelta(days=60)).date().isoformat()
    seen = {k: v for k, v in seen.items() if v and v[-1] >= old}
    d["seen"] = seen
    d["regulars"] = sum(1 for v in seen.values() if len(v) >= 2)
    _save(path, d)
    return d["regulars"]


# ======================================================================================== directors' meeting
DEPTS = ["writer", "editor", "art", "sound", "voice", "thumbnail"]


def directors_meeting(assets_dir, history, what, key=None, models=None, log=print):
    """Sundays: each department sets ONE improvement rule for next week from the week's facts"""
    if not on("DIRECTORS") or _now().weekday() != 6:
        return None
    path = os.path.join(assets_dir, "house_rules.json")
    d = _load(path, {})
    if d.get("day") == _now().date().isoformat():
        return None
    logs = _load(os.path.join(assets_dir, "house_log.json"), [])
    week = (_now() - dt.timedelta(days=7)).isoformat(timespec="minutes")
    facts = [f"{x['dept']}: {x['text']}" for x in logs if isinstance(x, dict) and x.get("t", "") >= week][-80:]
    vids = [{"title": str(h.get("title", ""))[:60], "views": (h.get("stats") or {}).get("views"),
             "pct": (h.get("stats") or {}).get("yt_avg_pct")} for h in history[-14:] if h.get("youtube")]
    j = ask(f"The weekly DIRECTORS' MEETING of a {what} production house. This week's department notes:\n"
            + "\n".join(facts) + "\nThe week's videos: " + json.dumps(vids, ensure_ascii=False)
            + f"\nEach department ({', '.join(DEPTS)}) sets ONE concrete improvement rule for next week (imperative "
            "English, checkable, based on these facts). Answer ONLY JSON: {\"rules\": {\"writer\": \"...\", ...}, "
            "\"summary_bn\": \"2-3 Bengali sentences for the owner\"}", key, models, log=log)
    if not isinstance(j, dict) or not isinstance(j.get("rules"), dict):
        return None
    d = {"day": _now().date().isoformat(), "rules": {k: str(v)[:220] for k, v in j["rules"].items() if k in DEPTS},
         "summary_bn": str(j.get("summary_bn", ""))[:400]}
    _save(path, d)
    return ["🪑 পরিচালক-সভা (এই সপ্তাহ): " + d["summary_bn"]] + [f"• {k}: {v[:120]}" for k, v in d["rules"].items()]


def house_rules_text(assets_dir):
    d = _load(os.path.join(assets_dir, "house_rules.json"), {})
    rr = d.get("rules") or {}
    if not rr or not on("DIRECTORS"):
        return ""
    return ("\nTHIS WEEK'S RULES FROM THE DIRECTORS' MEETING: "
            + " ".join(f"[{k}] {v}" for k, v in rr.items() if k in ("writer", "editor", "voice")) + "\n")


# ============================================================================== policy watch (+ the producer)
OFFICIAL = ("support.google.com", "blog.youtube", "youtube.com", "youtube.googleblog.com", "transparency.meta.com",
            "facebook.com", "about.fb.com", "www.facebook.com", "creators.facebook.com", "meta.com")
WATCH_ASK = """Search for the LATEST official changes (last 90 days, today is {today}) to: the YouTube Partner Programme
and its monetisation policies (inauthentic / repetitive / mass-produced content, AI-generated or altered content
disclosure, made-for-kids rules, advertiser-friendly guidelines) and Facebook / Meta content monetisation (unoriginal
content, AI labels, engagement bait, Reels payouts). For each REAL change that matters to an automated {what}
channel, give the official source page. Answer ONLY JSON: {{"changes": [{{"what": "the change in one English
sentence", "date": "when (if stated)", "source": "official URL", "quote": "a short exact phrase from that page",
"rule": "what our bot must do differently - one imperative English sentence"}}]}} ([] if nothing new)."""
VERIFY_ASK = """You are the PRODUCER. A department reports this policy change:
{claim}
Here is the text of the source page it gave (opened by us):
{page}
Does the page REALLY say this (not older, not a different rule)? Answer ONLY JSON: {{"true": true/false, "why": "one
English line", "bn": "one Bengali sentence for the owner describing the verified change"}}"""


def _page_text(url):
    r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"}, allow_redirects=True)
    if not r.ok:
        return "", r.url
    t = re.sub(r"(?s)<(script|style)[^>]*>.*?</\1>", " ", r.text)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return re.sub(r"\s+", " ", t)[:30000], r.url


def policy_watch(assets_dir, what, key=None, models=None, log=print, force=False):
    """weekly (Tuesday): the policy watcher finds changes; the producer verifies each one on its official page;
    verified changes become rules (assets/policy_rules.json). Bengali lines for the owner, or None."""
    if not on("POLICY_WATCH") or (not force and _now().weekday() != 1):
        return None
    path = os.path.join(assets_dir, "policy_rules.json")
    d = _load(path, {})
    d = d if isinstance(d, dict) else {}
    if not force and d.get("day") == _now().date().isoformat():
        return None
    j, srcs = ask(WATCH_ASK.format(today=_now().date().isoformat(), what=what), key, models, search=True, log=log)
    d["day"] = _now().date().isoformat()
    changes = [c for c in ((j or {}).get("changes") or []) if isinstance(c, dict)] if isinstance(j, dict) else []
    out, rejected = [], 0
    have = {r_.get("rule") for r_ in d.get("rules") or []}
    for c in changes[:6]:
        url = str(c.get("source") or "")
        try:
            page, real = _page_text(url) if url.startswith("http") else ("", url)
        except Exception:
            page, real = "", url
        host = re.sub(r"^https?://([^/]+).*$", r"\1", str(real)).lower()
        official = any(host == o or host.endswith("." + o) for o in OFFICIAL)
        quote_ok = bool(c.get("quote")) and str(c["quote"]).lower()[:40] in page.lower()
        ok = False
        bn = ""
        if official and page:
            v = ask(VERIFY_ASK.format(claim=json.dumps(c, ensure_ascii=False), page=page[:20000]), key, models, log=log)
            ok = isinstance(v, dict) and v.get("true") is True and (quote_ok or len(page) > 2000)
            bn = str((v or {}).get("bn", "")) if isinstance(v, dict) else ""
        if ok and c.get("rule") and c["rule"] not in have:
            d.setdefault("rules", []).append({"rule": str(c["rule"])[:240], "what": str(c.get("what", ""))[:240],
                                              "source": real, "day": d["day"]})
            out.append(f"✅ {bn or c.get('what', '')} (সূত্র: {real})")
        elif not ok:
            rejected += 1
    d["rules"] = (d.get("rules") or [])[-20:]
    _save(path, d)
    house_log(assets_dir, "নীতি-পাহারাদার", f"{len(changes)}টা খবর, প্রযোজক যাচাই করে {len(out)}টা মানল, {rejected}টা বাদ দিল")
    if not out:
        log(f"  policy watch: {len(changes)} report(s), none verified as new")
        return None
    return (["👮 নীতি-পাহারাদার: YouTube / Facebook-এর নিয়মে নতুন বদল - প্রযোজক সরকারি পাতা খুলে মিলিয়ে দেখেছে:"]
            + out + [f"(যাচাই না হওয়ায় বাদ: {rejected}টা খবর)" if rejected else "",
                     "এই নিয়মগুলো এখন থেকে লেখক আর নীতি-অফিসার মানবে।"])


def policy_rules_text(assets_dir):
    d = _load(os.path.join(assets_dir, "policy_rules.json"), {})
    rr = [r_["rule"] for r_ in (d.get("rules") or [])[-8:]] if isinstance(d, dict) else []
    if not rr or os.environ.get("POLICY_WATCH") == "0":
        return ""
    return "\nVERIFIED PLATFORM POLICY RULES (checked on the official pages - obey them): " + " ".join(
        f"({k + 1}) {r_}" for k, r_ in enumerate(rr)) + "\n"
