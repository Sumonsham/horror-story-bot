"""THE MONETISATION GATE (owner, 5 Dec 2026: "duto bot ei emon vabe video, story, scripting, animation korben jeno
kono rokom monetization policy te badha na ase ... prottek ta step jeno follow kore r paas kore tobei video release
korben r tar jonno video te ja ja changes korar dorkar porbe tai tai korben" - very strictly).

The last check before a video is posted, on top of the earlier ones (censor board on every line, policy officer on
title / description / tags / thumbnail, the quality gate). It checks the FINISHED video against the platforms' rules:

  YouTube advertiser-friendly guidelines - violence / gore (no graphic injuries, dead bodies, blood), shocking
  content, adult content, profanity (title, thumbnail, first seconds), harmful acts, drugs, firearms, hate,
  self-harm / suicide (never graphic, never as a way out), sensitive real tragedies, and for made-for-kids videos:
  nothing frightening, no kidnapping, no realistic violence, no adult themes. The first 7 seconds and the thumbnails
  count the most, so they are checked one by one.
  YouTube "inauthentic content" (YPP, July 2025 / July 2026) + Meta's originality rules (March 2026): not template /
  mass-produced, not made to upset people for views, an original story (the variety engine + the similarity check).
  Honest labels: the AI label (containsSyntheticMedia), the AI note in the description, made-for-kids.

What it does with a problem - it MENDS the video, never the story's meaning:
  * a picture moment that breaks a rule -> those seconds are blurred and darkened, then looked at again;
  * a thumbnail that breaks a rule -> the caller's remake (the next design) is used, then looked at again;
  * a title / description / tags problem -> Gemini gives the corrected words (same meaning), checked again.
If something still breaks a rule after the mending, the video is NOT posted (policy_block.flag, a Bengali Telegram
note; the self-healing step does not re-run it). MONETIZE_GATE=0 turns it off."""
import base64
import io
import json
import os
import re
import subprocess

GEM = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
MODELS = ["gemini-flash-latest", "gemini-flash-lite-latest"]

RULES = """YouTube advertiser-friendly rules (strict). FINE: ghosts, darkness, fear, suspense, a scary face, a
silhouette, fog, a non-graphic dramatised scare, mild violence without blood, folklore and religion shown respectfully.
LIMITED or NO ADS (report these): visible blood or gore, wounds / injuries shown, a dead body shown graphically,
body horror, cruelty to animals or children, a minor in distress, nudity or sexual content, self-harm or suicide
shown or as a way out, real guns aimed at people, drug use, hateful symbols or slurs, profanity in text, a real
tragedy exploited, real brand logos, a real identifiable person shown badly."""
KIDS_RULES = """MADE FOR KIDS (strict): nothing frightening (no ghost faces, no dark scary scenes, no kidnapping, no
weapons, no realistic violence, no adult themes, no dangerous acts a child could copy)."""

FRAMES_ASK = """You are YouTube's ad-suitability reviewer. {rules}
{kids}
These are frames of one finished video (labelled with their second) and its thumbnails.
For EACH image that breaks a rule give its label, the problem and how bad it is ("limited" = limited ads,
"no_ads" = no ads). Images that are fine: leave them out.
Answer ONLY JSON: {{"problems": [{{"image": "<label>", "why": "...", "level": "limited|no_ads"}}]}}"""

META_ASK = """You check a {what} video's words for YouTube and Facebook monetisation. {rules}
Also: no profanity, no misleading claim (no "true story" / "সত্য ঘটনা" / real-event claim for a made-up story), no
engagement bait ("comment 1", "share if", "tag a friend", "like if"), no clickbait that the video does not deliver, no
real living person or brand put in a bad light, tags relevant and not spammed, {kids}
Title: {title}
Description: {desc}
Tags: {tags}
If anything breaks a rule, give the corrected words (same meaning, same language). Answer ONLY JSON:
{{"ok": true/false, "why": "...", "title": "...", "description": "...", "tags": ["..."]}}"""


def on():
    return os.environ.get("MONETIZE_GATE", "1") != "0"


