"""V9 story-to-animation manifest contract.

This module is deliberately standalone: it validates story-derived production data
without changing or activating any existing V8/V1 renderer or publishing workflow.
Only the Python standard library is required.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Set

SCHEMA_VERSION = "1.0"
ALLOWED_ACTION_STATUS = {"MATCH", "SUBSTITUTE", "MISSING", "COMMAND", "MENTIONED", "SOUND", "NOT_VISUAL"}


def _items(value: Any) -> Iterable[dict]:
    return value if isinstance(value, list) else ()


def validate_episode_manifest(data: Dict[str, Any]) -> List[str]:
    """Return all contract violations; an empty list means the manifest is valid.

    Story evidence is mandatory for visual facts. This prevents the asset stage from
    inventing a character's appearance or silently changing a location/action.
    """
    errors: List[str] = []
    if not isinstance(data, dict):
        return ["manifest must be an object"]

    if data.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"schema_version must be {SCHEMA_VERSION!r}")
    for key in ("episode_id", "language", "aspect_ratio"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            errors.append(f"{key} must be a non-empty string")

    render = data.get("render")
    if not isinstance(render, dict):
        errors.append("render must be an object")
    else:
        for key in ("width", "height", "fps"):
            if not isinstance(render.get(key), int) or render[key] <= 0:
                errors.append(f"render.{key} must be a positive integer")

    characters = data.get("characters")
    if not isinstance(characters, list):
        errors.append("characters must be a list")
        characters = []
    char_ids: Set[str] = set()
    for i, char in enumerate(_items(characters)):
        cid = char.get("id") if isinstance(char, dict) else None
        if not isinstance(cid, str) or not cid.strip():
            errors.append(f"characters[{i}].id must be a non-empty string")
            continue
        if cid in char_ids:
            errors.append(f"duplicate character id: {cid}")
        char_ids.add(cid)
        evidence = char.get("evidence")
        if not isinstance(evidence, list) or not evidence or not all(
            isinstance(x, str) and x.strip() for x in evidence
        ):
            errors.append(f"characters[{i}].evidence must cite story text for visual traits")

    locations = data.get("locations")
    if not isinstance(locations, list):
        errors.append("locations must be a list")
        locations = []
    location_ids: Set[str] = set()
    for i, loc in enumerate(_items(locations)):
        lid = loc.get("id") if isinstance(loc, dict) else None
        if not isinstance(lid, str) or not lid.strip():
            errors.append(f"locations[{i}].id must be a non-empty string")
            continue
        if lid in location_ids:
            errors.append(f"duplicate location id: {lid}")
        location_ids.add(lid)
        if not isinstance(loc.get("evidence"), list) or not loc["evidence"]:
            errors.append(f"locations[{i}].evidence must cite the story")

    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        errors.append("scenes must be a non-empty list")
        scenes = []
    scene_ids: Set[str] = set()
    for i, scene in enumerate(_items(scenes)):
        if not isinstance(scene, dict):
            errors.append(f"scenes[{i}] must be an object")
            continue
        sid = scene.get("id")
        if not isinstance(sid, str) or not sid.strip():
            errors.append(f"scenes[{i}].id must be a non-empty string")
        elif sid in scene_ids:
            errors.append(f"duplicate scene id: {sid}")
        else:
            scene_ids.add(sid)
        if scene.get("location_id") not in location_ids:
            errors.append(f"scenes[{i}].location_id does not reference a known location")
        refs = scene.get("character_ids", [])
        if not isinstance(refs, list) or any(cid not in char_ids for cid in refs):
            errors.append(f"scenes[{i}].character_ids contains an unknown character")
        for j, action in enumerate(_items(scene.get("actions", []))):
            if not isinstance(action, dict) or action.get("status") not in ALLOWED_ACTION_STATUS:
                errors.append(f"scenes[{i}].actions[{j}] has an invalid or missing status")
        for j, line in enumerate(_items(scene.get("dialogue", []))):
            if not isinstance(line, dict):
                errors.append(f"scenes[{i}].dialogue[{j}] must be an object")
                continue
            speaker = line.get("speaker_id")
            if speaker not in char_ids:
                errors.append(f"scenes[{i}].dialogue[{j}].speaker_id is unknown")

    return errors


def require_valid_episode_manifest(data: Dict[str, Any]) -> Dict[str, Any]:
    """Return the original manifest or raise ValueError with actionable errors."""
    errors = validate_episode_manifest(data)
    if errors:
        raise ValueError("Invalid V9 episode manifest:\n- " + "\n- ".join(errors))
    return data
