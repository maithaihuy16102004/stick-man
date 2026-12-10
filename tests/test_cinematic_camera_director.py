"""Unit & negative tests for VEBAY V23.2 Generalized Cinematic Camera Director & QA."""
from __future__ import annotations

import copy
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from engine.entity_3d.cinematic_camera_director import (
    CAMERA_DIRECTOR_VERSION,
    CAMERA_RIGS,
    MOTIVATED_TRANSITIONS,
    compile_cinematic_camera_plan,
    count_camera_state_changes,
    validate_compiled_camera_plan,
)
from engine.entity_3d.generalized_3d_director import compile_generalized_entity3d_plan
from tools.cinematic_camera_qa import REQUIRED_METRIC_KEYS, evaluate_episode_camera_qa

ROOT = Path(__file__).resolve().parents[1]


def _make_sample_timeline(
    *,
    domain: str = "aviation",
    diag_type: str = "",
    shots_cfg: list[tuple[str, float, float, str]] | None = None,
    countries: list[dict] | None = None,
    route_pts: list[list[float]] | None = None,
) -> dict:
    fps = 30
    cfg = shots_cfg or [
        ("SHOT_01", 0.0, 3.6, "Tại sao đường bay qua vùng cực lại ngắn hơn?"),
        ("SHOT_02", 3.6, 8.4, "Trên mặt cầu 3D, quãng đường tiết kiệm tới 2.000 km!"),
        ("SHOT_03", 8.4, 13.0, "Nhờ luồng gió thuận, tốc độ hành trình vượt 900 km/h!"),
        ("SHOT_04", 13.0, 17.2, "Toàn tuyến nối liền hai châu lục chỉ trong một cung cong."),
    ]
    shots = []
    for idx, (sid, s0, s1, voice) in enumerate(cfg):
        ovs = [{"type": diag_type, "delay": 0.24, "end": 0.78}] if (idx == 2 and diag_type) else []
        shots.append({
            "id": sid,
            "start_frame": round(s0 * fps),
            "end_frame": round(s1 * fps),
            "voice": voice,
            "overlays": ovs,
        })
    return {
        "fps": fps,
        "total_frames": shots[-1]["end_frame"],
        "width": 540,
        "height": 960,
        "entity3d_domain": domain,
        "shot3_v18_diagram": diag_type or None,
        "shots": shots,
        "scene": {
            "map_layer": {
                "countries": countries or [],
                "routes": [{"id": "main", "type": "route", "points": route_pts or [[10.0, 50.0], [25.0, 58.0], [40.0, 62.0]]}],
            }
        },
    }


def _simulate_telemetry_from_plan(plan: dict, hero_frac: float = 0.22) -> list[dict]:
    """Deterministically sample camera_beats into per-frame telemetry for QA testing."""
    beats = list(plan.get("camera_beats") or [])
    total_s = float(beats[-1]["time_s"])
    fps = 30
    n = max(60, int(round(total_s * fps)))
    frames = []
    for f in range(n):
        t = f / fps
        idx = 0
        while idx < len(beats) - 2 and float(beats[idx + 1]["time_s"]) <= t:
            idx += 1
        b0 = beats[idx]
        b1 = beats[min(len(beats) - 1, idx + 1)]
        span = max(1e-5, float(b1["time_s"]) - float(b0["time_s"]))
        raw_u = max(0.0, min(1.0, (t - float(b0["time_s"])) / span))
        is_cut_step = bool(b1.get("is_camera_cut")) and span <= 0.04
        u = (1.0 if raw_u >= 0.5 else 0.0) if is_cut_step else (raw_u * raw_u * (3.0 - 2.0 * raw_u))
        pitch = float(b0["pitch_deg"]) + (float(b1["pitch_deg"]) - float(b0["pitch_deg"])) * u
        dh = ((float(b1["heading_deg"]) - float(b0["heading_deg"]) + 540.0) % 360.0) - 180.0
        hdg = (float(b0["heading_deg"]) + dh * u) % 360.0
        rng = float(b0["range_m"]) + (float(b1["range_m"]) - float(b0["range_m"])) * u
        act = b0 if raw_u < 0.5 else b1
        is_hero = act.get("target_mode") in ("hero_entity", "hero_wipe")
        cut_frame = bool(b0.get("is_camera_cut") and (t - float(b0["time_s"])) <= 0.04) or is_cut_step
        frames.append({
            "frame": f,
            "shot": act.get("shot_id") or "SHOT_01",
            "rig": act.get("rig"),
            "shot_scale": act.get("shot_scale"),
            "phase_role": act.get("phase_role"),
            "target_mode": act.get("target_mode"),
            "pitch_deg": round(pitch, 2),
            "heading_deg": round(hdg, 2),
            "range_m": round(rng, 1),
            "foreground_parallax": bool(act.get("foreground_parallax")),
            "depth_layer_count": int(act.get("depth_layer_count") or 2),
            "hero_screen_height_frac": hero_frac if is_hero else 0.0,
            "cam_alt_m": round(max(300.0, rng * 0.4), 1),
            "terrain_collision": False,
            "model_camera_intersection": False,
            "horizon_clipping": False,
            "hero_waterline_error_m": 0.0,
            "effective_raster_overzoom": False,
            "transition_type": act.get("transition_type") or "continuous",
            "is_camera_cut": cut_frame,
        })
    return frames


