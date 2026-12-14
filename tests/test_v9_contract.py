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

    def test_rejects_character_without_story_evidence(self):
        data = sample()
        data["characters"][0]["evidence"] = []
        self.assertTrue(any("characters[0].evidence" in e for e in validate_episode_manifest(data)))

    def test_rejects_unknown_scene_character(self):
        data = sample()
        data["scenes"][0]["character_ids"].append("invented-person")
        self.assertTrue(any("unknown character" in e for e in validate_episode_manifest(data)))

    def test_rejects_unknown_location(self):
        data = sample()
        data["scenes"][0]["location_id"] = "not-in-story"
        self.assertTrue(any("location_id" in e for e in validate_episode_manifest(data)))

    def test_rejects_unclassified_action(self):
        data = sample()
        data["scenes"][0]["actions"][0]["status"] = "GUESS"
        self.assertTrue(any("invalid or missing status" in e for e in validate_episode_manifest(data)))


if __name__ == "__main__":
    unittest.main()