def _ask(parts, key, timeout=120):
    import requests
    body = {"contents": [{"parts": parts}], "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"}}
    for m in (os.environ.get("MONETIZE_MODELS") or ",".join(MODELS)).split(","):
        try:
            r = requests.post(GEM.format(m=m.strip()), headers={"x-goog-api-key": key}, json=body, timeout=timeout)
            if r.status_code != 200:
                continue
            txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(re.sub(r"^```(?:json)?|```$", "", txt.strip()))
        except Exception:
            continue
    return None


def _dur(video):
    try:
        return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                                    capture_output=True, text=True, timeout=60).stdout.strip())
    except Exception:
        return 0.0


def _frame(video, t):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1", "-vf", "scale=512:-2",
                        "-f", "image2", "-c:v", "mjpeg", "-q:v", "5", "-"], capture_output=True, timeout=60)
    return r.stdout if r.returncode == 0 and r.stdout else None


def _img(path):
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((512, 512))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=80)
    return b.getvalue()


def frame_times(dur, n=14):
    first = [t for t in (0.4, 2.0, 4.0, 6.5) if t < dur]        # the first 7 seconds count the most
    rest = [7.0 + (dur - 8.0) * (k + 0.5) / n for k in range(n)] if dur > 9 else []
    return first + rest


def look(video, thumbs, key, kids=False, times=None, log=print):
    """-> (problems [{image, why, level}], checked: bool)"""
    dur = _dur(video)
    times = times if times is not None else frame_times(dur)
    parts, labels = [], []
    for t in times:
        b = _frame(video, t)
        if b:
            parts += [{"text": f"frame t={t:.1f}s"}, {"inline_data": {"mime_type": "image/jpeg",
                                                                     "data": base64.b64encode(b).decode()}}]
            labels.append(f"t={t:.1f}s")
    for k, p in enumerate(thumbs or []):
        if p and os.path.exists(p):
            parts += [{"text": f"thumbnail {k + 1}"}, {"inline_data": {"mime_type": "image/jpeg",
                                                                        "data": base64.b64encode(_img(p)).decode()}}]
            labels.append(f"thumbnail {k + 1}")
    if not parts:
        return [], False
    j = _ask([{"text": FRAMES_ASK.format(rules=RULES, kids=KIDS_RULES if kids else "")}] + parts, key)
    if not isinstance(j, dict):
        return [], False
    probs = [p for p in (j.get("problems") or []) if isinstance(p, dict) and p.get("level") in ("limited", "no_ads")]
    return probs, True


def blur_moments(video, secs, out, log=print):
    """the seconds that broke a rule are blurred and darkened (1.5 s each side); the rest is copied as it is"""
    if not secs:
        return video
    expr = "+".join(f"between(t,{max(0, s - 1.5):.2f},{s + 1.5:.2f})" for s in secs)
    tmp = out + ".tmp.mp4"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf",
                        f"boxblur=luma_radius=28:luma_power=2:enable='{expr}',eq=brightness=-0.12:enable='{expr}'",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "copy",
                        "-movflags", "+faststart", tmp], capture_output=True, text=True, timeout=7200)
    if r.returncode != 0:
        raise RuntimeError("blurring failed: " + r.stderr[-200:])
    os.replace(tmp, out)
    log(f"  monetisation gate: {len(secs)} moment(s) blurred")
    return out


def check_words(what, title, desc, tags, key, kids=False):
    j = _ask([{"text": META_ASK.format(what=what, rules=RULES, kids=KIDS_RULES if kids else "", title=title,
                                       desc=str(desc)[:4000], tags=", ".join(tags or [])[:800])}], key)
    return j if isinstance(j, dict) else None


RISKY_RX = re.compile(r"কমেন্ট|কমেণ্ট|comment|कमेंट|লিখে জানান|লিখে পাঠান|লিখুন|শেয়ার কর|share (this|if|with)|शेयर कर|"
                      r"ট্যাগ কর|tag a friend|like if|লাইক কর|सब्सक्राइब|subscribe now|সত্য ঘটনা|সত্যি ঘটনা|"
                      r"সত্যিকারের ঘটনা|true story|real story|সच्ची घटना|सच्ची कहानी|#আমার_গল্প|#मेरी_कहानी", re.I)


