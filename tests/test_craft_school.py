"""the craft school (6 Dec 2026): skills saved, every story its own combination"""
import craft_school as CS


def test_each_story_gets_its_own_skills(tmp_path):
    p = str(tmp_path / "craft.json")
    d = CS.load(p)
    for k in CS.KINDS:
        for i in range(4):
            d["skills"].append({"id": f"{k}{i}", "kind": k, "name": f"{k} {i}", "how": "do it", "used": 0, "score": 0})
    CS.save(p, d)
    a = [s["id"] for s in CS.pick(p, "2026-12-06@14")]
    b = [s["id"] for s in CS.pick(p, "2026-12-06@20")]
    assert len(a) == 5 and not set(a) & set(b)
    assert [s["id"] for s in CS.pick(p, "2026-12-06@14")] == a          # same story = same skills
    assert "STRICT" in CS.rule(p, "2026-12-07@14")
    CS.credit(p, "2026-12-06@14", True)
    assert any(s["score"] > 0 for s in CS.load(p)["skills"])


def test_empty_book_no_rule(tmp_path):
    assert CS.rule(str(tmp_path / "x.json"), "2026-12-06@14") == ""


def test_cinema_school_gives_each_video_its_picture_skills(tmp_path):
    p = str(tmp_path / "cinema.json")
    d = CS.load(p)
    for k in CS.CINEMA_KINDS:
        for i in range(3):
            d["skills"].append({"id": f"{k}{i}", "kind": k, "name": f"{k} {i}", "how": "do it", "used": 0, "score": 0})
    CS.save(p, d)
    a = CS.cinema_rule(p, "2026-12-07@14")
    b = CS.cinema_rule(p, "2026-12-07@20")
    assert a.startswith(" CINEMATOGRAPHY:") and a != b
