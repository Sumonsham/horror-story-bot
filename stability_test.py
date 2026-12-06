"""IMAGE STABILITY / CHARACTER REGISTRATION TESTS (owner's master correction, 7 Dec 2026: "the image floats during
speech"). Existing paintings + the original voices of the 6 Dec 8 PM video; no Cloudflare picture, nothing posted.

Every test is rendered twice through the real engine (cartoon25d.render_scene):
  OLD = today's production look (C25D_LOCK=0, C25D_ACT=0)
  NEW = registration lock + face / body acting (C25D_LOCK=1, C25D_ACT=1)
and measured two ways:
  1. the engine's own transforms (cartoon25d.TRACE): where the person's feet are vs where the painted ground under
     them is in that frame (px), the person's extra zoom vs the ground's, frame-to-frame jitter of that gap;
  2. the rendered video itself (optical flow): the person's own movement against the ground right beside the feet.
    python stability_test.py <out> --video <published mp4 of 2026-12-06 20>
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SH = os.path.join(HERE, "assets", "cinematic_shots")
ST = "পরম আফসোস... উসকে বাদ ফণীভূষণ সাহা যব রুপেয়া জোগাড় করকে ঘরে ফিরলেন, তব ক্যা হুয়া মাস্টারমশাই"
MA = "ফণীভূষণ অলৌকিকভাবে বন্ধুদের সাহায্যে সমস্ত ঋণ শোধ করে জয়ী হয়ে ফিরে এসেছিলেন। ভেবেছিলেন স্ত্রীকে নিয়ে নতুন করে সংসার"
TESTS = [  # id, name, painting, audio at, seconds, talk, meta
    ("A", "static camera + speaking", "2026-12-06_20/shot_05_01", 782.3, 6.0, [[0, 6, False, "sad", ST]], {"force_shot": "static"}),
    ("B", "static camera + silent (narration)", "2026-12-06_20/shot_05_00", 754.0, 6.0, [[0, 6, True, "", ""]], {"force_shot": "static"}),
    ("C", "camera zoom + speaking", "2026-12-06_20/shot_05_01", 782.3, 6.0, [[0, 6, False, "sad", ST]], {"force_shot": "establish_dolly"}),
    ("D", "camera pan + speaking", "2026-12-06_20/shot_09_04", 793.8, 6.0, [[0, 6, False, "calm", MA]],
     {"force_shot": "parallax_lr", "act_speaker_pick": "largest"}),
    ("E", "two people - one speaks, one silent", "2026-12-05_20/shot_04_02", 782.3, 6.0, [[0, 6, False, "sad", ST]],
     {"act_speaker_pick": "largest"}),
    ("F", "front speech", "2026-12-06_20/shot_05_01", 782.3, 6.0, [[0, 6, False, "sad", ST]], {}),
    ("G", "three-quarter speech", "2026-12-06_20/shot_09_04", 793.8, 6.0, [[0, 6, False, "calm", MA]], {"act_speaker_pick": "largest"}),
    ("H", "side-profile speech", "2026-12-06_20/shot_00_03", 782.2, 6.0, [[0, 6, False, "sad", ST]], {"act_speaker_pick": "side"}),
    ("I", "blink - static camera", "2026-12-04_20/shot_00_03", 754.0, 4.0, [[0, 4, True, "", ""]],
     {"force_shot": "static", "act_blinks": [0.5, 1.6, 2.7]}),
    ("J", "blink - moving camera", "2026-12-04_20/shot_00_03", 754.0, 4.0, [[0, 4, True, "", ""]],
     {"force_shot": "parallax_lr", "act_blinks": [0.5, 1.6, 2.7]}),
    ("K", "fear -> anger", "2026-12-06_20/shot_03_01", 754.0, 6.0, [[0, 3, True, "scared", ""], [3, 6, True, "angry", ""]],
     {"act_blinks": []}),
    ("L", "long Bengali dialogue (20 s)", "2026-12-06_20/shot_09_04", 793.8, 20.0, [[0, 20, False, "calm", MA]],
     {"act_speaker_pick": "largest"}),
]


def _run(cmd):
    subprocess.run(cmd, check=True, capture_output=True)


def _cut():
    try:
        from rembg import new_session, remove
        sess = new_session("u2netp")
        return lambda pic, w, h: np.array(remove(pic, session=sess, only_mask=True).convert("L").resize((w, h)))
    except Exception:
        return None


def render_one(T, video, out, tag, cut, lock, act):
    import cartoon25d as C
    tid, name, shot, at, dur, talk, extra = T
    wav = os.path.join(out, f"_{tid}.wav")
    if not os.path.exists(wav):
        _run(["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}", "-t", f"{dur:.2f}", "-i", video, "-vn", "-ac", "1",
              "-ar", "44100", wav])
    os.environ["C25D_LOCK"], os.environ["C25D_ACT"] = lock, act
    C._LAYER_CACHE.clear()
    C.TRACE = []
    meta = {"place": "রাত, নদী", "ambience": ["night"], "actions": [""] * len(talk), "speakers": [""] * len(talk)}
    meta.update(extra)
    p = os.path.join(out, f"_{tid}_{tag}.mp4")
    C.render_scene([(os.path.join(SH, shot + ".jpg"), 0.0)], wav, p, 1, "creepy", talk=[tuple(x) for x in talk],
                   meta=meta, cutout_fn=cut, log=lambda *a: None)
    tr = C.TRACE
    C.TRACE = None
    return p, tr, meta.get("lip_method")


def trace_metrics(tr):
    """the person's feet vs the ground under them, from the engine's own numbers"""
    gaps, zooms = [], []
    for t in tr:
        Mf = np.array(t["Mf"])
        fx, fy = t["feet"]
        px = Mf[0, 0] * fx + Mf[0, 1] * fy + Mf[0, 2] - t["story_move"][0]
        py = Mf[1, 0] * fx + Mf[1, 1] * fy + Mf[1, 2] - t["story_move"][1]
        gaps.append((px - t["ground"][0], py - t["ground"][1]))
        zooms.append(float(np.hypot(Mf[0, 0], Mf[0, 1]) / t["ground_zoom"] - 1.0))
    g = np.array(gaps)
    d = np.linalg.norm(g, axis=1)
    cuts = [i for i in range(1, len(tr)) if tr[i]["t_norm"] < tr[i - 1]["t_norm"]]     # a planned cut, not a drift
    ok = [i for i in range(1, len(g)) if i not in cuts]
    jit = np.array([np.linalg.norm(g[i] - g[i - 1]) for i in ok]) if ok else np.zeros(1)
    feet = np.array([[np.array(t["Mf"])[0, 0] * t["feet"][0] + np.array(t["Mf"])[0, 1] * t["feet"][1] + np.array(t["Mf"])[0, 2],
                      np.array(t["Mf"])[1, 0] * t["feet"][0] + np.array(t["Mf"])[1, 1] * t["feet"][1] + np.array(t["Mf"])[1, 2]]
                     for t in tr])
    acc = [np.linalg.norm(feet[i + 1] - 2 * feet[i] + feet[i - 1]) for i in range(1, len(feet) - 1)
           if i not in cuts and i + 1 not in cuts]
    return {"planned_cuts_at_frame": cuts,
            "person_jerk_px_max": round(float(max(acc)), 2) if acc else 0.0,"feet_off_ground_px_mean": round(float(d.mean()), 2), "feet_off_ground_px_max": round(float(d.max()), 2),
            "frame_to_frame_slip_px_max": round(float(jit.max()), 2),
            "extra_zoom_vs_ground_pct_max": round(100 * float(np.abs(zooms).max()), 2)}


def flow_metrics(path, tr, step=6):
    """the rendered video: the person's own movement at the feet against the ground beside them (optical flow)"""
    import cv2
    cap = cv2.VideoCapture(path)
    fr = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        fr.append(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY))
    rel = []
    for i in range(0, min(len(fr), len(tr)) - step, step):
        Mb = np.array(tr[i]["Mb"])
        Mf = np.array(tr[i]["Mf"])
        fx, fy = tr[i]["feet"]
        x = int(Mf[0, 0] * fx + Mf[0, 1] * fy + Mf[0, 2])
        y = int(Mf[1, 0] * fx + Mf[1, 1] * fy + Mf[1, 2])
        H, W = fr[0].shape
        if not (40 <= x < W - 40 and 40 <= y < H - 4):
            continue
        a, b = fr[i], fr[i + step]
        fl = cv2.calcOpticalFlowFarneback(a, b, None, 0.5, 3, 15, 3, 5, 1.2, 0)
        person = fl[max(0, y - 40):y - 4, max(0, x - 30):x + 30].reshape(-1, 2)
        ground = np.concatenate([fl[max(0, y - 30):y, max(0, x - 120):max(1, x - 70)].reshape(-1, 2),
                                 fl[max(0, y - 30):y, min(W - 1, x + 70):min(W, x + 120)].reshape(-1, 2)])
        if len(person) and len(ground):
            rel.append(float(np.linalg.norm(np.median(person, 0) - np.median(ground, 0))) / step)
    return {"video_feet_vs_ground_px_per_frame_median": round(float(np.median(rel)), 3) if rel else None,
            "video_feet_vs_ground_px_per_frame_max": round(float(np.max(rel)), 3) if rel else None}


