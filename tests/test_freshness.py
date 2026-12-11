import freshness as F


def e(title, summary, place="", names=(), ending="", fresh=None):
    return {"title": title, "summary": summary, "place": place, "names": list(names), "ending": ending,
            "_fresh": fresh or {}}


DB = [e("কুয়াশার রাতের ঘণ্টা", "কুয়াশা ঢাকা মাঝরাতে থানার কনস্টেবল ট্রেন স্টেশনে", "Kurseong hill station", ["Paresh", "Kanai"],
        "আজও সেখানে ভেসে আসে"),
      e("শেষ লোকালের সেই রাত", "কুয়াশায় রাত বারোটায় লোকাল ট্রেন থামল, থানার দারোগা", "Kurseong", ["Paresh"]),
      e("চরের সেই টিকিট", "কুয়াশা আর ঝড়ের রাতে চরের মাঝি কানাই", "Muriganga estuary", ["Kanai", "Bhabesh"])]


def test_brief_bans_what_came_back():
    b, ch = F.brief("2026-12-12@14", DB)
    assert "fog" in ch["banned"]["elements"] and "a train / station / last local" in ch["banned"]["elements"]
    assert "Kurseong" in ch["banned"]["places"] and "Kanai" in ch["banned"]["names"]
    assert "সেই" in ch["banned"]["title_words"] and ch["banned"]["echo_end"]
    assert ch["weather"] in F.WEATHER_TIME and "STRICT" in b


def test_choices_never_repeat_the_last_six():
    used = [e("t", "s", fresh={"weather": w}) for w in F.WEATHER_TIME[:6]]
    _b, ch = F.brief("2026-12-12@14", used)
    assert ch["weather"] not in F.WEATHER_TIME[:6]


def test_stale_counts_reuse():
    _b, ch = F.brief("2026-12-12@14", DB)
    old_like = {"title": "কুয়াশার সেই রাত", "summary": "কুয়াশা ঢাকা মাঝরাতে Kurseong স্টেশনে",
                "characters": [{"name": "Kanai"}], "scenes": []}
    new = {"title": "গ্রীষ্মের দুপুরে হাসপাতালের লিফট", "summary": "লোডশেডিংয়ের গরম সন্ধ্যায় হাসপাতালের ক্যান্টিনে নার্স রুমা",
           "characters": [{"name": "Ruma"}], "scenes": []}
    assert F.stale(old_like, ch["banned"])[0] >= 3
    assert F.stale(new, ch["banned"])[0] < 3
    assert F.stale(dict(old_like, title="X #3"), ch["banned"], series=True)[0] < F.stale(old_like, ch["banned"])[0]


def test_off(monkeypatch):
    monkeypatch.setenv("FRESHNESS", "0")
    assert F.brief("2026-12-12@14", DB) == ("", {})
