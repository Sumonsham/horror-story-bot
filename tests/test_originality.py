import originality as O


def st(title, summary, lines, ending, ghosts=("পেত্নী",), names=("রমেন", "শ্যামল")):
    chars = [{"name": n, "kind": "human"} for n in names] + [{"name": g, "kind": "ghost"} for g in ghosts]
    return {"title": title, "summary": summary, "characters": chars,
            "scenes": [{"lines": [{"text": x} for x in lines]}, {"lines": [{"text": ending}]}]}


A = st("প্রথম গল্প", "নদীর ধারে পুরোনো ঘাটে এক মাঝি রাতে একটা ডাক শুনতে পায় এবং নৌকা নিয়ে চরের দিকে যায়",
       ["রাত তখন বারোটা বাজে, কুয়াশা নামছে নদীর ওপর", "মাঝি শুনল কেউ তার নাম ধরে ডাকছে বারবার"],
       "ভোরে ঘাটে শুধু তার ভেজা গামছাটা পড়ে ছিল আর কেউ ছিল না")


def test_same_story_under_new_name_is_a_repeat():
    db = [O.dna(A, "k1")]
    b = dict(A, title="অন্য নাম")
    assert O.check(b, "k2", db=db)["verdict"] == "repeat"


def test_new_story_is_original():
    db = [O.dna(A, "k1")]
    b = st("দ্বিতীয় গল্প", "শহরের মেসবাড়িতে এক ছাত্র পরীক্ষার আগের রাতে আয়নায় নিজের ছায়াকে হাসতে দেখে",
           ["পরীক্ষার আগের রাত, মেসের আলো নিভে গেছে", "আয়নার ভেতরের ছায়াটা তার আগে নড়ে উঠল"],
           "সকালে আয়নাটা দেওয়ালের দিকে ঘোরানো ছিল", ghosts=("ছায়া",), names=("অয়ন",))
    assert O.check(b, "k2", db=db)["verdict"] == "original"


def test_own_key_and_posted_self_ignored():
    db = [O.dna(A, "k1")]
    assert O.check(A, "k1", db=db)["verdict"] == "original"
    assert O.check(A, "k9", history=[{"title": "x", "summary": A["summary"]}], db=[])["verdict"] == "original"


def test_series_keeps_its_people():
    db = [O.dna(A, "k1")]
    b = st("শেষ লোকাল #3", "পাহাড়ি স্টেশনে শেষ ট্রেনের গার্ড একটা খালি কামরায় আলো জ্বলতে দেখে",
           ["শীতের রাত, শেষ ট্রেন ছেড়ে গেছে", "খালি কামরায় একটা লণ্ঠন জ্বলছে"], "গার্ড আর কোনোদিন সেই লাইনে কাজ করেনি")
    assert O.check(b, "k3", db=db)["verdict"] in ("original", "close")


def test_off(monkeypatch):
    monkeypatch.setenv("ORIGINALITY", "0")
    assert not O.on()