def side_by_side(a, b, dst, la="OLD (production today)", lb="NEW (lock + acting)"):
    _run(["ffmpeg", "-y", "-v", "error", "-i", a, "-i", b, "-filter_complex",
          f"[0:v]scale=640:360,drawtext=text='{la}':x=10:y=10:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.5[x];"
          f"[1:v]scale=640:360,drawtext=text='{lb}':x=10:y=10:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.5[y];"
          "[x][y]hstack", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac",
          "-ar", "44100", "-ac", "2", dst])


def concat(parts, dst):
    lst = dst + ".txt"
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.abspath(p)}'\n" for p in parts)
    _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", dst])


def run(out, video, only=None):
    os.makedirs(out, exist_ok=True)
    cut = _cut()
    rep = {"cloudflare_requests": 0, "tests": {}}
    for T in TESTS:
        if only and T[0] not in only:
            continue
        po, tro, _ = render_one(T, video, out, "old", cut, "0", "0")
        pn, trn, lip = render_one(T, video, out, "new", cut, "1", "1")
        r = {"name": T[1], "painting": T[2], "lip_method_new": lip,
             "old": {**trace_metrics(tro), **flow_metrics(po, tro)}, "new": {**trace_metrics(trn), **flow_metrics(pn, trn)}}
        rep["tests"][T[0]] = r
        side_by_side(po, pn, os.path.join(out, f"_{T[0]}_sbs.mp4"))
        print(T[0], json.dumps(r, ensure_ascii=False))
    os.environ["C25D_LOCK"] = os.environ["C25D_ACT"] = "0"
    groups = {"image_stability_test.mp4": "ABE", "camera_motion_stability_test.mp4": "CDJ",
              "character_registration_before_after.mp4": "FGHIKL"}
    for name, ids in groups.items():
        parts = [os.path.join(out, f"_{i}_sbs.mp4") for i in ids if os.path.exists(os.path.join(out, f"_{i}_sbs.mp4"))]
        if parts:
            concat(parts, os.path.join(out, name))
    with open(os.path.join(out, "image_stability_qa.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    return rep


if __name__ == "__main__":
    a = sys.argv[1:]
    run(a[0], a[a.index("--video") + 1], a[a.index("--only") + 1] if "--only" in a else None)
