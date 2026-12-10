"""Comprehensive sandboxed acceptance suite (tests 2..17) for the Malacca 3D vertical slice."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from build_episode import apply_preset_to_timeline, lock_timeline_to_spoken_wav, parse_script
from engine.cinematic_earth_renderer import build_runtime_config
from engine.editorial_overlays_v18 import documentary_photo_callout
from engine.editorial_policy import list_presets, load_preset
from engine.entity_3d.camera_choreographer import (
    compile_malacca_entity3d_plan,
    schedule_preset_compliant_sfx,
)
from engine.entity_3d.entity_director import (
    VERIFIED_HEADING_OFFSET_DEG,
    select_lod_tier,
    wake_geometry_for_speed,
)
from engine.entity_3d.license_policy import (
    LicensePolicyEngine,
    LicensePolicyError,
    load_approved_registry,
)
from engine.geographic_integrity import audit_geographic_integrity
from engine.production_pipeline import _normalize_delivery_audio, prepare_satellite_imagery
from tools.artifact_qa_gate import _verify_provenance_dir
from tools.build_audit_3d_evidence import build_audit_3d_pack
from tools.stage_malacca_3d_slice import (
    DEFAULT_SOURCE,
    SLICE_CHANGED_FILES,
    build_source_closure_manifest,
    stage_malacca_3d_slice,
    verify_source_closure_manifest,
)
from tools.validate_3d_assets import parse_glb, validate_glb


class TestV23Malacca3DSlice(unittest.TestCase):
    """Covers tests 2..17 of Malacca V23 3D vertical slice on an isolated temp copy."""

    _occlusion_report: dict | None = None
    _tmp_root: tempfile.TemporaryDirectory[str] | None = None

    @classmethod
    def setUpClass(cls) -> None:
        cls.live_ep_dir = ROOT / "episodes" / "EP_V23_SLICE_MALACCA_3D"
        if not (cls.live_ep_dir / "assets" / "3d" / "vebay_container_ship_generic_400m.glb").is_file():
            stage_malacca_3d_slice()
        cls._tmp_root = tempfile.TemporaryDirectory()
        cls.ep_dir = Path(cls._tmp_root.name) / "EP_V23_SLICE_MALACCA_3D"
        shutil.copytree(
            cls.live_ep_dir,
            cls.ep_dir,
            ignore=shutil.ignore_patterns("renders", "__pycache__"),
        )
        proc = subprocess.run(
            ["node", str(ROOT / "scripts" / "verify_cesium_3d_occlusion_and_errors.mjs")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=90,
        )
        cls._occlusion_proc = proc
        if proc.stdout.strip():
            cls._occlusion_report = json.loads(proc.stdout)

    @classmethod
    def tearDownClass(cls) -> None:
        if cls._tmp_root is not None:
            cls._tmp_root.cleanup()

    def _prepare_sandbox_imagery(self, tl: dict) -> None:
        from engine import satellite_imagery as _sat_mod

        repo_cache = ROOT / "cache" / "satellite_tiles"
        orig_rb = _sat_mod.readiness_barrier

        def _rb(selected, tile_union, cache_root, *, final=False):
            return orig_rb(selected, tile_union, repo_cache if repo_cache.is_dir() else cache_root, final=final)

        with patch.object(_sat_mod, "readiness_barrier", side_effect=_rb):
            prepare_satellite_imagery(self.ep_dir, tl, final=False)
        rt = tl.get("scene", {}).get("map_layer", {}).get("imagery_runtime")
        if isinstance(rt, dict) and repo_cache.is_dir():
            rt["cache_root"] = str(repo_cache)

    def test_02_missing_and_corrupt_glb_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            missing = tmp / "does_not_exist.glb"
            with self.assertRaises(FileNotFoundError):
                parse_glb(missing)

            corrupt = tmp / "corrupt.glb"
            corrupt.write_bytes(b"BADHEADER_NOT_GLB_DATA_123456")
            with self.assertRaises(ValueError):
                parse_glb(corrupt)

        tl = lock_timeline_to_spoken_wav(self.ep_dir, parse_script(self.ep_dir))
        audit_geographic_integrity(self.ep_dir, tl)
        self._prepare_sandbox_imagery(tl)
        tl = apply_preset_to_timeline(tl, load_preset("vebay_v23_3d"), self.ep_dir)
        tl_bad = copy.deepcopy(tl)
        tl_bad["entity3d_plan"]["entities"][0]["model_url"] = "/episode/assets/3d/missing_model.glb"
        with self.assertRaises(FileNotFoundError):
            build_runtime_config(self.ep_dir, tl_bad)

        self.assertEqual(self._occlusion_proc.returncode, 0, self._occlusion_proc.stderr)
        assert self._occlusion_report is not None
        self.assertIn("Missing 3D GLB asset", self._occlusion_report["missing_glb_error"])
        self.assertIn("Invalid GLB header magic", self._occlusion_report["corrupt_glb_error"])

    def test_03_scale_axis_and_waterline_pivot(self) -> None:
        hero_glb = ROOT / "assets" / "3d" / "models" / "vebay_container_ship_generic_400m.glb"
        low_glb = ROOT / "assets" / "3d" / "models" / "vebay_container_ship_generic_lod_low.glb"
        hero_rep = validate_glb(
            hero_glb,
            expected_dims_m=(59.0, 400.0, 60.0),
            expected_z_min_m=-6.0,
            max_triangles=5000,
            run_blender_reimport=True,
        )
        low_rep = validate_glb(
            low_glb,
            expected_dims_m=(59.0, 400.0, 58.0),
            expected_z_min_m=-6.0,
            max_triangles=1000,
            run_blender_reimport=False,
        )
        self.assertTrue(hero_rep["valid"], hero_rep["errors"])
        self.assertTrue(low_rep["valid"], low_rep["errors"])
        self.assertEqual(VERIFIED_HEADING_OFFSET_DEG, 90.0)
        self.assertEqual(hero_rep["binary"]["missing_uris"], [])

    def test_04_wgs84_sea_level_clamping(self) -> None:
        tl = lock_timeline_to_spoken_wav(self.ep_dir, parse_script(self.ep_dir))
        plan = compile_malacca_entity3d_plan(tl, load_preset("vebay_v23_3d"), episode_id="EP_V23_SLICE_MALACCA_3D")
        self.assertGreaterEqual(len(plan.entities), 1)
        for ent in plan.entities:
            self.assertEqual(ent.waterline_alt_m, 0.0)
            self.assertEqual(ent.waterline_offset_m, 0.0)
            for st in ent.key_states:
                self.assertEqual(float(st["alt_m"]), 0.0)

        self.assertEqual(self._occlusion_proc.returncode, 0, self._occlusion_proc.stderr)
        assert self._occlusion_report is not None
        wl = self._occlusion_report["waterline_clamp_check"]
        self.assertLess(float(wl["normal_error_m"]), 0.05)
        self.assertGreaterEqual(float(wl["mis_pivoted_error_m"]), 8.0)
        sp = self._occlusion_report["shadow_policy"]
        self.assertTrue(sp["rocket_shadow_hidden"])
        self.assertTrue(sp["maritime_shadow_shown"])

    def test_05_route_spline_heading_velocity_and_banking(self) -> None:
        tl = lock_timeline_to_spoken_wav(self.ep_dir, parse_script(self.ep_dir))
        plan = compile_malacca_entity3d_plan(tl, load_preset("vebay_v23_3d"), episode_id="EP_V23_SLICE_MALACCA_3D")
        hero = next(e for e in plan.entities if e.role == "hero")
        speeds = [float(s["speed_mps"]) for s in hero.key_states]
        rolls = [abs(float(s["roll_deg"])) for s in hero.key_states]
        hdgs = [float(s["heading_deg"]) for s in hero.key_states]
        self.assertLess(min(speeds), 9.0, "ship must decelerate in Phillip Channel bend & choke incident")
        self.assertGreater(max(speeds), 17.0, "ship must reach cruise surge speed")
        self.assertGreater(max(rolls), 0.0)
        self.assertLessEqual(max(rolls), 1.8)
        for a, b in zip(hdgs, hdgs[1:]):
            diff = abs(((b - a + 540.0) % 360.0) - 180.0)
            self.assertLess(diff, 12.0, f"sudden heading snap between states: {a} -> {b}")

    def test_06_lod_switching_and_convoy_cap(self) -> None:
        self.assertEqual(select_lod_tier(920.0, role="hero"), "lod_hero")
        self.assertEqual(select_lod_tier(4500.0, role="hero"), "lod_hero")
        self.assertEqual(select_lod_tier(7900.0, role="hero"), "lod_low")
        self.assertEqual(select_lod_tier(900.0, role="background"), "lod_low")
        tl = lock_timeline_to_spoken_wav(self.ep_dir, parse_script(self.ep_dir))
        plan = compile_malacca_entity3d_plan(tl, load_preset("vebay_v23_3d"), episode_id="EP_V23_SLICE_MALACCA_3D")
        hero_cnt = sum(1 for e in plan.entities if e.role == "hero")
        bg_cnt = sum(1 for e in plan.entities if e.role == "background")
        self.assertEqual(hero_cnt, 1)
        self.assertLessEqual(bg_cnt, 2)

    def test_07_real_webgl_depth_occlusion(self) -> None:
        self.assertEqual(self._occlusion_proc.returncode, 0, self._occlusion_proc.stderr)
        assert self._occlusion_report is not None
        bluff = self._occlusion_report["bluff_occlusion"]
        sub = self._occlusion_report["subsurface_waterline_occlusion"]
        self.assertGreater(bluff["red_pixels_bluff_off"], 200)
        self.assertEqual(bluff["red_pixels_bluff_on"], 0, "opaque 3D coastal bluff must depth-occlude target behind it")
        self.assertGreater(bluff["bluff_green_pixels_on"], 5000)
        self.assertGreater(sub["magenta_pixels_globe_off"], 200)
        self.assertEqual(sub["magenta_pixels_globe_on"], 0, "WGS84 globe depth test must clip submerged hull keel")

    def test_08_velocity_coupled_wake_lifecycle(self) -> None:
        w0 = wake_geometry_for_speed(0.0)
        self.assertEqual(w0, {"length_m": 0.0, "width_m": 0.0, "opacity": 0.0})
        w_slow = wake_geometry_for_speed(5.0)
        w_fast = wake_geometry_for_speed(16.0)
        w_decel = wake_geometry_for_speed(8.0)
        self.assertGreater(w_fast["length_m"], w_slow["length_m"])
        self.assertGreater(w_fast["width_m"], w_slow["width_m"])
        self.assertGreater(w_fast["opacity"], w_slow["opacity"])
        self.assertLess(w_decel["length_m"], w_fast["length_m"])

    def test_09_feature_flag_off_preserves_v22(self) -> None:
        self.assertEqual(list_presets(), ["geoglobe", "mapmath", "varykhampha", "vebay_master"])
        master = load_preset("vebay_master")
        self.assertFalse(bool(master.get("enable_3d_entities", False)))
        baseline_cfg_path = ROOT / "episodes" / "EP_V19_PREVIEW_B_MALACCA" / "reports" / "cinematic_earth_runtime.json"
        baseline_cfg = json.loads(baseline_cfg_path.read_text(encoding="utf-8"))
        self.assertFalse(bool(baseline_cfg.get("enable_3d_entities", False)))
        self.assertNotIn("entity3d", baseline_cfg)

        tl_off = lock_timeline_to_spoken_wav(self.ep_dir, parse_script(self.ep_dir))
        tl_off = apply_preset_to_timeline(tl_off, master, self.ep_dir)
        audit_geographic_integrity(self.ep_dir, tl_off)
        self._prepare_sandbox_imagery(tl_off)
        cfg = build_runtime_config(self.ep_dir, tl_off)
        self.assertFalse(bool(cfg.get("enable_3d_entities", False)))
        self.assertNotIn("entity3d", cfg)
        self.assertEqual(cfg["map"]["routes"], baseline_cfg["map"]["routes"])
        self.assertEqual(cfg["map"]["routes"][0]["marker_kind"], "ship")

    def test_10_provenance_license_and_containment_fail_closed(self) -> None:
        reg = load_approved_registry()
        base_dict = reg["vebay_container_ship_generic_400m"].to_dict()
        policy = LicensePolicyEngine(in_video_attribution=False, root=ROOT)

        for bad_lic in (
            "CC-BY-NC-4.0",
            "CC-BY-ND-4.0",
            "unknown",
            "proprietary",
            "All Rights Reserved",
            "CustomVendorLicense-1.0",
        ):
            sample = copy.deepcopy(base_dict)
            sample["license_id"] = bad_lic
            with self.assertRaises(LicensePolicyError):
                policy.validate_entity_asset(sample, verify_checksum=False)

        pending_asset = copy.deepcopy(base_dict)
        pending_asset["quarantine_status"] = "pending"
        with self.assertRaises(LicensePolicyError):
            policy.validate_entity_asset(pending_asset, verify_checksum=False)

        no_url = copy.deepcopy(base_dict)
        no_url["source_url"] = ""
        with self.assertRaises(LicensePolicyError):
            policy.validate_entity_asset(no_url, verify_checksum=False)

        bad_sha = copy.deepcopy(base_dict)
        bad_sha["checksum_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            policy.validate_entity_asset(bad_sha, verify_checksum=True)

        # T001: Per-LOD SHA-256 metadata required and fail-closed on missing or tampered LOD GLBs
        missing_lod_sha = copy.deepcopy(base_dict)
        missing_lod_sha["lod_checksums_sha256"] = {"hero": base_dict["lod_checksums_sha256"]["hero"]}
        with self.assertRaises(LicensePolicyError):
            policy.validate_entity_asset(missing_lod_sha, verify_checksum=False)

        with tempfile.TemporaryDirectory() as tmp_lod_root:
            lod_root = Path(tmp_lod_root)
            (lod_root / "assets" / "3d" / "models").mkdir(parents=True, exist_ok=True)
            hero_src = ROOT / base_dict["model_rel_path"]
            shutil.copy2(hero_src, lod_root / base_dict["model_rel_path"])
            tmp_policy = LicensePolicyEngine(in_video_attribution=False, root=lod_root)
            with self.assertRaises(FileNotFoundError):
                tmp_policy.validate_entity_asset(base_dict, verify_checksum=True)

            low_dst = lod_root / base_dict["lod_variants"]["low"]
            low_dst.write_bytes(b"TAMPERED_LOW_LOD_GLB_BYTES")
            with self.assertRaises(ValueError):
                tmp_policy.validate_entity_asset(base_dict, verify_checksum=True)

        # T231: stage_malacca_3d_slice refuses out-of-episodes/root/source targets before touching rmtree
        for unsafe_tgt in (
            Path("C:/"),
            ROOT,
            ROOT / "episodes",
            DEFAULT_SOURCE,
            ROOT / "episodes" / ".." / "outside_escape",
        ):
            with patch("tools.stage_malacca_3d_slice.shutil.rmtree", side_effect=AssertionError("rmtree must not run")):
                with self.assertRaises(ValueError):
                    stage_malacca_3d_slice(source_dir=DEFAULT_SOURCE, target_dir=unsafe_tgt, clean_first=True)

        # T238: build_audit_3d_pack rejects path traversal / invalid run_id
        for bad_id in ("../../outside", "bad/id", "../escape", "x"):
            with self.assertRaises(ValueError):
                build_audit_3d_pack(bad_id)

        # T232: LicensePolicyEngine enforces strict root/assets-3d containment for model_rel_path & lod_variants
        abs_win = Path(r"C:\Windows\win.ini") if os.name == "nt" else Path("/etc/hosts")
        if abs_win.is_file():
            abs_sample = copy.deepcopy(base_dict)
            abs_sample["model_rel_path"] = str(abs_win)
            abs_sample["checksum_sha256"] = hashlib.sha256(abs_win.read_bytes()).hexdigest()
            with self.assertRaises(LicensePolicyError):
                policy.validate_entity_asset(abs_sample, verify_checksum=True)
            with self.assertRaises(LicensePolicyError):
                policy.validate_entity_asset(abs_sample, verify_checksum=False)

        for bad_rel in (
            "assets/3d/../../build_episode.py",
            "presets/vebay_master.json",
            "assets/3d/models/../outside.glb",
        ):
            bad_path_sample = copy.deepcopy(base_dict)
            bad_path_sample["model_rel_path"] = bad_rel
            with self.assertRaises(LicensePolicyError):
                policy.validate_entity_asset(bad_path_sample, verify_checksum=False)

            bad_lod_sample = copy.deepcopy(base_dict)
            bad_lod_sample["lod_variants"] = {"low": bad_rel}
            with self.assertRaises(LicensePolicyError):
                policy.validate_entity_asset(bad_lod_sample, verify_checksum=False)

        # T303 / T233 / T002: Source-closure builder & verifier reject unsafe paths BEFORE reading/hashing
        if abs_win.is_file():
            with patch("tools.stage_malacca_3d_slice._sha256_file", side_effect=AssertionError("builder must reject before hashing")):
                with self.assertRaises(ValueError):
                    build_source_closure_manifest([str(abs_win)], root=ROOT)
        with patch("tools.stage_malacca_3d_slice._sha256_file", side_effect=AssertionError("builder must reject before hashing")):
            for bad_builder_input in (
                [],
                ["../outside_escape.py"],
                ["build_episode.py", "build_episode.py"],
                ["tools/does_not_exist_999.py"],
            ):
                with self.assertRaises(ValueError):
                    build_source_closure_manifest(bad_builder_input, root=ROOT)
            with patch("tools.stage_malacca_3d_slice._has_reparse_or_symlink", return_value=True):
                with self.assertRaises(ValueError):
                    build_source_closure_manifest(["build_episode.py"], root=ROOT)

        closure = build_source_closure_manifest(SLICE_CHANGED_FILES, root=ROOT)
        verify_source_closure_manifest(closure, SLICE_CHANGED_FILES, root=ROOT)
        bad_head = copy.deepcopy(closure)
        bad_head["git_head"] = "0" * 40
        with self.assertRaises(ValueError):
            verify_source_closure_manifest(bad_head, SLICE_CHANGED_FILES, root=ROOT)
        bad_changed = copy.deepcopy(closure)
        first_cf = next(iter(bad_changed["changed_files_sha256"]))
        bad_changed["changed_files_sha256"][first_cf]["sha256"] = "f" * 64
        with self.assertRaises(ValueError):
            verify_source_closure_manifest(bad_changed, SLICE_CHANGED_FILES, root=ROOT)
        if closure["external_dirty_runtime_dependencies"]:
            ext_key = next(iter(closure["external_dirty_runtime_dependencies"]))
            omitted = copy.deepcopy(closure)
            del omitted["external_dirty_runtime_dependencies"][ext_key]
            with self.assertRaises(ValueError):
                verify_source_closure_manifest(omitted, SLICE_CHANGED_FILES, root=ROOT)
            tampered = copy.deepcopy(closure)
            tampered["external_dirty_runtime_dependencies"][ext_key]["sha256"] = "0" * 64
            with self.assertRaises(ValueError):
                verify_source_closure_manifest(tampered, SLICE_CHANGED_FILES, root=ROOT)
            stale_ext = copy.deepcopy(closure)
            stale_ext["external_dirty_runtime_dependencies"]["tools/fake_extra_dirty.py"] = {"sha256": "0" * 64, "size_bytes": 12}
            with self.assertRaises(ValueError):
                verify_source_closure_manifest(stale_ext, SLICE_CHANGED_FILES, root=ROOT)

        empty_cf = copy.deepcopy(closure)
        empty_cf["changed_files"] = []
        with self.assertRaises(ValueError):
            verify_source_closure_manifest(empty_cf, SLICE_CHANGED_FILES, root=ROOT)

        dup_cf = copy.deepcopy(closure)
        dup_cf["changed_files"] = list(dup_cf["changed_files"]) + [dup_cf["changed_files"][0]]
        with self.assertRaises(ValueError):
            verify_source_closure_manifest(dup_cf, SLICE_CHANGED_FILES, root=ROOT)

        escape_cf = copy.deepcopy(closure)
        escape_cf["changed_files"] = ["../outside_escape.py"]
        with self.assertRaises(ValueError):
            verify_source_closure_manifest(escape_cf, SLICE_CHANGED_FILES, root=ROOT)

        missing_cf = copy.deepcopy(closure)
        missing_cf["changed_files"] = list(missing_cf["changed_files"]) + ["tools/does_not_exist_999.py"]
        with self.assertRaises(ValueError):
            verify_source_closure_manifest(missing_cf, list(SLICE_CHANGED_FILES) + ["tools/does_not_exist_999.py"], root=ROOT)

        extra_sha = copy.deepcopy(closure)
        extra_sha["changed_files_sha256"]["tools/fake_extra.py"] = {"sha256": "a" * 64, "size_bytes": 10}
        with self.assertRaises(ValueError):
            verify_source_closure_manifest(extra_sha, SLICE_CHANGED_FILES, root=ROOT)

        bad_size = copy.deepcopy(closure)
        bad_size["changed_files_sha256"][first_cf]["size_bytes"] = int(bad_size["changed_files_sha256"][first_cf]["size_bytes"]) + 1
        with self.assertRaises(ValueError):
            verify_source_closure_manifest(bad_size, SLICE_CHANGED_FILES, root=ROOT)

    def test_11_branded_logo_and_quaternius_hero_rejected(self) -> None:
        reg = load_approved_registry()
        base_dict = reg["vebay_container_ship_generic_400m"].to_dict()
        policy = LicensePolicyEngine(in_video_attribution=False, root=ROOT)

        for brand_id in (
            "vebay_passenger_jet_a350",
            "ship_yang_ming_400m",
            "zim_container_vessel",
            "maersk_triple_e",
            "airbus_cargo_freighter",
        ):
            sample = copy.deepcopy(base_dict)
            sample["asset_id"] = brand_id
            with self.assertRaises(LicensePolicyError):
                policy.validate_entity_asset(sample, verify_checksum=False)

        logo_sample = copy.deepcopy(base_dict)
        logo_sample["has_brand_logo"] = True
        with self.assertRaises(LicensePolicyError):
            policy.validate_entity_asset(logo_sample, verify_checksum=False)

        quat_sample = copy.deepcopy(base_dict)
        quat_sample["source_provider"] = "quaternius"
        quat_sample["documentary_fit"] = "low"
        with self.assertRaises(LicensePolicyError):
            policy.validate_entity_asset(quat_sample, intended_role="hero", verify_checksum=False)

    def test_12_visible_attribution_and_audio_terminal_assertion(self) -> None:
        reg = load_approved_registry()
        base_dict = reg["vebay_container_ship_generic_400m"].to_dict()
        policy = LicensePolicyEngine(in_video_attribution=False, root=ROOT)

        for bad_prov, bad_lic in (
            ("sketchfab_cc_by", "CC-BY-4.0"),
            ("wikimedia_cc_by", "CC-BY-SA-4.0"),
            ("openstreetmap", "ODbL"),
            ("cesium_ion", "Cesium ion Terms"),
            ("cesium_world_terrain", "Cesium ion Attribution Required"),
            ("google_photorealistic_3d_tiles", "Google Map Tiles Policy"),
            ("nasa_archive", "NASA 3D PD"),
            ("unverified_geo_vendor", "MIT"),
        ):
            with self.assertRaises(LicensePolicyError):
                policy.validate_geospatial_source({"provider_id": bad_prov, "license_id": bad_lic})

        ccby_asset = copy.deepcopy(base_dict)
        ccby_asset["license_id"] = "CC-BY-4.0"
        ccby_asset["attribution_required_in_video"] = True
        with self.assertRaises(LicensePolicyError):
            policy.validate_entity_asset(ccby_asset, verify_checksum=False)

        cv = Image.new("RGBA", (540, 960), (0, 0, 0, 255))
        with self.assertRaises(PermissionError):
            documentary_photo_callout(
                cv,
                self.ep_dir,
                {
                    "type": "documentary_photo_callout",
                    "path": "assets/flags/sgp.png",
                    "license": "CC BY-SA 4.0",
                    "credit": "Example Author",
                    "in_video_attribution": False,
                },
                0.5,
                1.0,
            )

        tl = lock_timeline_to_spoken_wav(self.ep_dir, parse_script(self.ep_dir))
        tl["scene"]["map_layer"]["imagery"] = {"provider": "cesium_ion", "license_id": "Cesium ion"}
        with self.assertRaises(LicensePolicyError):
            apply_preset_to_timeline(tl, load_preset("vebay_v23_3d"), self.ep_dir)

        # A002: Verify provenance binding passes artifact_qa_gate._verify_provenance_dir cleanly
        dir_3d = self.ep_dir / "assets" / "3d"
        glbs = sorted(dir_3d.glob("*.glb"))
        self.assertEqual(len(glbs), 2)
        self.assertTrue(_verify_provenance_dir(dir_3d, glbs), "assets/3d/provenance.json must satisfy artifact_qa_gate")

        # T235: _normalize_delivery_audio raises RuntimeError when 3 passes fail terminal loudness bounds
        with tempfile.TemporaryDirectory() as tmp_a:
            p_mp4 = Path(tmp_a) / "clip.mp4"
            p_log = Path(tmp_a) / "render.log"
            p_mp4.write_bytes(b"0000")
            p_mp4.with_name("clip.normalized.mp4").write_bytes(b"1111")

            def _fake_run(cmd, **_kwargs):
                for idx in range(3):
                    p_mp4.with_name(f"clip.gain{idx}.mp4").write_bytes(b"2222")
                if "-af" in cmd and "loudnorm=" in cmd[cmd.index("-af") + 1]:
                    payload = json.dumps({
                        "input_i": "-19.40",
                        "input_tp": "-0.30",
                        "input_lra": "5.2",
                        "input_thresh": "-29.0",
                        "target_offset": "0.0",
                    })
                    return subprocess.CompletedProcess(cmd, 0, stdout="", stderr=payload)
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

            with patch("engine.production_pipeline.subprocess.run", side_effect=_fake_run):
                with self.assertRaises(RuntimeError):
                    _normalize_delivery_audio(p_mp4, bitrate="192k", duration=10.0, log=p_log)

    def test_13_deterministic_milestone_frame_hashes(self) -> None:
        preset = load_preset("vebay_v23_3d")
        tl = lock_timeline_to_spoken_wav(self.ep_dir, parse_script(self.ep_dir))
        tl = apply_preset_to_timeline(tl, preset, self.ep_dir)

        ratio = 30.0 / max(1, int(tl["fps"]))
        tl["execution_profile"] = "B_ANIMATIC"
        tl["width"], tl["height"] = 540, 960
        tl.setdefault("scene", {}).setdefault("map_layer", {})["render_size"] = [540, 960]
        tl["fps"] = 30
        cursor = 0
        for s in tl["shots"]:
            s["start_frame"] = cursor
            s["end_frame"] = max(cursor + 2, round(int(s["end_frame"]) * ratio))
            cursor = s["end_frame"]
        tl["total_frames"] = tl["shots"][-1]["end_frame"]
        tl["entity3d_plan"] = compile_malacca_entity3d_plan(
            tl, preset, episode_id="EP_V23_SLICE_MALACCA_3D"
        ).to_dict()

        audit_geographic_integrity(self.ep_dir, tl)
        self._prepare_sandbox_imagery(tl)
        cfg = build_runtime_config(self.ep_dir, tl)

        last_m = max(1, int(tl["total_frames"]) - 5)
        milestones = [0, 95, 150, 260, 380, last_m]
        idx_arg = ",".join(str(i) for i in milestones)
        env = dict(os.environ, VEBAY_EARTH_WORKERS="1")

        import numpy as np

        hashes_by_run: list[dict[int, str]] = []
        arrays_by_run: list[dict[int, np.ndarray]] = []
        for _run_idx in range(2):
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
                run_hashes: dict[int, str] = {}
                run_arrays: dict[int, np.ndarray] = {}
                for f_idx in milestones:
                    png_p = frames_dir / f"frame_{f_idx:04d}.png"
                    self.assertTrue(png_p.is_file(), f"missing rendered frame {png_p}")
                    run_hashes[f_idx] = hashlib.sha256(png_p.read_bytes()).hexdigest()
                    with Image.open(png_p) as im:
                        run_arrays[f_idx] = np.asarray(im.convert("RGB"), dtype=np.int16)
                hashes_by_run.append(run_hashes)
                arrays_by_run.append(run_arrays)

        exact_matches = sum(1 for f_idx in milestones if hashes_by_run[0][f_idx] == hashes_by_run[1][f_idx])
        self.assertGreaterEqual(exact_matches, 4, f"Expected >=4/6 exact SHA-256 matches, got {exact_matches}/6")
        for f_idx in milestones:
            d = np.abs(arrays_by_run[0][f_idx] - arrays_by_run[1][f_idx])
            self.assertLessEqual(int(d.max()), 1, f"Frame {f_idx} max_abs_diff={d.max()}")
            self.assertLessEqual(float(d.mean()), 0.005, f"Frame {f_idx} mean_abs_diff={d.mean()}")

    def test_14_js_html_syntax_build(self) -> None:
        web_dir = ROOT / "engine" / "cinematic_earth_web"
        html_text = (web_dir / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("spatial_transitions.js", html_text)
        srcs = re.findall(r'<script\s+src="/([^"]+)"', html_text)
        self.assertGreaterEqual(len(srcs), 5)
        for src in srcs:
            if src == "cesium/Cesium.js":
                self.assertTrue((ROOT / "node_modules" / "cesium" / "Build" / "Cesium" / "Cesium.js").is_file())
            else:
                self.assertTrue((web_dir / src).is_file(), f"Missing script referenced in index.html: {src}")

        js_files = sorted(web_dir.glob("*.js")) + [
            ROOT / "scripts" / "verify_cesium_glb_roundtrip.mjs",
            ROOT / "scripts" / "verify_cesium_3d_occlusion_and_errors.mjs",
        ]
        for js_path in js_files:
            proc = subprocess.run(["node", "--check", str(js_path)], capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, f"JS syntax failed on {js_path.name}: {proc.stderr}")

    def test_15_multires_hud_and_hero_target_collision(self) -> None:
        node_script = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
vm.runInThisContext(fs.readFileSync(path.resolve('engine/cinematic_earth_web/cinematic_camera.js'), 'utf8'));
vm.runInThisContext(fs.readFileSync(path.resolve('engine/cinematic_earth_web/entity3d_runtime.js'), 'utf8'));

const cam = globalThis.VebayCinematicCamera;
const rt = globalThis.VebayEntity3DRuntime;
const hero = { lon: 103.65, lat: 1.15, heading_deg: 122, scale: 1.0 };
const beat = { fov_deg: 44, hero_screen_target_frac: [0.15, 0.27] };
const rLow = cam.clampRangeToHeroTarget(200, hero, 132, -21, beat);
const rHigh = cam.clampRangeToHeroTarget(6000, hero, 132, -21, beat);
if (!(rLow > 200 && rHigh < 6000 && rLow <= rHigh)) {
  throw new Error(`clampRangeToHeroTarget invalid: rLow=${rLow}, rHigh=${rHigh}`);
}

// T302: evaluatePose must not apply spatial transition twice when default applySpatialTransition callback is passed
const wipePlan = {
  camera_beats: [
    { beat_id: 'B3_WIPE_IN', time_s: 0.0, lon: 103.69, lat: 1.14, target_mode: 'hero_wipe', range_m: 1420, heading_deg: 142, pitch_deg: -22, transition_type: 'entity_pass_wipe' },
    { beat_id: 'B3_WIPE_OUT', time_s: 1.0, lon: 103.75, lat: 1.14, target_mode: 'hero_entity', range_m: 1920, heading_deg: 90, pitch_deg: -26, transition_type: 'entity_pass_wipe' },
  ],
};
const poseNoCb = cam.evaluatePose(wipePlan, 0.5, hero, null);
const poseWithCb = cam.evaluatePose(wipePlan, 0.5, hero, globalThis.VebaySpatialTransitions.applySpatialTransition);
if (JSON.stringify(poseNoCb) !== JSON.stringify(poseWithCb)) {
  throw new Error(`T302 double transition detected: ${JSON.stringify(poseNoCb)} vs ${JSON.stringify(poseWithCb)}`);
}

const results = [];
for (const [w, h] of [[540, 960], [720, 1280], [1080, 1920]]) {
  const s = w / 540.0;
  const heroBox = { minX: w * 0.28, maxX: w * 0.72, minY: h * 0.44, maxY: h * 0.62 };
  const cands = [
    { id: 'cal_width', x: w * 0.88, y: h * 0.36, width: 190 * s, height: 32 * s, priority: 85, minYFrac: 0.28, maxYFrac: 0.45 },
    { id: 'cal_ship', x: w * 0.50, y: h * 0.52, width: 150 * s, height: 30 * s, priority: 80, minYFrac: 0.28, maxYFrac: 0.80 },
    { id: 'shock_artery_east_asia', x: w * 0.96, y: h * 0.55, width: 240 * s, height: 28 * s, priority: 74, minYFrac: 0.27, maxYFrac: 0.70, shiftOffsetsX: [0, -36, 36, -72, 72] },
    { id: 'shock_me', x: w * 0.04, y: h * 0.55, width: 220 * s, height: 28 * s, priority: 72, minYFrac: 0.27, maxYFrac: 0.70, shiftOffsetsX: [0, -36, 36, -72, 72] },
    { id: 'incident_pill', x: w * 0.95, y: h * 0.70, width: 185 * s, height: 32 * s, priority: 95, minYFrac: 0.58, maxYFrac: 0.78 },
    { id: 'conclusion_banner_pill', x: w * 0.50, y: h * 0.745, width: 220 * s, height: 32 * s, priority: 98, minYFrac: 0.69, maxYFrac: 0.785, ignoreHeroExclusion: true, allowHorizontalShift: false },
  ];
  const out = rt.solveHudLayout({ candidates: cands, heroScreenBox: heroBox, widthPx: w, heightPx: h });
  if (out.collisions !== 0) {
    throw new Error(`HUD collision at ${w}x${h}: ${out.collisions}`);
  }
  for (const [cid, pl] of Object.entries(out.placements)) {
    if (!pl.visible) continue;
    if (pl.box.minX < w * 0.12 || pl.box.maxX > w * 0.88 || pl.box.minY < h * 0.15 || pl.box.maxY > h * 0.80) {
      throw new Error(`HUD ${cid} out of strict cyan safe zone at ${w}x${h}: ${JSON.stringify(pl.box)}`);
    }
    if (cid !== 'conclusion_banner_pill' && rt.boxesOverlap(pl.box, heroBox, 2)) {
      throw new Error(`HUD ${cid} overlapped hero at ${w}x${h}`);
    }
  }
  results.push({ width: w, height: h, collisions: out.collisions });
}
// T234 negative & positive test: solveHudLayout must honor custom shiftOffsetsX, sanitize dirty offsets, and enforce maxXFrac
const customX = rt.solveHudLayout({
  candidates: [
    { id: 'blocker', x: 270, y: 480, width: 120, height: 60, priority: 99, allowHorizontalShift: false, shiftOffsetsY: [0] },
    { id: 'mover', x: 270, y: 480, width: 80, height: 40, priority: 50, shiftOffsetsY: [0], shiftOffsetsX: [0, -110] },
    { id: 'dirty_mover', x: 270, y: 360, width: 100, height: 34, priority: 60, shiftOffsetsY: [NaN, 0], shiftOffsetsX: [NaN, Infinity, 'bad', 0] },
    { id: 'shock_right_edge', x: 520, y: 560, width: 210, height: 28, priority: 70, minXFrac: 0.10, maxXFrac: 0.78, minYFrac: 0.27, maxYFrac: 0.67 },
  ],
  widthPx: 540, heightPx: 960,
});
if (!customX.placements.mover.visible || customX.placements.mover.x >= 200) {
  throw new Error(`T234 failed to honor custom shiftOffsetsX: ${JSON.stringify(customX.placements.mover)}`);
}
if (!customX.placements.dirty_mover.visible || !Number.isFinite(customX.placements.dirty_mover.x)) {
  throw new Error(`T234 failed to sanitize dirty shiftOffsetsX: ${JSON.stringify(customX.placements.dirty_mover)}`);
}
if (!customX.placements.shock_right_edge.visible || customX.placements.shock_right_edge.box.maxX > 540 * 0.78 + 0.01) {
  throw new Error(`A002 failed maxXFrac=0.78 containment: ${JSON.stringify(customX.placements.shock_right_edge)}`);
}
// T233 negative & positive test: lighting_atmosphere.evaluateRasterOverzoom geometric predicate (with latDeg & un-capped rangeM)
vm.runInThisContext(fs.readFileSync(path.resolve('engine/cinematic_earth_web/lighting_atmosphere.js'), 'utf8'));
const ozEval = globalThis.VebayLightingAtmosphere.evaluateRasterOverzoom;
const ozBad = ozEval({ rangeM: 18000, latDeg: 1.2, fovDeg: 44, viewportHeightPx: 960, maxNativeZoom: 8, activeRasterAlpha: 0.85, hasCoastalStage: false, showCoast: false });
const ozBadHighAlt = ozEval({ rangeM: 1200000, latDeg: 1.2, fovDeg: 44, viewportHeightPx: 960, maxNativeZoom: 3, activeRasterAlpha: 0.90, hasCoastalStage: false, showCoast: false });
const ozGoodMasked = ozEval({ rangeM: 2500, latDeg: 1.2, fovDeg: 44, viewportHeightPx: 960, maxNativeZoom: 8, activeRasterAlpha: 0.24, hasCoastalStage: true, showCoast: true });
const ozGoodRegional = ozEval({ rangeM: 280000, latDeg: 1.2, fovDeg: 44, viewportHeightPx: 960, maxNativeZoom: 8, activeRasterAlpha: 0.90, hasCoastalStage: false, showCoast: false });
const ozBadCoastalHighAlpha = ozEval({ rangeM: 2500, latDeg: 1.2, fovDeg: 44, viewportHeightPx: 960, maxNativeZoom: 8, activeRasterAlpha: 0.85, hasCoastalStage: true, showCoast: true });
if (!ozBad.effective_raster_overzoom || !ozBadHighAlt.effective_raster_overzoom || !ozBadCoastalHighAlpha.effective_raster_overzoom || ozGoodMasked.effective_raster_overzoom || ozGoodRegional.effective_raster_overzoom) {
  throw new Error(`T233 overzoom predicate invalid: ${JSON.stringify({ ozBad, ozBadHighAlt, ozBadCoastalHighAlpha, ozGoodMasked, ozGoodRegional })}`);
}
// T005: solveHudLayout must reject 0.74W oversized card and fit 0.66W cutaway cleanly in all 3 resolutions
for (const [w, h] of [[540, 960], [720, 1280], [1080, 1920]]) {
  const over = rt.solveHudLayout({ candidates: [{ id: 'cut74', x: w * 0.5, y: h * 0.60, width: Math.round(w * 0.74), height: Math.round(h * 0.25), priority: 100, allowHorizontalShift: false }], widthPx: w, heightPx: h });
  if (over.placements.cut74.visible || over.placements.cut74.box !== null) {
    throw new Error(`T005 failed to reject oversized 0.74W at ${w}x${h}`);
  }
  const cwW = Math.round(w * 0.66), cwH = Math.round(h * 0.245);
  const okCut = rt.solveHudLayout({ candidates: [{ id: 'cut66', x: w * 0.5, y: h * 0.595, width: cwW, height: cwH, priority: 100, minYFrac: 0.46, maxYFrac: 0.745, allowHorizontalShift: false }], widthPx: w, heightPx: h });
  const pl = okCut.placements.cut66;
  if (!pl.visible || Math.abs((pl.box.maxX - pl.box.minX) - cwW) > 0.05 || pl.box.minX < w * 0.145 - 0.05 || pl.box.maxX > w * 0.835 + 0.05 || pl.box.maxY > h * 0.785 + 0.05) {
    throw new Error(`T005 cutaway 0.66W invalid box at ${w}x${h}: ${JSON.stringify(pl)}`);
  }
}
console.log(JSON.stringify({ rLow, rHigh, results, customMoverX: customX.placements.mover.x, shockMaxX: customX.placements.shock_right_edge.box.maxX, ozBad: ozBad.effective_raster_overzoom, ozBadHighAlt: ozBadHighAlt.effective_raster_overzoom }));
"""
        proc = subprocess.run(["node", "-e", node_script], cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr + "\n" + proc.stdout)

    def test_16_rendered_audio_stems_lufs_and_sync(self) -> None:
        import math
        import numpy as np
        import wave

        audio_dir = self.live_ep_dir / "audio"
        stems_dir = audio_dir / "stems"
        lock = json.loads((audio_dir / "timeline_lock.json").read_text(encoding="utf-8"))
        live_tl_path = self.live_ep_dir / "episode_timeline.json"
        self.assertTrue(live_tl_path.is_file(), "live episode_timeline.json missing")
        live_tl = json.loads(live_tl_path.read_text(encoding="utf-8"))
        self.assertEqual(lock["locked_total_frames"], live_tl["total_frames"])
        self.assertGreaterEqual(int(lock["locked_total_frames"]), 480)
        self.assertLessEqual(int(lock["locked_total_frames"]), 600)
        for sh_lock in lock["shots"]:
            expected_locked = max(
                int(sh_lock["authored_frames"]),
                math.ceil((float(sh_lock["voice_seconds"]) + float(lock["tail_padding_seconds"])) * float(live_tl["fps"])),
            )
            self.assertEqual(int(sh_lock["locked_frames"]), expected_locked)
        tl_dur = float(live_tl["total_frames"]) / float(live_tl["fps"])

        for s_id in ("SHOT_01", "SHOT_02", "SHOT_03"):
            self.assertTrue((audio_dir / f"{s_id}.wav").is_file())

        def read_wav_stereo_f32(p: Path) -> tuple[int, np.ndarray]:
            with wave.open(str(p), "rb") as wf:
                sr = wf.getframerate()
                ch = wf.getnchannels()
                sw = wf.getsampwidth()
                self.assertEqual(sr, 48000, f"{p.name} sample rate {sr} != 48000")
                self.assertEqual(ch, 2, f"{p.name} channels {ch} != 2")
                self.assertEqual(sw, 2, f"{p.name} sampwidth {sw} != 2")
                raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
                return sr, raw.reshape(-1, ch)

        stem_arrays: dict[str, np.ndarray] = {}
        for stem_name in ("VO.wav", "SFX.wav", "AMBIENCE.wav", "MASTER.wav"):
            sp = stems_dir / stem_name
            self.assertTrue(sp.is_file(), f"Missing exported stem {sp}")
            sr, arr = read_wav_stereo_f32(sp)
            dur_s = len(arr) / float(sr)
            self.assertLessEqual(abs(dur_s - tl_dur), 0.12, f"{stem_name} dur {dur_s:.3f}s vs timeline {tl_dur:.3f}s")
            stem_arrays[stem_name] = arr

        stems_rep = json.loads((self.live_ep_dir / "reports" / "audio_stems_report.json").read_text(encoding="utf-8"))
        self.assertLessEqual(float(stems_rep["sfx_to_vo_rms_db"]), -6.0)

        # Verify MASTER RMS envelope tracks VO + SFX + AMBIENCE mix cleanly
        n_cmp = min(len(a) for a in stem_arrays.values())
        hop = int(0.05 * 48000)
        n_bins = n_cmp // hop
        mix_sum = (
            stem_arrays["VO.wav"][:n_bins * hop].mean(axis=1)
            + stem_arrays["SFX.wav"][:n_bins * hop].mean(axis=1)
            + stem_arrays["AMBIENCE.wav"][:n_bins * hop].mean(axis=1)
        ).reshape(n_bins, hop)
        master_mono = stem_arrays["MASTER.wav"][:n_bins * hop].mean(axis=1).reshape(n_bins, hop)
        mix_rms = np.sqrt(np.mean(mix_sum ** 2, axis=1) + 1e-12)
        mas_rms = np.sqrt(np.mean(master_mono ** 2, axis=1) + 1e-12)
        corr = float(np.corrcoef(mix_rms, mas_rms)[0, 1])
        self.assertGreaterEqual(corr, 0.85, f"MASTER stem envelope correlation too low: {corr:.3f}")

        # Verify per-shot VO alignment near locked shot boundaries
        vo_mono = stem_arrays["VO.wav"].mean(axis=1)
        cursor_s = 0.0
        for sh in live_tl["shots"]:
            win_start = max(0, int((cursor_s - 0.10) * 48000))
            win_end = min(len(vo_mono), int((cursor_s + 0.65) * 48000))
            win_rms = float(np.sqrt(np.mean(vo_mono[win_start:win_end] ** 2) + 1e-12))
            self.assertGreater(20.0 * math.log10(win_rms), -42.0, f"{sh['id']} VO delayed at {cursor_s:.2f}s")
            cursor_s += (int(sh["end_frame"]) - int(sh["start_frame"])) / float(live_tl["fps"])

        # Measure real SFX energy onsets and check AV-sync against audio.sfx_events + visual beats
        sfx_mono = stem_arrays["SFX.wav"].mean(axis=1)
        step_n = int(0.02 * 48000)
        m_bins = len(sfx_mono) // step_n
        sfx_rms = np.sqrt(np.mean(sfx_mono[:m_bins * step_n].reshape(m_bins, step_n) ** 2, axis=1) + 1e-12)
        sfx_db = 20.0 * np.log10(sfx_rms)
        measured_onsets_s: list[float] = []
        last_on = -1.0
        for b_idx in range(len(sfx_db)):
            t_s = b_idx * 0.02
            prev_db = float(np.max(sfx_db[max(0, b_idx - 4):b_idx])) if b_idx > 0 else -90.0
            if sfx_db[b_idx] > -46.0 and (b_idx == 0 or sfx_db[b_idx] - prev_db > 6.0 or prev_db <= -52.0):
                if last_on < 0 or (t_s - last_on) >= 0.25:
                    measured_onsets_s.append(round(t_s, 3))
                    last_on = t_s

        from collections import Counter

        preset = load_preset("vebay_v23_3d")
        all_sfx_events = list((live_tl.get("audio") or {}).get("sfx_events") or [])
        self.assertGreaterEqual(len(all_sfx_events), 5)
        fg_events = sorted(
            [e for e in all_sfx_events if e.get("role") == "foreground_accent"],
            key=lambda e: float(e["at_seconds"]),
        )
        self.assertTrue(fg_events, "expected foreground_accent cues in live timeline")
        self.assertLessEqual(max(Counter(e["shot_id"] for e in fg_events).values()), 1)
        for a, b in zip(fg_events, fg_events[1:]):
            self.assertGreaterEqual(float(b["at_seconds"]) - float(a["at_seconds"]), 2.6 - 1e-3)

        # Negative test (T301): spammy manual SFX list must be trimmed strictly to preset limits
        spam_filtered = schedule_preset_compliant_sfx(
            [
                {"shot_id": "SHOT_01", "cue": "marimba_accent", "at_seconds": 0.10, "role": "foreground_accent", "_priority": 100},
                {"shot_id": "SHOT_01", "cue": "soft_pop", "at_seconds": 0.80, "role": "foreground_accent", "_priority": 90},
                {"shot_id": "SHOT_01", "cue": "tiny_chime", "at_seconds": 1.50, "role": "foreground_accent", "_priority": 80},
                {"shot_id": "SHOT_02", "cue": "soft_pop", "at_seconds": 2.00, "role": "foreground_accent", "_priority": 75},
                {"shot_id": "SHOT_02", "cue": "tiny_chime", "at_seconds": 3.40, "role": "foreground_accent", "_priority": 70},
            ],
            preset,
        )
        spam_fg = [e for e in spam_filtered if e.get("role") == "foreground_accent"]
        self.assertLessEqual(max(Counter(e["shot_id"] for e in spam_fg).values()), 1)
        for a, b in zip(spam_fg, spam_fg[1:]):
            self.assertGreaterEqual(float(b["at_seconds"]) - float(a["at_seconds"]), 2.6 - 1e-3)

        e3d = live_tl["entity3d_plan"]
        fx = e3d["stage_effects"]
        visual_anchors = (
            [0.0]
            + [float(s["start_frame"]) / float(live_tl["fps"]) for s in live_tl["shots"]]
            + [float(b["time_s"]) for b in e3d["camera_beats"]]
            + [float(c["start_s"]) for c in e3d["calipers"]]
            + [
                float(fx["hook_gate"]["start_s"]),
                float(fx["pinch_target"]["start_s"]),
                float(fx["cutaway_card"]["start_s"]),
                float(fx["incident_alert"]["start_s"]),
                float(fx["blockade_cross"]["start_s"]),
            ]
            + [float(a["trigger_s"]) for a in fx["shockwave_arteries"]]
        )

        def sync_ratio(events_list: list[dict[str, Any]]) -> float:
            hits = 0
            for ev in events_list:
                at_s = float(ev["at_seconds"])
                sfx_ok = bool(measured_onsets_s) and min(abs(at_s - o) for o in measured_onsets_s) <= 0.12
                vis_ok = min(abs(at_s - v) for v in visual_anchors) <= 0.18
                if sfx_ok and vis_ok:
                    hits += 1
            return hits / max(1, len(events_list))

        real_sync = sync_ratio(all_sfx_events)
        self.assertGreaterEqual(real_sync, 0.80, f"AV sync too low ({real_sync:.2f}); onsets={measured_onsets_s}, events={[e['at_seconds'] for e in all_sfx_events]}")
        shifted_events = [{**e, "at_seconds": float(e["at_seconds"]) + 0.45} for e in all_sfx_events]
        self.assertLess(sync_ratio(shifted_events), 0.50, "Negative sync check: shifted events should fail tolerance")

        live_mp4 = self.live_ep_dir / "renders" / "animatic_540p30.mp4"
        if not live_mp4.is_file():
            self.skipTest("540p30 MP4 not yet rendered on disk")

        probe = json.loads(
            subprocess.run(
                [
                    "ffprobe", "-v", "error",
                    "-show_entries", "format=duration:stream=codec_type,width,height,avg_frame_rate,nb_frames,sample_rate,channels",
                    "-of", "json", str(live_mp4),
                ],
                capture_output=True, text=True, check=True,
            ).stdout
        )
        mp4_dur = float(probe["format"]["duration"])
        self.assertLessEqual(abs(mp4_dur - tl_dur), 0.10)
        v_st = next(s for s in probe["streams"] if s["codec_type"] == "video")
        a_st = next(s for s in probe["streams"] if s["codec_type"] == "audio")
        self.assertEqual((int(v_st["width"]), int(v_st["height"])), (540, 960))
        self.assertEqual(int(v_st["nb_frames"]), int(live_tl["total_frames"]))
        self.assertEqual(int(a_st["channels"]), 2)
        self.assertEqual(int(a_st["sample_rate"]), 48000)

        null_out = "NUL" if os.name == "nt" else "/dev/null"
        ln = subprocess.run(
            ["ffmpeg", "-hide_banner", "-nostats", "-i", str(live_mp4),
             "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", null_out],
            capture_output=True, text=True, check=True,
        )
        m = re.findall(r"\{\s*\"input_i\".*?\}", ln.stderr, flags=re.S)
        self.assertTrue(m, "loudnorm measurement missing")
        vals = json.loads(m[-1])
        self.assertTrue(-16.0 <= float(vals["input_i"]) <= -12.5, vals)
        self.assertLessEqual(float(vals["input_tp"]), -1.0, vals)
        print(f"ATTESTED_AUDIO_SYNC I={vals['input_i']} TP={vals['input_tp']} sync={real_sync:.2f} stem_corr={corr:.3f} frames={v_st['nb_frames']}")

    def test_17_mandatory_visual_variety_and_fast_tile_cache(self) -> None:
        tl = lock_timeline_to_spoken_wav(self.ep_dir, parse_script(self.ep_dir))
        tl = apply_preset_to_timeline(tl, load_preset("vebay_v23_3d"), self.ep_dir)
        total = max(1, int(tl["total_frames"]))
        modes = [s["scene_type"] for s in tl["shots"]]
        self.assertEqual(len(set(modes)), 3, f"All 3 shots must have distinct visual modes: {modes}")
        for s in tl["shots"]:
            share = (int(s["end_frame"]) - int(s["start_frame"])) / total
            self.assertLess(share, 0.45, f"Shot {s['id']} mode share {share:.3f} exceeds 0.45")
            self.assertEqual(s.get("popup", ""), "")
        self.assertEqual(tl["scene"]["map_layer"]["markers"], [])

        fx = tl["entity3d_plan"]["stage_effects"]
        for key in ("hook_gate", "pinch_target", "cutaway_card", "incident_alert", "blockade_cross", "shockwave_arteries", "conclusion_banner"):
            self.assertIn(key, fx)
        self.assertEqual(len(fx["shockwave_arteries"]), 3)

        light_js = (ROOT / "engine" / "cinematic_earth_web" / "lighting_atmosphere.js").read_text(encoding="utf-8")
        self.assertIn("tileCacheSize = 1024", light_js)
        self.assertIn("skyAtmosphere.show = true", light_js)


if __name__ == "__main__":
    unittest.main()
