"""ACTING TEST (owner's master prompt, 7 Dec 2026, part 11): tests A-F of the face + body acting (act25d.py,
lipsync_bn.py) on EXISTING painted shots and the ORIGINAL recorded voice - no Cloudflare picture, nothing posted.

    python acting_test.py <out_dir> [--video <published mp4 of the slot>] [--slot 2026-12-06_20]

Every test is rendered twice with the same painted 2.5D engine: before (C25D_ACT=0) and after (C25D_ACT=1), put
side by side, plus: a face comparison (original face | animated face), contact sheets, the landmark QA picture
(QA only - never in a video) and qa_report.json / .md with measured numbers. The technical result, the visual QA
result and the production readiness are kept apart: production readiness is ALWAYS "waiting for the owner's eyes".
"""
import json
import math
import os
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# the Monihara (6 Dec 2026, 8 PM) test plan: shots of the story, the times of its published video
PLAN = {
    "slot": "2026-12-06_20",
    "cast_names": ["মাস্টারমশাই", "পথিক", "ফণীভূষণ", "মণিমালিকা"],      # the cast sheet, left -> right
    "tests": [
        {"id": "A", "name": "breathing + idle acting (two people sitting, narration)", "at": 754.0, "dur": 14.0,
         "shots": [["shot_05_00", 0.0]], "talk": [[0.0, 14.0, True, "", ""]]},
        {"id": "B", "name": "facial expressions + eyes (close-up, emotions in turn)", "at": 754.0, "dur": 15.0,
         "shots": [["shot_05_01", 0.0]],
         "talk": [[0.0, 3.0, True, "calm", ""], [3.0, 6.0, True, "scared", ""], [6.0, 9.0, True, "sad", ""],
                  [9.0, 12.0, True, "angry", ""], [12.0, 15.0, True, "shock", ""]]},
        {"id": "C", "name": "Bengali dialogue lip-sync (the stranger speaks, close-up)", "at": 782.0, "dur": 11.6,
         "shots": [["shot_05_01", 0.0]],
         "talk": [[0.2, 11.2, False, "sad", "পরম আফসোস... উসকে বাদ ফণীভূষণ সাহা যব রুপেয়া জোগাড় করকে ঘরে ফিরলেন, তব ক্যা হুয়া মাস্টারমশাই"]],
         "speakers": ["পথিক"]},
        {"id": "D", "name": "walking (a full-figure painting, legs from the pose)", "at": 448.0, "dur": 8.0,
         "shots": [["shot_03_00", 0.0]], "talk": [[0.0, 8.0, True, "scared", "সে ধীরে ধীরে এগিয়ে গেল"]],
         "actions": ["walking slowly forward"]},
        {"id": "E", "name": "environment kept (river, fog, bats, parallax) with acting on", "at": 250.0, "dur": 10.0,
         "shots": [["shot_01_00", 0.0]], "talk": [[0.0, 10.0, True, "", ""]]},
        {"id": "F", "name": "combined 46 s horror scene (narration, the stranger, the master)", "at": 754.0, "dur": 46.0,
         "shots": [["shot_05_00", 0.0], ["shot_05_01", 27.5], ["shot_05_00", 40.0]],
         "talk": [[0.0, 27.4, True, "", ""],
                  [28.2, 39.2, False, "sad", "পরম আফসোস... উসকে বাদ ফণীভূষণ সাহা যব রুপেয়া জোগাড় করকে ঘরে ফিরলেন, তব ক্যা হুয়া মাস্টারমশাই"],
                  [39.8, 46.0, False, "calm", "ফণীভূষণ অলৌকিকভাবে বন্ধুদের সাহায্যে সমস্ত ঋণ শোধ করে জয়ী হয়ে ফিরে এসেছিলেন"]],
         "speakers": ["", "পথিক", "মাস্টারমশাই"]},
    ],
}


def _run(cmd):
    subprocess.run(cmd, check=True, capture_output=True)


def _cut_audio(video, at, dur, out):
    _run(["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}", "-t", f"{dur:.2f}", "-i", video, "-vn", "-ac", "1",
          "-ar", "44100", out])


def _frames(path, step=1):
    import cv2
    cap = cv2.VideoCapture(path)
    out, i = [], 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        if i % step == 0:
            out.append(f)
        i += 1
    return out


