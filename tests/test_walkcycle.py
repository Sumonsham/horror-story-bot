import os

import numpy as np

import walkcycle as WC


def _pose(leg_x):
    a = np.zeros((200, 80), np.float32)
    a[:130, 30:50] = 1.0                       # body
    a[130:, leg_x:leg_x + 8] = 1.0             # one leg
    a[130:, 36:44] = 1.0                       # the other
    return {"a": a, "bgr": np.zeros((200, 80, 3), np.float32), "stride": 20.0}


def test_frozen_legs_are_not_a_walk():
    r = WC.leg_check([_pose(20)] * 8)
    assert r["mean"] == 0.0 and "NOT a walk" in r["verdict"]


def test_moving_legs_are_seen():
    r = WC.leg_check([_pose(x) for x in (10, 20, 30, 40, 55, 40, 30, 20)])
    assert r["mean"] > 0.12 and r["verdict"] == "legs move"


def test_eight_phases_alternate_feet():
    names = [n for n, _ in WC.PHASES]
    assert len(names) == 8 and "left_planted" in names[0] and "right_planted" in names[4]
    assert "RIGHT leg swinging" in WC.PHASES[1][1] and "LEFT leg swinging" in WC.PHASES[5][1]


def _walker(back, front, lift=0, h=240, w=140):
    """a side-view figure: torso + two legs ending in feet at x = anchor + back / front (the back foot may lift)"""
    a = np.zeros((h, w), np.float32)
    ax = w // 2
    a[10:40, ax - 10:ax + 10] = 1.0                    # head
    a[40:150, ax - 18:ax + 18] = 1.0                   # body (anchor band 35-55%)
    for fx, up in ((back, lift), (front, 0)):
        x = ax + fx
        x0, x1 = sorted((ax, x))
        a[150:h - 1 - up, min(x0, x1 - 6):max(x1, x0 + 6)] = 1.0 if abs(fx) < 8 else 0.0
        a[150:h - 1 - up, x - 4:x + 4] = 1.0           # the leg column
        a[h - 10 - up:h - up, x - 8:x + 10] = 1.0      # the foot
    bgr = np.full((h, w, 3), 120.0, np.float32)
    return {"a": a, "bgr": bgr, "path": "synthetic"}


def _cycle():
    # the planted foot moves back 12 px each pose; legs alternate
    spec = [(-36, 30, 0), (-24, 18, 6), (-12, 6, 10), (0, -6, 0), (-36, 30, 0), (-24, 18, 6), (-12, 6, 10), (0, -6, 0)]
    return [_walker(b, f, l) for b, f, l in spec]


def test_v2_cycle_even_steps_and_frames(monkeypatch):
    monkeypatch.setenv("HORROR_WALK_SPEED", "normal")
    frames, rep = WC.build_cycle(_cycle(), log=lambda *a: None)
    assert rep["frames_per_pose"] == 3 and rep["cycle_frames"] == 24 == len(frames)
    st = rep["ground"]["steps"]
    assert len(set(st)) == 1 and st[0] > 0                  # one even step, walking right
    assert rep["facing"] == "right"


def test_v2_speed_setting(monkeypatch):
    monkeypatch.setenv("HORROR_WALK_SPEED", "slow")
    frames, rep = WC.build_cycle(_cycle(), log=lambda *a: None)
    assert rep["frames_per_pose"] == 4 and len(frames) == 32


def test_v2_pack_walks_then_stops_inside_the_picture(tmp_path, monkeypatch):
    monkeypatch.setenv("HORROR_WALK_INTERPOLATION", "0")
    frames, rep = WC.build_cycle(_cycle(), log=lambda *a: None)
    frames, facing = WC.orient(frames, rep, "auto")
    p = str(tmp_path / "pack.npz")
    WC.save_pack(p, frames, {"facing": facing, "fpp": rep["frames_per_pose"], "feet_y": 600.0, "cx": 640.0})
    P = WC.load_pack(p)
    xs = [WC.frame_layer_v2(P, t / 24.0, 20.0, 1280, 720, fps=24)[2] for t in range(0, 480, 4)]
    assert all(0.2 * 1280 - 1 <= x <= 0.8 * 1280 + 1 for x in xs)
    assert xs[-1] == xs[-2]                                  # a long line: she stopped (never slid to fit)
    assert xs[5] > xs[0]                                     # she travels to the right


