import unittest

from pipeline.studio_api import _attach_scene_timeline, build_v5_package


class _Director:
    def enrich_render_package(self, base, _script):
        return dict(base)


class UniversalV1WiringTests(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "script": "STUDIO SCRIPT V1",
            "voice": "vieneu-Thiện Minh",
            "plan": {
                "title": "Generic episode",
                "duration": 12.0,
                "cast": [{"name": "Hero", "character": "CHAR_A", "voice": "vieneu-Thiện Minh"}],
                "scenes": [
                    {"id": "L1", "shotId": "SH1", "sceneNumber": 1, "text": "One", "speaker": "Hero",
                     "duration": 5.0, "locationId": "LOC_A", "costume": "CHAR_A=COSTUME_1",
                     "visibleCharacters": ["Hero"], "action": "walk forward", "shot": "WIDE"},
                    {"id": "L2", "shotId": "SH2", "sceneNumber": 2, "text": "Two", "speaker": "Hero",
                     "duration": 7.0, "locationId": "LOC_B", "costume": "CHAR_A=COSTUME_2",
                     "visibleCharacters": ["Hero"], "action": "point upward", "shot": "MEDIUM"},
                ],
                "productionData": {
                    "characters": [{"id": "CHAR_A", "identity_id": "CHAR_A", "name": "Hero", "role": "LEAD",
                                    "head_ratio": 0.37, "fields": {"HAIR": "Distinct hair", "BODY_TYPE": "Athletic",
                                    "COSTUME": ["COSTUME_1: Blue", "COSTUME_2: Red"]}}],
                    "locations": [
                        {"id": "LOC_A", "name": "Location A", "type": "Forest", "architecture": "Natural",
                         "fields": {"ENVIRONMENT": ["Trees"], "WEATHER": "Clear"}},
                        {"id": "LOC_B", "name": "Location B", "type": "Interior", "architecture": "Wood",
                         "fields": {"ENVIRONMENT": ["Beams"], "WEATHER": "Indoor"}},
                    ],
                    "props": [{"id": "PROP_A", "name": "Tool"}],
                    "traitBlocks": [],
                },
            },
        }

    def test_v1_assets_survive_into_v5_package(self):
        pkg = build_v5_package(self.payload, _Director())
        self.assertEqual(pkg["durationSeconds"], 12.0)
        self.assertEqual(pkg["characters"][0]["characterId"], "CHAR_A")
        self.assertEqual(pkg["characters"][0]["hairStyle"], "Distinct hair")
        self.assertEqual(pkg["characters"][0]["headRatio"], 0.37)
        self.assertEqual([x["locationId"] for x in pkg["locations"]], ["LOC_A", "LOC_B"])
        self.assertNotIn("Story World", [x["name"] for x in pkg["locations"]])
        self.assertEqual([x["locationId"] for x in pkg["sceneTimeline"]], ["LOC_A", "LOC_B"])

    def test_runner_timeline_switches_world_and_costume(self):
        pkg = build_v5_package(self.payload, _Director())
        runner = {
            "scene_world": {"location_id": "OLD", "canonical_name": "Old"},
            "actors": [{"actor_id": "CHAR_A", "dna": {"costume": {
                "variants": ["COSTUME_1: Blue", "COSTUME_2: Red"]
            }}}],
        }
        result = _attach_scene_timeline(runner, pkg)
        self.assertEqual(len(result["scene_timeline"]), 2)
        self.assertEqual(result["scene_timeline"][0]["scene_world"]["location_id"], "LOC_A")
        self.assertEqual(result["scene_timeline"][1]["scene_world"]["location_id"], "LOC_B")
        self.assertEqual(result["scene_timeline"][0]["actors"][0]["dna"]["costume"]["stateId"], "COSTUME_1")
        self.assertEqual(result["scene_timeline"][1]["actors"][0]["dna"]["costume"]["stateId"], "COSTUME_2")
        self.assertEqual(result["scene_timeline"][0]["actors"][0]["dna"]["costume"]["description"], "Blue")


if __name__ == "__main__":
    unittest.main()
