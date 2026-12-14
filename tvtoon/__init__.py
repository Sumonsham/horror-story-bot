"""tvtoon - Bengali TV cartoon character & animation production system (23 Nov 2026).

Characters are LAYERED VECTOR puppets designed in code (no AI image generation, no API, zero cost): every part
(head, hair front/back, eyes, brows, mouth, torso, upper arm, forearm, hand, thigh, shin, foot, costume) is its own
shape on its own bone, so the same character looks exactly the same in every frame.

Isolated from the production bot: nothing here is imported by main.py, nothing publishes. Only the owner approves
characters (tvtoon/approvals.json).
"""
VERSION = "1.0"

# (owner, 14 Dec 2026 night - his reference "SSOFTOONS"-style Bengali horror cartoon: "Ei rokom kore din") the FLAT TV
# look: clean flat colours with one simple cel shadow, crisp dark outlines, no 3D relief / sheen / rim light.
# TVTOON_FLAT_TV=0 = the shaded 3D look of 14 Dec. A switch the owner sets himself always wins.
import os as _os
if _os.environ.get("TVTOON_FLAT_TV", "1") != "0":
    _os.environ.setdefault("TVTOON_SHADE3D", "0")
    _os.environ.setdefault("TVTOON_LIGHT_WRAP", "0")
