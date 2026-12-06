"""PRODUCTION DESK (owner's final master prompt, 7 Dec 2026: premium horror on GitHub Actions + Cloudflare Workers AI).

* Cloudflare usage ledger: every picture request is counted per day (model, account 1/2, ok / error class) in
  assets/cf_usage.json (14 days kept). Error classes: auth, quota, rate, unsupported_model, safety, api, other.
* Daily safety budget: CF_DAILY_BUDGET (default 90 requests a day, both accounts together). Past 85 % only the
  pictures the story needs are made - optional remakes (the picture inspector) stop. The story's own pictures are
  never stopped by the budget; the provider's own limit (4006) already moves to account 2, then Agnes.
* Connectivity check (`python prodreport.py cfcheck`): Cloudflare's free token-verify endpoint for each account -
  prints only "account 1: ok" / "auth failed"; never a secret, never a picture, costs no neurons.
* Production report (work/production_report.json + .md) and a contact sheet of 12 frames (work/contact_sheet.jpg)
  for every finished video; both go into the run's artifact.
PRODUCTION_REPORT=0 turns off the report + sheet; CF_LEDGER=0 the ledger.
"""
import datetime as _dt
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER = os.path.join(HERE, "assets", "cf_usage.json")


def _proc_start():
    """when this run's python started (Linux), so the render time counts the whole run, not from the first import"""
    try:
        with open("/proc/self/stat") as f:
            ticks = float(f.read().rsplit(")", 1)[1].split()[19])
        with open("/proc/uptime") as f:
            up = float(f.read().split()[0])
        return time.time() - (up - ticks / os.sysconf("SC_CLK_TCK"))
    except Exception:
        return time.time()


_T0 = _proc_start()
_RUN = {"requests": 0, "ok": 0, "errors": {}, "models": {}, "accounts": {}, "stages": [], "failed_stage": ""}


