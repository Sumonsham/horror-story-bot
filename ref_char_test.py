"""Reference-look character test (owner, 15 Dec 2026 19:24: "Kore dekhan agey").

ONE original character drawn as hand-made Indian TV-cartoon artwork (the look of the owner's reference video,
never its characters): a master picture first, then 5 more pictures made WITH the master as the reference so
the face, hair, clothes and colours stay the same. Each picture is cut out of its plain background and a contact
sheet is made. Nothing is posted, nothing is approved, nothing goes into production.

Cloudflare: at most 6 pictures (one try each, a second try only for a refused / empty answer, MAX_PICS hard cap).
Run only by the owner's explicit order (workflow 'Reference character test').
"""
import base64
import io
import json
import os
import sys
import time

import numpy as np
import requests
from PIL import Image, ImageDraw

MODEL = "@cf/black-forest-labs/flux-2-klein-4b"
MAX_PICS = int(os.environ.get("REF_MAX_PICS", "7"))
OUT = sys.argv[1] if len(sys.argv) > 1 else "work/ref_char"

STYLE = ("Professional Indian 2D TV cartoon character artwork, hand-drawn digital illustration like a Hindi or Bengali "
         "animated moral-story series: clean dark brown outlines of even medium thickness, flat colours with ONE soft "
         "cel-shadow tone, realistic adult proportions about seven heads tall, slim natural body, natural expressive "
         "face with almond eyes, white eye whites, dark brown irises, defined eyebrows, a drawn nose with nostrils, "
         "shaped lips, neat ears. Plain flat light grey background, the WHOLE body inside the picture with wide "
         "margins, no floor, no shadow, no other objects, no text, no watermark")
WHO = ("Haripada Das, a 48-year-old Bengali village tea-stall owner: medium build, warm brown skin, short black "
       "side-parted hair with a little grey at the temples, a thick black moustache, kind tired eyes, a cream cotton "
       "kurta with sleeves rolled to the elbow and two small patches, a red-and-white checked gamchha over his left "
       "shoulder, a white dhoti folded to just below the knees, simple brown leather chappals")
SAME = ("EXACTLY the same character as the reference picture: identical face, hair, moustache, skin colour, kurta, "
        "patches, gamchha, dhoti, chappals, colours, outline thickness and drawing style")

POSES = [
    ("master", None, "seen in three-quarter view turned slightly to the RIGHT, standing straight, arms hanging relaxed a "
     "little away from the body, open hands, feet flat, calm neutral face, mouth closed"),
    ("front", "master", "now seen straight from the FRONT facing the viewer, standing straight, arms relaxed by the sides, "
     "calm face, mouth closed"),
    ("talk", "master", "three-quarter view turned to the RIGHT, standing and TALKING to someone on the right: the right-side "
     "arm raised forward at chest height with the open palm turned up in an explaining gesture, the other arm relaxed, "
     "mouth open mid-word, eyebrows slightly raised"),
    ("walk", "master", "seen from the SIDE in profile walking to the RIGHT, mid-stride: the front leg forward with the heel on "
     "the ground, the back leg behind on its toes, the arms swinging opposite to the legs"),
    ("sit", "master", "three-quarter view turned to the RIGHT, SITTING on a simple low wooden bench (the bench is the only "
     "object): thighs horizontal, knees bent, both feet flat on the ground, hands resting on the knees"),
    ("face", "master", "a CLOSE-UP of the head and shoulders only, three-quarter view turned to the RIGHT, a WORRIED "
     "expression: eyebrows drawn up in the middle, eyes wide, mouth slightly open"),
]


def accounts():
    out = []
    for suf in ("", "_2"):
        a, t = os.environ.get("CF_ACCOUNT_ID" + suf, ""), os.environ.get("CF_API_TOKEN" + suf, "")
        if a and t:
            out.append((a, t))
    return out


def _small_jpeg(path):
    im = Image.open(path).convert("RGB")
    im.thumbnail((504, 504))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=92)
    return b.getvalue()


USED = {"n": 0}


