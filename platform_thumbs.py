"""PLATFORM THUMBNAILS (owner, 15 Dec 2026: the two master prompts "STORY-WISE CINEMATIC HORROR THUMBNAIL GENERATION
ENGINE" and "INTELLIGENT STORY-WISE CARTOON THUMBNAIL GENERATION ENGINE" - "duto bot er khetre use kore push korun").
Same file in both repos.

For every story THREE independently composed thumbnails:
  * youtube_thumbnail.png  1280 x 720  - the bot's own story-aware YouTube thumbnail (thumb_story + thumb_director:
    blueprint, quality loop, the story's title + the hook line), saved here as it is;
  * facebook_story.png     1080 x 1920 - full-screen vertical storytelling: foreground / middle / background, the
    subject in the lower two thirds, the title + hook at the top;
  * reels_cover.png        1080 x 1920 - ONE subject in the centre, everything that matters inside the centre
    square (the profile grid crops it), a SHORT title (<= 4 words) and nothing else.
Each portrait cover has its OWN picture made from its own prompt (never a crop of another one).

1. analysis   - Gemini reads the COMPLETE story: the horror prompt's 19 points / the cartoon prompt's 20 points
                (+ the cartoon's characters: look, clothes, age, expression - from the story's own cast sheet), then
                5 titles, 5 hooks, 3 short phrases and 3 visual concepts, each scored on the prompt's criteria; the
                strongest are chosen (`choose`). Nothing the story does not contain (checked words, no ending told).
2. prompts    - one prompt per platform from the chosen concept + the story's own facts + the bot's style rules
                (horror: low-key cinematic poster, no blood unless the story has it - and never gore; cartoon: the
                cartoon's established 2D style, the same characters) + the composition of that platform.
3. pictures   - made by the BOT's own picture function (Cloudflare, the same accounts and budget as every picture;
                the cartoon paints the place and draws OUR vector characters in front - identity kept).
4. typography - the bot's typesetter (thumb_director.render: Pillow + libraqm shaping, the bot's Bengali fonts,
                glyph check `fit_glyphs`, auto size + line breaks, shadow / outline / glow, the title zone kept off
                the subject) - the picture model never writes letters.
5. quality    - per image: exact size, decodes, not empty, not a duplicate of the other two (perceptual hash), the
                title's letters all drawable, a face / subject found (advisory), and Gemini's story / genre score
                (thumb_story.check); a failed image is made ONCE more with the faults named; a failed picture is
                never reported as made.
Files: <work>/output/thumbnails/<id>/ (horror) or <work>/output/cartoon_thumbnails/<id>/ (cartoon) with the three PNGs
and the JSON reports the prompts name. PLATFORM_THUMBS=0 turns it off; PLATFORM_THUMBS_PICS=0 = analysis + reports
only (no new pictures)."""
import json
import os
import re
import shutil

FB = (1080, 1920)
YT = (1280, 720)
GEN_TALL = (768, 1344)              # the picture model's tall size (scaled up to 1080 x 1920 by the typesetter)

BAN = r"(?i)সত্য ঘটনা|সত্যি ঘটনা|true story|লাইক|সাবস্ক্রাইব|কমেন্ট|শেয়ার|শেয়ার|subscribe|\blike\b|comment|share|" \
      r"আত্মহত্যা|(?<![ঀ-৿])(ফাঁসি|রক্ত|খুন)|গলায় দড়ি|suicide|\bhang|murder|\bkill"

H_POINTS = ["title", "genre", "subgenre", "location", "time_environment", "protagonist", "antagonist", "entity",
            "secondary_characters", "most_frightening_scene", "most_mysterious_scene", "conflict", "twist",
            "most_visual_moment", "emotional_intensity", "psychological_fear", "symbols", "best_concept",
            "best_hook", "best_title"]
C_POINTS = ["title", "category", "main_character", "supporting_characters", "relationships", "appearance",
            "clothing", "age_appearance", "expressions", "location", "conflict", "most_exciting_scene",
            "funniest_scene", "most_emotional_scene", "most_surprising_moment", "moral", "most_visual_scene",
            "dominant_emotion", "best_concept", "best_title", "best_hook"]

