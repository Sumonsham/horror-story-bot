"""Walk engine v2 long tests (owner, 7 Dec 2026): 30 s and 60 s continuous walking, a long dialogue line,
walk -> stop -> walk, left-to-right and right-to-left. Uses the CACHED pose pictures (no Cloudflare). Every test is
rendered through the production renderer (cartoon25d.render_scene) and measured on the walker's own layers:
planted-foot slide (walking frames only), feet off the ground, walk-in-place share, frozen frames (the same picture
at the same place for >= 0.5 s while a line is playing), loop seam jump, identity gate result.

usage: python walk_long_test.py <out_dir> [--gate-off]   (--gate-off = test the ENGINE with all 8 poses even though
the identity gate rejects them; production never does this)"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
PAINT = os.path.join(HERE, "assets", "cinematic_shots", "2026-12-06_20", "shot_03_00.jpg")
POSES = os.path.join(HERE, "assets", "walk_poses", "shot_03_00")
FPS = 25


def tests():
    w = "সে ধীরে ধীরে হাঁটতে লাগল"
    s = "সে থমকে দাঁড়াল, চারদিকে তাকাল"
    return [
        ("T1_walk_30s", 30.0, [(0.0, 30.0, w)], None),
        ("T2_walk_60s", 60.0, [(0.0, 60.0, w)], None),
        ("T3_long_dialogue_12s", 12.0, [(0.0, 12.0, w)], None),
        ("T4_walk_stop_walk", 16.0, [(0.0, 5.0, w), (5.0, 9.5, s), (9.5, 16.0, w)], None),
        ("T5_ltr", 8.0, [(0.0, 8.0, w)], "ltr"),
        ("T6_rtl", 8.0, [(0.0, 8.0, w)], "rtl"),
    ]


def cutout_fn():
    from rembg import new_session, remove
    sess = new_session("u2netp")
    return lambda pic, w_, h_: np.array(remove(pic, session=sess, only_mask=True).convert("L").resize((w_, h_)))


def measure(P, lines, dur, W=1280, H=720):
    import cartoon25d as C
    import walkcycle as WC
    wk = WC.Walker(P, W, H)
    layers, skip, states, sig = [], set(), [], []
    n = int(dur * FPS)
    for f in range(n):
        t = f / float(FPS)
        ln = next((l for l in lines if l[0] <= t < l[1]), None)
        verb = C.detect_motion(ln[2]) if ln else "idle"
        r = wk.at(t, (ln[0], ln[1]) if verb in ("walk", "run") else None)
        if r is None:
            states.append("painted")
            continue
        src, al, X, st = r
        layers.append((al, P["feet_y"]))
        if st != "walk":
            skip.add(len(layers) - 1)
        states.append(st)
        sig.append((st, round(X, 1), float(al.sum())))
    m = WC.measure_slide(layers, FPS, skip=skip)
    frozen, run_ = 0, 1                                        # identical picture at the same place, line playing
    for i in range(1, len(sig)):
        same = sig[i][1] == sig[i - 1][1] and abs(sig[i][2] - sig[i - 1][2]) < 1.0
        run_ = run_ + 1 if same else 1
        if run_ >= int(0.5 * FPS):
            frozen += 1
    m.update({"frames": n, "walking": states.count("walk"), "walk_in_place": states.count("in_place"),
              "settled_breathing": states.count("settled"), "frozen_frames": frozen,
              "x_range": [round(min(s_[1] for s_ in sig), 1), round(max(s_[1] for s_ in sig), 1)] if sig else None})
    return m


def main(out, gate_off=False):
    import cartoon25d as C
    import walkcycle as WC
    os.makedirs(out, exist_ok=True)
    if gate_off:
        os.environ["WALK_ENGINE_TEST"] = "1"                 # the renderer may use the marked engine-test pack
    os.environ.setdefault("C25D_LOCK", "1")
    os.environ.setdefault("C25D_ACT", "1")
    cut = cutout_fn()
    poses = sorted(os.path.join(POSES, f) for f in os.listdir(POSES) if f.endswith(".png"))
    it = iter(poses)
    work = os.path.join(out, "_work")
    shutil.rmtree(work, ignore_errors=True)
    report = {"gate_overridden_for_engine_test": gate_off, "tests": {}}
    only = [x for x in (os.environ.get("WALK_TESTS") or "").split(",") if x]
    # T0: PRODUCTION mode - the real gate, Gemini not available here -> the safe static scene through the renderer
    if not only or "T0" in only:
        it0 = iter(poses)
        shutil.rmtree(work, ignore_errors=True)
        os.environ.pop("WALK_ENGINE_TEST", None)
        spent = []
        pk0 = WC.prepare_pack(PAINT, lambda p, r, s: spent.append(1) or open(next(it0), "rb").read(), cut, work,
                              log=lambda *a: None, vision_fn=None)
        wav = os.path.join(out, "_T0.wav")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=d=6:c=pink:a=0.015",
                        "-ar", "44100", "-ac", "1", wav], check=True)
        C._LAYER_CACHE.clear()
        C._WALKERS.clear()
        w0 = "সে ধীরে ধীরে হাঁটতে লাগল"
        C.render_scene([(PAINT, 0.0)], wav, os.path.join(out, "T0_production_gemini_unavailable.mp4"), 2, "creepy",
                       talk=[(0.0, 6.0, True, "", w0)], meta={"place": "রাত", "ambience": ["night"], "actions": [w0],
                       "speakers": [""], "walk_packs": {PAINT: pk0} if pk0 else {}}, cutout_fn=cut, log=lambda *a: None)
        os.remove(wav)
        report["tests"]["T0_production_gemini_unavailable"] = {
            "pack": pk0, "cloudflare_pictures_requested": len(spent),
            "result": "STATIC SCENE (safe fallback)" if not pk0 else "WALK (unexpected)"}
        print("T0", report["tests"]["T0_production_gemini_unavailable"], flush=True)
        if gate_off:
            os.environ["WALK_ENGINE_TEST"] = "1"
    for tid, dur, lines, direction in tests():
        if only and not any(tid.startswith(o) for o in only):
            continue
        WC._PACKS.clear()
        it = iter(poses)
        os.environ["HORROR_WALK_DIRECTION"] = direction or "auto"
        shutil.rmtree(work, ignore_errors=True)
        pk = WC.prepare_pack(PAINT, lambda p, r, s: open(next(it), "rb").read(), cut, work, log=lambda *a: None,
                             engine_test=gate_off)
        if not pk:
            report["tests"][tid] = {"result": "NOT WALKING - no pack"}
            continue
        P = WC.load_pack(pk)
        P = dict(P, feet_y=P["feet_y"], cx=P["cx"])
        report["tests"][tid] = measure(P, lines, dur)
        wav = os.path.join(out, f"_{tid}.wav")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"anoisesrc=d={dur}:c=pink:a=0.015",
                        "-ar", "44100", "-ac", "1", wav], check=True)
        talk = [(a, b, True, "", t) for a, b, t in lines]
        meta = {"place": "রাত", "ambience": ["night"], "actions": [t for _, _, t in lines],
                "speakers": [""] * len(lines), "walk_packs": {PAINT: pk}}
        C._LAYER_CACHE.clear()
        C._WALKERS.clear()
        C.render_scene([(PAINT, 0.0)], wav, os.path.join(out, f"{tid}.mp4"), 2, "creepy", talk=talk, meta=meta,
                       cutout_fn=cut, log=lambda *a: None)
        os.remove(wav)
        print(tid, json.dumps(report["tests"][tid]), flush=True)
    try:
        qa_ = json.load(open(os.path.join(work, "walk", os.listdir(os.path.join(work, "walk"))[0], "qa.json")))
        report["engine_test_pack_qa"] = {k: qa_.get(k) for k in ("identity_gate", "continuity", "used_pose_numbers")}
    except Exception:
        pass
    with open(os.path.join(out, "walk_long_qa.json"), "w") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    return report


if __name__ == "__main__":
    main(sys.argv[1], gate_off="--gate-off" in sys.argv)
