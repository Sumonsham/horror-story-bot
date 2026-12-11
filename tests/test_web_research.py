import json
import web_research as W


class Resp:
    ok = True

    def __init__(self, js):
        self._js = js

    def json(self):
        return self._js


TEXT = ("Garh Panchakot is a ruined fort in Purulia district. Local legend says the ghost of a queen walks the ruins "
        "on moonlit nights; villagers report a woman's voice from the temple. The fort was attacked by Bargis in the "
        "18th century and the queens are said to have died there. " * 3)


def fake_get(url, params=None, timeout=25):
    return Resp({"query": {"pages": {"1": {"extract": TEXT}}}})


def fake_wiki(q, lang):
    return [{"title": "Garh Panchakot", "url": "https://en.wikipedia.org/wiki/Garh_Panchakot", "snippet": ""}]


def fake_news(q, lang):
    return [{"title": "Haunted fort draws visitors in Purulia", "link": "https://news.example/1", "source": "X"}]


def test_gather_reads_public_texts():
    s = W.gather("Purulia", fake_get, fake_wiki, fake_news)
    assert s and s[0]["url"].startswith("https://en.wikipedia.org") and "ghost" in s[0]["text"]


def test_supported_account_is_used():
    ask = lambda p: json.dumps({"found": True, "place": "Garh Panchakot, Purulia", "era": "18th century",
                                "title_en": "The queen of Garh Panchakot", "what_is_reported": TEXT[:400],
                                "used_sources": [1]})
    a = W.reported_account("Purulia", [], ask, log=lambda *x: None, get=fake_get, wiki=fake_wiki, news=fake_news)
    assert a and a["sources"][0]["url"].endswith("Garh_Panchakot")


def test_unsupported_place_is_refused():
    ask = lambda p: json.dumps({"found": True, "place": "Ayodhya Hills, Purulia", "era": "x", "title_en": "y",
                                "what_is_reported": "z" * 300, "used_sources": [1]})
    assert W.reported_account("Purulia", [], ask, log=lambda *x: None, get=fake_get, wiki=fake_wiki,
                              news=fake_news) is None


def test_already_used_is_refused():
    ask = lambda p: json.dumps({"found": True, "place": "Garh Panchakot, Purulia", "era": "x",
                                "title_en": "The queen of Garh Panchakot", "what_is_reported": TEXT[:400],
                                "used_sources": [1]})
    assert W.reported_account("Purulia", ["The queen of Garh Panchakot"], ask, log=lambda *x: None, get=fake_get,
                              wiki=fake_wiki, news=fake_news) is None
