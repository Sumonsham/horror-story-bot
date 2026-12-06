"""FACIAL ANIMATION TEST DELIVERABLES (owner's audits, 7 Dec 2026). Existing paintings + the ORIGINAL recorded
Bengali voices of the published 6 Dec 8 PM video - no new Cloudflare picture, nothing posted.

    python facial_test.py <out_dir> --video <published mp4 of 2026-12-06 20>

Makes: corrected_contact_sheet.jpg + face_matrix_qa.json (face_matrix.py), blink_sequence.jpg,
side_profile_before_after.jpg, failed_cases_before_after.jpg, side_profile_speech.mp4 (12 s, the same engine as the
video), facial_animation_test.mp4 (~20 s: front / three-quarter / side speech, blinks, fear, anger) and
facial_qa_report.md. Debug landmarks are never drawn into a video (checked: green pixels).
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SH = os.path.join(HERE, "assets", "cinematic_shots")
STRANGER = "পরম আফসোস... উসকে বাদ ফণীভূষণ সাহা যব রুপেয়া জোগাড় করকে ঘরে ফিরলেন, তব ক্যা হুয়া মাস্টারমশাই"
MASTER = "ফণীভূষণ অলৌকিকভাবে বন্ধুদের সাহায্যে সমস্ত ঋণ শোধ করে জয়ী হয়ে ফিরে এসেছিলেন। ভেবেছিলেন স্ত্রীকে নিয়ে নতুন করে সংসার"
SEGMENTS = [   # (title, painting, audio at, seconds, talk, extra meta)
    ("front - Bengali speech", "2026-12-06_20/shot_05_01", 782.3, 4.2, [[0.0, 4.2, False, "sad", STRANGER]], {}),
    ("three-quarter - Bengali speech", "2026-12-06_20/shot_09_04", 793.8, 4.0, [[0.0, 4.0, False, "calm", MASTER]],
     {"act_speaker_pick": "largest"}),
    ("side profile - Bengali speech", "2026-12-06_20/shot_00_03", 786.5, 4.0, [[0.0, 4.0, False, "sad", STRANGER[30:]]],
     {"act_speaker_pick": "side"}),
    ("blink cycle", "2026-12-04_20/shot_00_03", 754.0, 3.0, [[0.0, 3.0, True, "", ""]], {"act_blinks": [0.4, 1.3, 2.2]}),
    ("fear reaction", "2026-12-06_20/shot_03_01", 754.0, 3.0, [[0.0, 3.0, True, "scared", ""]], {"act_blinks": []}),
    ("angry reaction", "2026-12-06_20/shot_02_02", 754.0, 3.0, [[0.0, 3.0, True, "angry", ""]], {"act_blinks": []}),
]


def _run(cmd):
    subprocess.run(cmd, check=True, capture_output=True)


def _cut():
    try:
        from rembg import new_session, remove
        sess = new_session("u2netp")

        def cut(pic, w, h):
            return np.array(remove(pic, session=sess, only_mask=True).convert("L").resize((w, h)))
        return cut
    except Exception:
        return None


def render(out, video, segs, name, cut, act="1", log=print):
    """the segments through the real painted 2.5D engine (render_scene), joined into one continuous mp4"""
    import cartoon25d as C
    os.environ["C25D_ACT"] = act
    parts = []
    for i, (title, shot, at, dur, talk, extra) in enumerate(segs):
        wav = os.path.join(out, f"_{name}_{i}.wav")
        _run(["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}", "-t", f"{dur:.2f}", "-i", video, "-vn", "-ac", "1",
              "-ar", "44100", wav])
        C._LAYER_CACHE.clear()
        p = os.path.join(out, f"_{name}_{i}.mp4")
        meta = {"place": "রাত, নদী", "ambience": ["night"], "actions": [""] * len(talk),
                "speakers": [""] * len(talk)}
        meta.update(extra)
        C.render_scene([(os.path.join(SH, shot + ".jpg"), 0.0)], wav, p, 1, "creepy", talk=[tuple(t) for t in talk],
                       meta=meta, cutout_fn=cut, log=log)
        lab = os.path.join(out, f"_{name}_{i}_l.mp4")
        _run(["ffmpeg", "-y", "-v", "error", "-i", p, "-vf",
              f"drawtext=text='{title}':x=20:y=20:fontsize=30:fontcolor=white:box=1:boxcolor=black@0.55",
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-ar", "44100", "-ac", "2", lab])
        parts.append(lab)
    lst = os.path.join(out, f"_{name}.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.abspath(p)}'\n" for p in parts)
    dst = os.path.join(out, name)
    _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", dst])
    os.environ["C25D_ACT"] = "0"
    return dst


def stills(out, cut):
    """blink_sequence.jpg, side_profile_before_after.jpg, failed_cases_before_after.jpg (the painting's own pixels)"""
    import cv2
    import cartoon25d as C
    import act25d as A
    import face_matrix as FM
    os.environ["C25D_ACT"] = "1"
    os.environ["C25D_ACT_BODY"] = "0"

    def face_of(shot, side=False):
        C._LAYER_CACHE.clear()
        L = C.split_25d_layers(os.path.join(SH, shot + ".jpg"), 1280, 720, cutout_fn=cut)
        AA = A.analyse(L)
        c = [p for p in AA["people"] if p.get("face")]
        if side:
            c = [p for p in c if p["face"]["kind"] == "side"] or c
        return L, max(c, key=lambda q: q["face"]["box"][2])

    def crop(img, cx, cy, r, size=260):
        return cv2.resize(np.clip(img, 0, 255).astype(np.uint8)[max(0, cy - r):cy + r, max(0, cx - r):cx + r],
                          (size, size), interpolation=cv2.INTER_CUBIC)

    def label(t, s, col=(0, 255, 255)):
        cv2.rectangle(t, (0, 0), (t.shape[1], 20), (0, 0, 0), -1)
        cv2.putText(t, s, (4, 15), 0, 0.48, col, 1, cv2.LINE_AA)
        return t
    # --- blink sequence: open, half, closed, half (re-opening), open - on a face with visible eyes
    L, p = face_of("2026-12-04_20/shot_00_03")
    F = p["face"]
    ex = int(np.mean([e["c"][0] for e in F["eyes"]]))
    ey = int(np.mean([e["c"][1] for e in F["eyes"]]))
    r = int(0.42 * F["box"][2])
    tiles = []
    for t, lab in ((0.0, "open"), (0.045, "closing"), (0.09, "closed"), (0.14, "re-opening"), (0.30, "open")):
        for q in L["act"]["people"]:
            q["blinks"] = [0.0]
        src, _ = A.frame(L, L["fg"], L["fg_a"], t, {"dt": 0.04})
        tiles.append(label(crop(src, ex, ey, r), f"t={t:.2f}s {lab}"))
    cv2.imwrite(os.path.join(out, "blink_sequence.jpg"), np.hstack(tiles))
    # --- side profile: rest / speak_A / speak_O / fear / angry, mouth and eye
    rows = []
    for shot in ("2026-12-06_20/shot_00_03",):           # (the stranger, looking right)
        L, p = face_of(shot, side=True)
        F = p["face"]
        P = F["profile"]
        w = F["box"][2]
        mx, my = int(P["xf"] - P["s"] * 0.15 * w), int(P["ym"])
        vx, vy = [int(v) for v in A._visible_eye(F)]
        mt, et = [], []
        for name in ("rest", "speak_A", "speak_O", "fear", "angry"):
            img = FM.render_state(L, p, name, FM.STATES[name], A)
            mt.append(label(crop(img, mx, my, int(0.32 * w)), "mouth " + name))
            et.append(label(crop(img, vx, vy, int(0.25 * w)), "eye " + name))
        rows += [np.hstack(mt), np.hstack(et)]
    cv2.imwrite(os.path.join(out, "side_profile_before_after.jpg"), np.vstack(rows))
    # --- the cases that failed in the owner's audit: original (rest) next to the corrected state
    cases = [("2026-12-06_20/shot_05_01", False, "speak_O", "mouth"), ("2026-12-06_20/shot_09_04", False, "speak_O", "mouth"),
             ("2026-12-06_20/shot_03_01", False, "speak_O", "mouth"), ("2026-12-06_20/shot_00_03", True, "speak_A", "mouth"),
             ("2026-12-06_20/shot_00_03", True, "blink", "eye"), ("2026-12-06_20/shot_00_03", True, "fear", "eye"),
             ("2026-12-06_20/shot_00_03", True, "angry", "eye"), ("2026-12-05_20/shot_04_02", False, "blink", "eye")]
    rows = []
    for shot, side, state, where in cases:
        L, p = face_of(shot, side=side)
        F = p["face"]
        w = F["box"][2]
        if where == "mouth":
            cx, cy = (int(F["profile"]["xf"] - F["profile"]["s"] * 0.15 * w), int(F["profile"]["ym"])) if F.get("profile") \
                else (int(F["mouth"]["c"][0]), int(F["mouth"]["c"][1]))
            rr = int(0.34 * w)
        else:
            cx, cy = [int(v) for v in A._visible_eye(F)] if F["kind"] == "side" else \
                (int(np.mean([e["c"][0] for e in F["eyes"]])), int(np.mean([e["c"][1] for e in F["eyes"]])))
            rr = int(0.3 * w) if F["kind"] == "side" else int(0.45 * w)
        a = crop(FM.render_state(L, p, "rest", {}, A), cx, cy, rr, 220)
        b = crop(FM.render_state(L, p, state, FM.STATES[state], A), cx, cy, rr, 220)
        rows.append(np.hstack([label(a, f"{shot[-10:]} {F['kind'][:5]} original"), label(b, f"{state} now")]))
    rows = [np.hstack(rows[i:i + 2]) if i + 1 < len(rows) else np.hstack([rows[i], rows[i] * 0])
            for i in range(0, len(rows), 2)]
    cv2.imwrite(os.path.join(out, "failed_cases_before_after.jpg"), np.vstack(rows))
    # --- full-face fear / angry next to rest: front, three-quarter, side
    rows = []
    for shot, side in (("2026-12-06_20/shot_03_01", False), ("2026-12-06_20/shot_09_04", False),
                       ("2026-12-06_20/shot_05_01", False), ("2026-12-06_20/shot_00_03", True)):
        L, p = face_of(shot, side=side)
        F = p["face"]
        x, y, w, h = [int(v) for v in F["box"]]
        cx, cy, rr = x + w // 2, y + int(0.55 * h), int(0.75 * max(w, h))
        tl = [label(crop(FM.render_state(L, p, n, FM.STATES[n], A), cx, cy, rr, 300), f"{F['kind']} {n}")
              for n in ("rest", "fear", "angry")]
        rows.append(np.hstack(tl))
    cv2.imwrite(os.path.join(out, "fear_angry_full_face.jpg"), np.vstack(rows))
    os.environ["C25D_ACT"] = "0"
    os.environ.pop("C25D_ACT_BODY", None)


def video_checks(path):
    import cv2
    cap = cv2.VideoCapture(path)
    n = green = 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        if n % 5 == 0:
            green += int(((f[..., 1] > 240) & (f[..., 0] < 30) & (f[..., 2] < 30)).sum())
        n += 1
    return {"frames": n, "green_debug_pixels": green}


if __name__ == "__main__":
    a = sys.argv[1:]
    out = a[0]
    video = a[a.index("--video") + 1]
    os.makedirs(out, exist_ok=True)
    import face_matrix as FM
    cut = _cut()
    rep = {"matrix": FM.run(out)}
    stills(out, cut)
    rep["side_profile_speech"] = video_checks(render(out, video, [
        ("side profile - the stranger speaks (11 s)", "2026-12-06_20/shot_00_03", 782.2, 11.2,
         [[0.0, 11.2, False, "sad", STRANGER]], {"act_speaker_pick": "side"})], "side_profile_speech.mp4", cut))
    rep["facial_animation_test"] = video_checks(render(out, video, SEGMENTS, "facial_animation_test.mp4", cut))
    with open(os.path.join(out, "facial_test.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1, default=str)
    print(json.dumps({k: v for k, v in rep.items() if k != "matrix"}, indent=1))
