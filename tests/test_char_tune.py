import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tvtoon import char_tune as CT, characters as CH


def test_update_is_gradual_and_limited():
    p = os.path.join(tempfile.mkdtemp(), "cs.json")
    now = CT.update({"head_scale": 1.5, "eye_size": 0.1, "bogus": 3}, path=p)
    assert 1.0 < now["head_scale"] <= 1.14 * 1.0 and now["head_scale"] < 1.06      # 40 % of the way, never the full jump
    assert now["eye_size"] >= 0.85 and "bogus" not in now
    for _ in range(20):
        now = CT.update({"head_scale": 1.5}, path=p)
    assert now["head_scale"] <= 1.14                                               # the hard limit holds


def test_tune_copies_and_scales():
    spec = CH.SPECS["haripada"]
    before = json.dumps(spec, sort_keys=True, default=str)
    t = CT.tune(spec, {"head_scale": 1.1, "eye_size": 1.2, "line_scale": 0.8, "saturation": 1.2})
    assert json.dumps(spec, sort_keys=True, default=str) == before                 # the library is untouched
    assert t["heads"] < spec["heads"] and t["face"]["eye_size"] > spec["face"]["eye_size"]
    assert abs(t["line_scale"] - 0.8) < 1e-9
    assert CT.tune({"animal": True, "heads": 3}, {"head_scale": 1.1})["heads"] == 3


def test_design_needs_two_votes_and_skips_fixed():
    p = os.path.join(tempfile.mkdtemp(), "cs.json")
    assert CT.update_design({"nose": "pointed", "head_shape": "bogus"}, path=p) == {}      # one vote: nothing yet
    assert CT.update_design({"nose": "broad"}, path=p) == {}                                # another option: restarts
    assert CT.update_design({"nose": "broad"}, path=p) == {"nose": "broad"}                 # two in a row: it changes
    spec = CH.SPECS["haripada"]
    t = CT.tune(spec, {"_design": {"nose": "pointed", "hair_men": "curly", "sleeve_men": "full"}})
    assert t["face"]["nose"] == "pointed" and spec["face"]["nose"] != "pointed"
    god = dict(spec, deity=True)
    assert CT.tune(god, {"_design": {"nose": "pointed"}}) is god
    kid = dict(spec, cast="kids")
    assert CT.tune(kid, {"_design": {"nose": "pointed"}})["face"]["nose"] == spec["face"]["nose"]
