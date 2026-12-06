"""monetize_gate + story_variety (5 Dec 2026)"""
import monetize_gate as MG
import story_variety as SV


def test_story_shapes_never_repeat_next_to_each_other():
    keys = ["2026-12-05@14", "2026-12-05@20", "2026-12-06@14", "2026-12-06@20"]
    ss = [SV.shape("horror", k) for k in keys]
    for a, b in zip(ss, ss[1:]):
        assert all(a[f] != b[f] for f in a)
    cs = [SV.shape("cartoon", k, (7, 13, 19)) for k in ["2026-12-05@7", "2026-12-05@13", "2026-12-05@19"]]
    for a, b in zip(cs, cs[1:]):
        assert all(a[f] != b[f] for f in a)
    assert "ORIGINAL" in SV.brief("horror", "2026-12-05@20")


def test_first_seconds_always_checked():
    ts = MG.frame_times(600)
    assert ts[:4] == [0.4, 2.0, 4.0, 6.5] and len(ts) == 18 and ts[-1] < 600


def test_similarity():
    a = "এক গ্রামের পুকুরে রাতে এক মহিলার ভূত দেখা যেত এবং সবাই ভয় পেত"
    assert MG.similar(a, [a]) > 0.9
    assert MG.similar(a, ["পাহাড়ের বাংলোয় এক পুরোনো ঘড়ি রাত বারোটায় নিজে থেকে বাজত"]) < 0.2


def test_gate_without_gemini_passes_honest_video(tmp_path, monkeypatch):
    monkeypatch.setenv("MOCK", "1")
    ok, v, t, d, tg, rep = MG.gate("x.mp4", [], "শিরোনাম", "বর্ণনা", ["a"], "test", str(tmp_path))
    assert ok and rep["warnings"]


def test_gate_blocks_missing_ai_label(tmp_path, monkeypatch):
    monkeypatch.setenv("MOCK", "1")
    ok, *_rest = MG.gate("x.mp4", [], "t", "d", [], "test", str(tmp_path), synthetic_flag=False)
    assert not ok


def test_same_reel_never_posted_twice(tmp_path):
    import subprocess
    a, b = str(tmp_path / "a.mp4"), str(tmp_path / "b.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=360x640:d=6", "-pix_fmt", "yuv420p", a], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "mandelbrot=size=360x640", "-t", "6", "-pix_fmt", "yuv420p", b], check=True)
    ok, cap = MG.reel_ok(a, "গল্পের নাম #horror", str(tmp_path))
    assert ok
    MG.reel_note(a, cap, str(tmp_path), "1")
    assert MG.reel_ok(a, "অন্য ক্যাপশন", str(tmp_path))[0] is False          # the same Reel again: stopped
    ok2, cap2 = MG.reel_ok(b, "গল্পের নাম #horror", str(tmp_path))           # another Reel, the same caption
    assert ok2 and cap2 != "গল্পের নাম #horror"


def test_teaser_opens_on_a_striking_frame(tmp_path):
    import subprocess
    import growth
    v = str(tmp_path / "v.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=320x180:d=3", "-f", "lavfi", "-i",
                    "testsrc=s=320x180:d=30", "-filter_complex", "[0][1]concat=n=2:v=1[v]", "-map", "[v]",
                    "-pix_fmt", "yuv420p", v], check=True)
    t = growth.striking_start(v, 0.0, 33.0)
    assert t >= 3.0


def test_bad_thumbnail_is_repaired_twice_before_any_block(tmp_path, monkeypatch):
    """(6 Dec 2026) 'a person hanging' on both thumbnails: the bot remakes them (a safe story picture, then the place
    with nobody in it) and the video still goes out"""
    monkeypatch.delenv("MOCK", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(MG, "check_words", lambda *a, **k: {"ok": True})
    looks = iter([[{"image": "thumbnail 1", "why": "hanging"}], [{"image": "thumbnail 1", "why": "hanging"}], []])
    monkeypatch.setattr(MG, "look", lambda *a, **k: (next(looks), True))
    rounds = []
    ok, *_r, rep = MG.gate("x.mp4", ["a.jpg"], "t", "d", [], "test", str(tmp_path),
                           remake_thumbs=lambda rnd=0: rounds.append(rnd) or ["b.jpg"])
    assert ok and rounds == [0, 1] and len(rep["mended"]) == 2


def test_hanging_never_reaches_the_picture_prompt():
    import thumb_story as TS
    s = TS.safe("a woman hanging from a rope, her dangling feet, a noose; ঝুলন্ত দেহ", "horror").lower()
    assert "hanging" not in s and "dangling" not in s and "noose" not in s and "ঝুলন্ত" not in s
    assert "noose" in TS.negative("horror").lower()


def test_self_heal_finds_the_broken_extra():
    import autopilot as A
    t = ('Traceback (most recent call last):\n  File "/w/main.py", line 9, in main\n'
         '  File "/w/tvtoon/depthpar.py", line 50, in apply\nValueError: x')
    offs, _ = A.heal_plan(t)
    assert offs == ["TVTOON_DEPTH"]
    assert not (set(A.HEAL_SWITCHES) & A.NEVER_OFF)
