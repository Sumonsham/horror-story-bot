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


def music_bed(path, sec, sr=44100, seed="intro"):
    """(owner, 5 Dec 2026: "amar voice er pichune ektu soft music") our OWN soft music under his intro - a low
    bowed drone on Sa + Pa and a slow bansuri line in a dusky raga, synthesised by composer.py (no one else's
    recording, no copyright question). Different notes for every video (the seed is the video's slot).
    Writes a stereo 16-bit wav; True when written. OWNER_INTRO_MUSIC=0 = no music."""
    if os.environ.get("OWNER_INTRO_MUSIC") == "0":
        return False
    try:
        import wave
        import numpy as np
        import composer as C
        n = int(sr * (sec + 0.5))
        t = np.arange(n) / sr
        rnd = np.random.default_rng(C._seed("bed:" + str(seed)))
        drone = sum(C._note(C.SA / 2 * r, sec + 0.5, sr, "bowed", rnd)[:n] * g for r, g in ((1.0, 0.6), (1.5, 0.35)))
        drone *= 0.75 + 0.25 * np.sin(2 * np.pi * t / 7.0)            # a slow breathing swell
        mood = ("horror", "sad", "tense", "calm")[int(rnd.integers(0, 4))]
        line = C._melody("bed:" + str(seed), mood, 10, sr, "flute", 0.9)
        line = np.tile(line, int(np.ceil(n / len(line))))[:n] if len(line) < n else line[:n]
        a = drone / (np.abs(drone).max() + 1e-9) * 0.5 + line / (np.abs(line).max() + 1e-9) * 0.35
        f_in, f_out = int(sr * 1.2), int(sr * 1.0)
        a[:f_in] *= np.linspace(0, 1, f_in)
        a[-f_out:] *= np.linspace(1, 0, f_out)
        a = a / (np.abs(a).max() + 1e-9) * 0.8
        st = np.stack([a, np.roll(a, int(sr * 0.012))], 1)             # a little width
        with wave.open(path, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes((st * 32767).astype("<i2").tobytes())
        return True
    except Exception:
        return False


def fit(src, out, size=(1280, 720), fps=25, sr=44100, ch=2, max_sec=MAX_SEC, log=print, tall_zoom=False,
        music_seed=None):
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
    # the sound: his voice clear and at the channel's loudness, our own soft music under it (ducked while he speaks);
    # a clip with no sound gets the music alone (or silence) - a sound track is needed to join the story
    lay = "stereo" if ch == 2 else "mono"
    bed = out + ".bed.wav"
    has_bed = music_bed(bed, sec, sr, music_seed or os.path.basename(out))
    ends = f"afade=t=out:st={max(0.0, sec - 0.25):.2f}:d=0.25,apad"
    if p["audio"] and has_bed:
        af = (f"[0:a]aresample={sr},highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11,aformat=sample_rates={sr}:"
              f"channel_layouts={lay},asplit[vo][sc];"
              f"[1:a]aformat=sample_rates={sr}:channel_layouts={lay},volume=-25dB[m];"
              f"[m][sc]sidechaincompress=threshold=0.03:ratio=4:attack=30:release=600[md];"
              f"[vo][md]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.89,{ends}[a]")
        ins = ["-i", src, "-i", bed]
    elif p["audio"]:
        af = (f"[0:a]aresample={sr},highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11,"
              f"aformat=sample_rates={sr}:channel_layouts={lay},{ends}[a]")
        ins = ["-i", src]
    elif has_bed:
        af = f"[1:a]aformat=sample_rates={sr}:channel_layouts={lay},volume=-14dB,{ends}[a]"
        ins = ["-i", src, "-i", bed]
    else:
        af = f"[1:a]aformat=sample_rates={sr}:channel_layouts={lay}[a]"
        ins = ["-i", src, "-f", "lavfi", "-i", f"anullsrc=r={sr}:cl={lay}"]
    tmp = out + ".part.mp4"
    try:
        _run(["ffmpeg", "-y", "-loglevel", "error"] + ins + ["-filter_complex", vf + ";" + af, "-map", "[v]",
             "-map", "[a]", "-t", f"{sec:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
             "-pix_fmt", "yuv420p", "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-ar", str(sr), "-ac", str(ch),
             "-movflags", "+faststart", tmp])
        os.replace(tmp, out)
        if os.path.exists(bed):
            os.remove(bed)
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


HOOK_SEC = 10.0


def hook_start(video, sec=HOOK_SEC, segs=None):
    """(owner, 5 Dec 2026: "sob theke voyonkor jaiga ta ketey 10 second dekhiye tar por suru hobe") where the story's
    most frightening 10 seconds start: the loudest sudden moment of the sound (a scream, a thump, the ghost's cry),
    never in the first minute (the opening) and never in the last quarter (the ending is not given away). The scare
    lands ~6.5-8 s in; the start is moved back to the start of the spoken line it falls in, so no word is cut."""
    import extras
    total = probe(video)["dur"]
    st = extras.scariest_window(video, length=sec, skip_start=min(60.0, total * 0.1), skip_end=max(60.0, total * 0.25))
    st = min(max(0.0, total - sec), st + sec * 0.1)   # (scariest_window puts the peak at 75 %: now ~6.5 s in)
    for s in segs or []:                    # don't start in the middle of a word
        try:
            a, ln = float(s[0]), float(s[1])
        except (TypeError, ValueError, IndexError):
            continue
        if a < st < a + ln and st - a < 1.5:
            st = max(0.0, a - 0.1)
            break
    return round(st, 2)


def cut(video, start, sec, out, log=print):
    """`sec` seconds of `video` from `start`, re-encoded to the same size / rate / sound (a clean join), a quick sound
    fade at both ends, no fade from black (FIRST_FRAME_BRIGHT rule). True when made."""
    try:
        p = probe(video)
        tmp = out + ".part.mp4"
        _run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start:.3f}", "-i", video, "-t", f"{sec:.3f}",
              "-vf", f"fps={round(p.get('fps') or 25)},format=yuv420p,fade=t=out:st={sec - 0.2:.2f}:d=0.2",
              "-af", f"afade=t=in:d=0.12,afade=t=out:st={sec - 0.35:.2f}:d=0.35",
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "192k",
              "-ar", str(p.get("sr") or 44100), "-ac", str(p.get("ch") or 2), "-movflags", "+faststart", tmp])
        os.replace(tmp, out)
        return abs(probe(out)["dur"] - sec) < 0.6
    except Exception as e:
        log("  the 10-second hook could not be cut:", str(e)[:150])
        return False
