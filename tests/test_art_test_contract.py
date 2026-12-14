"""Static safety checks for the isolated reference-style art test."""
import ast
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "art_test.py"


class ReferenceArtTestContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tree = ast.parse(SOURCE.read_text(encoding="utf-8"))

    def test_plan_cast_is_new_and_has_three_distinct_characters(self):
        plan = next(n for n in self.tree.body if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "PLAN_CAST" for t in n.targets))
        cast = ast.literal_eval(plan.value)
        ids = {c["id"] for c in cast}
        self.assertEqual(ids, {"arindam_new", "madhabi_new", "chhaya_new"})
        self.assertEqual(len(cast), 3)

    def test_scenes_only_use_the_new_cast(self):
        plan = next(n for n in self.tree.body if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == "PLAN_CAST" for t in n.targets))
        scenes = next(n for n in self.tree.body if isinstance(n, ast.Assign)
                      and any(isinstance(t, ast.Name) and t.id == "SCENES" for t in n.targets))
        ids = {c["id"] for c in ast.literal_eval(plan.value)}
        for scene in ast.literal_eval(scenes.value):
            self.assertTrue(set(scene["cast"]).issubset(ids), scene["id"])

    def test_legacy_story_cast_is_never_loaded(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertNotIn("ST.designed_cast", source)
        self.assertNotIn('cast = ST.designed_cast', source)

    def test_unready_scenes_are_skipped_not_replaced_by_vector_cast(self):
        source = SOURCE.read_text(encoding="utf-8")
        self.assertIn('if missing:', source)
        self.assertIn('"skipped - not ready:', source)
        self.assertIn('CA.status_of(reg', source)


if __name__ == "__main__":
    unittest.main()
