"""DISGUISE / A NEW LOOK FROM THE STORY (owner, 15 Dec 2026 20:00: "sob chalu korun"; the Lalchi Brahman reference:
the hero dresses as a sadhu, a beggar, a rich man ...).

When the story says a character puts on a disguise ("সাধুর ছদ্মবেশে", "ভিখারি সেজে", "disguised as a sadhu", "साधु का
वेश बनाकर"), that character is drawn in the new clothes from that part on - the SAME face and body, only the dress /
hair / accessories change (scene cast "patch", merged by scene._patch_spec) - until the story says the disguise comes
off ("ছদ্মবেশ খুলে", "আসল রূপে", "असली रूप"). TVTOON_DISGUISE=0 turns it off."""
import os
import re

TRIGGER = r"(ছদ্মবেশ|বেশে|বেশ ধর|সেজে|সাজল|সাজলেন|রূপ ধর|disguise|disguised|dressed (?:up )?as|posing as|वेश|भेष|बनकर|बन कर)"
KINDS = [
    ("sadhu", r"সাধু|সন্ন্যাসী|সন্নাসী|যোগী|বাবাজি|ফকির|তান্ত্রিক|sadhu|saint|hermit|ascetic|yogi|monk|साधु|संन्यासी|सन्यासी|बाबा|जोगी|फकीर"),
    ("beggar", r"ভিখারি|ভিখিরি|ভিক্ষুক|গরিব লোক|beggar|pauper|भिखारी|भिखमंगा"),
    ("rich", r"শেঠ|ধনী|বড়লোক|জমিদার|বণিক|সওদাগর|মহাজন|রাজা|merchant|rich man|wealthy|seth|king|zamindar|सेठ|अमीर|व्यापारी|राजा|ज़मींदार|जमींदार"),
]
OFF = re.compile(r"ছদ্মবেশ খুল|ছদ্মবেশ ছেড়|আসল রূপ|আসল চেহারা|নিজের রূপে|took off (?:the|his|her) disguise|true form|real self|"
                 r"असली रूप|भेष उतार|वेश उतार", re.I)

MAN = {
    "sadhu": {"costume": {"type": "kurta_dhoti", "sleeve": "full"},
              "colours": {"kurta": "#e07a1f", "dhoti": "#f6e7c8", "shawl": "#c9561a"},
              "hair": {"style": "jata"}, "accessories_add": ["rudraksha", "shawl"], "face": {"beard": 0.8}},
    "beggar": {"costume": {"type": "kurta_dhoti", "sleeve": "half"},
               "colours": {"kurta": "#8f8268", "dhoti": "#b5aa90", "shirt": "#8f8268", "trousers": "#6d6253"},
               "accessories_add": ["torn", "patched"]},
    "rich": {"costume": {"type": "kurta_dhoti", "sleeve": "full"},
             "colours": {"kurta": "#f3e3b0", "dhoti": "#fbf6ea", "vest": "#5a2340"},
             "accessories_add": ["nehru_vest"]},
}
WOMAN = {
    "sadhu": {"colours": {"saree": "#e07a1f", "border": "#c9561a", "blouse": "#e07a1f"},
              "accessories_add": ["rudraksha"]},
    "beggar": {"colours": {"saree": "#8f8268", "border": "#6d6253", "blouse": "#7a6f58"},
               "accessories_add": ["patched"]},
    "rich": {"colours": {"saree": "#7a1f5c", "border": "#d4a72c", "blouse": "#d4a72c"}},
}


def on():
    return os.environ.get("TVTOON_DISGUISE", "1") != "0"


def kind_of(clause):
    if not re.search(TRIGGER, clause, re.I):
        return None
    for k, rx in KINDS:
        if re.search(rx, clause, re.I):
            return k
    return None


def track(texts, who_in):
    """texts in story order -> {actor: kind} still in force after the last text"""
    state = {}
    for tx in texts:
        for cl in re.split(r"[.;!?।]", str(tx or "")):
            if not cl.strip():
                continue
            who = who_in(cl) or []
            if OFF.search(cl):
                for a in (who or list(state)):
                    state.pop(a, None)
                continue
            k = kind_of(cl)
            if k and who:
                state[who[0]] = k
    return state


def patch_for(kind, spec):
    woman = (spec.get("costume") or {}).get("type") in ("saree",) or spec.get("gender") == "female"
    return (WOMAN if woman else MAN).get(kind)


def apply(spec_scene, earlier_texts, part_texts, who_in, get_spec):
    """put the disguise patch on the scene's cast (in place); -> {actor: kind}"""
    if not on():
        return {}
    st = track(list(earlier_texts) + list(part_texts), who_in)
    for c in spec_scene.get("cast", []):
        k = st.get(c["id"])
        if not k or c.get("patch"):
            continue
        try:
            p = patch_for(k, get_spec(c["id"]))
        except Exception:
            p = None
        if p:
            c["patch"] = p
            c["disguise_kind"] = k
    return st