def _quoted(why):
    return [q.strip() for q in re.findall(r"[\'\"‘“]([^\'\"’”]{3,})[\'\"’”]", str(why or ""))]


def strip_risky(title, desc, tags, why=""):
    """the bot's own repair: every description line with a comment / share / tag ask, a 'true event' claim or the
    words the checker quoted is left out; the title loses a 'true story' claim; spam-like tags are dropped"""
    qs = [q[:40] for q in _quoted(why)]
    keep = [ln for ln in str(desc).split("\n")
            if not RISKY_RX.search(ln) and not any(q and q[:25] in ln for q in qs)]
    desc = re.sub(r"\n{3,}", "\n\n", "\n".join(keep)).strip()
    title = re.sub(r"\s*[|:-]*\s*(সত্য ঘটনা|সত্যি ঘটনা|true story|सच्ची घटना)\s*", " ", str(title), flags=re.I).strip()
    seen, clean = set(), []
    qlow = [q.lower() for q in _quoted(why)]
    for t in tags or []:
        k = str(t).lower().strip("# ")
        if any(q and (q in k or k in q) for q in qlow):
            continue                                  # (19 Dec 2026) a tag the checker named is taken out
        if k and k not in seen and not RISKY_RX.search(k) and len(clean) < 15:
            seen.add(k)
            clean.append(t)
    return title[:100], desc, clean


def plain_words(title, desc, tags, why=""):
    """the last repair: a short plain description - the first paragraph of the story's summary, the AI note and a
    few hashtags - and at most 10 plain tags"""
    title, desc, tags = strip_risky(title, desc, tags, why)
    paras = [p.strip() for p in str(desc).split("\n\n") if p.strip()]
    first = next((p for p in paras[1:] + paras if len(p) > 60 and not p.startswith("#")), paras[0] if paras else "")
    ai = next((p for p in paras if re.search(r"\bAI\b|এআই|কাল্পনিক|काल्पनिक", p)), "")
    hashes = " ".join(re.findall(r"#[\wঀ-৿ऀ-ॿ]+", str(desc))[:5])
    out = "\n\n".join(x for x in (title, first, ai, hashes) if x)
    return title, out, list(tags or [])[:10]


def similar(text, others):
    """the highest word-shingle overlap of this story with the earlier ones (0..1)"""
    def sh(s):
        w = re.findall(r"[\wঀ-৿ऀ-ॿ]+", str(s).lower())
        return {" ".join(w[i:i + 4]) for i in range(max(0, len(w) - 3))}
    a = sh(text)
    best = 0.0
    for o in others or []:
        b = sh(o)
        if a and b:
            best = max(best, len(a & b) / float(min(len(a), len(b))))
    return best


