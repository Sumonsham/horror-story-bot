import os
import subprocess

import prodreport as PR


def test_classify():
    assert PR.classify("HTTP 400: 4006 daily free allocation") == "quota"
    assert PR.classify("HTTP 429: Too Many Requests") == "rate"
    assert PR.classify("HTTP 401: Authentication error 10000") == "auth"
    assert PR.classify("HTTP 404: No such model") == "unsupported_model"
    assert PR.classify("HTTP 503 bad gateway") == "api"
    assert PR.wait_for("rate", 0) and PR.wait_for("rate", 2) is None
    assert PR.wait_for("auth", 0) is None and PR.wait_for("quota", 0) is None


def test_ledger_budget_report(tmp_path, monkeypatch):
    monkeypatch.setattr(PR, "LEDGER", str(tmp_path / "cf.json"))
    monkeypatch.setenv("CF_DAILY_BUDGET", "4")
    assert PR.optional_ok()
    for i in range(4):
        PR.record("@cf/black-forest-labs/flux-1-schnell", 1, i != 2, "HTTP 429")
    assert PR.used_today() == 4 and not PR.optional_ok()
    txt = open(tmp_path / "cf.json").read()
    assert "rate" in txt and "Bearer" not in txt
    v = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=10:duration=4",
                    "-pix_fmt", "yuv420p", str(v)], check=True)
    rep = PR.write_report(str(tmp_path), {"title": "t", "outputs": ["final.mp4"]}, video=str(v))
    assert rep["contact_sheet"] == "contact_sheet.jpg"
    from PIL import Image
    im = Image.open(tmp_path / "contact_sheet.jpg").convert("L")
    assert im.getextrema()[1] > 100                       # real frames, not an empty black sheet
    assert os.path.exists(tmp_path / "production_report.md")
