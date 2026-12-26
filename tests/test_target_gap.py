import os, sys, json
os.environ["MOCK"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import target_gap as TG


def test_store_keeps_only_allowed_switches_and_apply_next_respects_owner(tmp_path, monkeypatch):
    monkeypatch.setattr(TG, "LESSONS", str(tmp_path / "l.json"))
    monkeypatch.setattr(TG, "HERE", str(tmp_path))
    j = {"target": {"characters": 8}, "ours": {"characters": 4},
         "switches": [{"name": "TVTOON_CALM", "value": "0"}, {"name": "QC_GATE", "value": "0"},
                      {"name": "MONETIZE_GATE", "value": "0"}, {"name": "TVTOON_LIFT", "value": "evil"}],
         "movement_note": "more arm acts", "background_note": "richer street", "story_note": "open on the hook"}
    row = TG._store(j, "cartoon", {"id": "x", "title": "t"}, lambda *a: None)
    assert [s["name"] for s in row["switches"]] == ["TVTOON_CALM"]
    monkeypatch.delenv("TVTOON_CALM", raising=False)
    monkeypatch.setenv("TVTOON_IDLE_ACT", "1")
    TG.apply_next("cartoon", lambda *a: None)
    assert os.environ.get("TVTOON_CALM") == "0" and os.environ.get("TARGET_MOVE_NOTE") == "more arm acts"
    monkeypatch.setenv("TVTOON_CALM", "1")          # the owner's repo variable wins
    TG.apply_next("cartoon", lambda *a: None)
    assert os.environ["TVTOON_CALM"] == "1"
    assert json.load(open(tmp_path / "assets" / "brain.json"))["target_notes"] == ["open on the hook"]
