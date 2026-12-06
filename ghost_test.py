"""GHOSTING TEST (owner, 7 Dec 2026: "double image"). Finds DOUBLE-IMAGE frames in the rendered videos: a frame that
is a mix of the frame before a change and the frame after it (a crossfade / trail) is caught by fitting
frame = a * before + (1 - a) * after; a real single image cannot be fitted with 0.1 < a < 0.9.
Also: background pixel stability in a static shot, and the only places where the renderer blends frames
(code audit: cartoon25d.render_scene crossfade at a shot change - nowhere else).
    python ghost_test.py <out> --video <published mp4>
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def frames(p):
    import cv2
    cap = cv2.VideoCapture(p)
    o = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        o.append(cv2.resize(f, (640, 360)).astype(np.float32))
    return o


def ghost_frames(fr, cuts, span=8):
    """frames around each planned shot change that are a MIX of the frames before and after it"""
    found = []
    for c in cuts:
        if c - 2 < 0 or c + span + 1 >= len(fr):
            continue
        A, B = fr[c - 2], fr[c + span + 1]
        for i in range(c - 1, c + span):
            F = fr[i]
            d = (A - B).ravel()
            den = float((d * d).sum())
            if den < 1e-3:
                continue
            a = float(((F - B).ravel() * d).sum() / den)
            res = float(np.abs(F - (a * A + (1 - a) * B)).mean())
            single = min(float(np.abs(F - A).mean()), float(np.abs(F - B).mean()))
            if 0.1 < a < 0.9 and res < 0.6 * single:
                found.append({"frame": i, "mix_of_before": round(a, 2), "residual": round(res, 2)})
    return found


def run(out, video):
    import stability_test as S
    os.makedirs(out, exist_ok=True)
    cut = S._cut()
    rep = {"blending_in_code": "only cartoon25d.render_scene: crossfade (XF = 6 frames) at a shot change; with the "
                               "lock a change between two framings of the SAME painting is a clean cut",
           "tests": {}}
    for T in [t for t in S.TESTS if t[0] in ("B", "D", "E", "F")]:
        r = {"name": T[1]}
        for tag, lock, act in (("old", "0", "0"), ("new", "1", "1")):
            p, tr, _ = S.render_one(T, video, out, "g" + tag, cut, lock, act)
            cuts = [i for i in range(1, len(tr)) if tr[i]["t_norm"] < tr[i - 1]["t_norm"]]
            fr = frames(p)
            g = ghost_frames(fr, cuts)
            bg = [float(np.abs(fr[i][5:70] - fr[i + 1][5:70]).mean()) for i in range(len(fr) - 1)
                  if not any(-1 <= i - c < 8 for c in cuts)]
            r[tag] = {"shot_changes_at_frame": cuts, "double_image_frames": len(g), "examples": g[:3],
                      "background_change_per_frame_mean": round(float(np.mean(bg)), 3)}
        rep["tests"][T[0]] = r
        print(T[0], json.dumps(r))
    with open(os.path.join(out, "ghosting_qa.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    return rep


if __name__ == "__main__":
    a = sys.argv[1:]
    run(a[0], a[a.index("--video") + 1])