def test_v2_mirror_for_right_to_left():
    frames, rep = WC.build_cycle(_cycle(), WC.cfg() | {"interp": False}, log=lambda *a: None)
    m, facing = WC.orient(frames, rep, "rtl")
    assert facing == -1 and m[1]["dx"] == -frames[1]["dx"]
    assert np.array_equal(m[0]["a"], frames[0]["a"][:, ::-1])


def test_split_sheet_counts_and_flags(tmp_path):
    import cv2
    sheet = np.full((300, 1000, 3), 128, np.uint8)
    for i in range(5):                                       # 5 figures (any count is allowed)
        cv2.rectangle(sheet, (40 + i * 190, 30), (110 + i * 190 + (i == 4) * 20, 270), (40, 40, 200), -1)
    cv2.rectangle(sheet, (40 + 2 * 190, 30), (60 + 2 * 190, 120), (40, 200, 40), -1)
    p = str(tmp_path / "sheet.png")
    cv2.imwrite(p, sheet)
    paths, rep = WC.split_sheet(p, str(tmp_path / "poses"), log=lambda *a: None)
    assert len(rep) == 5
    dup = [r for r in rep if any("duplicate" in f for f in r.get("flags", []))]
    assert dup                                               # identical figures are flagged
    cut = np.full((300, 300, 3), 128, np.uint8)
    cv2.rectangle(cut, (100, 0), (180, 299), (40, 40, 200), -1)   # head cut at the top
    q = str(tmp_path / "cut.png")
    cv2.imwrite(q, cut)
    _, rep2 = WC.split_sheet(q, str(tmp_path / "p2"), log=lambda *a: None)
    assert any("incomplete" in f for f in rep2[0]["flags"])


def test_v2_settings_names(monkeypatch):
    monkeypatch.setenv("HORROR_WALK_ENABLED", "0")
    assert WC.on() is False
    monkeypatch.setenv("HORROR_WALK_ENABLED", "1")
    monkeypatch.setenv("HORROR_WALK_DIRECTION", "RTL")
    assert WC.on() and WC.cfg()["direction"] == "rtl"


def _pack(tmp_path, monkeypatch):
    monkeypatch.setenv("HORROR_WALK_INTERPOLATION", "0")
    frames, rep = WC.build_cycle(_cycle(), log=lambda *a: None)
    frames, facing = WC.orient(frames, rep, "auto")
    p = str(tmp_path / "pk.npz")
    WC.save_pack(p, frames, {"facing": facing, "fpp": rep["frames_per_pose"], "feet_y": 600.0, "cx": 640.0})
    WC._PACKS.pop(p, None)
    return WC.load_pack(p)


def test_identity_gate_footwear_and_judge():
    poses = _cycle()
    judged = {"reference_footwear": "unclear", "poses": [
        {"pose": i + 1, "same_person": i != 2, "same_hair": True, "same_outfit": True,
         "footwear": "heels" if i == 5 else "barefoot", "distorted": False} for i in range(8)]}
    keep, rep = WC.identity_gate(poses, judged)
    assert 2 not in keep and 5 not in keep and len(keep) == 6
    assert rep["footwear"] == "barefoot"
    assert any("footwear heels" in r for r in rep["poses"][5]["reasons"])


