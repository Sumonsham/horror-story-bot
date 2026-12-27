"""Own-numbers desk (owner, 27 Dec 2026: "views, followers asche na"): our own history.json -> which TITLE WORDS and which
LENGTH actually got views (recent 45 days, full videos only), as plain rules for every story brief
(brain.json "own_patterns", read by brain.rule). Counts only; needs >= 3 videos a word. OWN_DATA=0 off. Same file in both repos."""
import json, os, re, statistics as S, datetime as dt

def _med(a):
    return S.median(a) if a else 0

def analyse(history_path="history.json", days=45):
    try:
        h = json.load(open(history_path, encoding="utf-8"))
    except Exception:
        return []
    since = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    rows = []
    for r in h if isinstance(h, list) else []:
        st = r.get("stats") or {}
        try:
            v, ln = int(st.get("views")), int(st.get("length_s") or 0)
        except Exception:
            continue
        if ln < 420 or str(r.get("date", ""))[:10] < since:
            continue
        rows.append((v, ln, r.get("title") or ""))
    if len(rows) < 12:
        return []
    base = _med([x[0] for x in rows])
    notes = []
    cnt = {}
    for v, _l, t in rows:
        for w in set(re.findall(r"[\u0980-\u09FF]{3,}", t)):
            cnt.setdefault(w, []).append(v)
    good = sorted(((_med(a), w, len(a)) for w, a in cnt.items() if len(a) >= 3 and _med(a) >= max(3 * base, 20)), reverse=True)[:4]
    bad = sorted(((_med(a), w, len(a)) for w, a in cnt.items() if len(a) >= 4 and _med(a) <= base / 3), key=lambda x: x[0])[:3]
    if good:
        notes.append("Title words that really got views on OUR channel lately (use the idea - the season / the moment - only when the story truly fits): "
                     + ", ".join(f"{w} (median {int(m)} views, {n} videos)" for m, w, n in good) + ".")
    if bad:
        notes.append("Title words that did NOT work for us (avoid): " + ", ".join(w for _m, w, _n in bad) + ".")
    best = None
    for lo, hi in ((0, 900), (900, 1200), (1200, 1500), (1500, 9999)):
        a = [x[0] for x in rows if lo <= x[1] < hi]
        if len(a) >= 5 and (best is None or _med(a) > best[0]):
            best = (_med(a), lo, hi, len(a))
    if best and best[0] > 1.5 * base:
        notes.append(f"Videos of {best[1] // 60}-{best[2] // 60 if best[2] < 9999 else 'more'} minutes did best lately (median {int(best[0])} views vs {int(base)} for all): aim there; keep the first 30 seconds an active scare or a spoken line.")
    return notes

def update(assets_dir="assets", history_path="history.json"):
    if os.environ.get("OWN_DATA") == "0":
        return []
    notes = analyse(history_path)
    p = os.path.join(assets_dir, "brain.json")
    try:
        mem = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
        mem["own_patterns"] = notes
        json.dump(mem, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception:
        pass
    return notes

if __name__ == "__main__":
    for n in update():
        print("-", n)
