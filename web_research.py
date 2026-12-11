"""OUR OWN RESEARCH for the 8 PM reported account (11 Dec 2026).

Found: for a whole week (4-11 Dec) every night's "true-story search" got 429 from Google Search grounding on all three
models, so the 8 PM story never came from a real reported account. This desk needs NO Search quota: the bot itself
fetches public pages - Wikipedia (English + Bengali, the free MediaWiki API) and Google News RSS headlines - and Gemini
only READS the fetched text with a normal request. Nothing is accepted unless:
  * the account comes from the fetched text (Gemini names the source numbers it used),
  * the place it names really appears in one of those sources,
  * it is not one of the accounts already used for that district.
The sources (real page addresses) go into the video description, as before."""
import json
import re

try:
    import discovery as D
except Exception:                     # (tests)
    D = None

KEYS = re.compile(r"haunt|ghost|spirit|legend|paranormal|supernatural|myth|folklore|curse|ভূত|অলৌকিক|প্রেত|"
                  r"অশরীরী|কিংবদন্তি|রহস্য", re.I)
ASK = """You are a careful researcher. Below are texts the bot fetched from public pages (numbered). From ONLY these
texts, pick ONE real, reported ghost incident, haunted place or ghost legend in {district} district, West Bengal
(any town or village of the district) - not a film, novel or web series. Not these (already used): {avoid}.
Write what the sources report, in time order (the place and its history, when it began, what people say they saw or
heard, the local belief, how the place is today) - NOTHING that is not in the texts, no real private person's name.
Reply ONLY JSON: {{"found": true, "place": "town / village, district", "era": "when (as the texts say)",
"title_en": "short name of the account", "what_is_reported": "8-16 sentences in English", "used_sources": [numbers]}}
or {{"found": false}}.

TEXTS:
{texts}"""


def _wiki_extract(title, lang, get):
    r = get(f"https://{lang}.wikipedia.org/w/api.php", params={
        "action": "query", "prop": "extracts", "explaintext": 1, "titles": title, "format": "json", "redirects": 1})
    if not r.ok:
        return ""
    pages = (r.json().get("query") or {}).get("pages") or {}
    return " ".join(str(p.get("extract") or "") for p in pages.values())


def gather(district, get=None, wiki=None, news=None, most=7):
    """-> [{"n", "title", "url", "text"}] public texts about ghosts / legends of the district"""
    get = get or (D._get if D else None)
    wiki = wiki or (D.wiki_search if D else None)
    news = news or (D.news_rss if D else None)
    out, seen = [], set()
    qs = [(f"{district} haunted", "en"), (f"{district} ghost legend West Bengal", "en"),
          (f"haunted places {district}", "en"), (f"{district} ভূত", "bn"), (f"{district} কিংবদন্তি", "bn")]
    for q, lang in qs:
        try:
            hits = wiki(q, lang) or []
        except Exception:
            hits = []
        for h in hits[:4]:
            if h["url"] in seen:
                continue
            seen.add(h["url"])
            try:
                txt = _wiki_extract(h["title"], lang, get)
            except Exception:
                txt = ""
            if not txt or not KEYS.search(txt):
                continue
            # keep the paragraphs that talk about it (pages can be long)
            paras = [p for p in re.split(r"\n+", txt) if KEYS.search(p) or district.split()[0].lower() in p.lower()]
            body = " ".join(paras)[:3500]
            if len(body) > 300:
                out.append({"title": h["title"], "url": h["url"], "text": body})
            if len(out) >= most:
                break
        if len(out) >= most:
            break
    for q, lang in ((f"{district} ভূতুড়ে", "bn"), (f"haunted {district}", "en")):
        try:
            items = news(q, lang) or []
        except Exception:
            items = []
        heads = [i for i in items[:12] if KEYS.search(i.get("title", ""))]
        if heads:
            out.append({"title": f"news headlines ({lang})", "url": heads[0]["link"],
                        "text": " | ".join(f"{i['title']} ({i.get('source', '')})" for i in heads[:10])})
    for k, o in enumerate(out, 1):
        o["n"] = k
    return out


def reported_account(district, avoid, ask, log=print, get=None, wiki=None, news=None):
    """-> {place, era, title_en, what_is_reported, sources:[{title, url}]} or None. ask(prompt) -> JSON text"""
    src = gather(district, get, wiki, news)
    if not src:
        log(f"  own research: nothing public about ghosts / legends found for {district}")
        return None
    texts = "\n\n".join(f"[{s['n']}] {s['title']} ({s['url']})\n{s['text']}" for s in src)
    raw = ask(ASK.format(district=district, avoid=json.dumps(avoid or [], ensure_ascii=False), texts=texts[:16000]))
    try:
        ans = json.loads(raw) if isinstance(raw, str) else raw
    except Exception:
        m = re.search(r"\{.*\}", str(raw or ""), re.S)
        try:
            ans = json.loads(m.group(0)) if m else None
        except Exception:
            ans = None
    if not isinstance(ans, dict) or not ans.get("found"):
        log(f"  own research: {len(src)} source(s) read for {district}, no single reported account in them")
        return None
    used = [s for s in src if s["n"] in {int(x) for x in ans.get("used_sources") or [] if str(x).isdigit()}]
    rep = str(ans.get("what_is_reported") or "")
    place_word = re.split(r"[,(/]", str(ans.get("place") or ""))[0].strip().lower()
    if not used or len(rep) < 200 or not place_word or \
            not any(place_word.split()[0] in s["text"].lower() or place_word.split()[0] in s["title"].lower()
                    for s in used):
        log(f"  own research: the answer for {district} was not supported by the fetched texts - not used")
        return None
    if any(str(ans.get("title_en", "")).lower() == str(a).lower() for a in avoid or []):
        return None
    ans["sources"] = [{"title": s["title"], "url": s["url"]} for s in used][:5]
    ans.pop("used_sources", None)
    return ans
