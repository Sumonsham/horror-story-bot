"""THE AI INSPECTOR (owner, 30 Nov 2026: "make the automation more powerful"). Every finished cartoon part is WATCHED
by Gemini (video understanding, a small silent 480p copy - nothing leaves except to Google's own model) before it goes
into the video. It looks for what a human editor would catch:
  * a person cut by the frame edge or out of the picture while speaking,
  * a hand held over a mouth / face while that person talks,
  * a mouth that does not move while that person is clearly the one talking (when it can tell),
  * a person walking on a wall, floating, or crossing over a door / furniture,
  * a broken / frozen / empty picture.
inspect(path, info) -> {"ok": bool, "severe": bool, "issues": [...]} or None (no key / no answer).
A severe part is drawn once more in the SAFE way (bot.render_part: wide and two-shots only, no hand at the face, no
self-made acts) - the safer drawing is kept. TVTOON_INSPECT=0 turns the inspector off."""
import base64
import json
import os
import re
import subprocess

import requests

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
MODELS = ["gemini-flash-lite-latest", "gemini-flash-latest"]

ASK = """You are the strict picture editor of an Indian 2D cartoon series. Watch this clip (one scene, silent copy).
{info}
Report ONLY real, clearly visible faults:
- "frame": a person cut by the frame edge or out of the picture while the scene is about him;
- "hand_face": a hand held over the mouth / face for a long time (more than a moment);
- "float": a person walking on a wall, in the air, or across a door / furniture;
- "broken": a broken, frozen, empty or garbled picture;
- "lipsync": the clearly speaking person's mouth never moves;
- "story": the picture clearly does not show what this scene is about (another kind of place, day for night, a
  close-up of an object or furniture instead of the place, a happy bright picture in a frightening moment);
- "background": a painted PERSON, a giant figure, hands or body parts in the background picture behind our drawn
  cartoon people (they would look like two different worlds);
- "scale": our cartoon people standing on a table / shelf / furniture, tiny next to the painted things, or far too
  big for the place;
- "weather": rain falling inside a room, white rings / circles floating in the air or on walls, wavy walls;
- "cast": a person drawn clearly against the description (a woman drawn as a man, an adult drawn as a small child).
Answer ONLY JSON: {{"issues": [{{"kind": "frame|hand_face|float|broken|lipsync|story|background|scale|weather|cast",
"second": n, "how_bad": 1-3, "what": "short English"}}]}} - an empty list when the clip is fine. Do not report style
choices."""


def _proxy(path, out):
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", path, "-an", "-vf", "scale=-2:480,fps=2", "-c:v", "libx264",
                        "-preset", "veryfast", "-crf", "32", out], capture_output=True)
    return out if r.returncode == 0 and os.path.exists(out) and os.path.getsize(out) < 18 * 1024 * 1024 else None


def inspect(path, info="", log=print):
    key = os.environ.get("GEMINI_API_KEY")
    if os.environ.get("TVTOON_INSPECT") == "0" or os.environ.get("MOCK") == "1" or not key or not os.path.exists(path):
        return None
    px = _proxy(path, path.replace(".mp4", "_inspect.mp4"))
    if not px:
        return None
    data = base64.b64encode(open(px, "rb").read()).decode()
    try:
        os.remove(px)
    except OSError:
        pass
    body = {"contents": [{"parts": [{"inline_data": {"mime_type": "video/mp4", "data": data}},
                                    {"text": ASK.format(info=info or "")}]}],
            "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json",
                                 "mediaResolution": "MEDIA_RESOLUTION_LOW"}}
    from tvtoon import gkeys as _GK
    for key, m in [(k_, m_) for k_ in (_GK.keys() or [key])
                   for m_ in (os.environ.get("TVTOON_INSPECT_MODELS") or ",".join(MODELS)).split(",")]:
        try:                                         # (19 Dec 2026) every key in turn
            r = requests.post(f"{GEMINI_BASE}/models/{m.strip()}:generateContent", headers={"x-goog-api-key": key},
                              json=body, timeout=180)
            if not r.ok:
                continue
            txt = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"] if not p.get("thought"))
            j = json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
        except Exception:
            continue
        iss = [i for i in (j.get("issues") or []) if isinstance(i, dict) and i.get("kind")]
        severe = any(int(i.get("how_bad") or 1) >= 2 and i["kind"] in ("frame", "hand_face", "float", "broken", "scale",
                                                                       "weather") for i in iss)
        lim_ = 1 if os.environ.get("INSPECT_BG_STRICT") == "1" else 2      # (video_review lessons: stricter)
        bg_bad = any(int(i.get("how_bad") or 1) >= lim_ and i["kind"] in ("background", "story", "scale") for i in iss)
        return {"ok": not iss, "severe": severe or bg_bad, "bg_bad": bg_bad, "issues": iss[:8]}
    return None