ASK = """You are the art director of a {chan}. Read the COMPLETE story below, then answer ONLY JSON.
A) "analysis": an object with exactly these keys: {points}. Every value is short, in ENGLISH, and comes ONLY from
   this story (write "none" when the story has no such thing; never invent a ghost, a weapon, a place or a person).
{extra}
B) "titles": 5 different {lang} THUMBNAIL titles, 2-5 words each, natural {lang}, short, readable at a glance; they
   match the story, create curiosity, never tell the ending or the twist, never mislead. Each with scores 1-10:
   {crit}.
C) "hooks": 5 {lang} curiosity hooks, 3-7 words, supported by the story (not invented), with the same scores.
D) "phrases": 3 emotionally powerful {lang} phrases, 2-4 words.
E) "concepts": 3 genuinely different visual concepts, each: {{"name": "...", "subject": "ENGLISH: who / what is the
   dominant subject, exactly as the story describes it", "characters": ["names that appear, from the story"],
   "visible_entity": "{entity_q}", "elements": ["2-4 story-specific visual elements ONLY from this story"],
   "palette": "...", "lighting": "...", "camera": "angle + lens", "expression": "the main face's feeling",
   "fb_story": "ENGLISH: the full-screen VERTICAL composition (foreground / middle ground / background, where the
   subject stands, free sky / dark space at the TOP for the title)", "youtube": "ENGLISH: the WIDE composition",
   "reels": "ENGLISH: ONE subject in the exact CENTRE, close, simple background, nothing important near the top or
   bottom edges", "score": 1-10}}.
Rules: {safety} No text, letters or logos in any picture idea.
Exact story title: {title}
STORY:
{text}
Answer ONLY JSON: {{"analysis": {{...}}, {extra_key}"titles": [{{"text": "...", "scores": {{...}}}}], "hooks": [{{"text": "...",
"scores": {{...}}}}], "phrases": ["..."], "concepts": [{{...}}]}}"""

H_CRIT = "curiosity, emotional_impact, horror_relevance, story_accuracy, readability, originality, mobile_visibility"
C_CRIT = "story_relevance, curiosity, emotional_impact, visual_relevance, readability, originality, engagement"

STYLE_H = ("professional cinematic horror-film poster artwork, dramatic low-key lighting, one cold light source, deep "
           "shadows, atmospheric depth, mist, high contrast, sharp focus on the subject, photographic film still, "
           "Bengal setting")
STYLE_C = ("official promotional poster of a Bengali 2D TV cartoon episode, clean hand-drawn 2D animation style with "
           "ink outlines and flat colour washes, bright attractive colours, expressive cartoon faces, anatomically "
           "complete characters with two hands and two feet, clean uncluttered composition")
NEG = ("no text, no letters, no words, no watermark, no logo, no frame, no extra limbs, no distorted face, no "
       "duplicated person, no red colour")
NEG_H = " no blood, no gore, no wounds, no corpse, no noose, no hanging, no weapon unless the story has one,"


def on():
    return os.environ.get("PLATFORM_THUMBS", "1") != "0"


def _clean(t, words=6):
    t = re.sub(r"\s+", " ", str(t or "")).strip(" \"'“”-–—:|")
    t = re.sub("[\U0001F000-\U0001FAFF☀-➿️‍]+", "", t).strip()
    if not t or re.search(BAN, t) or len(t.split()) > words or len(t) > 48:
        return ""
    return t


def _score(item, crit):
    sc = (item or {}).get("scores") or {}
    vals = []
    for c in crit.split(", "):
        try:
            vals.append(max(1.0, min(10.0, float(sc.get(c, 6)))))
        except (TypeError, ValueError):
            vals.append(6.0)
    acc = vals[3] if len(vals) > 3 else 6.0                  # story accuracy / relevance must be high
    return sum(vals) / len(vals) - (3.0 if min(acc, vals[0]) < 6 else 0.0)


