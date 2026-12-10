import importlib
import importlib.util
import unittest


class ReferenceEditAuditTests(unittest.TestCase):
    def _module(self):
        self.assertIsNotNone(importlib.util.find_spec("tools.audit_reference_edit"))
        return importlib.import_module("tools.audit_reference_edit")

    @staticmethod
    def _valid_plan():
        return {
            "schema": "vebay.reference-edit-plan.v1",
            "profile": "VEBAY_REFERENCE_MAP_V1",
            "shots": [
                {"id": "SHOT_01", "phase": "hook", "start_seconds": 0,
                 "end_seconds": 5, "allowed_interval_seconds": [1.2, 2.0],
                 "max_event_gap_seconds": 1.8, "status": "PASS", "violations": [],
                 "events": [
                     {"type": "country_reveal", "at_seconds": 0.8, "source": "map:countries:0"},
                     {"type": "route_reveal", "at_seconds": 2.2, "source": "map:routes:0",
                      "payload": {"type": "flight", "start_label": "Hà Nội",
                                  "end_label": "Tokyo"}},
                 ],
                 "layout": [{"type": "progress_hud", "bounds": [.10, .15, .90, .25]}]},
                {"id": "SHOT_02", "phase": "hook", "start_seconds": 5,
                 "end_seconds": 10, "allowed_interval_seconds": [1.2, 2.0],
                 "max_event_gap_seconds": 1.9, "status": "PASS", "violations": [],
                 "events": [{"type": "data_reveal", "at_seconds": 6.5,
                              "source": "overlay:0"}], "layout": []},
            ],
        }

    def test_valid_plan_passes_all_deterministic_gates(self):
        report = self._module().audit_plan(self._valid_plan())
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["issues"], [])

    def test_dead_gap_fails_pacing_gate(self):
        plan = self._valid_plan()
        plan["shots"][0]["max_event_gap_seconds"] = 2.6
        report = self._module().audit_plan(plan)
        self.assertIn("SHOT_01:visual_event_gap", report["issues"])
        self.assertIn("SHOT_01:principal_picture_inactivity", report["issues"])

    def test_unsafe_layout_fails_safe_zone_gate(self):
        plan = self._valid_plan()
        plan["shots"][0]["layout"][0]["bounds"] = [.02, .06, .98, .95]
        report = self._module().audit_plan(plan)
        self.assertIn("SHOT_01:unsafe_layout:progress_hud", report["issues"])

    def test_route_without_semantic_direction_fails(self):
        plan = self._valid_plan()
        plan["shots"][0]["events"][1]["payload"] = {"type": "flight"}
        report = self._module().audit_plan(plan)
        self.assertIn("SHOT_01:route_missing_endpoints", report["issues"])


if __name__ == "__main__":
    unittest.main()