def _today():
    return (_dt.datetime.utcnow() + _dt.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")


def _load():
    try:
        with open(LEDGER, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def classify(err):
    """an error text -> its class (decides: next account, wait, give up, or tell the owner)"""
    s = str(err or "").lower()
    if any(k in s for k in ("4006", "daily free allocation", "neurons")):
        return "quota"
    if "http 429" in s or "too many requests" in s or "rate limit" in s:
        return "rate"
    if any(k in s for k in ("http 401", "http 403", "authentication", "10000", "unauthorized", "invalid api token")):
        return "auth"
    if any(k in s for k in ("http 404", "no such model", "5007", "not found", "unsupported")):
        return "unsupported_model"
    if any(k in s for k in ("3030", "nsfw", "flagged", "safety")):
        return "safety"
    if any(k in s for k in ("http 5", "timeout", "timed out", "connection", "no image in reply")):
        return "api"
    return "other"


def record(model, account, ok, err=""):
    """one Cloudflare request into the run's counts and the day's ledger (never the prompt, never a key)"""
    cls = "" if ok else classify(err)
    _RUN["requests"] += 1
    _RUN["ok"] += 1 if ok else 0
    if cls:
        _RUN["errors"][cls] = _RUN["errors"].get(cls, 0) + 1
    m = str(model).split("/")[-1]
    _RUN["models"][m] = _RUN["models"].get(m, 0) + 1
    _RUN["accounts"][str(account)] = _RUN["accounts"].get(str(account), 0) + 1
    if os.environ.get("CF_LEDGER", "1") == "0":
        return cls
    try:
        d = _load()
        day = d.setdefault(_today(), {"requests": 0, "ok": 0, "errors": {}, "models": {}, "accounts": {}})
        day["requests"] += 1
        day["ok"] += 1 if ok else 0
        if cls:
            day["errors"][cls] = day["errors"].get(cls, 0) + 1
        day["models"][m] = day["models"].get(m, 0) + 1
        day["accounts"][str(account)] = day["accounts"].get(str(account), 0) + 1
        for k in sorted(d)[:-14]:
            d.pop(k, None)
        os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
        with open(LEDGER, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    except Exception:
        pass
    return cls


def used_today():
    return int((_load().get(_today()) or {}).get("requests", 0))


def budget():
    try:
        return max(1, int(os.environ.get("CF_DAILY_BUDGET") or 90))
    except ValueError:
        return 90


def optional_ok():
    """may an OPTIONAL picture (a remake, an extra) be asked for? False past 85 % of the day's safety budget"""
    return used_today() < 0.85 * budget()


def wait_for(cls, attempt):
    """seconds to wait before ONE more try (rate / api only, max 2 tries); None = do not retry here"""
    if attempt >= 2:
        return None
    if cls == "rate":
        return 8 * (attempt + 1)
    if cls == "api":
        return 4 * (attempt + 1)
    return None


def stage(name, ok=True, note=""):
    _RUN["stages"].append({"stage": name, "ok": bool(ok), "note": str(note)[:200],
                           "at_s": round(time.time() - _T0, 1)})
    if not ok and not _RUN["failed_stage"]:
        _RUN["failed_stage"] = name


# ------------------------------------------------------------------ contact sheet + report
def contact_sheet(video, out, n=12, cols=4):
    """n frames spread over the video in one labelled sheet (ffmpeg + PIL)"""
    from PIL import Image, ImageDraw
    try:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                    "default=nw=1:nk=1", video], capture_output=True, text=True,
                                   timeout=60).stdout.strip() or 0)
    except Exception:
        dur = 0.0
    if dur <= 0:
        return None
    tw, th = 400, 225
    rows = (n + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 22)), (14, 14, 16))
    dr = ImageDraw.Draw(sheet)
    tmp = out + ".f.jpg"
    for i in range(n):
        t = dur * (i + 0.5) / n
        try:
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1",
                            "-vf", f"scale={tw}:-2", tmp], check=True, timeout=60)
            src = Image.open(tmp).convert("RGB")
            src.thumbnail((tw, th))
            im = Image.new("RGB", (tw, th), (0, 0, 0))
            im.paste(src, ((tw - src.width) // 2, (th - src.height) // 2))
        except Exception:
            continue
        x, y = (i % cols) * tw, (i // cols) * (th + 22)
        sheet.paste(im, (x, y))
        dr.text((x + 6, y + th + 4), f"{int(t // 60)}:{int(t % 60):02d}", fill=(220, 220, 220))
    try:
        os.remove(tmp)
    except OSError:
        pass
    sheet.save(out, quality=88)
    return out


def write_report(work, info, video=None):
    """work/production_report.json + .md (+ contact sheet). info: title, slot, engine, outputs ..."""
    if os.environ.get("PRODUCTION_REPORT", "1") == "0":
        return None
    rep = dict(info or {})
    rep.update({"date": _today(), "render_minutes": round((time.time() - _T0) / 60.0, 1),
                "cloudflare": {"this_run": {k: _RUN[k] for k in ("requests", "ok", "errors", "models", "accounts")},
                               "today_total": used_today(), "daily_safety_budget": budget()},
                "stages": _RUN["stages"], "failed_stage": _RUN["failed_stage"] or rep.get("failed_stage", "")})
    if video and os.path.exists(video):
        try:
            cs = contact_sheet(video, os.path.join(work, "contact_sheet.jpg"))
            rep["contact_sheet"] = os.path.basename(cs) if cs else ""
        except Exception as e:
            rep["contact_sheet"] = "failed: " + str(e)[:80]
    os.makedirs(work, exist_ok=True)
    with open(os.path.join(work, "production_report.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    cf = rep["cloudflare"]
    md = [f"# প্রোডাকশন রিপোর্ট — {rep.get('title', '')}", "",
          f"- তারিখ: {rep['date']}  ·  স্লট: {rep.get('slot', '')}  ·  ইঞ্জিন: {rep.get('engine', '')}",
          f"- রেন্ডার সময়: {rep['render_minutes']} মিনিট",
          f"- Cloudflare: এই run-এ {cf['this_run']['requests']} অনুরোধ ({cf['this_run']['ok']} সফল), "
          f"আজ মোট {cf['today_total']} / নিরাপত্তা-সীমা {cf['daily_safety_budget']}",
          f"- ত্রুটির ধরন: {cf['this_run']['errors'] or 'নেই'}",
          f"- মান-পরীক্ষা: {rep.get('quality_gate', '')}",
          f"- আটকে যাওয়া ধাপ: {rep['failed_stage'] or 'নেই'}", ""]
    for o in rep.get("outputs", []):
        md.append(f"- ফাইল: {o}")
    with open(os.path.join(work, "production_report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    return rep


# ------------------------------------------------------------------ connectivity check (no secret printed)
def cfcheck():
    import requests
    n = 0
    for i, suf in enumerate(("", "_2"), 1):
        a, t = os.environ.get("CF_ACCOUNT_ID" + suf), os.environ.get("CF_API_TOKEN" + suf)
        if not (a and t):
            print(f"Cloudflare account {i}: not set")
            continue
        n += 1
        try:
            r = None
            for u in ("https://api.cloudflare.com/client/v4/user/tokens/verify",      # user token
                      f"https://api.cloudflare.com/client/v4/accounts/{a}/tokens/verify"):  # account token
                r = requests.get(u, headers={"Authorization": f"Bearer {t}"}, timeout=20)
                if r.ok:
                    break
            st = (r.json().get("result") or {}).get("status", "") if r.ok else ""
            print(f"Cloudflare account {i}: " + ("ok" if r.ok and st == "active" else
                                                 f"auth failed (HTTP {r.status_code})"))
        except Exception as e:
            print(f"Cloudflare account {i}: network error ({type(e).__name__})")
    print(f"Cloudflare pictures used today: {used_today()} / safety budget {budget()}")
    return n


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "cfcheck":
        cfcheck()