def test_long_line_slows_then_walks_in_place_never_frozen(tmp_path, monkeypatch):
    P = _pack(tmp_path, monkeypatch)
    wk = WC.Walker(P, 1280, 720, fps=25)
    states, sig = [], []
    for f in range(0, 25 * 40):
        r = wk.at(f / 25.0, (0.0, 40.0))
        states.append(r[3])
        sig.append((round(r[2], 1), float(r[1].sum())))
    assert "walk" in states and "in_place" in states       # she walks, and when the space ends the legs go on
    assert all(0.2 * 1280 - 1 <= x <= 0.8 * 1280 + 1 for x, _ in sig)
    run, worst = 1, 1
    for i in range(16, len(sig) - 13):                    # (between the 0.35 s ease-in and the ease-out stop)
        run = run + 1 if sig[i] == sig[i - 1] else 1
        worst = max(worst, run)
    assert worst < 13                                         # never the same picture for 0.5 s


def test_pace_fits_the_line(tmp_path, monkeypatch):
    P = _pack(tmp_path, monkeypatch)
    short = WC.plan_line(P, 1.0, 1280, 25)
    long_ = WC.plan_line(P, 30.0, 1280, 25)
    assert short["pace"] >= long_["pace"] >= 0.55


def test_walk_stop_walk_continues_from_the_stop(tmp_path, monkeypatch):
    P = _pack(tmp_path, monkeypatch)
    wk = WC.Walker(P, 1280, 720, fps=25)
    for f in range(0, 50):
        wk.at(f / 25.0, (0.0, 2.0))
    X_stop, j_stop, _ = wk.stop
    assert j_stop in P["contact"]                             # she stops on a contact pose (both feet down)
    s1 = wk.at(2.5, None)
    assert s1[3] == "settled" and abs(s1[2] - X_stop) < 1e-6  # stands where she stopped (breathing)
    r = wk.at(3.0, (3.0, 5.0))
    assert abs(r[2] - X_stop) < 30                           # sets off again from there, no jump


def _answer(ok=True, fw="barefoot", ref_fw="barefoot", **over):
    a = {"face_same": ok, "hair_same": True, "saree_same": True, "blouse_same": True, "proportions_same": True,
         "legs_feet_ok": True, "footwear_reference": ref_fw, "footwear_pose": fw, "footwear_same": fw == ref_fw,
         "style_same": True, "distortion": False, "notes": "x"}
    a.update(over)
    return a


def _vision_for(answers):
    calls = []

    def fn(prompt, images):
        calls.append(images)
        k = int(os.path.basename(images[1]).split("_")[1]) - 1
        return answers[k]
    return fn, calls


def _paths(tmp_path, n=8):
    ps = []
    for k in range(n):
        p = tmp_path / f"{k:02d}_{k + 1}_pose.png"
        p.write_bytes(b"x")
        ps.append(str(p))
    return ps


def test_gate_gemini_unavailable_never_approves(tmp_path):
    keep, rep = WC.production_gate(str(tmp_path / "ref.jpg"), _paths(tmp_path), _cycle(), None)
    g = rep["identity_gate"]
    assert keep == [] and g["verification_status"] == "unavailable" and g["production_approved"] is False
    assert g["passed"] == 0 and g["failed"] == 8
    assert all(r["gemini_vision"]["status"] == "no_response" for r in rep["poses"])


def test_gate_one_request_per_pose_and_numbering(tmp_path):
    fn, calls = _vision_for([_answer() for _ in range(8)])
    keep, rep = WC.production_gate(str(tmp_path / "ref.jpg"), _paths(tmp_path), _cycle(), fn)
    assert len(calls) == 8 and all(len(c) == 2 for c in calls)        # reference + ONE pose each time
    assert keep == list(range(8)) and rep["identity_gate"]["production_approved"] is True
    assert [r["pose_number"] for r in rep["poses"]] == list(range(1, 9))
    assert [r["index"] for r in rep["poses"]] == list(range(8))


def test_gate_exactly_six_pass(tmp_path):
    ans = [_answer() for _ in range(8)]
    ans[1] = _answer(ok=False)                                         # another face
    ans[6] = _answer(fw="heels")                                       # heels on a barefoot character
    fn, _ = _vision_for(ans)
    keep, rep = WC.production_gate(str(tmp_path / "ref.jpg"), _paths(tmp_path), _cycle(), fn)
    g = rep["identity_gate"]
    assert g["passed"] == 6 and g["production_approved"] is True and 1 not in keep and 6 not in keep
    assert any("footwear heels" in x for x in rep["poses"][6]["reasons"])
    assert rep["footwear"]["character"] == "barefoot"


