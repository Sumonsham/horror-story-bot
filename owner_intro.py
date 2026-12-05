"""THE OWNER'S OWN INTRO VIDEO (owner, 5 Dec 2026: "ami introduction video kore debo 16 second er. Tar por video ta
asbe. Eta aro besi authentic hobe").

After the bot sends him the day's two horror titles on Telegram, he may send a short video of himself (about 16 s)
with '1' (the 2 PM story) or '2' (the 8 PM story) as its caption or as a text right after it. The bot puts that clip
at the very START of that story's video, before everything else (the hook, the brand intro, the story).

This file does the picture / sound work only (no Telegram, no network):
  fit(src, out, size, fps, sr)       -> his clip as a clean 16:9 piece (a phone's tall video gets a soft blurred
                                        background, never stretched; no fade from black - FIRST_FRAME_BRIGHT rule)
  prepend(intro, video, out)         -> intro + video as one file (stream copy when the two match, else one encode)
OWNER_INTRO=0 turns it off. A clip that cannot be read is skipped - the video goes out as before."""
import json
import os
import subprocess

MAX_SEC = 30.0          # (he said 16 s; anything up to 30 s is kept whole, a longer one is cut at 30 s)
MIN_SEC = 2.0


def on():
    return os.environ.get("OWNER_INTRO") != "0"


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:3])}...: {r.stderr[-600:]}")
    return r.stdout


def probe(path):
    """{'dur', 'w', 'h', 'fps', 'audio', 'sr', 'ch', 'vcodec', 'pix', 'tb', 'acodec'} of a media file"""
    j = json.loads(_run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]))
    out = {"dur": float((j.get("format") or {}).get("duration") or 0.0), "audio": False}
    for s in j.get("streams") or []:
        if s.get("codec_type") == "video" and "w" not in out:
            num, _, den = str(s.get("r_frame_rate") or "25/1").partition("/")
            try:
                fps = float(num) / float(den or 1)
            except (ValueError, ZeroDivisionError):
                fps = 25.0
            out.update(w=int(s.get("width") or 0), h=int(s.get("height") or 0), fps=fps,
                       vcodec=s.get("codec_name"), pix=s.get("pix_fmt"), tb=s.get("time_base"),
                       rot=int(((s.get("tags") or {}).get("rotate")) or 0))
        elif s.get("codec_type") == "audio" and not out["audio"]:
            out.update(audio=True, sr=int(s.get("sample_rate") or 44100), ch=int(s.get("channels") or 2),
                       acodec=s.get("codec_name"))
    return out


def bars(src, p=None):
    """black bars baked into his clip (a letter-box) -> 'crop=w:h:x:y,' that removes them, or ''"""
    try:
        p = p or probe(src)
        err = subprocess.run(["ffmpeg", "-hide_banner", "-t", "4", "-i", src, "-vf", "cropdetect=limit=24:round=2:reset=0",
                              "-f", "null", "-"], capture_output=True, text=True).stderr
        found = [c for c in __import__("re").findall(r"crop=(\d+:\d+:\d+:\d+)", err)]
        if not found:
            return ""
        w, h, x, y = (int(v) for v in max(set(found), key=found.count).split(":"))
        if (w * h < 0.94 * p["w"] * p["h"]) and w >= 0.6 * p["w"] and h >= 0.6 * p["h"]:
            return f"crop={w}:{h}:{x}:{y},"
    except Exception:
        pass
    return ""


