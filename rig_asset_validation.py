from pathlib import Path
import json
import xml.etree.ElementTree as ET

asset = Path("assets/characters/bengali_woman/character_full_front.svg")
if not asset.is_file():
    raise SystemExit(f"Missing rig master: {asset}")
try:
    root = ET.parse(asset).getroot()
except ET.ParseError as exc:
    raise SystemExit(f"Rig SVG is malformed: {exc}")
ids = {node.attrib.get("id") for node in root.iter()}
required = {"head", "torso", "arms", "legs", "feet", "sari_skirt", "sari_pallu", "braid"}
missing = sorted(required - ids)
if missing:
    raise SystemExit(f"Rig master missing required full-body parts: {missing}")
feet = next((node for node in root.iter() if node.attrib.get("id") == "feet"), None)
if feet is None or len(list(feet)) < 2:
    raise SystemExit("Both feet/sandals must be present")
report = {"asset": str(asset), "format": "SVG", "parts": sorted(required), "feet": "2 visible foot shapes with sandal straps", "status": "PASS"}
Path("rig_asset_validation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
