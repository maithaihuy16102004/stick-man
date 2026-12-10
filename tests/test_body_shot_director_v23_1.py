"""Acceptance & unit tests for Generalized Body-Shot Director V23.1."""
from __future__ import annotations

import copy
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from engine.entity_3d.body_shot_director import (
    BODY_DIRECTOR_VERSION,
    analyze_vo_semantic_beats,
    apply_body_director_to_3d_plan,
    compile_body_shot_plan,
    is_serious_topic,
)

ROOT = Path(__file__).resolve().parents[1]


class BodyShotDirectorV231Tests(unittest.TestCase):
    def test_structured_phases_for_body_shot_gt_3_8s(self) -> None:
        res = compile_body_shot_plan(
            shot_id="SHOT_02",
            shot_index=1,
            shot_start_s=4.0,
            shot_end_s=8.8,
            narration_text="Tàu Shinkansen Tokaido đạt tốc độ lên tới 320 km/h qua đường ray siêu thẳng!",
            domain="rail",
            has_entity=True,
            has_route=True,
            text_overlay="320 KM/H",
        )
        self.assertTrue(res["is_structured_body_shot"])
        meta = res["metadata"]
        self.assertEqual(meta["body_director_version"], BODY_DIRECTOR_VERSION)
        phases = meta["phases"]
        self.assertEqual([p["role"] for p in phases], ["setup", "accent", "settle"])
        self.assertGreaterEqual(phases[2]["end_s"] - phases[2]["start_s"], 0.55)
        self.assertAlmostEqual(phases[0]["start_s"], 4.0, places=3)
        self.assertAlmostEqual(phases[-1]["end_s"], 8.8, places=3)
        # Contiguous & ordered
        self.assertEqual(phases[0]["end_s"], phases[1]["start_s"])
        self.assertEqual(phases[1]["end_s"], phases[2]["start_s"])
        # Stat anchor detected accurately
        self.assertIn("320", phases[1]["semantic_anchor"])

    def test_semantic_boundary_does_not_split_proper_noun_or_number_unit(self) -> None:
        text = "Tại khúc cua Kênh đào Suez hẹp, con tàu container khổng lồ chỉ còn 2,8 km để xoay xở!"
        sem = analyze_vo_semantic_beats(text, 4.0, 9.0, domain="maritime")
        words = sem["words"]
        for boundary_s in (sem["accent_start_s"], sem["settle_start_s"]):
            for idx in range(len(words) - 1):
                mid = 0.5 * (words[idx]["end_s"] + words[idx + 1]["start_s"])
                if abs(boundary_s - mid) < 0.01:
                    pair = f"{words[idx]['word']} {words[idx + 1]['word']}"
                    self.assertNotIn("2,8 km", pair)
                    self.assertNotIn("Kênh đào", pair)
                    self.assertNotIn("đào Suez", pair)

    def test_serious_topic_suppresses_comic_action(self) -> None:
        text = "Một sự cố tắc nghẽn nghiêm trọng tại nút thắt chiến lược có thể làm sụp đổ chuỗi cung ứng!"
        self.assertTrue(is_serious_topic(text, domain="maritime"))
        res = compile_body_shot_plan(
            shot_id="SHOT_03",
            shot_index=2,
            shot_start_s=8.5,
            shot_end_s=13.5,
            narration_text=text,
            domain="maritime",
        )
        accent_phase = [p for p in res["metadata"]["phases"] if p["role"] == "accent"][0]
        self.assertEqual(accent_phase["entity_action"], "steady_focal_lock")

    def test_apply_body_director_to_3d_plan_adds_accents_and_preserves_bespoke(self) -> None:
        timeline = {
            "fps": 30,
            "total_frames": 540,
            "entity3d_domain": "aviation",
            "shots": [
                {"id": "SHOT_01", "start_s": 0.0, "end_s": 3.8, "text": "Tại sao bay vòng Bắc Cực lại ngắn hơn?", "overlays": []},
                {"id": "SHOT_02", "start_s": 3.8, "end_s": 8.4, "text": "Trái Đất hình cầu khiến cung lớn tiết kiệm 2.000 km bay.", "overlays": [{"type": "kinetic_headline", "text": "2.000 KM CUNG LỚN"}]},
                {"id": "SHOT_03", "start_s": 8.4, "end_s": 13.4, "text": "Máy bay đón gió thuận trên độ cao 11.000 m suốt hành trình.", "overlays": [{"type": "scientific_flow_field", "delay": 0.08, "end": 0.90}]},
                {"id": "SHOT_04", "start_s": 13.4, "end_s": 18.0, "text": "Nhờ vậy tổng thời gian rút ngắn tới 3 giờ bay!", "overlays": []},
            ],
        }
        plan = {
            "schema": "vebay.entity3d-plan.v1",
            "domain": "aviation",
            "entities": [
                {
                    "role": "hero",
                    "key_states": [
                        {"t_norm": 0.0, "lon": 140.0, "lat": 36.0, "alt_m": 11500.0},
                        {"t_norm": 1.0, "lon": 141.0, "lat": 37.0, "alt_m": 11500.0},
                    ],
                }
            ],
            "calipers": [],
            "camera_beats": [
                {"beat_id": "B1_HOOK_CLOSE", "time_s": 0.0, "target_mode": "hero_entity", "range_m": 322000.0, "pitch_deg": -42.0, "lon": 140.0, "lat": 36.0, "heading_deg": 10.0},
                {"beat_id": "B1_HOOK_CLOSE_DRIFT", "time_s": 1.25, "target_mode": "hero_entity", "range_m": 257600.0, "pitch_deg": -42.0, "lon": 140.0, "lat": 36.0, "heading_deg": 10.0},
                {"beat_id": "B1B_REGION_PULLBACK", "time_s": 1.28, "target_mode": "geo", "range_m": 6000000.0, "pitch_deg": -82.0, "lon": 140.0, "lat": 45.0, "heading_deg": 0.0},
                {"beat_id": "B1_HOOK_HOLD", "time_s": 3.79, "target_mode": "geo", "range_m": 5600000.0, "pitch_deg": -82.0, "lon": 140.0, "lat": 45.0, "heading_deg": 0.0},
                {"beat_id": "B2_HERO_TRACK", "time_s": 3.80, "target_mode": "hero_entity", "range_m": 280000.0, "pitch_deg": -45.0, "lon": 140.5, "lat": 36.5, "heading_deg": 12.0},
                {"beat_id": "B2_HERO_HOLD", "time_s": 8.39, "target_mode": "hero_entity", "range_m": 268000.0, "pitch_deg": -45.0, "lon": 140.8, "lat": 36.8, "heading_deg": 12.0},
                {"beat_id": "B3_HERO_TRACK", "time_s": 8.40, "target_mode": "geo", "range_m": 400000.0, "pitch_deg": -80.0, "lon": 140.5, "lat": 55.0, "heading_deg": 0.0},
                {"beat_id": "B3_HERO_HOLD", "time_s": 13.39, "target_mode": "geo", "range_m": 400000.0, "pitch_deg": -80.0, "lon": 140.5, "lat": 55.0, "heading_deg": 0.0},
                {"beat_id": "B4_PAYOFF_MACRO", "time_s": 13.40, "target_mode": "geo", "range_m": 5000000.0, "pitch_deg": -82.0, "lon": 70.0, "lat": 70.0, "heading_deg": 0.0},
                {"beat_id": "B_END_HOLD", "time_s": 18.0, "target_mode": "geo", "range_m": 5000000.0, "pitch_deg": -82.0, "lon": 70.0, "lat": 70.0, "heading_deg": 0.0},
            ],
            "stage_effects": {
                "shockwave_arteries": [{"id": "corridor_main", "points": [[140.0, 36.0], [0.0, 51.5]]}],
                "conclusion_banner": {"start_s": 16.7, "end_s": 18.0, "text": "NGẮN HƠN 3 GIỜ BAY"},
            },
        }

        out = apply_body_director_to_3d_plan(copy.deepcopy(timeline), copy.deepcopy(plan))
        self.assertEqual(out.get("body_director_version"), BODY_DIRECTOR_VERSION)
        self.assertEqual(len(out["shots_body_director"]), 4)
        for sid, meta in out["shots_body_director"].items():
            self.assertEqual(meta["body_director_version"], BODY_DIRECTOR_VERSION, sid)

        accents = out["stage_effects"].get("focal_accents") or []
        self.assertEqual([a["shot_id"] for a in accents], ["SHOT_02", "SHOT_03", "SHOT_04"])
        # Aviation hero_entity range must stay in close chase band (not 280km)
        hero_beats = [b for b in out["camera_beats"] if b.get("target_mode") == "hero_entity"]
        self.assertTrue(all(float(b["range_m"]) <= 10000.0 for b in hero_beats))
        # Settle hold beats (SETTLE -> HOLD) have matching pose
        b2_settle = next(b for b in out["camera_beats"] if b["beat_id"] == "B2_SETTLE")
        b2_hold = next(b for b in out["camera_beats"] if b["beat_id"] == "B2_HOLD")
        self.assertEqual(b2_settle["range_m"], b2_hold["range_m"])
        self.assertGreaterEqual(b2_hold["time_s"] - b2_settle["time_s"], 0.55)

        # Negative test: shot covered by caliper skips duplicate focal_accent
        plan_cal = copy.deepcopy(plan)
        plan_cal["calipers"] = [{"caliper_id": "C1", "start_s": 4.2, "end_s": 8.0}]
        out_cal = apply_body_director_to_3d_plan(copy.deepcopy(timeline), plan_cal)
        self.assertNotIn("SHOT_02", [a["shot_id"] for a in (out_cal["stage_effects"].get("focal_accents") or [])])

    def test_no_hardcoded_episode_ids_in_director_module(self) -> None:
        src = (ROOT / "engine" / "entity_3d" / "body_shot_director.py").read_text(encoding="utf-8")
        for forbidden in ("EP_LAB_", "MALACCA", "PILOT_SUEZ", "POINT_NEMO", "MARIANA", "ICELAND"):
            self.assertIsNone(re.search(forbidden, src, flags=re.IGNORECASE))

    def test_generalized_3d_director_no_hardcoded_gazetteer_or_episode_ids_and_fail_closed(self) -> None:
        from engine.entity_3d.generalized_3d_director import _extract_corridor_waypoints

        gen_src = (ROOT / "engine" / "entity_3d" / "generalized_3d_director.py").read_text(encoding="utf-8")
        self.assertNotIn("CORRIDOR_GAZETTEER:", gen_src)
        self.assertNotIn("EP_V23_SLICE_MALACCA_3D", gen_src)
        self.assertNotIn("103.65, 1.15", gen_src)
        with self.assertRaises(ValueError) as ctx:
            _extract_corridor_waypoints({"shots": [], "scene": {"map_layer": {}}})
        self.assertIn("GEOGRAPHIC_CORRIDOR_MISSING", str(ctx.exception))

    def test_entity3d_runtime_syntax_and_no_node_errors(self) -> None:
        node = shutil.which("node")
        if node:
            res = subprocess.run(
                [node, "--check", str(ROOT / "engine" / "cinematic_earth_web" / "entity3d_runtime.js")],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