def _flow_motion(frames, box, bg_box, step=12):
    """the person's OWN movement: 95th percentile optical flow in the person's box minus the background's"""
    import cv2
    own = []
    for i in range(0, len(frames) - step, step):
        a, b = [cv2.cvtColor(frames[j], cv2.COLOR_BGR2GRAY) for j in (i, i + step)]

        def m(bx):
            x, y, w, h = bx
            fl = cv2.calcOpticalFlowFarneback(a[y:y + h, x:x + w], b[y:y + h, x:x + w], None, 0.5, 3, 15, 3, 5, 1.2, 0)
            return fl.reshape(-1, 2)
        fp, fb = m(box), m(bg_box)
        rel = fp - np.median(fb, 0)
        own.append(float(np.percentile(np.linalg.norm(rel, axis=1), 95)))
    return round(float(np.median(own)), 2) if own else 0.0, round(float(max(own)), 2) if own else 0.0


def run(out, video, slot=None, log=print):
    import cv2
    import cartoon25d as C
    import act25d as ACT
    import prodreport as PR
    os.makedirs(out, exist_ok=True)
    slot = slot or PLAN["slot"]
    sdir = os.path.join(HERE, "assets", "cinematic_shots", slot)
    sheet = os.path.join(sdir, "cast.jpg.raw")
    sheet = sheet if os.path.exists(sheet) else os.path.join(sdir, "cast.jpg")
    try:
        from rembg import new_session, remove
        sess = new_session("u2netp")

        def cut(pic, w, h):
            return np.array(remove(pic, session=sess, only_mask=True).convert("L").resize((w, h)))
    except Exception:
        cut = None
    report = {"slot": slot, "started": time.strftime("%Y-%m-%d %H:%M"), "cloudflare_requests": 0, "tests": [],
              "models": {k: bool(ACT.model(k)) for k in ACT.MODELS}}
    import lipsync_bn as LB
    report["rhubarb"] = bool(LB.rhubarb_bin())
    for T in PLAN["tests"]:
        if os.environ.get("ACT_TESTS") and T["id"] not in os.environ["ACT_TESTS"]:
            continue
        t0 = time.time()
        wav = os.path.join(out, f"test_{T['id']}.wav")
        _cut_audio(video, T["at"], T["dur"], wav)
        segs = [(os.path.join(sdir, s + ".jpg"), st) for s, st in T["shots"]]
        talk = [tuple(x) for x in T["talk"]]
        meta = {"place": "গ্রামের নদীর ঘাট, রাত, কুয়াশা", "ambience": ["night", "river"],
                "actions": T.get("actions") or [""] * len(talk),
                "speakers": T.get("speakers") or [""] * len(talk), "cast_sheet": sheet,
                "cast_names": PLAN["cast_names"]}
        outs = {}
        for tag, val in (("before", "0"), ("after", "1")):
            os.environ["C25D_ACT"] = val
            C._LAYER_CACHE.clear()
            p = os.path.join(out, f"test_{T['id']}_{tag}.mp4")
            m_ = dict(meta)
            C.render_scene(segs, wav, p, 1, "scare" if T["id"] in ("B", "D") else "creepy", talk=talk, meta=m_,
                           cutout_fn=cut, log=log)
            outs[tag] = p
            if tag == "after":
                T["lip_method"] = m_.get("lip_method", "none")
        os.environ["C25D_ACT"] = "0"
        ba = os.path.join(out, f"test_{T['id']}_before_after.mp4")
        _run(["ffmpeg", "-y", "-v", "error", "-i", outs["before"], "-i", outs["after"], "-filter_complex",
              "[0:v]scale=960:540,drawtext=text='BEFORE':x=16:y=14:fontsize=30:fontcolor=white:box=1:boxcolor=black@0.5[a];"
              "[1:v]scale=960:540,drawtext=text='AFTER (acting)':x=16:y=14:fontsize=30:fontcolor=white:box=1:boxcolor=black@0.5[b];"
              "[a][b]hstack", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac",
              "-shortest", ba])
        # ---- measurements on the AFTER video (and the BEFORE for comparison)
        os.environ["C25D_ACT"] = "1"
        C._LAYER_CACHE.clear()
        L = C.split_25d_layers(segs[0][0], 1280, 720, cutout_fn=cut)
        A = ACT.analyse(L)
        ACT.identify(L, sheet, PLAN["cast_names"])
        dbg = ACT.debug_sheet(L, os.path.join(out, f"test_{T['id']}_QA_landmarks.jpg"))
        os.environ["C25D_ACT"] = "0"
        fa, fb = _frames(outs["after"]), _frames(outs["before"])
        res = {"id": T["id"], "name": T["name"], "seconds": T["dur"], "render_s": round(time.time() - t0, 1),
               "lip_method": T.get("lip_method"), "found": dbg,
               "who": [{"who": p.get("who", "?"), "score": p.get("who_score")} for p in A.get("people", [])]}
        if A.get("people"):
            p0 = max(A["people"], key=lambda p: (p.get("face") or {"box": (0, 0, 0, 0)})["box"][2])
            bx0, by0, bx1, by1 = p0["bbox"]
            box = (max(0, bx0), max(0, by0), max(8, min(1279, bx1) - max(0, bx0)), max(8, min(719, by1) - max(0, by0)))
            bg = (40, 20, 220, 140) if bx0 > 300 else (1000, 20, 220, 140)
            res["own_motion_px_after"] = _flow_motion(fa, box, bg)
            res["own_motion_px_before"] = _flow_motion(fb, box, bg)
        # debug overlays never in the video: pure green dots
        g = sum(int(((f[..., 1] > 240) & (f[..., 0] < 30) & (f[..., 2] < 30)).sum()) for f in fa[::10])
        res["green_debug_pixels_in_video"] = g
        # mouth during silence (the lip track itself)
        try:
            import lipsync_bn as LB
            env = C.voice_envelope(wav, 25)
            trk, _m = LB.scene_track(wav, talk, env, 25)
            res["speaking_frames"] = len(trk)
            res["mouth_open_in_silence_frames"] = sum(1 for f_, v in trk.items() if v[0] > 0.02 and
                                                      (f_ >= len(env) or env[f_] < 0.06))
        except Exception as e:
            res["lip_error"] = str(e)[:80]
        report["tests"].append(res)
        log(f"  test {T['id']} done in {res['render_s']} s")
    # face comparison clip (test C or F): original face | animated face
    try:
        C_ = next((t for t in report["tests"] if t["id"] == "C"), None)
        if C_ and C_["found"]["faces"]:
            x, y, w, h = C_["found"]["faces"][0]["box"]
            pad = int(0.45 * w)
            cr = f"crop={w + 2 * pad}:{h + 2 * pad}:{max(0, x - pad)}:{max(0, y - pad)},scale=480:-2"
            _run(["ffmpeg", "-y", "-v", "error", "-i", os.path.join(out, "test_C_before.mp4"), "-i",
                  os.path.join(out, "test_C_after.mp4"), "-filter_complex",
                  f"[0:v]{cr},drawtext=text='original':x=10:y=10:fontsize=24:fontcolor=white[a];"
                  f"[1:v]{cr},drawtext=text='animated':x=10:y=10:fontsize=24:fontcolor=white[b];[a][b]hstack",
                  "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-shortest",
                  os.path.join(out, "face_original_vs_animated.mp4")])
    except Exception as e:
        report["face_compare_error"] = str(e)[:100]
    for t in ("F",):
        p = os.path.join(out, f"test_{t}_after.mp4")
        if os.path.exists(p):
            PR.contact_sheet(p, os.path.join(out, f"contact_sheet_{t}_after.jpg"))
            PR.contact_sheet(os.path.join(out, f"test_{t}_before.mp4"), os.path.join(out, f"contact_sheet_{t}_before.jpg"))
    report["technical_result"] = "renders finished, measurements below"
    report["visual_qa"] = "see the before/after videos and the face comparison - judged by eye, not by these numbers"
    report["production_readiness"] = "NOT active (C25D_ACT=0) - waits for the owner's visual approval"
    with open(os.path.join(out, "qa_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1, default=str)
    return report


if __name__ == "__main__":
    a = sys.argv[1:]
    out = a[0] if a else "work/acting_test"
    video = a[a.index("--video") + 1] if "--video" in a else None
    slot = a[a.index("--slot") + 1] if "--slot" in a else None
    if not video:
        sl = (slot or PLAN["slot"]).replace("_", "-")
        video = os.path.join(out, sl + ".mp4")
        if not os.path.exists(video):
            os.makedirs(out, exist_ok=True)
            subprocess.run(["curl", "-sL", "-m", "900", "-o", video,
                            f"https://github.com/Sumonsham/horror-story-bot/releases/download/videos/{sl}.mp4"], check=True)
    r = run(out, video, slot)
    print(json.dumps(r, ensure_ascii=False, indent=1, default=str)[:4000])