def fit(src, out, size=(1280, 720), fps=25, sr=44100, ch=2, max_sec=MAX_SEC, log=print, tall_zoom=False):
    """his clip -> `out` (H.264 + AAC, exactly `size`, `fps`, `sr`). Returns the seconds or 0.0 when unusable.
    tall_zoom: a WIDE clip on a TALL (9:16, Facebook) frame is shown bigger - the same way the story itself looks
    there (the picture ~44 % of the height, a little of the left / right edges left out, the middle kept)."""
    try:
        p = probe(src)
    except Exception as e:
        log("  your intro video could not be read:", str(e)[:120])
        return 0.0
    if not p.get("w") or p["dur"] < MIN_SEC:
        log(f"  your intro video skipped: {'no picture' if not p.get('w') else 'too short'}")
        return 0.0
    W, H = size
    sec = min(p["dur"], max_sec)
    cut = bars(src, p)
    pw, ph = (p["h"], p["w"]) if abs(p.get("rot", 0)) in (90, 270) else (p["w"], p["h"])
    wide_on_tall = bool(tall_zoom) and H > W and pw > ph
    # the picture: whole clip inside the frame (never stretched, never cropped); the space around it is the same
    # clip blurred and darkened - a tall phone video looks finished, not boxed in black bars
    vf = (f"[0:v]{cut}fps={fps},split[a][b];"
          f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=24:2,eq=brightness=-0.12[bg];"
          + (f"[b]scale=-2:{int(H * 0.4375) // 2 * 2},crop='min(iw,{W})':ih[fg];" if wide_on_tall else
             f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease[fg];") +
          f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,format=yuv420p,"
          f"fade=t=out:st={max(0.0, sec - 0.25):.2f}:d=0.25[v]")
    # the sound: his voice clear and at the channel's loudness; a clip with no sound gets silence (needed to join)
    if p["audio"]:
        af = (f"[0:a]aresample={sr},highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11,"
              f"aformat=sample_rates={sr}:channel_layouts={'stereo' if ch == 2 else 'mono'},"
              f"afade=t=out:st={max(0.0, sec - 0.25):.2f}:d=0.25,apad[a]")
        ins = ["-i", src]
    else:
        af = f"[1:a]aformat=sample_rates={sr}:channel_layouts={'stereo' if ch == 2 else 'mono'}[a]"
        ins = ["-i", src, "-f", "lavfi", "-i", f"anullsrc=r={sr}:cl={'stereo' if ch == 2 else 'mono'}"]
    tmp = out + ".part.mp4"
    try:
        _run(["ffmpeg", "-y", "-loglevel", "error"] + ins + ["-filter_complex", vf + ";" + af, "-map", "[v]",
             "-map", "[a]", "-t", f"{sec:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
             "-pix_fmt", "yuv420p", "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-ar", str(sr), "-ac", str(ch),
             "-movflags", "+faststart", tmp])
        os.replace(tmp, out)
        return round(probe(out)["dur"], 3)
    except Exception as e:
        log("  your intro video could not be prepared:", str(e)[:160])
        if os.path.exists(tmp):
            os.remove(tmp)
        return 0.0


def prepend(intro, video, out, log=print):
    """intro + video -> out. Tries a stream copy (the intro is made to match the video), checks the length, and
    falls back to one full encode. True when `out` is good."""
    try:
        pv, pi = probe(video), probe(intro)
    except Exception as e:
        log("  intro + video: could not read -", str(e)[:120])
        return False
    want = pv["dur"] + pi["dur"]
    lst = out + ".list.txt"
    with open(lst, "w") as f:
        f.write(f"file '{os.path.abspath(intro)}'\nfile '{os.path.abspath(video)}'\n")
    tmp = out + ".part.mp4"
    ok = False
    same = (pi.get("w"), pi.get("h"), pi.get("vcodec"), pi.get("pix"), pi.get("sr")) == \
           (pv.get("w"), pv.get("h"), pv.get("vcodec"), pv.get("pix"), pv.get("sr")) and \
           abs(pi.get("fps", 0) - pv.get("fps", 0)) < 0.01 and pv.get("audio")
    if same:
        try:
            _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                  "-movflags", "+faststart", tmp])
            got = probe(tmp)
            ok = abs(got["dur"] - want) < 1.0 and got.get("audio")
        except Exception as e:
            log("  intro + video: quick join failed -", str(e)[:120])
    if not ok:                         # one encode of the whole video (slower, always works)
        try:
            n_a = "[0:a][1:a]" if pv.get("audio") else None
            if n_a:
                fc = "[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][a]"
            else:
                fc = "[0:v][1:v]concat=n=2:v=1:a=0[v]"
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", intro, "-i", video, "-filter_complex", fc, "-map", "[v]"]
            cmd += (["-map", "[a]", "-c:a", "aac", "-b:a", "192k"] if n_a else [])
            _run(cmd + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", tmp])
            got = probe(tmp)
            ok = abs(got["dur"] - want) < 1.5
        except Exception as e:
            log("  intro + video: join failed -", str(e)[:160])
    if os.path.exists(lst):
        os.remove(lst)
    if ok:
        os.replace(tmp, out)
        return True
    if os.path.exists(tmp):
        os.remove(tmp)
    return False


def shift_timeline(part_times, segs, sec):
    """everything in the story's timeline moves `sec` later (chapters, subtitles' line list, Reels, retention)"""
    pt = [float(t) + sec for t in part_times]
    sg = [(float(s[0]) + sec,) + tuple(s[1:]) for s in segs]
    return pt, sg
