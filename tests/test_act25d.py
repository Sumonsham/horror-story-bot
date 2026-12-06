import os

import numpy as np

import act25d as A
import lipsync_bn as LB


def test_off_by_default():
    os.environ.pop("C25D_ACT", None)
    assert A.on() is False


def test_no_models_in_mock_means_no_acting(monkeypatch):
    monkeypatch.setenv("MOCK", "1")
    monkeypatch.setattr(A, "CACHE", "/nonexistent_sks_act")
    L = {"has_fg": True, "fg": np.zeros((72, 128, 3), np.float32), "fg_a": np.ones((72, 128), np.float32)}
    assert A.analyse(L)["ok"] is False
    src, al = A.frame(L, L["fg"], L["fg_a"], 1.0, {"speaking": True})
    assert src is L["fg"]


def test_bengali_syllables_and_closures():
    syl = LB.syllables("মা উমা")
    assert syl[0][0] == 0.0                       # ম: the lips close first
    assert syl[1][0] > 0.8                        # া: open
    assert any(r > 0.9 for _, _, r in syl)        # উ: round


def test_lip_track_closed_in_silence():
    env = np.array([0.0] * 10 + [0.6] * 20 + [0.0] * 10, np.float32)
    arr, method = LB.line_track("আমার কথা শোনো", 0.0, 40 / 25.0, env, 25)
    assert method == "bengali-text+energy"
    assert np.all(arr[:10, 0] == 0) and np.all(arr[30:, 0] == 0) and arr[10:30, 0].max() > 0.2


def test_narration_never_moves_a_mouth():
    track, method = LB.scene_track("x.wav", [(0.0, 2.0, True, "", "কথক বলছেন")], np.ones(50, np.float32), 25)
    assert track == {} and "no dialogue" in method


def test_speaker_choice_never_guesses_in_a_crowd():
    face = {"kind": "three_quarter", "box": (0, 0, 80, 80)}
    people = [{"face": face, "who": "পথিক"}, {"face": dict(face), "who": "মাস্টারমশাই"}]
    assert A.speaker_index(people, "পথিক", True) == 0
    assert A.speaker_index(people, "মণিমালিকা", True) is None      # not in the picture: no mouth moves
    anon = [{"face": face}, {"face": dict(face)}]
    assert A.speaker_index(anon, "", True) is None
    assert A.speaker_index([{"face": face}], "", True) == 0


def test_mouth_and_lid_on_a_drawn_face():
    """a synthetic face: speak_A opens a dark mouth, a blink darkens the eye line - and no green appears"""
    H, W = 240, 320
    img = np.full((H, W, 3), (120, 150, 190), np.float32)
    import cv2
    for x in (130, 190):
        cv2.ellipse(img, (x, 100), (16, 7), 0, 0, 360, (250, 250, 250), -1)
        cv2.circle(img, (x, 100), 5, (40, 40, 40), -1)
    cv2.line(img, (140, 160), (180, 160), (60, 60, 120), 3)
    F = {"box": (110, 60, 100, 130), "iod": 60.0, "yaw": 0.0, "roll": 0.0, "kind": "front", "confidence": "high",
         "eyes_visible": True, "species": "human",
         "eyes": [{"c": (130.0, 100.0), "hw": 16.0, "hh": 7.0}, {"c": (190.0, 100.0), "hw": 16.0, "hh": 7.0}],
         "brows": [np.array([[115, 80], [130, 78], [145, 80]], np.float32), np.array([[175, 80], [190, 78], [205, 80]], np.float32)],
         "mouth": {"c": (160.0, 160.0), "hw": 22.0, "chin": 185.0, "open_at_rest": False},
         "skin": np.array([120, 150, 190], np.float32), "lip": np.array([60, 60, 120], np.float32)}
    st = {"brow": 0, "inner": 0, "frown": 0, "gx": 0, "gy": 0, "open": 0.9, "wide": 0.6, "round": 0.0, "corner": 0}
    x0, y0, x1, y1, DX, DY, paint = A._face_fields(F, st, 1.0, H, W)
    out = img.copy()
    A._remap_region(out, None, x0, y0, x1, y1, DX, DY)
    A._paint(out, F, paint)
    assert out[150:175, 150:170].mean() < img[150:175, 150:170].mean() - 20      # the mouth opened (dark inside)
    assert np.abs(out[92:108, 115:145] - img[92:108, 115:145]).mean() > 10        # the lid came down
    assert not ((out[..., 1] > 240) & (out[..., 0] < 30) & (out[..., 2] < 30)).any()


def test_bengali_only_unless_the_story_says_so():
    os.environ["MOCK"] = "1"
    import main as M
    assert not M.explicitly_non_bengali({"name": "Pathik", "intro": "a mysterious stranger at the ghat"})
    assert not M.explicitly_non_bengali({"name": "Ramu", "intro": "the night watchman, Sharma"})
    assert M.explicitly_non_bengali({"name": "Seth", "intro": "a Marwari trader from Rajasthan"})
    assert M.hindi_leaks("উসকে বাদ ফণীভূষণ সাহা যব রুপেয়া জোগাড় করকে") >= 4
    assert M.hindi_leaks("তারপর ফণীভূষণ সাহা যখন টাকা জোগাড় করলেন") == 0
    st = {"characters": [{"name": "Pathik", "intro": "stranger", "speech_style": "non_bengali_hindi_mixed"}],
          "scenes": [{"lines": [{"speaker": "Pathik", "text": "উসকে বাদ যব রুপেয়া"}]}]}
    M.character_dialect_pass(st, "bn")
    assert st["characters"][0]["speech_style"] != "non_bengali_hindi_mixed"


def test_registration_lock_keeps_the_feet_on_the_ground(tmp_path, monkeypatch):
    """the cut-out person moves exactly with the painted ground under its feet (no float, no extra zoom)"""
    import cv2
    import cartoon25d as C
    img = np.zeros((360, 640, 3), np.uint8)
    img[:] = (36, 26, 20)
    cv2.rectangle(img, (275, 155), (365, 340), (60, 110, 195), -1)
    p = str(tmp_path / "s.jpg")
    cv2.imwrite(p, img)

    def cutout(pic, W, H):
        a = np.zeros((H, W), np.uint8)
        cv2.rectangle(a, (int(W * 0.43), int(H * 0.43)), (int(W * 0.57), int(H * 0.94)), 255, -1)
        return a
    L = C.split_25d_layers(p, 640, 360, cutout_fn=cutout)
    tex = C._textures(640, 360)
    wx = C.detect_weather("রাত", [], "creepy", [])
    for lock, expect_zero in (("1", True), ("0", False)):
        monkeypatch.setenv("C25D_LOCK", lock)
        C.TRACE = []
        for f in range(0, 50, 7):
            C.render_frame_25d(L, 640, 360, f, f / 25.0, f / 50.0, "parallax_lr", "creepy", wx, tex,
                               speaking=True, mouth=0.9)
        tr, C.TRACE = C.TRACE, None
        gaps = []
        for t in tr:
            Mf = np.array(t["Mf"])
            fx, fy = t["feet"]
            gaps.append(abs(Mf[0, 0] * fx + Mf[0, 1] * fy + Mf[0, 2] - t["ground"][0]) +
                        abs(Mf[1, 0] * fx + Mf[1, 1] * fy + Mf[1, 2] - t["ground"][1]))
        assert (max(gaps) < 0.01) == expect_zero