def test_gate_fewer_than_six_rejects(tmp_path):
    ans = [_answer() for _ in range(8)]
    for k in (0, 2, 4):
        ans[k] = _answer(fw="sandals")
    fn, _ = _vision_for(ans)
    keep, rep = WC.production_gate(str(tmp_path / "ref.jpg"), _paths(tmp_path), _cycle(), fn)
    assert keep == [] and rep["identity_gate"]["passed"] == 5 and rep["identity_gate"]["production_approved"] is False


def test_gate_partial_answers_count_as_unverified(tmp_path):
    ans = [_answer() for _ in range(8)]
    ans[3] = None
    fn, _ = _vision_for(ans)
    keep, rep = WC.production_gate(str(tmp_path / "ref.jpg"), _paths(tmp_path), _cycle(), fn)
    assert rep["identity_gate"]["verification_status"] == "partial"
    assert rep["poses"][3]["final_passed"] is False and 3 not in keep


def test_local_checks_are_reported_apart_from_gemini(tmp_path):
    poses = _cycle()
    b = np.zeros_like(poses[2]["bgr"])
    b[..., 1] = 210.0                                                    # a green costume instead of grey
    poses[2] = dict(poses[2], bgr=b)
    fn, _ = _vision_for([_answer() for _ in range(8)])
    keep, rep = WC.production_gate(str(tmp_path / "ref.jpg"), _paths(tmp_path), poses, fn)
    r = rep["poses"][2]
    assert r["gemini_vision"]["passed"] is True and r["local_heuristics"]["passed"] is False
    assert r["final_passed"] is False and all(x.startswith(("gemini:", "local:")) for x in r["reasons"])


def test_no_instant_flip_when_no_room(tmp_path, monkeypatch):
    P = _pack(tmp_path, monkeypatch)
    wk = WC.Walker(P, 1280, 720, fps=25)
    for f in range(0, 25 * 12):
        wk.at(f / 25.0, (0.0, 12.0))                     # walks to the end of her space
    sign = np.sign(wk.P["cycle_travel"])
    wk.at(12.5, None)
    wk.at(13.0, (13.0, 16.0))                            # next walk line: no room ahead
    assert np.sign(wk.P["cycle_travel"]) == sign         # she did NOT flip round
    r = wk.at(14.0, (13.0, 16.0))
    assert r[3] == "in_place"


def test_marching_poses_are_not_a_walk():
    poses = [_walker(-8, 6, 0) for _ in range(4)] + [_walker(-6, 8, 4) for _ in range(4)]
    sel, rep = WC.best_continuous(poses)
    assert sel is None


def test_no_gemini_no_cloudflare_picture(tmp_path, monkeypatch):
    import cartoon25d as C
    L = {"bbox": (10, 10, 60, 110), "fg": np.full((120, 80, 3), 100.0), "fg_a": np.ones((120, 80)),
         "feet_y": 110.0, "cx": 35.0}
    monkeypatch.setattr(C, "split_25d_layers", lambda *a, **k: L)
    monkeypatch.setattr(WC, "suitable", lambda L_: (True, ""))
    calls = []
    pk = WC.prepare_pack(str(tmp_path / "paint.jpg"), lambda *a: calls.append(a) or b"", None, str(tmp_path),
                         log=lambda *a: None, vision_fn=None)
    assert pk is None and calls == []                         # unverifiable -> not one credit spent


def test_master_words_lock_footwear(tmp_path):
    m = WC.master_reference.__wrapped__ if hasattr(WC.master_reference, "__wrapped__") else None
    ref = tmp_path / "r.jpg"
    from PIL import Image
    Image.new("RGB", (10, 10)).save(ref)
    mm = WC.master_reference(str(ref), lambda pr, ims: {"hair": "low bun", "footwear": "barefoot"}, str(tmp_path / "m"))
    w = WC.master_words(mm)
    assert "barefoot in EVERY picture" in w and "low bun" in w
    plan = WC.regeneration_plan("shot", mm, ["x"])
    assert plan["images_required"]["total_minimum"] == 8 and "WAITING" in plan["status"]


