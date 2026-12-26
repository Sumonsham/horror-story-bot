import os, sys
os.environ["MOCK"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_yt_safe_tags_obeys_youtube_rules():
    import main
    tags = ["#ভূতের গল্প", "a,b", "x" * 80, "<hi>", 'say "boo"'] + ["বাংলা ভূত গল্প %d" % i for i in range(60)]
    out = main.yt_safe_tags(tags)
    assert out and len(out) <= 15
    assert all(not any(c in t for c in '<>,"\n') and len(t) <= 30 for t in out)
    assert sum(len(t) + 1 + (2 if " " in t else 0) for t in out) <= 380


def test_spoken_sounds_add_sfx_accepts_dicts_and_strings():
    import spoken_sounds as S
    ln = {"text": "x"}
    S._add_sfx(ln, [{"sound": "door creak", "when": "before"}, "eerie sound"], "during")
    assert ln["sfx"] == [{"sound": "door creak", "when": "before"}, {"sound": "eerie sound", "when": "during"}]
