import unittest

from engine.universal_scene_director import audit_shot_plan, compile_shot_plan


class UniversalSceneDirectorTest(unittest.TestCase):
    def test_semantic_camera_solver_is_episode_agnostic(self):
        package = {
            "actors": [{"performance_cues": [
                {"time": 0, "pos": [-1, 0, 1]},
                {"time": 10, "pos": [0, 0, 1]},
            ]}],
            "interactive_objects": {"world_pos": [3, 1.5, 2]},
            "shots": [{
                "shot_id": "ANY_ID", "time_range": [0, 2], "shot_type": "MEDIUM_INFORMATION_INSERT_TRACKING",
                "camera": {"start_pos": [0, 0, 0], "end_pos": [0, 0, 0],
                           "start_tgt": [0, 0, 0], "end_tgt": [0, 0, 0], "fov": 50},
            }],
        }
        plan = compile_shot_plan(package)
        self.assertEqual(plan[0]["camera_solution"], "SEMANTIC_INFORMATION_INSERT")
        self.assertEqual(plan[0]["camera"]["fov"], 34.0)
        self.assertEqual(plan[0]["visual_grammar"]["profile"], "CAUSE_AND_EFFECT")
        self.assertEqual(plan[0]["visual_grammar"]["cut_motivation"], "new_story_information")
        self.assertNotIn("EP_", str(plan))

    def test_style_grammar_changes_direction_without_channel_copying(self):
        package = {
            "visual_direction": {"story_engine": "human emotion and late reveal", "pacing": "gentle"},
            "actors": [{"performance_cues": [{"time": 0, "pos": [0, 0, 0]}, {"time": 3, "pos": [0, 0, 0]}]}],
            "shots": [{
                "shot_id": "S1", "time_range": [0, 3], "shot_type": "REACTION_CLOSEUP",
                "camera": {"start_pos": [0, 0, 0], "end_pos": [0, 0, 0],
                           "start_tgt": [0, 0, 0], "end_tgt": [0, 0, 0], "fov": 50},
            }],
        }
        plan = compile_shot_plan(package)
        grammar = plan[0]["visual_grammar"]
        self.assertEqual(grammar["profile"], "EMOTIONAL_REVEAL")
        self.assertEqual(grammar["camera_energy"], "restrained")
        self.assertEqual(len(grammar["depth_layers"]), 3)
        self.assertNotIn("Ricks", str(plan))
        self.assertNotIn("Vin", str(plan))

    def test_audit_detects_repetitive_coverage(self):
        repeated = [{
            "camera_solution": "DECLARED_CAMERA", "camera": {"fov": 50},
            "visual_grammar": {"narrative_function": "ADVANCE_ACTION"},
        } for _ in range(4)]
        audit = audit_shot_plan(repeated)
        self.assertEqual(audit["status"], "FAIL")
        self.assertGreaterEqual(len(audit["issues"]), 3)


if __name__ == "__main__":
    unittest.main()
