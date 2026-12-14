"""V9 story-to-animation manifest contract.

Standalone, standard-library-only validation for story-derived production data.
It is intentionally not wired into or activated by any existing production workflow.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Set

SCHEMA_VERSION = "1.0"
ALLOWED_ACTION_STATUS = {
    "MATCH", "SUBSTITUTE", "MISSING", "COMMAND", "MENTIONED", "SOUND", "NOT_VISUAL"
}


def _items(value: Any) -> Iterable[Any]:
    return value if isinstance(value, list) else ()


def _evidence_ok(value: Any) -> bool:
    return isinstance(value, list) and bool(value) and all(
        isinstance(item, str) and item.strip() for item in value
    )


def validate_episode_manifest(data: Dict[str, Any]) -> List[str]:
    """Return all contract violations; an empty list means the manifest is valid.

    Story evidence is mandatory for character appearance and location facts.
    Unknown facts must remain unknown rather than being invented by asset generation.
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
            value = render.get(key)
            if type(value) is not int or value <= 0:
                errors.append(f"render.{key} must be a positive integer")

    characters = data.get("characters")
    if not isinstance(characters, list):
        errors.append("characters must be a list")
        characters = []
    char_ids: Set[str] = set()
    for i, char in enumerate(_items(characters)):
        if not isinstance(char, dict):
            errors.append(f"characters[{i}] must be an object")
            continue
        cid = char.get("id")
        if not isinstance(cid, str) or not cid.strip():
            errors.append(f"characters[{i}].id must be a non-empty string")
            continue
        if cid in char_ids:
            errors.append(f"duplicate character id: {cid}")
        char_ids.add(cid)
        if not _evidence_ok(char.get("evidence")):
            errors.append(f"characters[{i}].evidence must cite story text for visual traits")

    locations = data.get("locations")
    if not isinstance(locations, list):
        errors.append("locations must be a list")
        locations = []
    location_ids: Set[str] = set()
    for i, loc in enumerate(_items(locations)):
        if not isinstance(loc, dict):
            errors.append(f"locations[{i}] must be an object")
            continue
        lid = loc.get("id")
        if not isinstance(lid, str) or not lid.strip():
            errors.append(f"locations[{i}].id must be a non-empty string")
            continue
        if lid in location_ids:
            errors.append(f"duplicate location id: {lid}")
        location_ids.add(lid)
        if not _evidence_ok(loc.get("evidence")):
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
        if not isinstance(refs, list) or any(
            not isinstance(cid, str) or cid not in char_ids for cid in refs
        ):
            errors.append(f"scenes[{i}].character_ids contains an unknown character")

        actions = scene.get("actions", [])
        if not isinstance(actions, list):
            errors.append(f"scenes[{i}].actions must be a list")
        else:
            for j, action in enumerate(_items(actions)):
                if not isinstance(action, dict) or action.get("status") not in ALLOWED_ACTION_STATUS:
                    errors.append(f"scenes[{i}].actions[{j}] has an invalid or missing status")

        dialogue = scene.get("dialogue", [])
        if not isinstance(dialogue, list):
            errors.append(f"scenes[{i}].dialogue must be a list")
        else:
            for j, line in enumerate(_items(dialogue)):
                if not isinstance(line, dict):
                    errors.append(f"scenes[{i}].dialogue[{j}] must be an object")
                    continue
                speaker = line.get("speaker_id")
                if not isinstance(speaker, str) or speaker not in char_ids:
                    errors.append(f"scenes[{i}].dialogue[{j}].speaker_id is unknown")

    return errors


def require_valid_episode_manifest(data: Dict[str, Any]) -> Dict[str, Any]:
    """Return the original manifest or raise ValueError with actionable errors."""
    errors = validate_episode_manifest(data)
    if errors:
        raise ValueError("Invalid V9 episode manifest:\n- " + "\n- ".join(errors))
    return data
