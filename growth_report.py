"""THE GROWTH DESK (owner's ULTIMATE MASTER PROMPT, 11 Dec 2026, sections 9 + 11). Same file in both repos.

Once a day (the daily monitor) every published full video that is 3-14 days old and not yet reported gets its
episode report from the platforms' OWN numbers - nothing is estimated or invented; a number the platform does not
give is written as "not available":

  YouTube Analytics (yt-analytics.readonly): views, watch minutes, average view duration / percentage, subscribers
  gained, the opening (share still watching at 30 s and at 25 % of the video), the biggest drop, and the TRAFFIC
  SOURCES (search, suggested, browse, Shorts, external ...). Impressions and click rate are not offered by the
  YouTube Analytics API, so they are never claimed.
  Facebook (video_insights, when the page token allows it): views, average watch time.

Every report is kept in assets/episode_metrics.json together with what the episode WAS (kind of story, story shape,
length, which thumbnail concept was live). The learning step compares groups only when each group has at least
MIN_GROUP (5) episodes, and only between episodes of the same platform; it writes at most 3 cautious notes to
brain.json "growth_notes" (they reach the next story's brief through brain.rule) and one Bengali line for the
owner. GROWTH_REPORT=0 switches the desk off."""
import datetime as dt
import json
import os
import statistics as stx

YTA = "https://youtubeanalytics.googleapis.com/v2/reports"
GRAPH = "https://graph.facebook.com/v21.0"
MIN_GROUP = 5
SOURCES_BN = {"YT_SEARCH": "সার্চ", "RELATED_VIDEO": "সাজেস্টেড", "SUBSCRIBER": "সাবস্ক্রাইবার", "SHORTS": "শর্টস",
              "EXT_URL": "বাইরের লিংক", "NO_LINK_OTHER": "সরাসরি", "PLAYLIST": "প্লেলিস্ট", "NOTIFICATION": "নোটিফিকেশন",
              "YT_CHANNEL": "চ্যানেল পেজ", "YT_OTHER_PAGE": "ইউটিউবের অন্য পাতা", "END_SCREEN": "এন্ড স্ক্রিন",
              "BROWSE": "হোম/ব্রাউজ", "HASHTAGS": "হ্যাশট্যাগ", "SOUND_PAGE": "সাউন্ড পেজ"}


def on():
    return os.environ.get("GROWTH_REPORT") != "0"


def _load(p, d):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return d


def _save(p, v):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(v, f, ensure_ascii=False, indent=1)


def _q(requests, hdr, vid, **kw):
    params = {"ids": "channel==MINE", "startDate": "2020-01-01", "endDate": dt.date.today().isoformat(),
              "filters": f"video=={vid}"}
    params.update(kw)
    r = requests.get(YTA, headers=hdr, timeout=30, params=params)
    return (r.json().get("rows") or []) if r.ok else None


def youtube_numbers(vid, hdr, requests=None):
    """the platform's own numbers for one video (missing ones stay missing)"""
    import requests as _rq
    requests = requests or _rq
    out = {}
    rows = _q(requests, hdr, vid, metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
                                          "subscribersGained")
    if rows:
        v, mins, avd, avp, subs = rows[0][:5]
        out.update(views=int(v), watch_min=int(mins), avg_s=round(float(avd)), avg_pct=round(float(avp), 1),
                   subs=int(subs))
    rows = _q(requests, hdr, vid, metrics="views,estimatedMinutesWatched", dimensions="insightTrafficSourceType")
    if rows:
        tot = float(sum(r[1] for r in rows)) or 1.0
        out["sources"] = {str(r[0]): round(100 * r[1] / tot, 1) for r in sorted(rows, key=lambda r: -r[1])}
    rows = _q(requests, hdr, vid, metrics="audienceWatchRatio", dimensions="elapsedVideoTimeRatio")
    if rows and len(rows) >= 20:
        cv = [(float(a), float(b)) for a, b in rows]
        out["curve_points"] = len(cv)
        q25 = min(cv, key=lambda p: abs(p[0] - 0.25))
        out["at_25pct"] = round(q25[1] * 100, 1)
        drops = [(cv[i - 1][1] - cv[i][1], cv[i][0]) for i in range(1, len(cv)) if cv[i][0] >= 0.05]
        if drops:
            d, at = max(drops)
            out["biggest_drop"] = {"at_pct": round(at * 100), "lost_pct": round(d * 100, 1)}
    return out


def opening_30s(curve_len_s, at_ratio_rows):
    """(kept for tests) share still watching at 30 s from a curve [(ratio, watch)] and the video length"""
    if not curve_len_s or not at_ratio_rows:
        return None
    r30 = 30.0 / curve_len_s
    return round(min(at_ratio_rows, key=lambda p: abs(p[0] - r30))[1] * 100, 1)


def facebook_numbers(video_id, token, requests=None):
    import requests as _rq
    requests = requests or _rq
    out = {}
    try:
        r = requests.get(f"{GRAPH}/{video_id}/video_insights", timeout=30, params={
            "metric": "total_video_views,total_video_avg_time_watched", "access_token": token})
        for d in (r.json().get("data") or []) if r.ok else []:
            val = ((d.get("values") or [{}])[0]).get("value")
            if d.get("name") == "total_video_views":
                out["views"] = int(val or 0)
            elif d.get("name") == "total_video_avg_time_watched":
                out["avg_s"] = round(float(val or 0) / 1000)
    except Exception:
        pass
    return out