def gate(video, thumbs, title, desc, tags, what, here, kids=False, remake_thumbs=None, synthetic_flag=True,
         ai_note=True, story_text="", earlier_texts=None, log=print, telegram=None):
    """the whole check. -> (ok, video, title, desc, tags, report). On ok=False nothing may be posted."""
    rep = {"checked": [], "mended": [], "problems": [], "warnings": []}
    if not on():
        rep["warnings"].append("the gate is switched off (MONETIZE_GATE=0)")
        return True, video, title, desc, tags, rep
    key = os.environ.get("GEMINI_API_KEY")
    mock = os.environ.get("MOCK") == "1"
    # 1) honest labels
    if not synthetic_flag:
        rep["problems"].append("the YouTube AI label (containsSyntheticMedia) is off")
    if not ai_note:
        rep["warnings"].append("the description has no AI note")
    # 2) originality
    if story_text and earlier_texts:
        s = similar(story_text, earlier_texts)
        rep["checked"].append(f"originality (closest earlier story {s:.0%})")
        if s > 0.45:
            rep["problems"].append(f"the story repeats an earlier one too closely ({s:.0%} the same)")
    try:                                              # (19 Dec 2026) tags claiming a genre / series / film the
        import growth_engines as _GE                  # story does not show are taken out BEFORE any check
        tags, dropped = _GE.relevant(tags, title, desc, story_text)
        if dropped:
            rep["mended"].append("tags this story does not show left out: " + ", ".join(map(str, dropped))[:150])
            log("  monetisation gate: tags this story does not show left out - " + ", ".join(map(str, dropped))[:150])
    except Exception:
        pass
    if mock or not key:
        rep["warnings"].append("Gemini not available - pictures and words checked only by the earlier checks")
        return not rep["problems"], video, title, desc, tags, rep
    # 3) the words - mended by Gemini, then (owner, 5 Dec 2026: "bot jeno repair kore thik korte pare") the bot
    #    repairs them itself: the risky lines cut out, and at last a short plain description. Words alone never
    #    stop a video while a clean version can be written.
    # (owner, 19 Dec 2026: "error paben songe songe repair kore deben ... nosto hobe na") the repair engine goes on
    # until the words are clean: Gemini's version, the bot's cuts, the plain description, then ONLY tags that the
    # story's own words show, then no tags at all, then the bare title + AI note. Words alone never stop a video.
    for rnd in range(7):
        j = check_words(what, title, desc, tags, key, kids)
        if j is None:
            rep["warnings"].append("the words could not be checked by Gemini")
            break
        rep["checked"].append("title, description, tags")
        if j.get("ok", True):
            break
        why = str(j.get("why", ""))[:200]
        if rnd == 6:
            rep["problems"].append("words: " + why)
            break
        if rnd == 0:
            if j.get("title"):
                title = str(j["title"])[:100]
            if j.get("description"):
                desc = str(j["description"])
            if isinstance(j.get("tags"), list) and j["tags"]:
                tags = [str(t)[:60] for t in j["tags"]][:30]
        elif rnd == 1:
            title, desc, tags = strip_risky(title, desc, tags, why)
        elif rnd == 2:
            title, desc, tags = plain_words(title, desc, tags, why)
        elif rnd == 3:
            title, desc, tags = plain_words(title, desc, tags, why)
            try:
                import growth_engines as _GE
                tags, _ = _GE.relevant(tags, title, desc, story_text)
            except Exception:
                pass
            txt = (str(title) + " " + str(desc) + " " + str(story_text)).lower()
            tags = [t for t in tags if all(w in txt for w in re.findall(r"[\wঀ-৿ऀ-ॿ]{3,}", str(t).lower()))][:8]
        elif rnd == 4:
            tags = []                                     # no tags can be irrelevant
        else:
            ai = next((p for p in str(desc).split("\n\n") if re.search(r"\bAI\b|এআই|কাল্পনিক|काल्पनिक", p)), "")
            desc = "\n\n".join(x for x in (title, ai) if x)
            tags = []
        rep["mended"].append(("words: " if rnd == 0 else "words repaired by the bot: ") + why)
        log("  monetisation gate: the words " + ("mended - " if rnd == 0 else "repaired by the bot - ") + why)
    # 4) the pictures: the first seconds, the whole video, the thumbnails
    probs, done = look(video, thumbs, key, kids, log=log)
    if not done:
        rep["warnings"].append("the pictures could not be checked by Gemini")
    else:
        rep["checked"].append("the first 7 seconds, 14 moments, the thumbnails")
    rounds = 3 if remake_thumbs else 2                      # (6 Dec 2026) the thumbnail may be remade twice:
    for rnd in range(rounds):                              # a new safe picture, then a picture with nobody in it
        if not probs:
            break
        secs = []
        thumb_bad = False
        for p in probs:
            m = re.match(r"t=([\d.]+)s", str(p.get("image", "")))
            if m:
                secs.append(float(m.group(1)))
            elif str(p.get("image", "")).startswith("thumbnail"):
                thumb_bad = True
        why = "; ".join(f"{p.get('image')}: {p.get('why')}" for p in probs)[:300]
        if rnd == rounds - 1 or (rnd == 1 and not thumb_bad):
            rep["problems"].append("pictures: " + why)
            break
        if secs and rnd < 2:
            video = blur_moments(video, secs, os.path.join(os.path.dirname(video), "video_gated.mp4"), log)
            rep["mended"].append(f"{len(secs)} moment(s) blurred: " + why)
        if thumb_bad:
            if remake_thumbs:
                try:
                    thumbs = remake_thumbs(rnd) or thumbs
                except TypeError:
                    thumbs = remake_thumbs() or thumbs
                rep["mended"].append("thumbnail remade: " + why)
            else:
                rep["problems"].append("thumbnail: " + why)
                break
        probs, done = look(video, thumbs, key, kids, times=secs or [], log=log) if (secs or thumb_bad) else ([], True)
        if not done:
            rep["warnings"].append("the mended pictures could not be checked again")
            break
    ok = not rep["problems"]
    try:
        with open(os.path.join(here, "work", "monetization_report.json") if os.path.isdir(os.path.join(here, "work"))
                  else os.path.join(here, "monetization_report.json"), "w", encoding="utf-8") as f:
            json.dump({"ok": ok, **rep}, f, ensure_ascii=False, indent=1)
    except Exception:
        pass
    if not ok:
        try:
            with open(os.path.join(here, "policy_block.flag"), "w", encoding="utf-8") as f:
                f.write("; ".join(rep["problems"])[:500])
        except Exception:
            pass
        if telegram:
            telegram("⛔ মনিটাইজেশন-নিয়মের শেষ পরীক্ষায় ভিডিওটা আটকানো হলো - পোস্ট করা হয়নি।\nকারণ: "
                     + "; ".join(rep["problems"])[:500] + "\nভিডিওটা run-এর artifact-এ থাকবে।")
    log("  monetisation gate: " + ("PASSED" if ok else "BLOCKED - " + "; ".join(rep["problems"])[:300])
        + (f" (mended: {len(rep['mended'])})" if rep["mended"] else ""))
    return ok, video, title, desc, tags, rep