def ask(prompt, ref, w, h, seed, log):
    errs = []
    for acct, tok in accounts():
        for attempt in range(2):
            if USED["n"] >= MAX_PICS:
                raise RuntimeError("picture cap reached")
            fields = {"prompt": (None, prompt[:2000]), "width": (None, str(w)), "height": (None, str(h)),
                      "seed": (None, str(seed + attempt))}
            if ref:
                fields["input_image_0"] = ("ref.jpg", _small_jpeg(ref), "image/jpeg")
            r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai/run/{MODEL}",
                              headers={"Authorization": f"Bearer {tok}"}, files=fields, timeout=180)
            if r.ok:
                img = ((r.json().get("result") or {}).get("image"))
                if img:
                    USED["n"] += 1
                    return base64.b64decode(img)
            msg = f"HTTP {r.status_code}: {r.text[:200]}"
            errs.append(msg)
            log("  " + msg)
            if r.status_code in (401, 403) or "4006" in r.text:
                break                                  # this account: next one
            if r.status_code == 429:
                time.sleep(20)
    raise RuntimeError("; ".join(errs)[-400:])


def cutout(rgb):
    """the plain light background -> transparent (flood from the border by colour distance)"""
    import cv2
    a = np.asarray(rgb.convert("RGB")).astype(np.int16)
    h, w = a.shape[:2]
    border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    bg = np.median(border, axis=0)
    near = (np.abs(a - bg).sum(axis=2) < 46).astype(np.uint8)
    mask = np.zeros((h + 2, w + 2), np.uint8)
    flood = near.copy()
    for (x, y) in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        if flood[y, x]:
            cv2.floodFill(flood, mask, (x, y), 2)
    alpha = np.where(flood == 2, 0, 255).astype(np.uint8)
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0)
    out = np.dstack([np.asarray(rgb.convert("RGB")), alpha])
    return Image.fromarray(out, "RGBA")


def sheet(items, path):
    tw, th = 360, 540
    S = Image.new("RGB", (tw * len(items), th + 40), (236, 236, 230))
    d = ImageDraw.Draw(S)
    for i, (name, im) in enumerate(items):
        t = im.copy()
        t.thumbnail((tw - 20, th - 20))
        bgc = Image.new("RGB", t.size, (205, 222, 200))
        bgc.paste(t, (0, 0), t if t.mode == "RGBA" else None)
        S.paste(bgc, (i * tw + (tw - t.width) // 2, 10 + (th - 20 - t.height) // 2))
        d.text((i * tw + 12, th + 8), name, fill=(30, 30, 30))
    S.save(path, quality=92)


def main():
    os.makedirs(OUT, exist_ok=True)
    lines = []

    def log(s):
        print(s, flush=True)
        lines.append(s)

    if not accounts():
        log("no Cloudflare keys in this run - nothing made")
        return 1
    report, items = [], []
    for k, (name, ref, pose) in enumerate(POSES):
        w, h = (1024, 1024) if name == "face" else (832, 1248)
        prompt = f"{STYLE}. The character: {WHO}. " + (f"{SAME}, " if ref else "") + pose + "."
        refp = os.path.join(OUT, f"{ref}.png") if ref else None
        try:
            data = ask(prompt, refp, w, h, 4401 + k * 17, log)
        except Exception as e:
            log(f"{name}: FAILED {str(e)[:300]}")
            report.append({"pose": name, "ok": False, "error": str(e)[:300]})
            if name == "master":
                break
            continue
        im = Image.open(io.BytesIO(data)).convert("RGB")
        im.save(os.path.join(OUT, f"{name}.png"))
        cut = cutout(im)
        cut.save(os.path.join(OUT, f"{name}_cut.png"))
        items.append((name, cut))
        report.append({"pose": name, "ok": True, "size": im.size, "reference": ref})
        log(f"{name}: ok {im.size}")
    if items:
        sheet(items, os.path.join(OUT, "contact_sheet.jpg"))
    json.dump({"pictures_used": USED["n"], "poses": report, "approved": False,
               "note": "test only - nothing posted, nothing approved"},
              open(os.path.join(OUT, "report.json"), "w"), indent=1)
    log(f"pictures used: {USED['n']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
