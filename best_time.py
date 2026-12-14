"""THE BEST MINUTE TO GO LIVE (owner, 14 Dec 2026: "Kon time e better performance korbe sei onusare video post
korte hobe"; Meta's Creator assistant: a Reel that went live at 9:11 PM had 0.25x the usual views - "the slow start
in the first hour really set the pace").

Each video still belongs to its slot (the runs and the stories stay as they are), but the moment it goes live is
LEARNT from our own page:
  * every Reel of the page in the last 35 days: when it went live (India time) and how many plays it got
    (Facebook's own blue_reels_play_count - the page token already reads it for the top-Reel Story);
  * every posted video in history: its slot's clock time and its views / likes / comments;
  * candidate times for a slot: 30 min earlier, on time, 30 / 60 / 90 min later; each scored by the plays of the
    page's Reels that went live within 40 minutes of that clock time (median - one viral Reel does not decide);
  * a time with too few Reels behind it gets a small exploration chance (so the bot keeps learning), but never more
    than one slot in three explores; the result and its reason are logged and kept in assets/best_time.json.
A video not ready by an earlier time simply goes live when it is ready (extras.publish_time). BEST_TIME=0 = the slot
hour exactly, as before."""
import datetime as dt
import json
import os
import statistics

import requests

GRAPH = "https://graph.facebook.com/v21.0"
OFFSETS = (-30, 0, 30, 60, 90)
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def on():
    return os.environ.get("BEST_TIME", "1") != "0"


def _load(p):
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def reel_plays(days=35, log=print):
    """[(minute of the day IST, plays)] for the page's Reels of the last `days` days ([] without a token)"""
    page, token = os.environ.get("FB_PAGE_ID"), os.environ.get("FB_PAGE_TOKEN")
    if not (page and token) or os.environ.get("MOCK") == "1":
        return []
    since = int((dt.datetime.now(IST) - dt.timedelta(days=days)).timestamp())
    out = []
    try:
        r = requests.get(f"{GRAPH}/{page}/video_reels", params={"fields": "id,created_time", "since": since,
                                                                 "limit": 100, "access_token": token}, timeout=60).json()
    except Exception as e:
        log("  best time: Reels list skipped:", str(e)[:80])
        return out
    now = dt.datetime.now(dt.timezone.utc)
    for v in (r.get("data") or [])[:80]:
        try:
            t = dt.datetime.fromisoformat(str(v["created_time"]).replace("+0000", "+00:00"))
            if (now - t).total_seconds() < 20 * 3600:           # (too young to judge)
                continue
            ins = requests.get(f"{GRAPH}/{v['id']}/video_insights", params={"metric": "blue_reels_play_count",
                               "access_token": token}, timeout=30).json()
            n = int(((ins.get("data") or [{}])[0].get("values") or [{}])[0].get("value") or 0)
            ti = t.astimezone(IST)
            out.append((ti.hour * 60 + ti.minute, n))
        except Exception:
            continue
    return out


def history_points(history):
    """[(minute of the day IST, score)] from the posted videos' own stats"""
    pts = []
    for h in history or []:
        st = h.get("stats") or {}
        sl = str(h.get("slot") or "")
        if not st or "@" not in sl:
            continue
        try:
            hr = int(sl.split("@")[1])
        except ValueError:
            continue
        mn = hr * 60 + int(h.get("pub_off") or 0)
        sc = float(st.get("views", 0)) + float(st.get("fb_views", 0)) + 2 * float(st.get("likes", 0)) \
            + 4 * float(st.get("comments", 0))
        pts.append((mn, sc))
    return pts


def choose(slot_hour, history=None, assets_dir=None, log=print, seed=0):
    """the offset in minutes from the slot hour (0 when unsure / switched off)"""
    if not on():
        return 0, "BEST_TIME=0"
    reels = reel_plays(log=log)
    base = slot_hour * 60

    def near(points, mn, win=40):
        return [s for m, s in points if min(abs(m - mn), 1440 - abs(m - mn)) <= win]

    scores, notes = {}, []
    allr = [s for _, s in reels]
    med_all = statistics.median(allr) if allr else 0
    for off in OFFSETS:
        r_ = near(reels, base + off)
        if len(r_) >= 3:
            scores[off] = (statistics.median(r_), len(r_))
    if not scores:
        hp = history_points(history)
        for off in OFFSETS:
            h_ = near(hp, base + off)
            if len(h_) >= 4:
                scores[off] = (statistics.median(h_), len(h_))
    if not scores:
        return 0, "not enough data yet - on the slot hour"
    best = max(scores, key=lambda o: (scores[o][0], -abs(o)))
    why = ", ".join(f"{o:+d} min: {scores[o][0]:.0f} ({scores[o][1]})" for o in sorted(scores))
    unknown = [o for o in OFFSETS if o not in scores]
    if unknown and med_all and (seed % 3 == 0):              # learn: now and then try a time we know little about
        o = unknown[seed // 3 % len(unknown)]
        return o, f"trying a new time to learn ({why})"
    return best, f"most plays at {best:+d} min ({why})"


def plan(slot, history=None, assets_dir=None, log=print):
    """slot 'YYYY-MM-DD@HH' -> (datetime IST to go live, offset)"""
    day, hour = str(slot).split("@")
    y, m, d = (int(x) for x in day.split("-"))
    at = dt.datetime(y, m, d, int(hour), 0, tzinfo=IST)
    try:
        off, why = choose(int(hour), history, assets_dir, log, seed=dt.date(y, m, d).toordinal() + int(hour))
    except Exception as e:
        off, why = 0, f"skipped ({str(e)[:60]})"
    at = at + dt.timedelta(minutes=off)
    log(f"  best time: {at.strftime('%H:%M')} India time - {why}")
    if assets_dir:
        try:
            p = os.path.join(assets_dir, "best_time.json")
            db = _load(p)
            db[str(slot)] = {"at": at.strftime("%H:%M"), "off": off, "why": why[:300]}
            for k in sorted(db)[:-60]:
                db.pop(k, None)
            with open(p, "w", encoding="utf-8") as f:
                json.dump(db, f, ensure_ascii=False, indent=1)
        except Exception:
            pass
    return at, off
