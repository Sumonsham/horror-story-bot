import os, shutil, subprocess, tempfile
import owner_intro as OI


def _mk(path, size, fps, sec, audio=True):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc2=s={size}:r={fps}:d={sec}"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=f=400:r=44100:d={sec}", "-c:a", "aac", "-ar", "44100", "-ac", "2", "-shortest"]
    subprocess.run(cmd + ["-c:v", "libx264", "-pix_fmt", "yuv420p", path], check=True)


def test_tall_phone_intro_goes_first():
    d = tempfile.mkdtemp()
    _mk(os.path.join(d, "phone.mp4"), "720x1280", 30, 16)
    _mk(os.path.join(d, "story.mp4"), "1280x720", 25, 20)
    pv = OI.probe(os.path.join(d, "story.mp4"))
    sec = OI.fit(os.path.join(d, "phone.mp4"), os.path.join(d, "clip.mp4"), (1280, 720), 25, 44100, 2)
    assert 15.5 < sec < 16.5
    assert OI.prepend(os.path.join(d, "clip.mp4"), os.path.join(d, "story.mp4"), os.path.join(d, "out.mp4"))
    po = OI.probe(os.path.join(d, "out.mp4"))
    assert (po["w"], po["h"]) == (1280, 720) and po["audio"]
    assert abs(po["dur"] - (pv["dur"] + sec)) < 1.0
    shutil.rmtree(d)


def test_silent_or_broken_intro():
    d = tempfile.mkdtemp()
    _mk(os.path.join(d, "silent.mp4"), "480x480", 30, 5, audio=False)
    assert OI.fit(os.path.join(d, "silent.mp4"), os.path.join(d, "c.mp4")) > 4
    assert OI.probe(os.path.join(d, "c.mp4"))["audio"]
    open(os.path.join(d, "bad.mp4"), "w").write("x")
    assert OI.fit(os.path.join(d, "bad.mp4"), os.path.join(d, "c2.mp4"), log=lambda *a: None) == 0.0
    shutil.rmtree(d)


def test_timeline_moves():
    pt, sg = OI.shift_timeline([0.0, 30.0], [(1.0, 2.0, True, "a")], 16.0)
    assert pt == [16.0, 46.0] and sg[0][0] == 17.0 and sg[0][3] == "a"


def test_wide_intro_on_facebook_tall_film():
    d = tempfile.mkdtemp()
    _mk(os.path.join(d, "land.mp4"), "1920x1080", 30, 6)
    _mk(os.path.join(d, "fb.mp4"), "720x1280", 25, 8)
    assert OI.fit(os.path.join(d, "land.mp4"), os.path.join(d, "c.mp4"), (720, 1280), 25, tall_zoom=True) > 5
    assert OI.prepend(os.path.join(d, "c.mp4"), os.path.join(d, "fb.mp4"), os.path.join(d, "o.mp4"))
    po = OI.probe(os.path.join(d, "o.mp4"))
    assert (po["w"], po["h"]) == (720, 1280) and abs(po["dur"] - 14) < 1.0
    shutil.rmtree(d)


def test_soft_music_bed():
    d = tempfile.mkdtemp()
    assert OI.music_bed(os.path.join(d, "b.wav"), 5.0, 44100, "2026-12-05@20")
    os.environ["OWNER_INTRO_MUSIC"] = "0"
    try:
        assert not OI.music_bed(os.path.join(d, "c.wav"), 5.0, 44100, "x")
    finally:
        del os.environ["OWNER_INTRO_MUSIC"]
    shutil.rmtree(d)


def test_hook_cut_and_order():
    d = tempfile.mkdtemp()
    _mk(os.path.join(d, "story.mp4"), "1280x720", 25, 40)
    st = OI.hook_start(os.path.join(d, "story.mp4"), 10.0, [])
    assert 0.0 <= st <= 30.0
    assert OI.cut(os.path.join(d, "story.mp4"), st, 10.0, os.path.join(d, "hook.mp4"))
    assert abs(OI.probe(os.path.join(d, "hook.mp4"))["dur"] - 10.0) < 0.6
    shutil.rmtree(d)
