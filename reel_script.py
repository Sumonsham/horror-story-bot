"""REEL SCRIPT (owner, 14 Dec 2026: the 'Reel Script Master Prompt' PDF - "eta video er jonno follow korben duto bot
ei but amader golpo onujayi logic thakbe"). Same file in both repos.

The PDF's method, applied to OUR story (never generic advice, never invented facts):
  1. audience insight - who stops scrolling for THIS story and why;
  2. three different ANGLES on the story -> the strongest one is chosen;
  3. three TEXT hooks (on the screen) + three SPOKEN-style hooks (the caption's first line) -> the best of each;
  4. HOOK -> VALUE (what the viewer gets: the place, the mystery, the feeling) -> PAYOFF (why the full story is worth
     it - never the ending or the twist) -> ONE call to action;
  5. a retention review (does every line earn the next second? cut the weak line) and the cover headline.
Our rules win over the PDF: one audience, one idea, one goal; nothing that does not happen in the story; no 'সত্য
ঘটনা'; no like / share / comment / tag asks (Facebook engagement bait); a made-for-kids video gets NO call to action
at all; horror = psychological fear only. The result goes into the Reel caption (first lines), the big words at the
top of the Reel / trailer and the cover headline. Cached in story['_reel']. REEL_SCRIPT=0 = the old captions.
"""
import os
import re

ASK = """You are a short-form video strategist for a {chan}. Follow this method exactly, for THIS story only.
1. AUDIENCE INSIGHT: in one sentence, who stops scrolling for this story and what they feel or want.
2. ANGLES: write 3 genuinely different angles on this story (e.g. the place, the mystery object, the human fear /
   the funny problem, the question it raises). Score each 1-10 for scroll-stopping power and honesty; choose ONE.
3. HOOKS for the chosen angle: 3 TEXT hooks (shown big on the screen, {hw} words) and 3 SPOKEN hooks (said in the
   first 2 seconds, max 12 words). Choose the best of each.
4. VALUE: one sentence - what the viewer gets from this video (the place, the mystery, the feeling, the lesson).
5. PAYOFF: one sentence - why the full story is worth watching, WITHOUT telling the ending, the twist or {spoil}.
6. CTA: {cta}
7. RETENTION REVIEW: read hook -> value -> payoff as a viewer; name the weakest line and rewrite it once.
8. COVER HEADLINE: {cw} words for the Reel's cover.
Rules for every line: written in {lang}; it comes from THIS story; nothing that does not happen in the story; no
statistics, no research, no 'true story' / 'সত্য ঘটনা' claim; no like / subscribe / share / comment / tag request;
no emoji; no hashtags; {safety}
Exact title: {title}
STORY:
{text}
Answer ONLY JSON: {{"audience": "...", "angles": [{{"angle": "...", "score": 0}}], "angle": "...",
"text_hooks": ["..."], "spoken_hooks": ["..."], "text_hook": "...", "spoken_hook": "...", "value": "...",
"payoff": "...", "cta": "...", "weakest": "...", "cover": "..."}}"""

BAN = r"(?i)সত্য ঘটনা|সত্যি ঘটনা|true story|লাইক|সাবস্ক্রাইব|কমেন্ট|শেয়ার|শেয়ার|ট্যাগ|লিখে জানাও|লিখে জানান|" \
      r"subscribe|like|comment|share|tag |आत्महत्या|लाइक|शेयर|कमेंट|सब्सक्राइब|" \
      r"আত্মহত্যা|(?<![\u0980-\u09FF])(ফাঁসি|রক্ত|খুন)|গলায় দড়ি|suicide|\bhang|blood|murder|\bkill|#"


def on():
    return os.environ.get("REEL_SCRIPT") != "0"


def _clean(s, words=None):
    s = re.sub(r"\s+", " ", str(s or "")).strip(" \"'“”-–—:|")
    if not s or re.search(BAN, s):
        return ""
    if words and len(s.split()) > words:
        return ""
    return s


def make(story, title, bot="horror", kids=False, log=print):
    """-> {'text_hook', 'spoken_hook', 'value', 'payoff', 'cta', 'cover'} ('' fields when unknown); {} when off"""
    if not on() or not isinstance(story, dict):
        return {}
    if isinstance(story.get("_reel"), dict):
        return story["_reel"]
    import thumb_story as TS
    horror = bot == "horror"
    lang = "Hindi" if re.search(r"[ऀ-ॿ]", str(title)) else "Bengali"
    out = {}
    key = os.environ.get("GEMINI_API_KEY")
    if key and os.environ.get("MOCK") != "1":
        try:
            js = TS._ask_json(ASK.format(
                chan=("Bengali horror story page (Facebook Reels / YouTube Shorts)" if horror else
                      "Bengali children's cartoon page (made for kids)"),
                hw="3-7", cw="3-6", lang=lang,
                spoil="the ghost's secret" if horror else "how the problem is solved",
                cta=("NONE - this is a made-for-kids video: write an empty string." if kids else
                     "ONE short, calm line that invites the viewer to watch the full story on our page (no like / "
                     "share / comment request)."),
                safety=("psychological fear only: no blood, gore, a death shown, suicide or hanging words" if horror else
                        "warm, playful and wonder-filled; nothing frightening, mean or unsafe for children"),
                title=str(title).replace('"', "'"), text=TS.safe(TS.story_text(story, 14000), bot)), key) or {}
        except Exception as e:
            log("  reel script: Gemini failed -", str(e)[:120])
            js = {}
        out = {"text_hook": _clean(js.get("text_hook"), 8), "spoken_hook": _clean(js.get("spoken_hook"), 14),
               "value": _clean(js.get("value"), 30), "payoff": _clean(js.get("payoff"), 30),
               "cta": "" if kids else _clean(js.get("cta"), 16), "cover": _clean(js.get("cover"), 7),
               "angle": str(js.get("angle") or "")[:160], "audience": str(js.get("audience") or "")[:200]}
        if not out["text_hook"]:                         # the panel's thumbnail hook, else nothing
            out["text_hook"] = _clean(story.get("_thumb_hook"), 8)
    story["_reel"] = out
    if out.get("text_hook") or out.get("spoken_hook"):
        log(f"  reel script: angle '{out.get('angle', '')[:60]}' | hook '{out.get('text_hook')}' | "
            f"cta '{out.get('cta')}'")
    return out


def caption(story, title, tags=(), bot="horror", kids=False, log=print):
    """the Reel caption in the PDF's order: spoken hook -> value -> payoff -> one CTA -> the title -> max 3 tags.
    '' = no script (the caller keeps its old caption)."""
    r = make(story, title, bot, kids, log)
    if not r or not (r.get("spoken_hook") or r.get("text_hook")):
        return ""
    t = re.sub(r"\s*\|.*$", "", str(title)).strip()
    lines = [r.get("spoken_hook") or r.get("text_hook"),
             " ".join(x for x in (r.get("value"), r.get("payoff")) if x),
             "" if kids else r.get("cta", ""), t, " ".join(list(tags)[:3])]
    return "\n\n".join(x for x in lines if x)


def top_words(story, title, default=""):
    """the big words on top of the Reel / trailer: the chosen text hook (else the caller's own)"""
    r = story.get("_reel") if isinstance(story, dict) else None
    return (r or {}).get("text_hook") or default