def analyse(story, title, bot="horror", log=print):
    """the story analysis + scored titles / hooks / phrases / concepts (cached in story['_platform'])"""
    if isinstance(story.get("_platform"), dict):
        return story["_platform"]
    import thumb_story as TS
    horror = bot == "horror"
    lang = "Hindi" if re.search(r"[ऀ-ॿ]", str(title)) else "Bengali"
    out = {"analysis": {}, "titles": [], "hooks": [], "phrases": [], "concepts": [], "source": "none"}
    key = os.environ.get("GEMINI_API_KEY")
    if key and os.environ.get("MOCK") != "1":
        cast = [{"name": c.get("name") or c.get("name_local"), "look": c.get("look"), "gender": c.get("gender"),
                 "age": c.get("age"), "kind": c.get("kind")} for c in story.get("characters") or [] if isinstance(c, dict)]
        js = TS._ask_json(ASK.format(
            chan=("Bengali HORROR story channel (YouTube + Facebook)" if horror else
                  "Bengali children's 2D CARTOON channel (YouTube + Facebook, made for kids)"),
            points=", ".join(H_POINTS if horror else C_POINTS), lang=lang, crit=H_CRIT if horror else C_CRIT,
            extra=("" if horror else
                   'Also "characters": [{"name", "appearance", "clothing", "age_appearance", "hairstyle", "skin_tone", '
                   '"accessories", "relationship", "expression_in_best_scene"}] for the people / animals of the story, '
                   'taken from the story and THIS cast sheet (never redesign them): ' + json.dumps(cast, ensure_ascii=False)[:1800]),
            extra_key="" if horror else '"characters": [{...}], ',
            entity_q=("full / partly hidden / behind the protagonist / not shown" if horror else "none"),
            safety=("Psychological, atmospheric horror; blood only if the story itself has it, never gore, wounds, a "
                    "corpse, hanging or suicide." if horror else
                    "Warm, playful, safe for children; nothing frightening, mean or unsafe."),
            title=str(title).replace('"', "'"), text=TS.safe(TS.story_text(story, 16000), bot)), key, timeout=120) or {}
        if js:
            out.update({k: js.get(k) for k in ("analysis", "titles", "hooks", "phrases", "concepts", "characters")
                        if js.get(k) is not None})
            out["source"] = "gemini"
    if not out["concepts"]:                                  # no Gemini: the blueprint's own scene (honest fallback)
        try:
            bp = TS.fallback(story, title, bot)
            out["concepts"] = [{"name": "story scene", "subject": bp.get("subject", ""), "elements": [],
                                "fb_story": "", "youtube": "", "reels": "", "score": 5,
                                "characters": [c.get("name") for c in bp.get("characters") or [] if c.get("name")]}]
            out["source"] = out["source"] if out["source"] != "none" else "fallback"
        except Exception:
            pass
    story["_platform"] = out
    log(f"  platform thumbnails: analysis by {out['source']} - {len(out['titles'])} titles, {len(out['hooks'])} hooks,"
        f" {len(out['concepts'])} concepts")
    return out


def choose(an, story, title, bot="horror"):
    """the strongest title (short, for the Reels cover), hook and concept"""
    crit = H_CRIT if bot == "horror" else C_CRIT
    st_title = re.sub(r"\s*\|.*$", "", str(title)).strip()
    titles = sorted(((_score(t, crit), _clean((t or {}).get("text"), 5)) for t in an.get("titles") or []
                     if isinstance(t, dict)), reverse=True)
    hooks = sorted(((_score(h, crit), _clean((h or {}).get("text"), 8)) for h in an.get("hooks") or []
                    if isinstance(h, dict)), reverse=True)
    concepts = sorted((c for c in an.get("concepts") or [] if isinstance(c, dict)),
                      key=lambda c: -float(c.get("score") or 0) if str(c.get("score") or "").replace(".", "").isdigit() else 0)
    short = next((t for s, t in titles if t), "")
    if not short:                                            # the story's own title, cut to a whole short clause
        short = next((c.strip() for c in re.split(r"[,;:।!?—–]", st_title) if 1 <= len(c.split()) <= 4), st_title)
    hook = next((h for s, h in hooks if h and h != short and h != st_title), "") or \
        str(story.get("_thumb_hook") or story.get("tagline") or "").strip()
    return {"short_title": short, "story_title": st_title, "hook": _clean(hook, 8),
            "concept": concepts[0] if concepts else {}, "concept_b": concepts[1] if len(concepts) > 1 else {},
            "titles_ranked": [{"text": t, "score": round(s, 2)} for s, t in titles if t],
            "hooks_ranked": [{"text": h, "score": round(s, 2)} for s, h in hooks if h]}


