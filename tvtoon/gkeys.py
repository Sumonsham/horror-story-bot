"""(owner, 19 Dec 2026: "Bot e multiple gemini api use kora ache, switch korar bebostha jeno thake") every configured
Gemini text key, in order - a part that asks Gemini tries the next key when one is refused / out for the day."""
import os

NAMES = ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3", "GEMINI_API_KEY_4", "GEMINI_API_KEY_5",
         "GEMINI_API_KEY_6")


def keys():
    return list(dict.fromkeys(os.environ.get(n) for n in NAMES if os.environ.get(n)))
