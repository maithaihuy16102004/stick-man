"""End-to-end verification tests for contextual 3D asset pack, place synthesizer, sovereignty guards, and crawl provenance."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _fixture_md(name: str) -> Path:
    dl = Path(r"c:\Users\Administrator\Downloads") / name
    return dl if dl.is_file() else (ROOT / "tests" / "fixtures" / name)

from build_episode import apply_preset_to_timeline
from backend.script_preflight import (
    extract_research_production_spec,
    sanitize_authored_script,
    validate_script_preflight,
)
from engine.article_crawl_audit import run_article_crawl_qc
from engine.editorial_policy import load_preset
from engine.cinematic_earth_renderer import build_runtime_config
from engine.entity_3d.cinematic_camera_director import validate_compiled_camera_plan
from engine.entity_3d.generalized_3d_director import prepare_3d_styled_timeline
from engine.entity_3d.license_policy import LicensePolicyEngine
from engine.geographic_integrity import audit_geographic_integrity
from engine.hybrid_map_assets import provision_episode_map_assets
from engine.script_country_flags import apply_script_country_flags, is_subnational_country_collocation
from engine.script_geo_synthesizer import enrich_map_layer_from_script
from engine.sfx_engine import _ORIGINAL_SFX_KIT_IDS, materialize_episode_sfx, plan_event_sfx
from engine.universal_script_parser import parse_script
from engine.visual_asset_matcher import (
    _file_sha256,
    _prune_orphan_ref_manifest,
    _sync_reference_photos_source_json,
    _update_json_manifest,
)
from tools.artifact_qa_gate import _verify_provenance_dir
from tools.cinematic_camera_qa import evaluate_episode_camera_qa
from tests.test_cinematic_camera_director import _simulate_telemetry_from_plan


class Contextual3DAndCrawlPipelineTests(unittest.TestCase):
    def test_01_registry_validates_all_34_glb_assets(self) -> None:
        reg_path = ROOT / "assets" / "3d" / "registry.json"
        raw = json.loads(reg_path.read_text(encoding="utf-8"))
        assets = {str(a["asset_id"]): a for a in (raw.get("assets") or []) if isinstance(a, dict)}
        self.assertGreaterEqual(len(assets), 34)
        policy = LicensePolicyEngine(in_video_attribution=False, root=ROOT)
        for expected_id in (
            "vebay_sports_car_vice",
            "vebay_pickup_suv_offroad",
            "vebay_heavy_truck_industrial",
            "vebay_cruise_speedboat",
            "vebay_naval_patrol_vessel",
            "vebay_rescue_helicopter",
            "vebay_wildlife_alligator",
            "vebay_char_explorer_presenter",
            "vebay_char_worker_engineer",
        ):
            self.assertIn(expected_id, assets)
            self.assertIn(f"{expected_id}_lod_low", assets)
        for aid, rec in assets.items():
            role = str(rec.get("role") or "hero")
            policy.validate_entity_asset(rec, intended_role=role, verify_checksum=True)

    def test_02_subnational_guard_vietnam_sovereignty_and_open_ocean(self) -> None:
        self.assertTrue(
            is_subnational_country_collocation(
                ["panama", "city", "và", "tampa", "tại", "florida"], 0, 1, "PAN"
            )
        )
        self.assertFalse(
            is_subnational_country_collocation(
                ["kênh", "đào", "panama", "nối", "hai", "đại", "dương"], 2, 3, "PAN"
            )
        )

        gta_md = _fixture_md("script_ep_viral_gta6_florida_master_v23.md")
        self.assertTrue(gta_md.is_file(), f"Missing master script at {gta_md}")
        raw_gta = gta_md.read_text(encoding="utf-8")

        # SHOT 09 ends with '?' and 'CAMERA RULE: overhead_locked' -> auto-unlocked
        repaired_md, fixes = sanitize_authored_script(raw_gta, "EP_VIRAL_GTA6_FLORIDA_MASTER_V23", root=ROOT)
        self.assertIn("pull_back_context", repaired_md)
        self.assertTrue(any("overhead_locked" in f or "CAMERA RULE" in f for f in fixes), fixes)

        with tempfile.TemporaryDirectory() as td:
            pf_dir = Path(td) / "EP_PREFLIGHT_GTA6"
            pf_dir.mkdir(parents=True, exist_ok=True)
            pf = validate_script_preflight(pf_dir, raw_gta, root=ROOT)
            detected = {str(c.get("iso3") or "") for c in (pf.get("summary") or {}).get("detected_countries") or []}
            self.assertIn("USA", detected)
            self.assertNotIn("PAN", detected)

            ep_vn = Path(td) / "EP_TEST_VN"
            ep_vn.mkdir(parents=True, exist_ok=True)
            staged = provision_episode_map_assets(ep_vn)
            vn_shots = [
                {"id": "SHOT_01", "voice": "Hành lang bay qua Biển Đông nối Hà Nội và TP. Hồ Chí Minh.", "visual": "Bản đồ Việt Nam hiện Hoàng Sa và Trường Sa rõ nét."},
                {"id": "SHOT_02", "voice": "Lưu lượng hàng hải qua vùng biển Việt Nam tăng mạnh.", "visual": "Theo dõi tuyến bay qua Đà Nẵng."},
            ]
            layer_vn = dict(staged)
            layer_vn = apply_script_country_flags(ep_vn, layer_vn, vn_shots)
            layer_vn = enrich_map_layer_from_script(ep_vn, layer_vn, vn_shots, allow_network=False)
            isos = {str(c.get("iso_a3") or "") for c in (layer_vn.get("countries") or [])}
            self.assertIn("VNM", isos)
            sov_ids = {str(m.get("id") or "") for m in (layer_vn.get("markers") or [])}
            self.assertTrue(any("HOANG" in i.upper() for i in sov_ids), sov_ids)
            self.assertTrue(any("TRUONG" in i.upper() for i in sov_ids), sov_ids)
            tl_vn = {"episode_id": "EP_TEST_VN", "shots": vn_shots, "scene": {"map_layer": layer_vn}}
            geo_audit = audit_geographic_integrity(ep_vn, tl_vn)
            self.assertTrue(geo_audit["checks"]["vietnam_archipelago_sovereignty_verified"], geo_audit)

            # Open ocean (Point Nemo) must NOT emit country flags even when Chile / NZ are named
            ep_ocean = Path(td) / "EP_TEST_NEMO"
            ep_ocean.mkdir(parents=True, exist_ok=True)
            staged_ocean = provision_episode_map_assets(ep_ocean)
            ocean_shots = [
                {"id": "SHOT_01", "voice": "Giữa Thái Bình Dương có Point Nemo, điểm cực bất khả tiếp cận.", "visual": "Nghĩa địa tàu vũ trụ cách New Zealand và Chile hàng nghìn km."},
                {"id": "SHOT_02", "voice": "Đảo Phục Sinh vẫn ở rất xa cực đại dương này.", "visual": "Quét radar trên vùng biển trống Point Nemo."},
            ]
            layer_oc = apply_script_country_flags(ep_ocean, dict(staged_ocean), ocean_shots)
            layer_oc = enrich_map_layer_from_script(ep_ocean, layer_oc, ocean_shots, allow_network=False)
            self.assertEqual(layer_oc.get("countries"), [])

    def test_03_gta6_raw_script_compiles_contextual_3d_and_zero_replay_camera(self) -> None:
        gta_md = _fixture_md("script_ep_viral_gta6_florida_master_v23.md")
        raw_gta = gta_md.read_text(encoding="utf-8")
        repaired_md, _ = sanitize_authored_script(raw_gta, "EP_VIRAL_GTA6_FLORIDA_MASTER_V23", root=ROOT)
        with tempfile.TemporaryDirectory() as td:
            ep_dir = Path(td) / "EP_VIRAL_GTA6_FLORIDA_MASTER_V23"
            ep_dir.mkdir(parents=True, exist_ok=True)
            (ep_dir / "script.md").write_text(repaired_md, encoding="utf-8")
            timeline = parse_script(ep_dir)
            # Disable slow network photo crawl in offline unit test
            preset_3d = json.loads(json.dumps(load_preset("vebay_v23_3d")))
            preset_3d["overlay_profile"]["enable_crawled_photos"] = False
            preset_3d["overlay_profile"]["max_photos_per_episode"] = 0

            styled = prepare_3d_styled_timeline(
                timeline,
                preset_3d,
                ep_dir,
                apply_base_preset_fn=apply_preset_to_timeline,
            )
            sched = (styled.get("scene") or {}).get("entity_3d_schedule") or []
            domains = {str(x.get("domain") or "") for x in sched if isinstance(x, dict)}
            self.assertTrue({"sports_car", "wildlife_alligator"} & domains, f"Expected contextual 3D schedule, got {sched}")
            prov_3d = ep_dir / "assets" / "3d" / "provenance.json"
            self.assertTrue(prov_3d.is_file())
            glb_files = sorted((ep_dir / "assets" / "3d").glob("*.glb"))
            self.assertGreaterEqual(len(glb_files), 4)
            self.assertTrue(_verify_provenance_dir(ep_dir / "assets" / "3d", glb_files))

            plan = styled["entity3d_plan"]
            cam_plan = plan["camera_plan"]
            self.assertEqual(len(cam_plan), 9)
            total_s = styled["total_frames"] / float(styled["fps"])
            val = validate_compiled_camera_plan(cam_plan, total_s)
            self.assertTrue(val["valid"], val["errors"])
            frames = _simulate_telemetry_from_plan(plan, hero_frac=0.22)
            qa = evaluate_episode_camera_qa(telemetry_frames=frames, fps=30.0)
            self.assertEqual(qa["metrics"]["shot_replay_violations"], 0, qa)

    def test_04_reference_photos_source_json_and_orphan_prune(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ep_dir = Path(td) / "EP_TEST_PHOTO_PROV"
            ref_dir = ep_dir / "assets" / "reference_photos"
            ref_dir.mkdir(parents=True, exist_ok=True)
            manifest_path = ref_dir / "manifest.json"

            good_img = ref_dir / "ref_accepted.jpg"
            Image.new("RGB", (900, 540), (24, 96, 152)).save(good_img, quality=90)
            orphan_img = ref_dir / "ref_rejected_orphan.jpg"
            Image.new("RGB", (500, 800), (120, 40, 40)).save(orphan_img, quality=85)

            _update_json_manifest(
                manifest_path,
                good_img.name,
                {
                    "path": f"assets/reference_photos/{good_img.name}",
                    "caption": "Florida Keys",
                    "credit": "NASA Earth Observatory (Public Domain)",
                    "license": "Public Domain",
                    "source_url": "https://commons.wikimedia.org/wiki/File:Example.jpg",
                    "sha256": _file_sha256(good_img),
                    "shot_id": "SHOT_04",
                },
            )
            _prune_orphan_ref_manifest(manifest_path, ref_dir, orphan_img.name)
            _sync_reference_photos_source_json(ref_dir, manifest_path)

            self.assertFalse(orphan_img.exists(), "Orphan photo must be pruned")
            self.assertTrue((ref_dir / "source.json").is_file())
            asset_files = [
                p for p in ref_dir.rglob("*")
                if p.is_file() and p.name not in {"source.json", "manifest.json", "provenance.json", "provenance_manifest.json"}
            ]
            self.assertEqual([p.name for p in asset_files], [good_img.name])
            self.assertTrue(_verify_provenance_dir(ref_dir, asset_files))

    def test_05_ep070_research_bundle_map_only_original_sfx_and_zero_replay(self) -> None:
        ep070_md = _fixture_md("EP_070_AUSTRALIA_BEE_POLLINATION_52S_261207.md")
        self.assertTrue(ep070_md.is_file(), f"Missing EP_070 script at {ep070_md}")
        raw_ep070 = ep070_md.read_text(encoding="utf-8")

        prod_spec = extract_research_production_spec(raw_ep070)
        self.assertTrue(prod_spec["has_research_wrapper"], prod_spec)
        self.assertTrue(prod_spec["map_only_mode"], prod_spec)
        self.assertTrue(prod_spec["preserve_authored_sfx"], prod_spec)
        self.assertTrue(prod_spec["prefer_original_sfx"], prod_spec)
        self.assertTrue(prod_spec["forbid_epidemic_routes"], prod_spec)
        self.assertEqual(prod_spec["rights_status"], "RIGHTS_PENDING")
        self.assertFalse(prod_spec["allow_wikimedia_fallback"])
        self.assertEqual(prod_spec["bgm_status"], "BGM_PENDING")
        self.assertGreaterEqual(len(prod_spec["article_urls"]), 2)

        with tempfile.TemporaryDirectory() as td:
            ep_dir = Path(td) / "EP_070_AUSTRALIA_BEE_POLLINATION_52S_261207"
            ep_dir.mkdir(parents=True, exist_ok=True)
            (ep_dir / "episode_config.json").write_text(
                json.dumps({"production_spec": prod_spec}, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            repaired_md, _ = sanitize_authored_script(
                raw_ep070,
                "EP_070_AUSTRALIA_BEE_POLLINATION_52S_261207",
                root=ROOT,
            )
            (ep_dir / "script.md").write_text(repaired_md, encoding="utf-8")
            pf_raw = validate_script_preflight(ep_dir, raw_ep070, root=ROOT)
            self.assertTrue(pf_raw.get("can_autofix"), pf_raw)
            self.assertTrue(pf_raw.get("repaired_valid"), pf_raw)
            pf = validate_script_preflight(ep_dir, repaired_md, root=ROOT)
            self.assertTrue(pf.get("valid"), pf)
            detected = {str(c.get("iso3") or "") for c in (pf.get("summary") or {}).get("detected_countries") or []}
            self.assertIn("AUS", detected)

            staged_map = provision_episode_map_assets(ep_dir)
            run_article_crawl_qc(
                ep_dir,
                {"article_urls": [], "rights_status": "RIGHTS_PENDING", "allow_wikimedia_fallback": False},
            )
            timeline = parse_script(ep_dir)
            timeline["production_spec"] = prod_spec
            shots = list(timeline.get("shots") or [])
            self.assertEqual(len(shots), 8)
            layer_ep = apply_script_country_flags(ep_dir, dict(staged_map), shots)
            layer_ep = enrich_map_layer_from_script(ep_dir, layer_ep, shots, allow_network=False)
            self.assertEqual(layer_ep.get("routes"), [])
            crawled_dir = ep_dir / "assets" / "crawled"
            crawled_files = [p for p in crawled_dir.iterdir() if p.is_file() and p.name != "source.json"]
            self.assertTrue(_verify_provenance_dir(crawled_dir, crawled_files), crawled_files)
            timeline.setdefault("scene", {})["map_layer"] = layer_ep

            preset_3d = json.loads(json.dumps(load_preset("vebay_v23_3d")))
            styled = prepare_3d_styled_timeline(
                timeline,
                preset_3d,
                ep_dir,
                apply_base_preset_fn=apply_preset_to_timeline,
            )
            self.assertTrue(styled["map_only_3d_globe"])
            self.assertFalse(styled["enable_3d_entities"])
            self.assertEqual(styled.get("output_suffix"), "_vebay_v23_3d")
            self.assertEqual(((styled.get("scene") or {}).get("map_layer") or {}).get("routes") or [], [])
            self.assertFalse(list((ep_dir / "assets" / "3d").glob("*.glb")) if (ep_dir / "assets" / "3d").exists() else [])
            shot1_map = ((styled.get("scene") or {}).get("map_layer") or {}).get("shots", {}).get("SHOT_01", {})
            self.assertGreater(float(shot1_map.get("center_lon", 0.0)), 140.0, shot1_map)
            shot6_map = ((styled.get("scene") or {}).get("map_layer") or {}).get("shots", {}).get("SHOT_06", {})
            shot7_map = ((styled.get("scene") or {}).get("map_layer") or {}).get("shots", {}).get("SHOT_07", {})
            self.assertNotEqual(shot7_map.get("framing_start"), shot7_map.get("framing_end"), shot7_map)
            self.assertGreater(float(shot6_map.get("center_lon", 0.0)), 65.0, shot6_map)
            self.assertLess(float(shot7_map.get("center_lon", 90.0)), 55.0, shot7_map)
            self.assertGreaterEqual(abs(float(shot6_map.get("center_lon", 0.0)) - float(shot7_map.get("center_lon", 0.0))), 25.0)

            geo_ep = audit_geographic_integrity(ep_dir, styled)
            self.assertEqual(geo_ep.get("status"), "PASS", geo_ep)
            rt_cfg = build_runtime_config(ep_dir, styled)
            self.assertFalse(rt_cfg.get("enable_3d_entities"))
            self.assertTrue(rt_cfg.get("map_only_3d_globe"))
            self.assertIsInstance(rt_cfg.get("entity3d"), dict)
            self.assertEqual(len(rt_cfg["entity3d"]["camera_plan"]), 8)

            plan = styled["entity3d_plan"]
            self.assertTrue(plan.get("map_only_mode"))
            self.assertEqual(plan.get("entities"), [])
            self.assertEqual((plan.get("stage_effects") or {}).get("shockwave_arteries"), [])

            cam_plan = plan["camera_plan"]
            self.assertEqual(len(cam_plan), 8)
            non_geo = [
                b for sp in cam_plan for b in (sp.get("camera_beats") or [])
                if str(b.get("target_mode") or "") != "geo"
            ]
            self.assertEqual(non_geo, [], f"Expected pure geo camera beats for MAP-ONLY: {non_geo}")

            total_s = styled["total_frames"] / float(styled["fps"])
            val = validate_compiled_camera_plan(cam_plan, total_s, require_hero_beat=False)
            self.assertTrue(val["valid"], val["errors"])
            self.assertEqual(val["shot_replay_violations"], 0, val)

            frames = _simulate_telemetry_from_plan(plan, hero_frac=0.0)
            qa = evaluate_episode_camera_qa(telemetry_frames=frames, fps=30.0, camera_plan=plan)
            self.assertTrue(qa["passed"], qa)
            self.assertEqual(qa["metrics"]["shot_replay_violations"], 0, qa)

            authored_cues = [str(c) for sh in shots for c in (sh.get("sfx") or []) if str(c) in _ORIGINAL_SFX_KIT_IDS]
            self.assertGreaterEqual(len(authored_cues), 8)
            styled_sfx_cues = {
                str(ev.get("cue") or "")
                for ev in ((styled.get("audio") or {}).get("sfx_events") or [])
                if isinstance(ev, dict)
            }
            self.assertTrue(
                set(authored_cues).issubset(styled_sfx_cues),
                (authored_cues, styled_sfx_cues),
            )
            sfx_events = plan_event_sfx(
                {
                    "shots": [
                        {
                            **sh,
                            "start_seconds": float(sh.get("start_frame", 0)) / float(styled["fps"]),
                        }
                        for sh in styled["shots"]
                    ],
                    "preserve_authored_sfx": True,
                },
                preset_3d,
            )
            emitted_cues = {str(ev.get("cue") or "") for ev in sfx_events}
            self.assertTrue(set(authored_cues).issubset(emitted_cues), (authored_cues, emitted_cues))
            staged_wavs = materialize_episode_sfx(ep_dir, emitted_cues, ROOT)
            self.assertEqual(len(staged_wavs), len(emitted_cues))


if __name__ == "__main__":
    unittest.main()
