from pathlib import Path
from PIL import Image
import json

asset = Path("assets/characters/bengali_woman/character_full_front.webp")
if not asset.exists():
    raise SystemExit(f"Missing rig asset: {asset}")
im = Image.open(asset).convert("RGBA")
alpha = im.getchannel("A")
w, h = im.size
bbox = alpha.getbbox()
if not bbox:
    raise SystemExit("Character asset is fully transparent")
# Require visible pixels in the bottom 12% so the sandals/feet are not accidentally cropped.
hist = alpha.crop((0, int(h * 0.88), w, h)).histogram()
bottom_visible = sum(hist[1:])
if bottom_visible < 100:
    raise SystemExit("Feet/sandals region appears missing or transparent")
report = {
    "asset": str(asset),
    "size": [w, h],
    "alpha_bbox": list(bbox),
    "bottom_region_visible_pixels": bottom_visible,
    "feet_region_check": "PASS",
    "status": "PASS"
}
Path("rig_asset_validation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