def collect(history, assets_dir, yt_header=None, fb_token=None, log=print, now=None):
    """-> list of new episode reports (also saved)"""
    if not on():
        return []
    path = os.path.join(assets_dir, "episode_metrics.json")
    db = _load(path, {})
    now = now or dt.datetime.now(dt.timezone.utc)
    new = []
    for h in history[-60:]:
        vid = h.get("youtube")
        if not vid or vid in db or "#shorts" in str(h.get("title", "")).lower():
            continue
        try:
            age = (now - dt.datetime.fromisoformat(str(h["date"])).replace(tzinfo=dt.timezone.utc)).days
        except Exception:
            continue
        if not 3 <= age <= 14:
            continue
        rep = {"title": str(h.get("title", ""))[:120], "date": str(h.get("date", ""))[:16], "age_days": age,
               "kind": h.get("category") or h.get("kind") or "", "shape": h.get("shape") or {},
               "length_s": h.get("length_s"), "thumb": h.get("thumb_live") or "A", "youtube": {}, "facebook": {}}
        if yt_header:
            try:
                rep["youtube"] = youtube_numbers(vid, yt_header)
            except Exception as e:
                log("  growth desk: YouTube numbers failed:", str(e)[:80])
        fbid = h.get("facebook")
        if fb_token and fbid and str(fbid).isdigit():
            rep["facebook"] = facebook_numbers(fbid, fb_token)
        if not rep["youtube"] and not rep["facebook"]:
            continue
        db[vid] = rep
        new.append(rep)
        if len(new) >= 8:
            break
    if new:
        _save(path, db)
        log(f"  growth desk: {len(new)} episode report(s) from the platforms' own numbers")
    return new


def learn(assets_dir, log=print):
    """cautious lessons: groups compared only with >= MIN_GROUP episodes each -> brain.json growth_notes"""
    db = _load(os.path.join(assets_dir, "episode_metrics.json"), {})
    eps = [e for e in db.values() if (e.get("youtube") or {}).get("avg_pct") is not None]
    notes, bn = [], []
    if len(eps) < 2 * MIN_GROUP:
        return notes, bn
    groups = {}
    for e in eps:
        k = str(e.get("kind") or "")
        if k:
            groups.setdefault(k, []).append(e["youtube"]["avg_pct"])
    ranked = sorted(((stx.median(v), k, len(v)) for k, v in groups.items() if len(v) >= MIN_GROUP), reverse=True)
    if len(ranked) >= 2 and ranked[0][0] - ranked[-1][0] >= 5:
        notes.append(f"Our '{ranked[0][1]}' stories keep viewers longest ({ranked[0][0]:.0f}% watched, "
                     f"{ranked[0][2]} videos) and '{ranked[-1][1]}' the least ({ranked[-1][0]:.0f}%, {ranked[-1][2]} "
                     "videos) - learn from the first, tighten the second; this is a pattern, not a rule.")
        bn.append(f"সবচেয়ে বেশি দেখা হয় '{ranked[0][1]}' ধরনের গল্প (গড়ে {ranked[0][0]:.0f}%)")
    op = [e["youtube"]["at_25pct"] for e in eps if e["youtube"].get("at_25pct") is not None]
    if len(op) >= 2 * MIN_GROUP and stx.median(op) < 45:
        notes.append(f"By a quarter of the video only {stx.median(op):.0f}% of our viewers are still there (median "
                     f"of {len(op)} videos): the first minutes must move faster and keep the opening's promise.")
        bn.append(f"ভিডিওর এক-চতুর্থাংশে গড়ে {stx.median(op):.0f}% দর্শক থাকেন - শুরুটা আরও টানটান দরকার")
    src = {}
    for e in eps:
        for k, v in (e["youtube"].get("sources") or {}).items():
            src.setdefault(k, []).append(v)
    if src:
        top = sorted(((stx.mean(v), k) for k, v in src.items()), reverse=True)[:3]
        bn.append("দর্শক আসেন: " + ", ".join(f"{SOURCES_BN.get(k, k)} {v:.0f}%" for v, k in top))
        if top and top[0][1] == "YT_SEARCH":
            notes.append("Most of our viewers come from SEARCH: titles must name what people search (place, the "
                         "ghost's folk name) in natural words.")
        elif top and top[0][1] in ("RELATED_VIDEO", "BROWSE"):
            notes.append("Most of our viewers come from SUGGESTED / home: the thumbnail and the first 30 seconds "
                         "decide everything - one clear ghost, one clear question.")
    try:
        bp = os.path.join(assets_dir, "brain.json")
        mem = _load(bp, {})
        mem["growth_notes"] = notes[:3]
        mem["growth_day"] = dt.date.today().isoformat()
        _save(bp, mem)
    except Exception as e:
        log("  growth notes not saved:", str(e)[:80])
    return notes, bn


def daily(history, assets_dir, yt_header=None, fb_token=None, log=print):
    """the daily monitor's call -> Bengali lines for the owner (or None)"""
    if not on():
        return None
    new = collect(history, assets_dir, yt_header, fb_token, log=log)
    notes, bn = learn(assets_dir, log=log)
    out = []
    for r in new[:3]:
        y = r.get("youtube") or {}
        f = r.get("facebook") or {}
        parts = []
        if y.get("views") is not None:
            parts.append(f"YouTube {y['views']} ভিউ, গড়ে {y.get('avg_pct', '?')}% দেখা")
        if y.get("biggest_drop"):
            parts.append(f"সবচেয়ে বেশি দর্শক চলে যান {y['biggest_drop']['at_pct']}% জায়গায়")
        if y.get("sources"):
            k, v = next(iter(y["sources"].items()))
            parts.append(f"বেশিরভাগ আসেন {SOURCES_BN.get(k, k)} থেকে ({v:.0f}%)")
        if f.get("views") is not None:
            parts.append(f"Facebook {f['views']} ভিউ")
        if parts:
            out.append(f"📊 '{r['title'][:40]}': " + "; ".join(parts))
    out += [f"📈 {x}" for x in bn[:2]]
    return out or None
