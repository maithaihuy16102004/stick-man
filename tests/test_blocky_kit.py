"""Unit tests for the VEBAY diorama / landmark / vehicle / nature / FX kit integration (no human avatars)."""
from __future__ import annotations

import json
import struct
import subprocess
import unittest
from collections import Counter
from pathlib import Path

from engine.entity_3d import blocky_kit as bk
from engine.entity_3d.license_policy import load_approved_registry

ROOT = Path(__file__).resolve().parents[1]


def _tl(texts: list[str], *, camera_rules: list[str] | None = None, extra_scene: dict | None = None) -> dict:
    shots = []
    places = {}
    for i, t in enumerate(texts):
        sid = f"SHOT_{i + 1:02d}"
        sh = {"id": sid, "voice": t, "visual": "", "popup": "", "start_frame": i * 300, "end_frame": (i + 1) * 300}
        if camera_rules and i < len(camera_rules) and camera_rules[i]:
            sh["camera_rule"] = camera_rules[i]
        shots.append(sh)
        places[sid] = [{"lon": 14.0 + i * 0.2, "lat": 25.0}]
    scene = {"map_layer": {"resolved_shot_places": places}}
    if extra_scene:
        for k, v in extra_scene.items():
            if k == "map_layer" and isinstance(v, dict):
                scene["map_layer"].update(v)
            else:
                scene[k] = v
    return {"fps": 60, "shots": shots, "scene": scene}


def _glb_anim_names(glb_path: Path) -> set[str]:
    buf = glb_path.read_bytes()
    jlen = struct.unpack_from("<I", buf, 12)[0]
    gltf = json.loads(buf[20:20 + jlen].decode("utf-8"))
    return {str(a.get("name") or "") for a in (gltf.get("animations") or [])}