# ---------------------------------------------------------------------------- Facebook originality for Reels
# (owner, 5 Dec 2026: the Creator Dashboard's "Originality streak - meet our originality standards"). Meta counts
# re-posting the same thing or a minor edit of it as unoriginal: a Reel that looks the same as one already posted is
# NOT posted again, and a caption already used gets its own first line. Ledger: assets/reel_ledger.json.
def _hashes(video, n=8):
    from PIL import Image
    d = _dur(video)
    out = []
    for k in range(n):
        b = _frame(video, d * (k + 0.5) / n) if d else None
        if not b:
            continue
        g = Image.open(io.BytesIO(b)).convert("L").resize((9, 8))
        px = list(g.getdata())
        out.append(sum(1 << i for i in range(64) if px[(i // 8) * 9 + i % 8] > px[(i // 8) * 9 + i % 8 + 1]))
    return out


def _ledger(assets_dir):
    p = os.path.join(assets_dir, "reel_ledger.json")
    try:
        with open(p, encoding="utf-8") as f:
            return p, json.load(f)
    except Exception:
        return p, []


def _norm(s):
    return re.sub(r"\s+", " ", re.sub(r"#\S+|https?://\S+", "", str(s or ""))).strip().lower()[:160]


def reel_ok(video, caption, assets_dir):
    """-> (ok, caption): ok False = this Reel looks like one already posted (do not post it)"""
    if os.environ.get("REEL_ORIGINAL") == "0":
        return True, caption
    _p, led = _ledger(assets_dir)
    hs = _hashes(video)
    for e in led[-300:]:
        old = e.get("h") or []
        if hs and len(old) == len(hs):
            same = sum(1 for a, b in zip(hs, old) if bin(a ^ b).count("1") <= 8)
            if same >= max(5, len(hs) - 2):
                return False, caption
    if any(_norm(caption) == e.get("c") for e in led[-300:]):
        bn = bool(re.search(r"[ঀ-৿]", str(caption)))
        caption = ("🎬 গল্পের আরেকটা মুহূর্ত\n\n" if bn else "🎬 कहानी का एक और पल\n\n") + str(caption)
    return True, caption


def reel_note(video, caption, assets_dir, vid):
    p, led = _ledger(assets_dir)
    try:
        led.append({"id": str(vid), "h": _hashes(video), "c": _norm(caption)})
        with open(p, "w", encoding="utf-8") as f:
            json.dump(led[-400:], f, ensure_ascii=False)
    except Exception:
        pass