def prompts(sel, an, story, bot="horror", note=""):
    """three independent picture prompts (the YouTube one only for the report - the bot's own loop makes it)"""
    import thumb_story as TS
    horror = bot == "horror"
    c = sel.get("concept") or {}
    a = an.get("analysis") or {}
    facts = "; ".join(str(x) for x in (
        c.get("subject"), ", ".join(c.get("elements") or []), a.get("location"), a.get("time_environment"),
        c.get("palette"), c.get("lighting"), c.get("camera"), ("expression: " + str(c.get("expression"))) if c.get("expression") else "",
        ("the entity: " + str(c.get("visible_entity"))) if horror and c.get("visible_entity") else "") if x)
    if not horror and an.get("characters"):
        facts += "; characters exactly as designed: " + "; ".join(
            f"{ch.get('name')}: {ch.get('appearance')}, {ch.get('clothing')}" for ch in an["characters"][:3]
            if isinstance(ch, dict))
    style = STYLE_H + (". " + TS.HORROR_GENRE if horror and getattr(TS, "HORROR_GENRE", "") and
                       os.environ.get("HORROR_GENRE") != "0" else "") if horror else STYLE_C
    neg = NEG + (NEG_H if horror else "")
    comp = {
        "facebook_story": ("VERTICAL 9:16 full-screen poster: " + (c.get("fb_story") or
                           "the subject big in the lower two thirds, a real place in depth behind (foreground, middle "
                           "ground, background), dark empty sky / space in the TOP third for the title")),
        "youtube_thumbnail": ("WIDE 16:9 poster: " + (c.get("youtube") or "the subject big on one side, a strong focal "
                              "point, the other side darker and calmer for the title")),
        "reels_cover": ("VERTICAL 9:16 cover: " + (c.get("reels") or "ONE subject close-up in the exact CENTRE, a simple "
                        "dark background, nothing important near the top or bottom edges")),
    }
    out = {}
    for k, v in comp.items():
        p = f"{style}. {v}. {facts}. {neg}"
        if note:
            p = p[:1650] + " FIX: " + note
        out[k] = TS.safe(p, bot)[:1990]
    return out


def _dhash(path):
    from PIL import Image
    im = Image.open(path).convert("L").resize((17, 16))
    px = list(im.getdata())
    return [px[r * 17 + c] > px[r * 17 + c + 1] for r in range(16) for c in range(16)]


def _faces(path):
    """faces the YuNet detector finds (act25d's cached model in both workflows); -1 = the detector is not there"""
    try:
        import numpy as np
        from PIL import Image
        import act25d as A
        bgr = np.ascontiguousarray(np.asarray(Image.open(path).convert("RGB"))[..., ::-1])
        return len([f for f in A._yunet(bgr) if f[14] >= 0.6 and f[2] >= 0.03 * bgr.shape[1]])
    except Exception:
        return -1