class CinematicCameraDirectorTests(unittest.TestCase):
    def test_01_grammar_catalog_completeness_and_no_hardcoding(self) -> None:
        self.assertGreaterEqual(len(CAMERA_RIGS), 15)
        self.assertGreaterEqual(len(MOTIVATED_TRANSITIONS), 11)
        expected_rigs = {
            "globe_establish", "orbital_follow", "nadir_evidence", "low_oblique_reveal",
            "terrain_skimming", "leading_three_quarter", "side_tracking", "rear_chase",
            "foreground_parallax_pass", "orbit_reveal", "entity_pass_wipe", "route_flythrough",
            "macro_to_micro", "micro_to_macro_payoff", "turntable_scale_reveal",
        }
        self.assertTrue(expected_rigs.issubset(set(CAMERA_RIGS.keys())))
        for mod_rel in ("engine/entity_3d/cinematic_camera_director.py", "tools/cinematic_camera_qa.py"):
            src = (ROOT / mod_rel).read_text(encoding="utf-8")
            for forbidden in ("EP_LAB_", "EP_056", "MALACCA", "ICELAND", "GREENLAND", "MARIANA", "POINT_NEMO"):
                self.assertIsNone(re.search(forbidden, src, flags=re.IGNORECASE), f"Hardcoded token {forbidden} in {mod_rel}")

    def test_02_zoom_only_change_rejected_as_new_camera_state(self) -> None:
        a = {
            "shot_scale": "medium", "pitch_deg": -45.0, "heading_deg": 30.0,
            "heading_mode": "route_tangent_offset", "azimuth_offset_deg": 20.0,
            "foreground_parallax": False, "subject": "hero_entity", "target_mode": "hero_entity",
            "range_m": 4000.0, "relative_altitude_m": 2800.0,
        }
        b_zoom_only = dict(a, range_m=2800.0, relative_altitude_m=1980.0)
        self.assertEqual(count_camera_state_changes(a, b_zoom_only), 0)
        b_real_change = dict(a, shot_scale="close", pitch_deg=-22.0, heading_deg=110.0)
        self.assertGreaterEqual(count_camera_state_changes(a, b_real_change), 3)

    def test_03_diverse_archetypes_compile_valid_three_phase_camera_plans(self) -> None:
        cases = [
            ("space", "tectonic_divergence", [[-22.7, 63.9], [-20.5, 64.5], [-18.2, 65.1]], [{"iso_a3": "AAA", "reveal_shot": "SHOT_01", "label_lon": -20.5, "label_lat": 64.8}]),
            ("space", "equal_area_comparison", [[-42.0, 72.0], [10.0, 48.0], [133.8, -25.2]], [{"iso_a3": "BBB", "reveal_shot": "SHOT_01", "label_lon": -42.0, "label_lat": 72.0}, {"iso_a3": "CCC", "reveal_shot": "SHOT_02", "label_lon": 133.8, "label_lat": -25.2}]),
            ("aviation", "scientific_flow_field", [[139.7, 35.7], [170.0, 77.0], [20.0, 74.0], [-0.1, 51.5]], [{"iso_a3": "DDD", "reveal_shot": "SHOT_01", "label_lon": 138.0, "label_lat": 36.2}]),
            ("maritime", "", [[32.3, 31.2], [32.38, 30.6], [32.55, 29.9]], []),
            ("rail", "", [[139.7, 35.6], [138.4, 34.9], [135.5, 34.7]], []),
            ("subsea", "ocean_depth_profile", [[142.1, 11.3], [142.3, 11.45], [142.5, 11.6]], []),
        ]
        for dom, diag, pts, ctr in cases:
            tl = _make_sample_timeline(domain=dom, diag_type=diag, route_pts=pts, countries=ctr)
            plan = compile_generalized_entity3d_plan(tl, {"name": "vebay_v23_3d", "enable_3d_entities": True})
            self.assertEqual(plan.get("camera_director_version"), CAMERA_DIRECTOR_VERSION)
            cam_plan = plan.get("camera_plan") or []
            self.assertEqual(len(cam_plan), 4)
            summary = validate_compiled_camera_plan(cam_plan, tl["total_frames"] / tl["fps"])
            self.assertTrue(summary["valid"], f"{dom}/{diag}: {summary['errors']}")
            self.assertGreaterEqual(summary["camera_rig_diversity"], 4)
            self.assertGreaterEqual(summary["shot_scale_diversity"], 3)
            self.assertLessEqual(summary["top_down_duration_ratio"], 0.45)

    def test_04_qa_20_metrics_pass_on_valid_plan_and_fail_closed_on_regressions(self) -> None:
        tl = _make_sample_timeline(domain="aviation", diag_type="scientific_flow_field")
        plan = compile_generalized_entity3d_plan(tl, {"name": "vebay_v23_3d", "enable_3d_entities": True})
        frames = _simulate_telemetry_from_plan(plan, hero_frac=0.23)

        good = evaluate_episode_camera_qa(telemetry_frames=frames, fps=30.0, camera_plan=plan, scene_metrics={"guardrail_flags": []})
        self.assertTrue(good["passed"], good["failures"])
        self.assertTrue(set(REQUIRED_METRIC_KEYS).issubset(set(good["metrics"].keys())))

        # Negative 1: top-down static streak fails
        bad_static = copy.deepcopy(frames)
        for fr in bad_static:
            fr.update({"rig": "nadir_evidence", "shot_scale": "wide", "pitch_deg": -78.0, "heading_deg": 0.0, "range_m": 4000000.0, "foreground_parallax": False, "is_camera_cut": False})
        res_static = evaluate_episode_camera_qa(telemetry_frames=bad_static, fps=30.0)
        self.assertFalse(res_static["passed"])
        self.assertGreater(res_static["metrics"]["same_composition_streak_seconds"], 2.8)

        # Negative 2: tiny hero coverage fails (< 0.12)
        tiny_hero = _simulate_telemetry_from_plan(plan, hero_frac=0.05)
        res_tiny = evaluate_episode_camera_qa(telemetry_frames=tiny_hero, fps=30.0)
        self.assertFalse(res_tiny["passed"])
        self.assertFalse(res_tiny["metrics"]["hero_entity_visibility"])

        # Negative 3: terrain collision & model intersection fail closed
        coll_frames = copy.deepcopy(frames)
        coll_frames[25]["terrain_collision"] = True
        coll_frames[26]["model_camera_intersection"] = True
        res_coll = evaluate_episode_camera_qa(telemetry_frames=coll_frames, fps=30.0)
        self.assertFalse(res_coll["passed"])
        self.assertEqual(res_coll["metrics"]["terrain_collision"], 1)
        self.assertEqual(res_coll["metrics"]["model_camera_intersection"], 1)

        # Negative 4: guardrail passive_streak_body / long_shot_no_internal_beat / focal_clutter fail
        res_flags = evaluate_episode_camera_qa(
            telemetry_frames=frames, fps=30.0,
            scene_metrics={"guardrail_flags": [{"code": "passive_streak_body"}, {"code": "focal_clutter"}]},
        )
        self.assertFalse(res_flags["passed"])
        self.assertEqual(res_flags["metrics"]["passive_streak_body"], 1)
        self.assertEqual(res_flags["metrics"]["focal_clutter"], 1)

    def test_05_js_runtime_syntax_checks(self) -> None:
        node = shutil.which("node")
        if node:
            for js_name in ("cinematic_camera_runtime.js", "cinematic_camera.js", "entity3d_runtime.js", "lighting_atmosphere.js", "runtime.js"):
                proc = subprocess.run(
                    [node, "--check", str(ROOT / "engine" / "cinematic_earth_web" / js_name)],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(proc.returncode, 0, f"{js_name}: {proc.stderr}")

    def test_06_v23_technical_contracts_containment_escape_and_stems(self) -> None:
        import json
        import tempfile
        import wave
        from PIL import Image
        from engine.editorial_overlays_v18 import equal_area_comparison, tectonic_divergence
        from engine.entity_3d.generalized_3d_director import polish_generalized_3d_timeline

        # T001: runtime.js must recognize config.entity3d?.camera_plan and clamp round flag badges in cyan safe zone
        runtime_src = (ROOT / "engine" / "cinematic_earth_web" / "runtime.js").read_text(encoding="utf-8")
        self.assertIn("config.entity3d?.camera_plan", runtime_src)
        self.assertIn("fitBadgeInSafeZone", runtime_src)
        renderer_src = (ROOT / "engine" / "cinematic_earth_renderer.py").read_text(encoding="utf-8")
        self.assertIn('out_cfg["entity3d"] = entity3d_plan', renderer_src)

        # T002: validate_compiled_camera_plan must fail closed on unjustified holds > 2.8s
        tl = _make_sample_timeline(
            domain="space",
            diag_type="tectonic_divergence",
            countries=[{"name": "Iceland", "iso_a3": "ISL", "center": [-19.0, 64.9]}],
            route_pts=[[-27.6, 62.6], [-20.0, 64.5], [-12.5, 66.4]],
        )
        total_s = tl["total_frames"] / tl["fps"]
        plan = compile_generalized_entity3d_plan(tl, {"name": "varykhampha", "fps": 30, "enable_3d_entities": True})
        summary = validate_compiled_camera_plan(plan["camera_plan"], total_s)
        self.assertTrue(summary["valid"], f"baseline orbital_tectonic plan invalid: {summary['errors']}")
        # Verify orbital_tectonic hook opens immediately on geo (sliced landmass + fault) then cuts to 3D hero satellite
        hook_beats = plan["camera_plan"][0]["camera_beats"]
        self.assertEqual(hook_beats[0]["target_mode"], "geo")
        self.assertEqual(hook_beats[0]["rig"], "low_oblique_reveal")
        self.assertEqual(hook_beats[1]["target_mode"], "hero_entity")
        self.assertEqual(hook_beats[1]["transition_in"], "map_to_model_match_cut")

        bad_plan = copy.deepcopy(plan)
        bad_beat = bad_plan["camera_plan"][1]["camera_beats"][0]
        bad_beat["is_justified_evidence_hold"] = False
        bad_beat["end_s"] = round(float(bad_beat["start_s"]) + 3.25, 4)
        summary_bad = validate_compiled_camera_plan(bad_plan["camera_plan"], total_s)
        self.assertFalse(summary_bad["valid"])
        self.assertTrue(any("unjustified hold" in e for e in summary_bad["errors"]), f"expected unjustified hold error, got: {summary_bad['errors']}")

        # T003: equal_area_comparison rejects traversal and absolute boundary_dataset paths
        canvas = Image.new("RGBA", (540, 960), (0, 0, 0, 0))
        with tempfile.TemporaryDirectory() as td:
            ep_dir = Path(td)
            for unsafe in ("../../outside.geojson", "../secret.geojson", str(ROOT / "README.md")):
                with self.assertRaises(ValueError, msg=f"Should reject {unsafe}"):
                    equal_area_comparison(canvas, ep_dir, {"boundary_dataset": unsafe}, 0.5, 1.0)

        # T004: entity3d_runtime.js escapes cutaway_card fields before innerHTML interpolation
        ent_src = (ROOT / "engine" / "cinematic_earth_web" / "entity3d_runtime.js").read_text(encoding="utf-8")
        self.assertIn("const escHtml =", ent_src)
        for field in ("cw.title", "cw.ship_note", "cw.left_label", "cw.right_label", "cw.mid_label"):
            self.assertIn(f"escHtml({field}", ent_src)
            self.assertNotIn(f"${{{field} ", ent_src)

        # Tectonic cross-section renders split plates across anticipation/split/settle and polish aligns SFX onsets
        for tv in (0.08, 0.50, 0.90):
            frame_im = Image.new("RGBA", (540, 960), (0, 0, 0, 0))
            tectonic_divergence(frame_im, {"y": 0.30}, tv, 1.0)
            self.assertGreater(frame_im.getbbox()[2], 100)
        tl_sfx = copy.deepcopy(tl)
        tl_sfx["audio"] = {"sfx_events": [
            {"shot_id": "SHOT_01", "cue": "bass_drop", "at_seconds": 0.02, "event_type": "hook_open", "role": "foreground_accent"},
            {"shot_id": "SHOT_02", "cue": "whoosh", "at_seconds": 3.85, "event_type": "transition", "role": "transition"},
            {"shot_id": "SHOT_03", "cue": "pop", "at_seconds": 9.95, "event_type": "badge_reveal", "role": "foreground_accent"},
            {"shot_id": "SHOT_04", "cue": "riser", "at_seconds": 16.0, "event_type": "pre_climax_riser", "role": "transition"},
        ]}
        polish_generalized_3d_timeline(tl_sfx, {"name": "varykhampha", "sfx": {"min_sfx_gap_seconds": 1.0, "boundary_gap_seconds": 0.5, "max_total_sfx": 10}})
        ev_by_shot = {e["shot_id"]: e for e in tl_sfx["audio"]["sfx_events"]}
        self.assertGreater(ev_by_shot["SHOT_01"]["at_seconds"], 0.5)
        self.assertAlmostEqual(ev_by_shot["SHOT_02"]["at_seconds"], 3.6, places=2)
        self.assertAlmostEqual(ev_by_shot["SHOT_03"]["at_seconds"], round(8.4 + 0.24 * 4.6, 3), places=2)

        # T004b: validate_timeline_geospatial_policy rejects missing imagery provenance without verified NASA SHA-256
        from engine.entity_3d.generalized_3d_director import validate_timeline_geospatial_policy
        with self.assertRaises(ValueError):
            validate_timeline_geospatial_policy({"scene": {"map_layer": {"imagery": {}}}}, {})

        # Episode audio stems fail-closed verification across staged candidate & viral episodes
        stem_dirs = []
        for pat in ("EP_LAB_01_*", "EP_LAB_06_*", "EP_LAB_09_*"):
            matches = sorted((ROOT / "episodes").glob(pat))
            self.assertEqual(len(matches), 1, f"Expected single episode dir for {pat}, got {matches}")
            stem_dirs.append(matches[0])
        for pat in ("EP_VIRAL_TIBET_*", "EP_V0*"):
            for m_ep in sorted((ROOT / "episodes").glob(pat)):
                if (m_ep / "audio" / "stems" / "MASTER.wav").is_file() and (m_ep / "audio" / "timeline_lock.json").is_file():
                    stem_dirs.append(m_ep)
        for ep_stem_dir in stem_dirs:
            stems_dir = ep_stem_dir / "audio" / "stems"
            self.assertTrue(stems_dir.is_dir(), f"Missing stems directory {stems_dir}")
            stem_durs = {}
            for wav_name in ("VO.wav", "SFX.wav", "AMBIENCE.wav", "MASTER.wav"):
                wp = stems_dir / wav_name
                self.assertTrue(wp.exists(), f"Missing stem {wp}")
                with wave.open(str(wp), "rb") as wf:
                    self.assertGreater(wf.getnframes(), 1000)
                    self.assertGreaterEqual(wf.getframerate(), 22050)
                    stem_durs[wav_name] = wf.getnframes() / float(wf.getframerate())
            self.assertLessEqual(abs(stem_durs["VO.wav"] - stem_durs["MASTER.wav"]), 0.10, ep_stem_dir.name)
            stems_rep = ep_stem_dir / "reports" / "audio_stems_report.json"
            self.assertTrue(stems_rep.is_file(), f"Missing audio_stems_report.json in {ep_stem_dir.name}")
            s_data = json.loads(stems_rep.read_text(encoding="utf-8"))
            self.assertIn("integrated_lufs", s_data)
            self.assertIn("true_peak_dbtp", s_data)
            self.assertGreaterEqual(float(s_data["integrated_lufs"]), -18.0)
            self.assertLessEqual(float(s_data["integrated_lufs"]), -10.0)
            self.assertLessEqual(float(s_data["true_peak_dbtp"]), -1.0)

    def test_07_deterministic_generalized_camera_milestone_hashes(self) -> None:
        import json
        import os
        import tempfile
        import numpy as np
        from PIL import Image

        cfg_src = next(iter(sorted((ROOT / "episodes").glob("EP_LAB_06*/reports/cinematic_earth_runtime.json"))), None)
        if cfg_src is None:
            cfg_src = next(iter(sorted((ROOT / "episodes").glob("EP_LAB_*/reports/cinematic_earth_runtime.json"))), None)
        if cfg_src is None:
            self.skipTest("No staged EP_LAB runtime config found")

        cfg = json.loads(cfg_src.read_text(encoding="utf-8"))
        total_frames = int(cfg["total_frames"])
        milestones = sorted({0, max(1, total_frames // 5), max(2, total_frames // 2), max(3, total_frames - 5)})
        idx_arg = ",".join(str(i) for i in milestones)
        env = dict(os.environ, VEBAY_EARTH_WORKERS="1")

        arrays_by_run: list[dict[int, np.ndarray]] = []
        for _ in range(2):
            with tempfile.TemporaryDirectory() as tmp_dir:
                tmp = Path(tmp_dir).resolve()
                cfg_path = tmp / "cinematic_earth_runtime.json"
                frames_dir = tmp / "frames"
                cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
                proc = subprocess.run(
                    [
                        "node",
                        str(ROOT / "scripts" / "render_cinematic_earth.mjs"),
                        "--config",
                        str(cfg_path),
                        "--frames",
                        str(frames_dir),
                        "--frame-indices",
                        idx_arg,
                    ],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=240,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr + "\n" + proc.stdout)
                run_arrays: dict[int, np.ndarray] = {}
                for f_idx in milestones:
                    png_p = frames_dir / f"frame_{f_idx:04d}.png"
                    self.assertTrue(png_p.is_file(), f"missing rendered frame {png_p}")
                    with Image.open(png_p) as im:
                        arr = np.asarray(im.convert("RGB"), dtype=np.int16)
                    self.assertGreater(float(arr.mean()), 5.0, f"Blank frame {f_idx}")
                    self.assertGreater(float(arr.std()), 8.0, f"Flat frame {f_idx}")
                    run_arrays[f_idx] = arr
                arrays_by_run.append(run_arrays)

        for f_idx in milestones:
            diff = np.abs(arrays_by_run[0][f_idx] - arrays_by_run[1][f_idx])
            self.assertLessEqual(float(diff.mean()), 0.005, f"Frame {f_idx} mean_abs_diff={diff.mean()}")
            self.assertLessEqual(float((diff > 0).mean()), 0.002, f"Frame {f_idx} nonzero_frac={(diff > 0).mean()}")
            self.assertLessEqual(int(diff.max()), 6, f"Frame {f_idx} max_abs_diff={diff.max()}")

    def test_08_long_hook_with_cam_focus_and_unscheduled_shot01_splits_cleanly(self) -> None:
        shots_cfg = [
            ("SHOT_01", 0.0, 6.2, "Nhìn toàn cảnh địa cầu và vùng đất lịch sử!"),
            ("SHOT_02", 6.2, 13.5, "Thứ nhất, thực thể 3D bắt đầu xuất hiện từ trên cao."),
            ("SHOT_03", 13.5, 20.5, "Góc theo dõi song song tuyến di chuyển chính."),
            ("SHOT_04", 20.5, 26.5, "Tổng kết toàn cảnh rực sáng cả vùng."),
        ]
        for dom in ("aviation", "space"):
            tl = _make_sample_timeline(
                domain=dom,
                shots_cfg=shots_cfg,
                countries=[{"name": "Vietnam", "iso_a3": "VNM", "center": [105.2, 22.0]}],
                route_pts=[[103.8, 1.4], [109.0, 14.5], [116.0, 22.0]],
            )
            tl["shots"][0]["editorial"] = {
                "camera_focus": {"lon": 109.5, "lat": 16.0, "range_m": 3200000.0, "heading_deg": 0.0, "pitch_deg": -62.0}
            }
            tl["scene"]["entity_3d_schedule"] = [
                {
                    "entity_id": f"{dom.upper()}_DELAYED_01",
                    "domain": dom,
                    "shot_ids": ["SHOT_02", "SHOT_03"],
                    "corridor_points": [[103.8, 1.4], [109.0, 14.5], [116.0, 22.0]],
                    "alt_m": 22000.0 if dom == "aviation" else 260000.0,
                    "speed_mps": 250.0 if dom == "aviation" else 7600.0,
                }
            ]
            total_s = tl["total_frames"] / tl["fps"]
            plan = compile_generalized_entity3d_plan(tl, {"name": "vebay_v23_3d", "fps": 30, "enable_3d_entities": True})
            summary = validate_compiled_camera_plan(plan["camera_plan"], total_s)
            self.assertTrue(summary["valid"], f"{dom}: {summary['errors']}")
            hook_beats = plan["camera_plan"][0]["camera_beats"]
            self.assertEqual(hook_beats[0]["beat_id"], "B1_MACRO_HOOK_OPEN")
            self.assertGreaterEqual(float(hook_beats[0]["range_m"]), 2_500_000.0)
            self.assertTrue(
                all((float(b["end_s"]) - float(b["start_s"])) <= 2.35 for b in hook_beats),
                f"{dom} hook beats exceed 2.35s: {[(b['beat_id'], b['start_s'], b['end_s']) for b in hook_beats]}",
            )

    def test_09_anti_replay_gate_rejects_duplicate_geo_and_hero_shots(self) -> None:
        tl = _make_sample_timeline(
            domain="aviation",
            shots_cfg=[
                ("SHOT_01", 0.0, 5.5, "Khám phá tuyến bay Bắc bán cầu qua ba góc quay khác nhau."),
                ("SHOT_02", 5.5, 11.0, "Góc 3D đầu tiên tiếp cận từ mũi phía trước."),
                ("SHOT_03", 11.0, 16.5, "Góc 3D thứ hai bám đuôi dọc theo hành lang bay."),
                ("SHOT_04", 16.5, 22.0, "Tổng kết toàn tuyến rộng lớn phía trên châu lục."),
            ],
            countries=[{"name": "Vietnam", "iso_a3": "VNM", "center": [105.2, 22.0]}],
            route_pts=[[103.8, 1.4], [109.0, 14.5], [116.0, 22.0]],
        )
        tl["scene"]["entity_3d_schedule"] = [
            {
                "entity_id": "JET_DIVERSE_01",
                "domain": "aviation",
                "shot_ids": ["SHOT_02", "SHOT_03"],
                "corridor_points": [[103.8, 1.4], [109.0, 14.5], [116.0, 22.0]],
                "alt_m": 22000.0,
                "speed_mps": 250.0,
            }
        ]
        tl["shots"][0]["editorial"] = {
            "camera_focus": {"lon": 108.0, "lat": 14.0, "range_m": 4_200_000.0, "heading_deg": -20.0, "pitch_deg": -58.0}
        }
        tl["shots"][3]["editorial"] = {
            "camera_focus": {"lon": 122.0, "lat": 24.0, "range_m": 6_400_000.0, "heading_deg": 24.0, "pitch_deg": -66.0, "allow_nadir": True}
        }
        total_s = tl["total_frames"] / tl["fps"]
        plan = compile_generalized_entity3d_plan(tl, {"name": "vebay_v23_3d", "fps": 30, "enable_3d_entities": True})
        summary = validate_compiled_camera_plan(plan["camera_plan"], total_s)
        self.assertTrue(summary["valid"], f"Diverse 3D plan failed: {summary['errors']}")
        self.assertEqual(summary["shot_replay_violations"], 0)

        # Negative 1: cloning SHOT_02's hero_entity angle/pitch/range onto SHOT_03 fails closed
        bad_hero_plan = copy.deepcopy(plan["camera_plan"])
        src_b1 = bad_hero_plan[1]["camera_beats"][1]
        for bt in bad_hero_plan[2]["camera_beats"]:
            if bt.get("phase_role") == "accent":
                bt.update({
                    "rig": src_b1["rig"],
                    "azimuth_offset_deg": src_b1["azimuth_offset_deg"],
                    "pitch_deg": src_b1["pitch_deg"],
                    "range_m": src_b1["range_m"],
                    "end_azimuth_offset_deg": src_b1.get("end_azimuth_offset_deg", src_b1["azimuth_offset_deg"]),
                    "end_pitch_deg": src_b1.get("end_pitch_deg", src_b1["pitch_deg"]),
                    "end_range_m": src_b1.get("end_range_m", src_b1["range_m"]),
                })
        bad_hero_res = validate_compiled_camera_plan(bad_hero_plan, total_s)
        self.assertFalse(bad_hero_res["valid"])
        self.assertGreater(bad_hero_res["shot_replay_violations"], 0)

        # Negative 2: duplicate geo telemetry shots fail closed in cinematic_camera_qa
        frames = _simulate_telemetry_from_plan(plan, hero_frac=0.22)
        dup_frames = copy.deepcopy(frames)
        shot01_mid = next(f for f in dup_frames if f["shot"] == "SHOT_01")
        for f in dup_frames:
            if f["shot"] in ("SHOT_01", "SHOT_04"):
                f.update({
                    "target_mode": "geo",
                    "lon": 108.0,
                    "lat": 14.0,
                    "heading_deg": shot01_mid["heading_deg"],
                    "pitch_deg": shot01_mid["pitch_deg"],
                    "range_m": shot01_mid["range_m"],
                })
        res_dup = evaluate_episode_camera_qa(telemetry_frames=dup_frames, fps=30.0, camera_plan=plan, scene_metrics={"guardrail_flags": []})
        self.assertFalse(res_dup["passed"])
        self.assertGreater(res_dup["metrics"]["shot_replay_violations"], 0)

    def test_10_intra_shot_monotonic_continuity_and_multipoint_replay_gate(self) -> None:
        tl = _make_sample_timeline(
            domain="car",
            shots_cfg=[
                ("SHOT_01", 0.0, 5.5, "Xe ô tô tăng tốc qua dải bờ biển dài với góc quay liên tục."),
                ("SHOT_02", 5.5, 11.0, "Góc toàn cảnh vùng bán đảo với ánh sáng rõ nét."),
                ("SHOT_03", 11.0, 16.5, "Góc đối diện về phía nam cùng dải bờ biển khác biệt."),
                ("SHOT_04", 16.5, 22.0, "Tổng kết toàn vùng mở rộng dần lên cao."),
            ],
            countries=[{"name": "United States", "iso_a3": "USA", "center": [-81.5, 27.6]}],
            route_pts=[[-80.132, 25.768], [-80.125, 25.800], [-80.120, 25.830]],
        )
        tl["scene"]["entity_3d_schedule"] = [
            {
                "entity_id": "CAR_TEST_01",
                "domain": "car",
                "shot_ids": ["SHOT_01"],
                "corridor_points": [[-80.132, 25.768], [-80.125, 25.800], [-80.120, 25.830]],
                "alt_m": 8.0,
                "speed_mps": 28.0,
            }
        ]
        tl["shots"][1]["editorial"] = {
            "camera_focus": {"lon": -83.2, "lat": 26.8, "end_lon": -81.6, "end_lat": 28.0, "range_m": 2_650_000.0, "end_range_m": 2_150_000.0, "heading_deg": 26.0, "end_heading_deg": 46.0, "pitch_deg": -54.0, "end_pitch_deg": -40.0}
        }
        tl["shots"][2]["editorial"] = {
            "camera_focus": {"lon": -80.4, "lat": 25.0, "end_lon": -81.8, "end_lat": 24.5, "range_m": 1_620_000.0, "end_range_m": 1_460_000.0, "heading_deg": -116.0, "end_heading_deg": -142.0, "pitch_deg": -67.0, "end_pitch_deg": -46.0, "allow_nadir": True}
        }
        tl["shots"][3]["editorial"] = {
            "camera_focus": {"start_lon": -81.8, "start_lat": 28.8, "start_range_m": 3_450_000.0, "start_heading_deg": 158.0, "start_pitch_deg": -42.0, "end_lon": -81.0, "end_lat": 26.8, "end_range_m": 5_100_000.0, "end_heading_deg": 176.0, "end_pitch_deg": -60.0}
        }
        total_s = tl["total_frames"] / tl["fps"]
        plan = compile_generalized_entity3d_plan(tl, {"name": "vebay_v23_3d", "fps": 30, "enable_3d_entities": True})
        summary = validate_compiled_camera_plan(plan["camera_plan"], total_s)
        self.assertTrue(summary["valid"], summary["errors"])

        # Assert zero intra-shot hard cuts on continuous same-target keyframes
        kfs = list(plan.get("camera_keyframes") or [])
        for a, b in zip(kfs, kfs[1:]):
            if a.get("shot_id") == b.get("shot_id") and a.get("target_mode") == b.get("target_mode") and a.get("rig") != "nadir_evidence" and b.get("rig") != "nadir_evidence":
                self.assertFalse(bool(b.get("is_camera_cut")) and "_START" in str(b.get("beat_id")), f"Unexpected intra-shot cut at {b.get('beat_id')}")

        # Negative: end of SHOT_02 (80%) overlapping start of SHOT_04 (20%) must fail multi-point anti-replay gate even when midpoints differ
        bad_mp = copy.deepcopy(plan["camera_plan"])
        src_b = bad_mp[1]["camera_beats"][-1]
        bad_mp[3]["camera_beats"][0].update({
            "lon": src_b["lon"],
            "lat": src_b["lat"],
            "range_m": src_b["range_m"],
            "heading_deg": src_b["heading_deg"],
            "pitch_deg": src_b["pitch_deg"],
            "end_lon": src_b.get("end_lon", src_b["lon"]),
            "end_lat": src_b.get("end_lat", src_b["lat"]),
            "end_range_m": src_b.get("end_range_m", src_b["range_m"]),
            "end_heading_deg": src_b.get("end_heading_deg", src_b["heading_deg"]),
            "end_pitch_deg": src_b.get("end_pitch_deg", src_b["pitch_deg"]),
        })
        res_bad = validate_compiled_camera_plan(bad_mp, total_s)
        self.assertFalse(res_bad["valid"])
        self.assertGreater(res_bad["shot_replay_violations"], 0)


if __name__ == "__main__":
    unittest.main()