def test_no_new_pose_pictures_without_the_owners_approval(tmp_path, monkeypatch):
    import cartoon25d as C
    L = {"bbox": (10, 10, 60, 110), "fg": np.full((120, 80, 3), 100.0), "fg_a": np.ones((120, 80)),
         "feet_y": 110.0, "cx": 35.0}
    monkeypatch.setattr(C, "split_25d_layers", lambda *a, **k: L)
    monkeypatch.setattr(WC, "suitable", lambda L_: (True, ""))
    monkeypatch.delenv("HORROR_WALK_GENERATE", raising=False)
    calls = []
    pk = WC.prepare_pack(str(tmp_path / "p.jpg"), lambda *a: calls.append(a) or b"", None, str(tmp_path),
                         log=lambda *a: None, vision_fn=lambda pr, ims: {"hair": "bun", "footwear": "barefoot"})
    assert pk is None and calls == []


def _jpeg():
    from io import BytesIO
    from PIL import Image
    b = BytesIO()
    Image.new("RGB", (40, 80), (120, 120, 120)).save(b, "JPEG")
    return b.getvalue()


def _vis(bad=()):
    def fn(prompt, ims):
        if "Identity Specification" in prompt:
            return {"face_shape": "oval", "bun": "low bun at the nape", "footwear": "barefoot"}
        name = os.path.basename(ims[-1])
        fw = "sandals" if any(name.startswith(f"{b:02d}_") for b in bad) else "barefoot"
        return {"face_same": True, "hair_same": True, "saree_same": True, "blouse_same": True,
                "proportions_same": True, "legs_feet_ok": True, "footwear_reference": "barefoot",
                "footwear_pose": fw, "footwear_same": fw == "barefoot", "style_same": True, "distortion": False}
    return fn


def test_strict_generation_needs_gemini_first(tmp_path):
    calls = []
    paths, rep, spec = WC.generate_strict(str(tmp_path / "ref.jpg"), str(tmp_path / "o"),
                                          lambda *a: calls.append(a) or _jpeg(), None)
    assert paths is None and calls == [] and rep["status"] == "REJECTED — GEMINI UNAVAILABLE"


def test_strict_generation_refs_prompt_and_no_auto_regeneration(tmp_path):
    from PIL import Image
    ref = str(tmp_path / "ref.jpg")
    Image.new("RGB", (40, 80)).save(ref)
    seen = []
    paths, rep, spec = WC.generate_strict(ref, str(tmp_path / "o"),
                                          lambda p, refs, s: seen.append((p, list(refs))) or _jpeg(), _vis(bad=(2,)))
    assert len(paths) == 8 and rep["cloudflare_images_requested"] == 8 and rep["retries_used"] == 0
    assert all(r[1][0] == ref and len(r[1]) <= 3 for r in seen)          # the master is always image 0
    assert len(seen[1][1]) == 2 and len(seen[3][1]) == 3                 # + frame 1 (+ the previous frame)
    assert "BAREFOOT" in seen[0][0] and "low bun at the nape" in seen[0][0]
    assert [os.path.basename(p) for p in paths][0] == "00_1_left_planted.png"
    bad = [r for r in rep["poses"] if not r["passed"]]
    assert [r["pose_number"] for r in bad] == [3]


def test_strict_generation_retry_budget(tmp_path):
    from PIL import Image
    ref = str(tmp_path / "ref.jpg")
    Image.new("RGB", (40, 80)).save(ref)
    n = []
    paths, rep, _ = WC.generate_strict(ref, str(tmp_path / "o"), lambda p, refs, s: n.append(1) or _jpeg(),
                                       _vis(bad=(2,)), retries=1)
    assert rep["retries_used"] == 1 and len(n) == 9                    # pose 3 remade once, within the budget
