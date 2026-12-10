import unittest

from engine.ai_production_orchestrator import (_preview_timeline,
                                                _validate_script_animation_contract,
                                                _validate_sfx_visual_bindings)
from engine.director_animation_compiler import _choreograph_sfx, _resolve_country


class RepresentativePreviewTests(unittest.TestCase):
    def test_country_editorial_labels_resolve_to_verified_boundary_name(self):
        catalog = [{"name": "Norway", "iso_a3": "NOR", "iso_a2": "NO"},
                   {"name": "Sweden", "iso_a3": "SWE", "iso_a2": "SE"}]
        self.assertEqual(_resolve_country("Norway Identity Flag", catalog)["iso_a3"], "NOR")

    def test_unknown_country_label_is_not_drawn_approximately(self):
        catalog = [{"name": "Norway", "iso_a3": "NOR", "iso_a2": "NO"}]
        with self.assertRaisesRegex(ValueError, "GEOGRAPHIC_INTEGRITY_FAILED"):
            _resolve_country("Northern mystery zone", catalog)

    def test_sound_beds_do_not_consume_foreground_accent_budget(self):
        config = {"audio": {"sfx_offsets": {"SHOT_01": {
            "aircraft_pass_designed": .1, "naval_engine_designed": 1.0,
            "route_trace": 1.9, "location_ping": 2.8}}}}
        timeline = {"fps": 60, "shots": [{"id": "SHOT_01", "start_frame": 0,
                    "end_frame": 300, "scene_type": "map_studio_stage"}]}
        shot_sfx = {"SHOT_01": ["aircraft_pass_designed", "naval_engine_designed",
                                 "route_trace", "location_ping"]}
        report = _choreograph_sfx(config, timeline, shot_sfx)
        self.assertEqual(len(report["shots"][0]["scheduled"]), 4)
        self.assertEqual(config["audio"]["sfx_roles"]["SHOT_01"]["aircraft_pass_designed"],
                         "movement_bed")
        self.assertEqual(config["audio"]["sfx_roles"]["SHOT_01"]["route_trace"],
                         "foreground_accent")

    def test_required_script_motion_cannot_be_silently_skipped(self):
        timeline = {"shots": [{"id": "SHOT_01",
                                "motion_rule": "route_draw, aircraft_follow_path"}]}
        compiled = {"events": [{"shot_id": "SHOT_01", "kind": "route",
                                 "status": "SKIPPED", "payload": {
                                     "visualization_type": "flight_path"}}]}
        with self.assertRaisesRegex(RuntimeError, "required visuals were not compiled"):
            _validate_script_animation_contract(compiled, timeline)

    def test_required_script_motion_accepts_matching_compiled_visual(self):
        timeline = {"shots": [{"id": "SHOT_01",
                                "motion_rule": "route_draw, aircraft_follow_path"}]}
        compiled = {"events": [{"shot_id": "SHOT_01", "kind": "route",
                                 "status": "COMPILED", "payload": {
                                     "visualization_type": "flight_path"}}]}
        _validate_script_animation_contract(compiled, timeline)

    def test_evidence_popup_accepts_code_native_evidence_card(self):
        timeline = {"shots": [{"id": "SHOT_01", "motion_rule": "evidence_popup"}]}
        compiled = {"events": [{"shot_id": "SHOT_01", "kind": "data_callout",
                                 "status": "COMPILED", "payload": {"role": "evidence"}}]}
        _validate_script_animation_contract(compiled, timeline)

    def test_aircraft_sound_requires_visible_flight_path(self):
        timeline = {"shots": [{"id": "SHOT_01", "sfx": ["aircraft_pass_designed"]}]}
        compiled = {"events": [{"shot_id": "SHOT_01", "kind": "route",
                                 "status": "SKIPPED", "payload": {
                                     "visualization_type": "flight_path"}}]}
        with self.assertRaisesRegex(RuntimeError, "SFX_VISUAL_BINDING_FAILED"):
            _validate_sfx_visual_bindings(compiled, timeline)

    def test_aircraft_and_ship_sounds_accept_matching_routes(self):
        timeline = {"shots": [{"id": "SHOT_01", "sfx": [
            "aircraft_pass_designed", "naval_engine_designed"]}]}
        compiled = {"events": [
            {"shot_id": "SHOT_01", "kind": "route", "status": "COMPILED",
             "payload": {"visualization_type": "flight_path"}},
            {"shot_id": "SHOT_01", "kind": "route", "status": "COMPILED",
             "payload": {"visualization_type": "shipping_flow"}},
        ]}
        _validate_sfx_visual_bindings(compiled, timeline)

    def test_preview_is_one_focused_five_to_six_second_motion_proof(self):
        shots = [
            {"id": "SHOT_01", "start_frame": 0, "end_frame": 180,
             "motion_rule": "hold", "overlays": []},
            {"id": "SHOT_02", "start_frame": 180, "end_frame": 390,
             "motion_rule": "beach_sector_reveal, route_progress, landing_marker_move",
             "overlays": [{"type": "data_callout"}]},
            {"id": "SHOT_03", "start_frame": 390, "end_frame": 630,
             "motion_rule": "hold", "overlays": [
                 {"type": "reference_photo", "path": "assets/research/evidence.jpg"}
             ]},
        ]
        timeline = {"fps": 30, "width": 1080, "height": 1920,
                    "shots": shots, "total_frames": 630,
                    "scene": {"map_layer": {}}}
        result = _preview_timeline(timeline, {"assets/research/evidence.jpg"})
        self.assertEqual(result["fps"], 60)
        self.assertEqual([shot["id"] for shot in result["shots"]], ["SHOT_03"])
        self.assertEqual(result["shots"][0]["start_frame"], 0)
        self.assertEqual(result["total_frames"], 360)
        self.assertEqual((result["width"], result["height"]), (720, 1280))
        self.assertEqual(result["delivery_mode"], "AI_PREVIEW_720X1280_60FPS")
        self.assertEqual(result["preview_selection"]["strategy"],
                         "single_5_to_6_second_motion_design_proof")

    def test_preview_prioritizes_moving_route_entity_over_flag_only_shot(self):
        shots = [
            {"id": "SHOT_01", "start_frame": 0, "end_frame": 300,
             "motion_rule": "boundary_reveal, flag_reveal",
             "overlays": [{"type": "reference_photo", "path": "assets/flag.png"}]},
            {"id": "SHOT_02", "start_frame": 300, "end_frame": 600,
             "motion_rule": "route_draw, aircraft_follow_path", "overlays": []},
        ]
        timeline = {
            "fps": 60, "width": 1080, "height": 1920,
            "shots": shots, "total_frames": 600,
            "scene": {"map_layer": {"routes": [{
                "id": "flight", "visible_shots": ["SHOT_02"],
                "marker_kind": "aircraft", "head_marker": True,
            }]}},
        }
        result = _preview_timeline(timeline, {"assets/flag.png"})
        self.assertEqual(result["preview_selection"]["shot_ids"], ["SHOT_02"])


if __name__ == "__main__":
    unittest.main()