class BlockyKitTests(unittest.TestCase):
    def test_vehicle_variants_keep_space_rockets(self):
        self.assertEqual(bk.pick_vehicle_variant("aviation", "Phi đội máy bay chiến đấu cất cánh"), bk.FIGHTER)
        self.assertEqual(bk.pick_vehicle_variant("rocket", "Iran phóng tên lửa hành trình"), bk.MISSILE)
        self.assertIsNone(bk.pick_vehicle_variant("rocket", "tên lửa đẩy phóng vệ tinh lên quỹ đạo"))
        self.assertEqual(bk.pick_vehicle_variant("naval_vessel", "tàu sân bay tiến vào vịnh"), bk.CARRIER)
        self.assertEqual(bk.variant_domain(bk.MISSILE, "rocket"), "aviation")

    def test_scene_plan_landmarks_and_sensitive_skip(self):
        tl = _tl([
            "Hook mở đầu",
            "Cả thị trấn sống trong một tòa nhà 14 tầng",
            "Lối vào duy nhất là đường hầm xuyên núi",
            "Không kích bất ngờ khiến kho đạn phát nổ",
            "Quần đảo Hoàng Sa của Việt Nam có hải đăng",
        ])
        plan = bk.plan_blocky_scene(tl)
        by = {d["shot_id"]: d for d in plan}
        self.assertNotIn("SHOT_01", by)  # hook globe stays clean
        self.assertEqual(by["SHOT_02"]["landmark"]["asset_id"], "vebay_infra_apartment_tower")
        self.assertNotIn("presenter", by["SHOT_02"])
        self.assertEqual(by["SHOT_03"]["landmark"]["asset_id"], "vebay_infra_tunnel_portal")
        self.assertTrue(by["SHOT_04"].get("explosion"))
        self.assertNotIn("SHOT_05", by)  # sovereignty-sensitive shot: no props

    def test_spawn_entities_are_staged_and_deterministic_without_avatars(self):
        tl = _tl(["hook", "tòa nhà chung cư cao tầng", "nhà máy và khu công nghiệp bị không kích"])
        win = {s["id"]: (s["start_frame"] / 60, s["end_frame"] / 60) for s in tl["shots"]}
        ents_a, _ = bk.spawn_blocky_scene_props(tl, win, 15.0)
        ents_b, _ = bk.spawn_blocky_scene_props(tl, win, 15.0)
        self.assertEqual(json.dumps(ents_a, sort_keys=True), json.dumps(ents_b, sort_keys=True))
        staged = set(bk.blocky_stage_asset_ids(tl))
        for e in ents_a:
            self.assertIn(e["asset_id"], staged)
            self.assertIn(f"{e['asset_id']}_lod_low", staged)
            self.assertEqual(e["domain"], "scenery_prop")
            self.assertFalse(e["entity_id"].startswith("AVATAR_"))
            self.assertFalse(e["asset_id"].startswith("vebay_char_blocky_"))
        self.assertTrue(any(e["asset_id"] == bk.EXPLOSION and e["anim_clip"] == "*" for e in ents_a))

    def test_orient_props_faces_camera(self):
        plan = {"camera_beats": [{"shot_id": "SHOT_02", "heading_deg": 90.0}],
                "entities": [{"face_camera": True, "shot_ids": ["SHOT_02"], "key_states": [{"heading_deg": 0.0}, {"heading_deg": 0.0}]}]}
        self.assertEqual(bk.orient_props_to_camera(plan), 1)
        self.assertAlmostEqual(plan["entities"][0]["key_states"][0]["heading_deg"], (90.0 + 198.0) % 360.0, places=2)

    def test_all_30_kit_assets_registered_with_2_lods_and_named_clips(self):
        reg_path = ROOT / "assets" / "3d" / "registry.json"
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        ids = {a["asset_id"] for a in reg["assets"]}
        approved = load_approved_registry(reg_path)
        self.assertEqual(len(bk.ALL_BLOCKY_ASSET_IDS), 40)
        self.assertFalse(any(i.startswith("vebay_char_blocky_") for i in ids))
        self.assertFalse(list((ROOT / "assets" / "3d" / "models").glob("vebay_char_blocky_*.glb")))
        for aid in bk.ALL_BLOCKY_ASSET_IDS:
            self.assertIn(aid, ids)
            self.assertIn(f"{aid}_lod_low", ids)
            self.assertIn(aid, approved)
            self.assertIn(f"{aid}_lod_low", approved)
            self.assertTrue((ROOT / "assets" / "3d" / "models" / f"{aid}.glb").is_file(), aid)
            self.assertTrue((ROOT / "assets" / "3d" / "models" / f"{aid}_lod_low.glb").is_file(), aid)

        expected_clips = {
            "vebay_veh_container_ship": {"float_bob"},
            "vebay_veh_car_blocky": {"idle_bounce", "drive_roll"},
            "vebay_space_satellite": {"orbit_spin"},
            "vebay_bio_blue_whale": {"swim_glide"},
            "vebay_fx_hud_ring": {"hud_rotate"},
            "vebay_fx_red_cross": {"pulse_pop"},
        }
        for aid, clips in expected_clips.items():
            actual = _glb_anim_names(ROOT / "assets" / "3d" / "models" / f"{aid}.glb")
            self.assertTrue(clips.issubset(actual), (aid, clips, actual))

    def test_new_asset_keyword_routing_and_aliases(self):
        self.assertEqual(bk.resolve_asset_alias("veh_container_ship"), "vebay_veh_container_ship")
        self.assertEqual(bk.resolve_asset_alias("fx_red_cross"), "vebay_fx_red_cross")
        self.assertEqual(bk.resolve_asset_alias("veh_highspeed_train"), "vebay_veh_highspeed_train")
        self.assertEqual(bk.resolve_asset_alias("veh_oil_tanker"), "vebay_veh_oil_tanker")
        self.assertEqual(bk.resolve_asset_alias("mil_naval_destroyer"), "vebay_mil_naval_destroyer")

        # Landmark/nature/vehicle routing across shots 2..N (max_landmarks raised to check all)
        prompts = [
            "Hook mở đầu",
            "Tàu container khổng lồ tiến vào luồng tàu hẹp",
            "Xe cứu hỏa và ô tô chạy trên đường cao tốc",
            "Vệ tinh liên lạc bay trên quỹ đạo Trái Đất",
            "Cá voi xanh bơi dưới đại dương hồi sinh",
            "Núi lửa Mauna Kea cao sừng sững giữa biển",
            "Khu rừng thông bạt ngàn xanh ngát",
            "Tảng băng trôi khổng lồ ở Bắc Cực đang băng tan",
            "Kim tự tháp Ai Cập đứng vững 10.000 năm",
            "Con đập thủy điện khổng lồ chắn dòng sông lớn",
            "Điểm kiểm soát chiến lược có vòng radar theo dõi",
            "Vùng cấm bay bị phong tỏa với dấu X cảnh báo",
        ]
        tl = _tl(prompts)
        plan = bk.plan_blocky_scene(tl, max_landmarks=20)
        by = {d["shot_id"]: d for d in plan}
        self.assertEqual(by["SHOT_02"]["landmark"]["asset_id"], "vebay_veh_container_ship")
        self.assertEqual(by["SHOT_03"]["landmark"]["asset_id"], "vebay_veh_car_blocky")
        self.assertEqual(by["SHOT_04"]["landmark"]["asset_id"], "vebay_space_satellite")
        self.assertEqual(by["SHOT_05"]["landmark"]["asset_id"], "vebay_bio_blue_whale")
        self.assertEqual(by["SHOT_06"]["landmark"]["asset_id"], "vebay_env_volcano_mountain")
        self.assertEqual(by["SHOT_07"]["landmark"]["asset_id"], "vebay_env_tree_cluster")
        self.assertEqual(by["SHOT_08"]["landmark"]["asset_id"], "vebay_env_iceberg")
        self.assertEqual(by["SHOT_09"]["landmark"]["asset_id"], "vebay_landmark_pyramid")
        self.assertEqual(by["SHOT_10"]["landmark"]["asset_id"], "vebay_infra_hydro_dam")
        self.assertTrue(by["SHOT_11"].get("hud_ring"))
        self.assertTrue(by["SHOT_12"].get("red_cross"))

    def test_per_shot_budget_and_no_human_avatar_spawn(self):
        tl = _tl(
            [
                "Hook toàn cảnh",
                "Tòa nhà 14 tầng bị không kích phát nổ ngay điểm kiểm soát chiến lược vùng cấm bay bác sĩ",
                "Tàu container chở hàng trên biển sâu",
                "Cá voi xanh bơi lội cùng vệ tinh quỹ đạo",
                "Đoạn có phương tiện 3D riêng chạy trên tuyến",
            ],
            extra_scene={"entity_3d_schedule": [{"shot_ids": ["SHOT_05"], "domain": "rail"}]},
        )
        win = {s["id"]: (s["start_frame"] / 60, s["end_frame"] / 60) for s in tl["shots"]}
        ents, _ = bk.spawn_blocky_scene_props(tl, win, 25.0)
        counts = Counter(e["shot_ids"][0] for e in ents)
        for sid, cnt in counts.items():
            self.assertLessEqual(cnt, 2, (sid, cnt))
        self.assertEqual(counts.get("SHOT_01", 0), 0)
        self.assertEqual(counts.get("SHOT_05", 0), 0)
        self.assertFalse(any(e["entity_id"].startswith("AVATAR_") or "char_blocky" in e["asset_id"] for e in ents))

    def test_mandatory_exclusions_hook_wide_pullback_and_vietnam(self):
        tl = _tl(
            [
                "Tòa nhà 14 tầng trong hook",
                "Kim tự tháp Ai Cập toàn cảnh bán cầu",
                "Đập thủy điện rút toàn cảnh",
                "Nhà máy hiện đại ở Việt Nam phát triển mạnh",
                "Quần đảo Trường Sa và Hoàng Sa vững vàng trên Biển Đông",
                "Kim tự tháp Ai Cập cổ đại",
                "Vệ tinh quay quanh Trái Đất",
            ],
            camera_rules=["wide_establish", "wide_establish", "pull_back_context", "slow_push_in", "gentle_pan", "slow_push_in", "gentle_orbit"],
            extra_scene={
                "map_layer": {
                    "vnm_archipelago_shots": ["SHOT_06"],
                    "countries": [{"iso_a3": "VNM", "reveal_shot": "SHOT_07", "visible_shots": ["SHOT_07"]}],
                }
            },
        )
        plan = bk.plan_blocky_scene(tl)
        self.assertEqual(plan, [], f"Expected all excluded shots to yield 0 blocky props, got {plan}")

    def test_transition_curves_deterministic_and_js_parity(self):
        samples = [bk.ease_out_back_106(i / 200.0) for i in range(201)]
        self.assertAlmostEqual(samples[0], 0.0, places=5)
        self.assertAlmostEqual(samples[-1], 1.0, places=5)
        self.assertLessEqual(max(samples), 1.06)

        # Boundary / stagger / shrink monotonicity
        self.assertEqual(bk.evaluate_blocky_transition(4.99, 5.0, 10.0)["scale_mul"], 0.0)
        self.assertEqual(bk.evaluate_blocky_transition(10.0, 5.0, 10.0)["scale_mul"], 0.0)
        self.assertEqual(bk.evaluate_blocky_transition(5.10, 5.0, 10.0, enter_delay_s=0.15)["scale_mul"], 0.0)
        self.assertGreater(bk.evaluate_blocky_transition(5.25, 5.0, 10.0, enter_delay_s=0.15)["scale_mul"], 0.0)
        exit_vals = [bk.evaluate_blocky_transition(9.65 + k * 0.05, 5.0, 10.0)["scale_mul"] for k in range(7)]
        self.assertTrue(all(exit_vals[i] >= exit_vals[i + 1] for i in range(len(exit_vals) - 1)), exit_vals)

        # Node runtime parity check
        probe_times = [5.0, 5.08, 5.20, 5.30, 5.45, 7.5, 9.65, 9.82, 9.95, 10.0]
        js_cmd = (
            "globalThis.Cesium=undefined;"
            f"require({json.dumps(str(ROOT / 'engine' / 'cinematic_earth_web' / 'entity3d_runtime.js'))});"
            f"const ts={json.dumps(probe_times)};"
            "const out=ts.map(t=>globalThis.VebayEntity3DRuntime.evaluateBlockyTransition(t,5.0,10.0,{enter_delay_s:0.06}));"
            "console.log(JSON.stringify(out));"
        )
        raw = subprocess.check_output(["node", "-e", js_cmd], text=True)
        js_vals = json.loads(raw)
        for t, js_v in zip(probe_times, js_vals):
            py_v = bk.evaluate_blocky_transition(t, 5.0, 10.0, enter_delay_s=0.06)
            for key in ("scale_mul", "alpha", "sink_frac", "reveal"):
                self.assertAlmostEqual(py_v[key], js_v[key], places=5, msg=(t, key, py_v, js_v))

    def test_image_url_none_opt_out_and_contextual_3d_deduplication(self):
        import tempfile
        from build_episode import apply_preset_to_timeline
        from backend.script_preflight import sanitize_authored_script
        from engine.editorial_policy import load_preset
        from engine.entity_3d.generalized_3d_director import (
            prepare_3d_styled_timeline,
            synthesize_contextual_entity_3d_schedule,
        )
        from engine.universal_script_parser import parse_script

        self.assertEqual(
            bk.pick_vehicle_variant("maritime", "Tàu container blocky đi từ Chancay sang Thượng Hải"),
            bk.CONTAINER_SHIP,
        )
        md = (
            "EPISODE_ID: EP_TEST_AUDIT26_OPT_OUT\n"
            "FORMAT: 9:16\nFPS: 60\nSCENE_TYPE: map_studio_stage\n\n"
            "SHOT 01 | 00:00–00:05\n"
            "VOICE: Tuyến đường sắt mới mở đầu.\n"
            "HÌNH ẢNH: Ảnh vệ tinh Đông Nam Á.\n"
            "IMAGE_URL: none\nPOPUP: MỞ ĐẦU\nSFX: soft_pop\n"
            "MOTION RULE: kinetic_headline\nCAMERA RULE: wide_establish\n\n"
            "SHOT 02 | 00:05–00:11\n"
            "VOICE: Đường sắt Lào Cai nối thẳng ra cảng Hải Phòng.\n"
            "HÌNH ẢNH: Tuyến đường sắt đi qua Côn Minh và Lào Cai.\n"
            "IMAGE_URL: none\nPOPUP: HÀNH LANG MỚI\nSFX: train_pass\n"
            "MOTION RULE: border_trace\nCAMERA RULE: smooth_fly_to\n\n"
            "SHOT 03 | 00:11–00:17\n"
            "VOICE: Hàng từ Côn Minh nối ra cảng Hải Phòng của tàu hàng.\n"
            "HÌNH ẢNH: Cảng nước sâu miền Bắc kết nối tuyến hàng hải.\n"
            "IMAGE_URL: none\nPOPUP: RA CẢNG BIỂN\nSFX: ship_wake\n"
            "MOTION RULE: fly_to\nCAMERA RULE: gentle_pan\n\n"
            "SHOT 04 | 00:17–00:23\n"
            "VOICE: Tàu cao tốc chạy khổ ray tiêu chuẩn.\n"
            "HÌNH ẢNH: Duyên hải miền Trung với đoàn tàu chạy dọc bờ biển.\n"
            "IMAGE_URL: none\nPOPUP: KHỔ RAY 1.435 MM\nSFX: train_pass\n"
            "MOTION RULE: data_callout\nCAMERA RULE: gentle_orbit\n\n"
            "SHOT 05 | 00:23–00:29\n"
            "VOICE: Đoàn tàu tốc độ cao tiếp tục lướt qua miền Trung.\n"
            "HÌNH ẢNH: Đèo núi miền Trung với đường đôi khổ tiêu chuẩn.\n"
            "IMAGE_URL: none\nPOPUP: TỐC ĐỘ CAO\nSFX: train_pass\n"
            "MOTION RULE: zoom_out\nCAMERA RULE: pull_back_context\n\n"
            "SHOT 06 | 00:29–00:35\n"
            "VOICE: Bạn muốn đi tỉnh nào đầu tiên?\n"
            "HÌNH ẢNH: Toàn cảnh khu vực.\n"
            "IMAGE_URL: none\nPOPUP: CÂU HỎI\nSFX: tiny_chime\n"
            "MOTION RULE: hold\nCAMERA RULE: overhead_locked\n"
        )
        repaired, _ = sanitize_authored_script(md, "EP_TEST_AUDIT26_OPT_OUT", root=ROOT)
        self.assertIn("ASSET URL: none", repaired)
        with tempfile.TemporaryDirectory() as td:
            ep_dir = Path(td) / "EP_TEST_AUDIT26_OPT_OUT"
            ep_dir.mkdir(parents=True, exist_ok=True)
            (ep_dir / "SCRIPT.MD").write_text(repaired, encoding="utf-8")
            tl = parse_script(ep_dir)
            self.assertTrue(all(s.get("suppress_auto_photo") for s in tl["shots"]))
            sch = synthesize_contextual_entity_3d_schedule(tl, folder=None)
            rail_shots = [item for item in sch if item.get("domain") == "rail"]
            self.assertEqual([item["shot_ids"][0] for item in rail_shots], ["SHOT_02", "SHOT_04"])
            maritime_shots = [item for item in sch if item.get("domain") == "maritime"]
            self.assertEqual(len(maritime_shots), 1)
            lon_m, lat_m = maritime_shots[0]["corridor_points"][0]
            self.assertGreater(lon_m, 105.0)
            self.assertLess(lat_m, 23.0)
            styled = prepare_3d_styled_timeline(
                tl,
                json.loads(json.dumps(load_preset("vebay_v23_3d"))),
                ep_dir,
                apply_base_preset_fn=apply_preset_to_timeline,
            )
            for s in styled["shots"]:
                ov_types = {str(o.get("type") or "") for o in (s.get("overlays") or [])}
                self.assertNotIn("documentary_photo_callout", ov_types)
                self.assertNotIn("reference_photo", ov_types)

    def test_editorial_stat_hero_trailing_year_and_safe_zone_fallback(self):
        from PIL import Image
        from engine.editorial_overlays_v18 import editorial_stat_hero

        long_stress = "CÔNG SUẤT VƯỢT TRỘI TOÀN HÀNH LANG KINH TẾ CHIẾN LƯỢC"
        for size in ((540, 960), (720, 1280), (1080, 1920)):
            for txt in ("MỤC TIÊU XONG NĂM 2030", long_stress):
                canvas = Image.new("RGBA", size, (0, 0, 0, 0))
                editorial_stat_hero(
                    canvas,
                    {
                        "type": "editorial_stat_hero",
                        "value_text": txt,
                        "subtitle": "CỬA NGÕ LOGISTICS MIỀN BẮC ĐÔNG NAM Á",
                        "art_direction": "curious_earth",
                    },
                    0.75,
                    1.0,
                    {},
                )
                self.assertGreater(canvas.getbbox()[3], canvas.getbbox()[1])


if __name__ == "__main__":
    unittest.main()