def quality(path, size, title, bp, bot, others=(), log=print, gemini=True):
    """the quality report of one thumbnail (passed = every hard check passed)"""
    import thumb_story as TS
    from PIL import Image, ImageStat
    rep = {"file": os.path.basename(path), "checks": {}, "problems": []}
    try:
        im = Image.open(path)
        im.load()
        ok_size = im.size == tuple(size)
        rep["checks"]["exact_size"] = ok_size
        rep["checks"]["aspect"] = abs(im.size[0] / im.size[1] - size[0] / size[1]) < 0.01
        st = ImageStat.Stat(im.convert("L"))
        rep["checks"]["not_empty"] = st.stddev[0] > 12
        if not ok_size:
            rep["problems"].append(f"size {im.size} != {tuple(size)}")
        if not rep["checks"]["not_empty"]:
            rep["problems"].append("an empty / flat picture")
    except Exception as e:
        rep["checks"]["decodes"] = False
        rep["problems"].append(f"corrupt: {str(e)[:80]}")
        rep["passed"] = False
        return rep
    rep["checks"]["decodes"] = True
    try:
        h = _dhash(path)
        dup = [os.path.basename(o) for o in others if o and os.path.exists(o)
               and sum(a != b for a, b in zip(h, _dhash(o))) < 22]
        rep["checks"]["not_duplicate"] = not dup
        if dup:
            rep["problems"].append("too like " + ", ".join(dup))
    except Exception:
        pass
    try:
        import extras as X
        import thumb_director as TD
        _f, fpath = X._title_font("horror" if bot == "horror" else "cartoon", 60, None)
        raw = re.sub(r"\s+", "", X.no_tofu(title))
        got = re.sub(r"\s+", "", X.fit_glyphs(title, fpath))
        rep["checks"]["bengali_glyphs"] = len(got) >= len(raw) * 0.97
        if not rep["checks"]["bengali_glyphs"]:
            rep["problems"].append("the font cannot draw every letter of the title")
    except Exception:
        pass
    rep["faces_found"] = _faces(path)
    if gemini:
        try:
            q = TS.check(path, title, bp or {}, bot, log, tall=size[1] > size[0])
            rep["gemini"] = {k: q.get(k) for k in ("score", "scores", "fix", "note")}
            rep["problems"] += [p for p in q.get("problems") or [] if p not in rep["problems"]]
            sc = q.get("score")
            rep["checks"]["story_relevance"] = sc is None or sc >= float(os.environ.get("THUMB_MIN") or 6.5) - 0.5
        except Exception as e:
            rep["gemini"] = {"note": f"not checked: {str(e)[:80]}"}
    rep["passed"] = all(v is not False for v in rep["checks"].values())
    return rep


