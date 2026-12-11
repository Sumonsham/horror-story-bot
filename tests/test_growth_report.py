import datetime as dt
import json
import growth_report as GR


class R:
    def __init__(self, rows, ok=True):
        self.ok, self._rows = ok, rows

    def json(self):
        return {"rows": self._rows}


class FakeReq:
    def get(self, url, headers=None, timeout=None, params=None):
        if params.get("dimensions") == "insightTrafficSourceType":
            return R([["YT_SEARCH", 60, 300], ["RELATED_VIDEO", 40, 200]])
        if params.get("dimensions") == "elapsedVideoTimeRatio":
            return R([[i / 100, 1.0 - i / 150] for i in range(1, 101)])
        return R([[100, 900, 300, 42.5, 3]])


def test_youtube_numbers_are_the_platforms_own():
    y = GR.youtube_numbers("v1", {}, requests=FakeReq())
    assert y["views"] == 100 and y["avg_pct"] == 42.5 and y["subs"] == 3
    assert list(y["sources"])[0] == "YT_SEARCH" and y["sources"]["YT_SEARCH"] == 60.0
    assert "impressions" not in y and "ctr" not in y               # never claimed


def test_learn_needs_enough_episodes(tmp_path):
    db = {f"v{i}": {"title": "t", "kind": "gram" if i < 6 else "sohor",
                    "youtube": {"avg_pct": 50 if i < 6 else 30, "at_25pct": 40, "sources": {"YT_SEARCH": 70}}}
          for i in range(12)}
    (tmp_path / "episode_metrics.json").write_text(json.dumps(db))
    notes, bn = GR.learn(str(tmp_path))
    assert notes and "gram" in notes[0] and any("সার্চ" in x for x in bn)
    db2 = {k: v for k, v in list(db.items())[:6]}
    (tmp_path / "episode_metrics.json").write_text(json.dumps(db2))
    assert GR.learn(str(tmp_path)) == ([], [])


def test_collect_only_3_to_14_days(tmp_path, monkeypatch):
    monkeypatch.setattr(GR, "youtube_numbers", lambda vid, hdr, requests=None: {"views": 5, "avg_pct": 40})
    now = dt.datetime(2026, 12, 11, tzinfo=dt.timezone.utc)
    hist = [{"youtube": "a", "title": "x", "date": "2026-12-01T08:31"}, {"youtube": "b", "title": "y", "date": "2026-12-10T08:31"},
            {"youtube": "c", "title": "z #shorts", "date": "2026-12-01T08:31"}]
    new = GR.collect(hist, str(tmp_path), yt_header={"a": 1}, now=now)
    assert [n["title"] for n in new] == ["x"]
    assert GR.collect(hist, str(tmp_path), yt_header={"a": 1}, now=now) == []      # reported once
