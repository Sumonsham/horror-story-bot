import unittest

from v9_contract import require_valid_episode_manifest, validate_episode_manifest


def sample():
    return {
        "schema_version": "1.0",
        "episode_id": "pond-at-midnight",
        "language": "bn",
        "aspect_ratio": "16:9",
        "render": {"width": 1920, "height": 1080, "fps": 24},
        "characters": [
            {"id": "haren", "evidence": ["বৃদ্ধ হরেনের সাদা দাড়ি"]},
            {"id": "bishu", "evidence": ["বিশু নীল শার্ট পরে ছিল"]},
        ],
        "locations": [{"id": "pond-night", "evidence": ["রাতের পুকুরপাড়ে তারা বসেছিল"]}],
        "scenes": [{
            "id": "scene-01",
            "location_id": "pond-night",
            "character_ids": ["haren", "bishu"],
            "actions": [{"who": "haren", "action": "sit", "status": "MATCH"}],
            "dialogue": [{"speaker_id": "haren", "text": "কে ওখানে?"}],
        }],
    }


class V9ContractTests(unittest.TestCase):
    def test_accepts_complete_story_grounded_manifest(self):
        data = sample()
        self.assertEqual(validate_episode_manifest(data), [])
        self.assertIs(require_valid_episode_manifest(data), data)

    def test_rejects_non_object_manifest(self):
        self.assertIn("manifest must be an object", validate_episode_manifest([]))

    def test_rejects_character_without_story_evidence(self):
        data = sample()
        data["characters"][0]["evidence"] = []
        self.assertTrue(any("characters[0].evidence" in e for e in validate_episode_manifest(data)))

    def test_rejects_non_object_character_and_location(self):
        data = sample()
        data["characters"].append("not-a-character-object")
        data["locations"].append(None)
        errors = validate_episode_manifest(data)
        self.assertTrue(any("characters[2] must be an object" in e for e in errors))
        self.assertTrue(any("locations[1] must be an object" in e for e in errors))

    def test_rejects_duplicate_character_and_scene_ids(self):
        data = sample()
        data["characters"].append({"id": "haren", "evidence": ["same person"]})
        data["scenes"].append(dict(data["scenes"][0]))
        errors = validate_episode_manifest(data)
        self.assertTrue(any("duplicate character id" in e for e in errors))
        self.assertTrue(any("duplicate scene id" in e for e in errors))

    def test_rejects_unknown_scene_character(self):
        data = sample()
        data["scenes"][0]["character_ids"].append("invented-person")
        self.assertTrue(any("unknown character" in e for e in validate_episode_manifest(data)))

    def test_rejects_unknown_location(self):
        data = sample()
        data["scenes"][0]["location_id"] = "not-in-story"
        self.assertTrue(any("location_id" in e for e in validate_episode_manifest(data)))

    def test_rejects_unclassified_action_and_malformed_action(self):
        data = sample()
        data["scenes"][0]["actions"] = [{"status": "GUESS"}, None]
        errors = validate_episode_manifest(data)
        self.assertTrue(any("invalid or missing status" in e for e in errors))

    def test_rejects_unknown_dialogue_speaker(self):
        data = sample()
        data["scenes"][0]["dialogue"][0]["speaker_id"] = "ghost-not-in-cast"
        self.assertTrue(any("speaker_id is unknown" in e for e in validate_episode_manifest(data)))

    def test_rejects_boolean_render_dimensions(self):
        data = sample()
        data["render"]["fps"] = True
        self.assertTrue(any("render.fps" in e for e in validate_episode_manifest(data)))

    def test_rejects_non_list_actions_and_dialogue(self):
        data = sample()
        data["scenes"][0]["actions"] = {}
        data["scenes"][0]["dialogue"] = "not-a-list"
        errors = validate_episode_manifest(data)
        self.assertTrue(any("actions must be a list" in e for e in errors))
        self.assertTrue(any("dialogue must be a list" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