def run(story, title, bot, work, story_id, picture, youtube_path=None, design=None, log=print, kids=False):
    """the whole engine. picture(prompt, out_path, w, h, seed, platform) -> bool makes ONE picture with the bot's own
    service (False = it could not: reported, never faked). youtube_path = the bot's finished 16:9 thumbnail.
    -> {'dir', 'facebook_story', 'youtube_thumbnail', 'reels_cover' (paths or None), 'report'}"""
    import thumb_director as TD
    import thumb_story as TS
    from PIL import Image
    sub = "thumbnails" if bot == "horror" else "cartoon_thumbnails"
    sid = re.sub(r"[^\w@.-]+", "_", str(story_id or "story"))[:60]
    d = os.path.join(work, "output", sub, sid)
    os.makedirs(d, exist_ok=True)
    res = {"dir": d, "facebook_story": None, "youtube_thumbnail": None, "reels_cover": None}
    an = analyse(story, title, bot, log)
    sel = choose(an, story, title, bot)
    pr = prompts(sel, an, story, bot)
    bp = (story.get("_thumb_bits") or {}).get("_bp") or {}
    if not bp:
        try:
            bp = TS.fallback(story, title, bot)
        except Exception:
            bp = {}
    names = ("thumbnail_analysis.json", "title_options.json") if bot == "horror" else ("story_analysis.json", "title_options.json")
    _w(os.path.join(d, names[0]), {"analysis": an.get("analysis"), "concepts": an.get("concepts"), "source": an.get("source"),
                                   "chosen_concept": sel.get("concept")})
    _w(os.path.join(d, names[1]), {"titles": an.get("titles"), "hooks": an.get("hooks"), "phrases": an.get("phrases"),
                                   "chosen": {k: sel[k] for k in ("short_title", "story_title", "hook")},
                                   "ranked": {"titles": sel["titles_ranked"], "hooks": sel["hooks_ranked"]}})
    if bot != "horror":
        _w(os.path.join(d, "character_analysis.json"), {"characters": an.get("characters") or [],
                                                        "cast_sheet": [c for c in story.get("characters") or []
                                                                       if isinstance(c, dict)]})
    _w(os.path.join(d, "generation_prompts.json"), pr)
    reports = {}
    # ---- YouTube: the bot's own finished thumbnail (its own landscape picture, title + hook), as an exact PNG
    if youtube_path and os.path.exists(youtube_path):
        yp = os.path.join(d, "youtube_thumbnail.png")
        Image.open(youtube_path).convert("RGB").resize(YT, Image.LANCZOS).save(yp, optimize=True)
        res["youtube_thumbnail"] = yp
        reports["youtube_thumbnail"] = quality(yp, YT, sel["story_title"], bp, bot, log=log, gemini=False)
    else:
        reports["youtube_thumbnail"] = {"passed": False, "problems": ["the bot's YouTube thumbnail was not made"]}
    # ---- the two portrait covers: their OWN pictures, their OWN layouts
    pics = os.environ.get("PLATFORM_THUMBS_PICS", "1") != "0"
    base_d = design or TD.design(bot, story_id)
    plan = [("facebook_story", dict(base_d, tall_layout="top"), sel["story_title"], sel["hook"], 11),
            ("reels_cover", dict(TD.mirrored(base_d, bot, story_id) if hasattr(TD, "mirrored") else base_d,
                                 tall_layout="reels", subject="center"), sel["short_title"], "", 23)]
    done = [res["youtube_thumbnail"]]
    for name, dsg, ttl, hook, sd in plan:
        if not pics:
            reports[name] = {"passed": False, "problems": ["pictures switched off (PLATFORM_THUMBS_PICS=0)"]}
            continue
        out = os.path.join(d, name + ".png")
        rep, fix = None, ""
        for attempt in range(2):                             # made, checked, made ONCE more with the faults named
            base = os.path.join(d, f"{name}_art{attempt}.jpg")
            p = prompts(sel, an, story, bot, fix)[name] if fix else pr[name]
            try:
                ok = picture(p, base, GEN_TALL[0], GEN_TALL[1], sd * 7919 + attempt * 104729, name)
            except Exception as e:
                log(f"  {name}: picture failed - {str(e)[:120]}")
                ok = False
            if not ok or not os.path.exists(base):
                rep = {"passed": False, "problems": ["the picture could not be made (picture service refused / limit)"]}
                break
            try:
                tmp = os.path.join(d, name + "_typeset.jpg")
                TD.render(base, ttl, tmp, dsg, tall=True, hook=hook)
                Image.open(tmp).convert("RGB").resize(FB, Image.LANCZOS).save(out, optimize=True)
            except Exception as e:
                rep = {"passed": False, "problems": [f"typography failed: {str(e)[:120]}"]}
                break
            rep = quality(out, FB, ttl, bp, bot, others=done, log=log)
            rep["attempt"] = attempt + 1
            if rep["passed"]:
                break
            fix = "; ".join(rep["problems"])[:300] or (rep.get("gemini") or {}).get("fix") or ""
            log(f"  {name}: quality check failed ({fix[:100]}) - made once more")
        reports[name] = rep
        if rep and rep.get("passed") and os.path.exists(out):
            res[name] = out
            done.append(out)
        elif os.path.exists(out) and rep and "attempt" in rep:
            res[name + "_unpassed"] = out                    # kept for the owner, never used as a pass
    rep_all = {"platforms": reports, "story_id": sid, "bot": bot,
               "made": [k for k in ("facebook_story", "youtube_thumbnail", "reels_cover") if res.get(k)]}
    _w(os.path.join(d, "quality_report.json"), rep_all)
    res["report"] = rep_all
    log(f"  platform thumbnails: made {', '.join(rep_all['made']) or 'none'} -> {d}")
    return res


def _w(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
