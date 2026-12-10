import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

from backend import local_studio_api as studio
from backend.local_studio_api import app, initialize
from build_episode import apply_preset_to_timeline
from engine import media_warehouse
from engine.editorial_policy import load_preset
from engine.hybrid_map_assets import ensure_satellite_map_layer
from engine.sfx_engine import plan_event_sfx

ROOT = Path(__file__).resolve().parents[1]


def _hermetic_flag_png(svg_path: Path) -> Path:
    png = svg_path.with_suffix(".png")
    png.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (60, 45), (20, 90, 160, 255)).save(png)
    return png


class StudioPresetApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._state_temp = tempfile.TemporaryDirectory()
        state_dir = Path(cls._state_temp.name)
        wh_dir = state_dir / "media_warehouse"
        cls._patches = (
            patch.object(studio, "STATE", state_dir),
            patch.object(studio, "DB_PATH", state_dir / "studio.sqlite3"),
            patch.object(studio, "WAREHOUSE", wh_dir),
            patch.object(media_warehouse, "WAREHOUSE", wh_dir),
            patch.object(media_warehouse, "FILES", wh_dir / "files"),
            patch.object(media_warehouse, "CATALOG", wh_dir / "catalog.json"),
            patch.object(media_warehouse, "SOURCES", wh_dir / "sources.json"),
        )
        for p in cls._patches:
            p.start()
        initialize()
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.close()
        for p in reversed(cls._patches):
            p.stop()
        cls._state_temp.cleanup()

    def test_presets_endpoint_returns_three_reference_styles_and_rubric(self):
        res = self.client.get("/api/v1/presets")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        names = {item["name"] for item in data["items"]}
        self.assertEqual(names, {"vebay_master", "geoglobe", "varykhampha", "mapmath"})
        self.assertEqual(data["items"][0]["name"], "vebay_master")
        self.assertEqual(data["rubric"]["total_points"], 100)

    def _seed_hermetic_benchmark_project(self, episodes_root: Path, ep_id: str = "EP_TEST_BENCH_FIXTURE") -> None:
        import numpy as np

        ep_dir = episodes_root / ep_id
        renders_dir = ep_dir / "renders"
        renders_dir.mkdir(parents=True, exist_ok=True)
        (ep_dir / "script.md").write_text(f"EPISODE_ID: {ep_id}\nFORMAT: 9:16\nFPS: 60\n", encoding="utf-8")

        rng = np.random.default_rng(42)
        sheet_pixels = rng.integers(20, 235, size=(180, 320, 3), dtype=np.uint8)
        for key, score, status in (
            ("baseline", 63.0, "FAIL"),
            ("geoglobe", 100.0, "PASS"),
            ("varykhampha", 100.0, "PASS"),
            ("mapmath", 100.0, "PASS"),
        ):
            bench_dir = ep_dir / "reports" / "benchmarks" / key
            bench_dir.mkdir(parents=True, exist_ok=True)
            mp4 = renders_dir / f"prototype_2shots_{key}.mp4"
            mp4.write_bytes(b"\x00" * 1_050_000)
            Image.fromarray(sheet_pixels).save(bench_dir / "contact_sheet.png", format="PNG")
            (bench_dir / "shot_edit_plan.json").write_text(json.dumps({"status": "PASS", "shots": []}), encoding="utf-8")
            (bench_dir / "benchmark_report.json").write_text(
                json.dumps({"preset": key, "total_score": score, "status": status}),
                encoding="utf-8",
            )
        stamp = studio.now()
        with studio.db() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",
                (ep_id, ep_id, "RENDERED", "9:16", "1080p", "Cinematic Earth + NASA", "Vietnamese", 0, stamp, stamp),
            )

    def test_project_benchmarks_returns_baseline_and_three_passing_presets_with_media(self):
        ep_id = "EP_TEST_BENCH_FIXTURE"
        with tempfile.TemporaryDirectory() as tmp:
            episodes_root = Path(tmp) / "episodes"
            with patch.object(studio, "EPISODES", episodes_root):
                self._seed_hermetic_benchmark_project(episodes_root, ep_id)
                try:
                    res = self.client.get(f"/api/v1/projects/{ep_id}/benchmarks")
                    self.assertEqual(res.status_code, 200)
                    items = {item["key"]: item for item in res.json()["items"]}
                    self.assertEqual(set(items), {"baseline", "geoglobe", "varykhampha", "mapmath"})
                    self.assertEqual(items["baseline"]["report"]["total_score"], 63.0)
                    self.assertEqual(items["baseline"]["report"]["status"], "FAIL")
                    for key in ("geoglobe", "varykhampha", "mapmath"):
                        entry = items[key]
                        self.assertEqual(entry["report"]["total_score"], 100.0)
                        self.assertEqual(entry["report"]["status"], "PASS")
                        video_res = self.client.get(entry["video_url"])
                        self.assertEqual(video_res.status_code, 200)
                        self.assertIn("video/mp4", video_res.headers.get("content-type", ""))
                        self.assertGreater(len(video_res.content), 1_000_000)
                        sheet_res = self.client.get(entry["contact_sheet_url"])
                        self.assertEqual(sheet_res.status_code, 200)
                        self.assertIn("image/png", sheet_res.headers.get("content-type", ""))
                        self.assertGreater(len(sheet_res.content), 10_000)
                finally:
                    with studio.db() as conn:
                        conn.execute("DELETE FROM projects WHERE id=?", (ep_id,))

    def test_jobs_rejects_unknown_preset(self):
        ep_id = "EP_TEST_BENCH_FIXTURE"
        with tempfile.TemporaryDirectory() as tmp:
            episodes_root = Path(tmp) / "episodes"
            with patch.object(studio, "EPISODES", episodes_root):
                self._seed_hermetic_benchmark_project(episodes_root, ep_id)
                try:
                    res = self.client.post(
                        "/api/v1/jobs",
                        json={
                            "project_id": ep_id,
                            "kind": "BENCHMARK_PRESET",
                            "preset": "invalid_style",
                        },
                    )
                    self.assertEqual(res.status_code, 422)
                finally:
                    with studio.db() as conn:
                        conn.execute("DELETE FROM projects WHERE id=?", (ep_id,))

    def test_benchmark18_summary_lists_all_ten_scenarios_and_rejects_bad_profile(self):
        res = self.client.get("/api/v1/benchmark18/summary")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["count"], 10)
        self.assertEqual(data["audio_listening_status"], "AUDIO_LISTENING_PENDING")
        ids = [item["episode_id"] for item in data["items"]]
        self.assertEqual(len(ids), 10)
        self.assertIn("VEBAY_BENCH_09_COMPARISON", data["holdout_ids"])
        self.assertIn("VEBAY_BENCH_10_DOCUMENTARY", data["holdout_ids"])
        bad = self.client.post(
            "/api/v1/jobs",
            json={"project_id": "VEBAY_BENCH_01_TECTONIC", "kind": "VEBAY18_RUN", "profile": "Z"},
        )
        self.assertEqual(bad.status_code, 422)

    def test_list_jobs_exposes_output_url_and_log_tail(self):
        res = self.client.get("/api/v1/jobs?limit=5")
        self.assertEqual(res.status_code, 200)
        for item in res.json()["items"]:
            self.assertIn("output_url", item)
            self.assertNotIn("output_path", item)
            self.assertIn("log_tail", item)

    def test_scripted_cameras_do_not_propagate_globe_to_shot_2_and_frame_vietnam(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            shots = [
                {
                    "id": "SHOT_01", "scene_type": "map_studio_stage",
                    "motion_rule": "earth_reveal, border_trace, hold",
                    "camera_rule": "wide_reveal",
                    "visual": "Vẽ viền quốc gia Việt Nam.", "voice": "Việt Nam.",
                },
                {
                    "id": "SHOT_02", "scene_type": "map_studio_stage",
                    "motion_rule": "border_trace, hold",
                    "camera_rule": "overhead_locked",
                    "visual": "Khoanh quốc gia Singapore.", "voice": "Singapore.",
                },
            ]
            with patch("engine.script_country_flags._rasterize", side_effect=_hermetic_flag_png):
                scene = ensure_satellite_map_layer(ep, {}, shots, "9:16")
            cam_shots = scene["map_layer"]["shots"]
            self.assertEqual(cam_shots["SHOT_01"]["projection"], "globe")
            self.assertEqual(cam_shots["SHOT_02"]["projection"], "equirectangular")
            self.assertNotIn("range_start", cam_shots["SHOT_02"])
            # Framing must center around Vietnam/Southeast Asia (~102-110E), not Africa (0E).
            self.assertGreater(cam_shots["SHOT_01"]["framing_end"]["lon_min"], 85.0)
            self.assertLess(cam_shots["SHOT_01"]["framing_end"]["lon_max"], 130.0)

    def test_preset_timeline_is_data_driven_with_long_vietnamese_narration(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            timeline = {
                "episode_id": "EP_TEST_VN", "width": 1080, "height": 1920, "fps": 60,
                "shots": [
                    {
                        "id": "SHOT_01", "start_frame": 0, "end_frame": 480,
                        "voice": "Từ vùng biển miền Trung Việt Nam đến cửa ngõ hàng hải Đông Nam Á, tuyến tàu biển kết nối hơn sáu mươi phần trăm lưu lượng thương mại quốc tế.",
                        "visual": "Vẽ viền Việt Nam cùng tuyến hàng hải trọng yếu trên Biển Đông.",
                        "popup": "60% THƯƠNG MẠI",
                    },
                    {
                        "id": "SHOT_02", "start_frame": 480, "end_frame": 960,
                        "voice": "Singapore nắm giữ nút cổ chai chiến lược tại eo biển Malacca, nơi hàng vạn tàu container đi qua mỗi năm không ngừng nghỉ.",
                        "visual": "Phóng cận eo biển nối Việt Nam và Singapore cùng các điểm cảng trung chuyển lớn.",
                        "popup": "EO BIỂN MALACCA",
                    },
                ],
                "scene": {"map_layer": {
                    "countries": [
                        {"name": "Vietnam", "iso_a3": "VNM", "reveal_shot": "SHOT_01", "reveal_start": 0.1, "reveal_end": 0.45},
                        {"name": "Singapore", "iso_a3": "SGP", "reveal_shot": "SHOT_02", "reveal_start": 0.1, "reveal_end": 0.45},
                    ],
                }},
            }
            for preset_name in ("geoglobe", "varykhampha", "mapmath"):
                preset = load_preset(preset_name)
                styled = apply_preset_to_timeline(timeline, preset, ep)
                dump = json.dumps(styled, ensure_ascii=False)
                self.assertNotIn("NHẬT", dump)
                self.assertNotIn("HÀN QUỐC", dump)
                plan_path = ep / "reports" / "benchmarks" / preset_name / "shot_edit_plan.json"
                plan = json.loads(plan_path.read_text(encoding="utf-8"))
                self.assertEqual(plan["status"], "PASS", preset_name)
                for sh in styled["shots"]:
                    captions = [o for o in sh["overlays"] if o.get("type") == "semantic_caption"]
                    self.assertEqual(captions, [], f"{preset_name} emitted unexpected subtitles")
                sfx_plan = plan_event_sfx(plan, preset)
                self.assertTrue(all(not ev.get("event_type", "").endswith(":exit") for ev in sfx_plan))

    def test_consecutive_script_saves_preserve_exact_lf_revision_without_409(self):
        import shutil
        from backend.local_studio_api import ROOT, db as api_db

        res = self.client.post("/api/v1/projects", json={"name": "REV TEST"})
        self.assertEqual(res.status_code, 201)
        pid = res.json()["id"]
        try:
            g0 = self.client.get(f"/api/v1/projects/{pid}/script")
            self.assertEqual(g0.status_code, 200)
            rev0 = g0.json()["revision"]
            md1 = f"EPISODE_ID: {pid}\nFORMAT: 9:16\nFPS: 60\nSCENE_TYPE: map_studio_stage\n\n## SHOT 01 — 00:00–00:05\nVOICE: Xin chào Việt Nam.\nHÌNH ẢNH: Vẽ viền Việt Nam.\nCHARACTERS:\nPOPUP: VIỆT NAM\nSFX: whoosh\nMOTION RULE: earth_reveal, border_trace\nCAMERA RULE: wide_reveal\nSCENE TYPE: map_studio_stage\n"
            p1 = self.client.put(f"/api/v1/projects/{pid}/script", json={"markdown": md1, "expected_revision": rev0})
            self.assertEqual(p1.status_code, 200)
            rev1 = p1.json()["revision"]
            md2 = md1 + "\n## SHOT 02 — 00:05–00:10\nVOICE: Đến Singapore.\nHÌNH ẢNH: Khoanh Singapore.\nCHARACTERS:\nPOPUP: SINGAPORE\nSFX: pop\nMOTION RULE: border_trace\nCAMERA RULE: overhead_locked\nSCENE TYPE: map_studio_stage\n"
            p2 = self.client.put(f"/api/v1/projects/{pid}/script", json={"markdown": md2, "expected_revision": rev1})
            self.assertEqual(p2.status_code, 200)
        finally:
            shutil.rmtree(ROOT / "episodes" / pid, ignore_errors=True)
            with api_db() as conn:
                conn.execute("DELETE FROM jobs WHERE project_id=?", (pid,))
                conn.execute("DELETE FROM projects WHERE id=?", (pid,))

    def test_satellite_preflight_covers_per_shot_diagonal_pan_tiles(self):
        from unittest.mock import patch
        from engine.cinematic_earth_renderer import build_runtime_config
        from engine.geographic_integrity import audit_geographic_integrity
        from engine.satellite_imagery import prepare_satellite_imagery
        from engine.satellite_tile_engine import TileRef, visible_tiles
        from engine.imagery_providers import provider

        with tempfile.TemporaryDirectory(dir=ROOT / "episodes") as tmp:
            ep = Path(tmp)
            shots = [
                {
                    "id": "SHOT_01", "start_frame": 0, "end_frame": 300,
                    "scene_type": "map_studio_stage",
                    "motion_rule": "earth_reveal, border_trace, hold",
                    "camera_rule": "wide_reveal",
                    "visual": "Vẽ viền Việt Nam.", "voice": "Việt Nam.",
                },
                {
                    "id": "SHOT_02", "start_frame": 300, "end_frame": 600,
                    "scene_type": "map_studio_stage",
                    "motion_rule": "border_trace, hold",
                    "camera_rule": "overhead_locked",
                    "visual": "Khoanh quốc gia Singapore.", "voice": "Singapore.",
                },
            ]
            with patch("engine.script_country_flags._rasterize", side_effect=_hermetic_flag_png):
                scene = ensure_satellite_map_layer(ep, {}, shots, "9:16")
            tl = {"episode_id": ep.name, "width": 1080, "height": 1920, "fps": 60, "total_frames": 600, "scene": scene, "shots": shots}
            audit_geographic_integrity(ep, tl)
            captured_tiles: set[TileRef] = set()

            def _fake_barrier(_prov, tiles, _croot, *, final, workers=4):
                captured_tiles.update(tiles)
                return {
                    "provider_id": "nasa_gibs_blue_marble",
                    "required_tile_count": len(captured_tiles),
                    "loaded_tile_count": len(captured_tiles),
                    "missing_tile_count": 0,
                    "failed_tile_count": 0,
                    "cache_hits": len(captured_tiles),
                    "downloads": 0,
                    "final_ready": True,
                    "failures": [],
                }

            with patch("engine.satellite_imagery.readiness_barrier", side_effect=_fake_barrier):
                prepare_satellite_imagery(ep, tl, final=True)
            rt = build_runtime_config(ep, tl)
            rects = rt["tiles"]["rectangles"]
            self.assertGreaterEqual(len(rects), 2)
            sel = provider("nasa_gibs_blue_marble")
            for rect in rects:
                cov = {"lon_min": rect["west"], "lon_max": rect["east"], "lat_min": rect["south"], "lat_max": rect["north"]}
                for t in visible_tiles(cov, int(rect["max_level"]), sel.tile_size):
                    self.assertIn(t, captured_tiles, f"Tile {t} missing from preflight union")

            # Wide global framings must skip zoom < 5 plans (already served globally) and clamp >= 360 deg wraps.
            tl_wide = json.loads(json.dumps(tl))
            rt_meta = tl_wide["scene"]["map_layer"]["imagery_runtime"]
            rt_meta["plans"] = {
                "SHOT_01": {
                    "render_zoom": 4,
                    "keyframes": [{"coverage_framing": {"lon_min": -330.0, "lon_max": 370.0, "lat_min": -85.0, "lat_max": 85.0}}],
                },
                "SHOT_02": {
                    "render_zoom": 6,
                    "keyframes": [{"coverage_framing": {"lon_min": -290.0, "lon_max": 340.0, "lat_min": -85.0, "lat_max": 85.0}}],
                },
            }
            rt_wide = build_runtime_config(ep, tl_wide)
            self.assertEqual(len(rt_wide["tiles"]["rectangles"]), 1)
            wide_rect = rt_wide["tiles"]["rectangles"][0]
            self.assertEqual(wide_rect["min_level"], 6)
            self.assertEqual(wide_rect["max_level"], 6)
            self.assertEqual((wide_rect["west"], wide_rect["east"]), (-180.0, 180.0))

    def test_compact_phrase_keeps_full_vietnamese_strip_with_en_dash(self):
        from build_episode import _compact_phrase

        self.assertEqual(
            _compact_phrase("CLAIM – CƠ CHẾ – KẾT QUẢ", 6, 36),
            "CLAIM – CƠ CHẾ – KẾT QUẢ",
        )

    def test_split_caption_clauses_eliminates_short_orphan_vietnamese_tails(self):
        from build_episode import _split_caption_clauses
        from engine.editorial_copy import VN_DANGLING_WORDS, _norm_token
        from engine.universal_script_parser import parse_script

        text = (
            "Từ bờ biển dài hơn ba nghìn hai trăm kilômét của Việt Nam, "
            "hàng hải Đông Nam Á nắm giữ hơn sáu mươi phần trăm dòng tàu biển toàn cầu."
        )
        clauses = _split_caption_clauses(text)
        self.assertGreaterEqual(len(clauses), 2)
        for idx, clause in enumerate(clauses):
            self.assertGreaterEqual(len(clause.split()), 4, f"Orphan tail: {clause!r}")
            if idx < len(clauses) - 1:
                last_tok = _norm_token(clause.split()[-1])
                self.assertNotIn(last_tok, VN_DANGLING_WORDS, f"Dangling tail word in {clause!r}")

        timeline = parse_script(Path("episodes/EP_058_NEW_PROJECTEP_E2E_VN_FULLSTACK_261204_202817"))
        self.assertEqual(timeline["scene"]["character_render_mode"], "DISABLED")
        for shot in timeline["shots"]:
            self.assertEqual(shot["characters"], [])

    def test_editorial_copy_and_vebay_master_generalize_across_diverse_topics(self):
        from engine.editorial_copy import VN_DANGLING_WORDS, _norm_token, extract_vietnamese_stat, split_caption_clauses

        self.assertEqual(extract_vietnamese_stat("đạt tốc độ 320 km/h trên đường ray"), "320 KM/H")
        self.assertEqual(extract_vietnamese_stat("chiều dài kênh đào 82 km nối hai đại dương"), "82 KM")
        self.assertEqual(extract_vietnamese_stat("bờ biển dài hơn ba nghìn hai trăm kilômét của vùng vịnh"), "3.200 KM")
        self.assertEqual(extract_vietnamese_stat("nắm giữ hơn sáu mươi phần trăm lượng hàng"), "60%")
        self.assertEqual(extract_vietnamese_stat("nơi hàng vạn siêu tàu container đi qua"), "10.000+ TÀU")
        self.assertEqual(extract_vietnamese_stat("Hai mảng kiến tạo tách rời giữa Đại Tây Dương."), "")

        preset = load_preset("vebay_master")
        scenarios = [
            ("Iceland", "Hai mảng kiến tạo Á-Âu và Bắc Mỹ tách rời dần giữa Đại Tây Dương khiến địa hình nứt toác qua từng thế kỷ.", "TÁCH MẢNG KIẾN TẠO", False),
            ("Arctic", "Chuyến bay đường dài vượt qua vòng Bắc Cực rút ngắn ba giờ hành trình so với tuyến truyền thống.", "ĐƯỜNG BAY BẮC CỰC", True),
            ("Panama", "Kênh đào Panama dài 82 km nâng những con tàu container khổng lồ qua bậc thang âu tàu nối hai đại dương.", "82 KM ÂU TÀU", True),
            ("Shinkansen", "Tàu cao tốc Shinkansen đạt vận tốc 320 km/h nhờ hệ thống ray hàn liền và mũi khí động học kéo dài.", "320 KM/H", True),
            ("Maritime", "Từ bờ biển dài hơn ba nghìn hai trăm kilômét của khu vực, dòng tàu biển giữ sáu mươi phần trăm thương mại toàn cầu.", "60% THƯƠNG MẠI", True),
        ]
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            for tag, voice, popup, expect_stat in scenarios:
                ep = Path(tmp) / tag
                ep.mkdir(parents=True, exist_ok=True)
                clauses = split_caption_clauses(voice)
                for idx, clause in enumerate(clauses):
                    self.assertGreaterEqual(len(clause.split()), 3, f"{tag} orphan clause: {clause!r}")
                    if idx < len(clauses) - 1:
                        self.assertNotIn(_norm_token(clause.split()[-1]), VN_DANGLING_WORDS, f"{tag} dangling in {clause!r}")
                timeline = {
                    "episode_id": f"EP_GEN_{tag.upper()}", "width": 1080, "height": 1920, "fps": 60,
                    "shots": [
                        {"id": "SHOT_01", "start_frame": 0, "end_frame": 420, "voice": voice, "visual": voice, "popup": popup},
                        {"id": "SHOT_02", "start_frame": 420, "end_frame": 840, "voice": voice, "visual": voice, "popup": popup},
                    ],
                    "scene": {"map_layer": {"countries": [{"name": "Japan", "display_name": "Nhật Bản", "iso_a3": "JPN", "reveal_shot": "SHOT_01"}]}},
                }
                styled = apply_preset_to_timeline(timeline, preset, ep)
                dump = json.dumps(styled, ensure_ascii=False)
                for bad_frag in ("CẢNH", "ĐI QUA MỖI", "MỖI NĂM", "\"CẦU\""):
                    self.assertNotIn(bad_frag, dump, f"{tag} leaked broken fragment {bad_frag}")
                plan = json.loads((ep / "reports" / "benchmarks" / "vebay_master" / "shot_edit_plan.json").read_text(encoding="utf-8"))
                self.assertEqual(plan["status"], "PASS", tag)
                for sh in styled["shots"]:
                    overlays = sh["overlays"]
                    captions = [o for o in overlays if o.get("type") == "semantic_caption"]
                    self.assertEqual(captions, [], f"{tag} emitted unexpected subtitles")
                    if expect_stat:
                        self.assertTrue(
                            any(o.get("type") in {
                                "editorial_stat_hero", "data_callout", "radial_stat_gauge",
                                "ocean_depth_profile", "orbital_altitude_diagram",
                                "strait_width_caliper", "river_confluence_diagram",
                            } for o in overlays),
                            f"{tag} missing stat callout",
                        )
                    # Ensure top overlays (y < 0.34) never overlap simultaneously in time.
                    top_focus = [
                        o for o in overlays
                        if o.get("type") in {"teaser_strip", "data_callout", "editorial_stat_hero", "kinetic_headline"}
                        or (o.get("type") == "map_tape_label" and float(o.get("y", 0.5)) < 0.34)
                    ]
                    for i in range(len(top_focus)):
                        for j in range(i + 1, len(top_focus)):
                            a, b = top_focus[i], top_focus[j]
                            self.assertTrue(
                                float(a["end"]) <= float(b["delay"]) + 1e-6 or float(b["end"]) <= float(a["delay"]) + 1e-6,
                                f"{tag} overlapping top overlays: {a} vs {b}",
                            )
        from build_episode import _compact_phrase
        self.assertEqual(_compact_phrase("hơn một vạn siêu tàu container", 4, 30), "siêu tàu container")

    def test_initialize_preserves_live_owner_pid_jobs_and_marks_dead_jobs(self):
        import os
        import uuid
        from backend.local_studio_api import db as api_db, now

        live_jid = f"testlive_{uuid.uuid4().hex[:8]}"
        dead_jid = f"testdead_{uuid.uuid4().hex[:8]}"
        stamp = now()
        pid_proj = "EP_058_NEW_PROJECTEP_E2E_VN_FULLSTACK_261204_202817"
        try:
            with api_db() as conn:
                conn.execute(
                    "INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (live_jid, pid_proj, "BENCHMARK_PRESET", "RUNNING", "MAP_RENDER", "Live", 10, 100, None, "test.log", None, 0, stamp, stamp, os.getpid()),
                )
                conn.execute(
                    "INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (dead_jid, pid_proj, "BENCHMARK_PRESET", "RUNNING", "MAP_RENDER", "Dead", 10, 100, None, "test.log", None, 0, stamp, stamp, 9999999),
                )
            initialize()
            with api_db() as conn:
                live_row = conn.execute("SELECT status, stage FROM jobs WHERE id=?", (live_jid,)).fetchone()
                dead_row = conn.execute("SELECT status, stage FROM jobs WHERE id=?", (dead_jid,)).fetchone()
            self.assertEqual(live_row["status"], "RUNNING")
            self.assertEqual(dead_row["status"], "FAILED")
            self.assertEqual(dead_row["stage"], "INTERRUPTED")
        finally:
            with api_db() as conn:
                conn.execute("DELETE FROM jobs WHERE id IN (?,?)", (live_jid, dead_jid))

    def test_script_country_flags_adds_valid_illustrative_connector_and_vietnamese_display_names(self):
        from engine.geographic_integrity import audit_geographic_integrity

        with tempfile.TemporaryDirectory(dir=ROOT / "episodes") as tmp:
            ep = Path(tmp)
            shots = [
                {
                    "id": "SHOT_01", "start_frame": 0, "end_frame": 300,
                    "scene_type": "map_studio_stage",
                    "motion_rule": "earth_reveal, border_trace, hold",
                    "camera_rule": "wide_reveal",
                    "visual": "Vẽ viền quốc gia Japan.", "voice": "Nhật Bản.",
                },
                {
                    "id": "SHOT_02", "start_frame": 300, "end_frame": 600,
                    "scene_type": "map_studio_stage",
                    "motion_rule": "border_trace, hold",
                    "camera_rule": "overhead_locked",
                    "visual": "Khoanh quốc gia Australia trên tuyến hàng hải.",
                    "voice": "Tuyến tàu kết nối sang Úc mỗi năm.",
                },
            ]
            with patch("engine.script_country_flags._rasterize", side_effect=_hermetic_flag_png):
                scene = ensure_satellite_map_layer(ep, {}, shots, "9:16")
            ml = scene["map_layer"]
            countries = {c["iso_a3"]: c for c in ml.get("countries", [])}
            self.assertEqual(countries["JPN"]["display_name"], "Nhật Bản")
            self.assertEqual(countries["AUS"]["display_name"], "Úc")
            self.assertIn("label_lon", countries["JPN"])
            routes = ml.get("routes", [])
            self.assertEqual(len(routes), 1)
            self.assertEqual(routes[0]["fact_status"], "illustrative")
            self.assertTrue(routes[0]["schematic"])
            self.assertEqual(routes[0]["disclosure_label"], "TUYẾN MINH HỌA")
            tl = {"episode_id": ep.name, "width": 1080, "height": 1920, "fps": 60, "total_frames": 600, "scene": scene, "shots": shots}
            audit = audit_geographic_integrity(ep, tl)
            self.assertEqual(audit["status"], "PASS")

    def test_initialize_marks_stale_instance_even_if_pid_reused(self):
        import os
        import uuid
        from backend.local_studio_api import BACKEND_INSTANCE_ID, db as api_db, now

        reused_jid = f"testinst_{uuid.uuid4().hex[:8]}"
        stamp = now()
        pid_proj = "EP_058_NEW_PROJECTEP_E2E_VN_FULLSTACK_261204_202817"
        try:
            with api_db() as conn:
                conn.execute(
                    "INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (reused_jid, pid_proj, "BENCHMARK_PRESET", "RUNNING", "MAP_RENDER", "Reused", 10, 100, None, "test.log", None, 0, stamp, stamp, os.getpid()),
                )
                conn.execute(
                    "INSERT OR REPLACE INTO job_runtime(job_id, owner_instance, child_pid, child_birth) VALUES(?,?,?,?)",
                    (reused_jid, f"stale_{BACKEND_INSTANCE_ID}", os.getpid(), None),
                )
            initialize()
            with api_db() as conn:
                row = conn.execute("SELECT status, stage FROM jobs WHERE id=?", (reused_jid,)).fetchone()
            self.assertEqual(row["status"], "FAILED")
            self.assertEqual(row["stage"], "INTERRUPTED")
        finally:
            with api_db() as conn:
                conn.execute("DELETE FROM job_runtime WHERE job_id=?", (reused_jid,))
                conn.execute("DELETE FROM jobs WHERE id=?", (reused_jid,))

    def test_benchmark18_summary_isolates_corrupt_json(self):
        import shutil
        from backend.local_studio_api import EPISODES, db as api_db

        corrupt_dir = EPISODES / "VEBAY_BENCH_99_CORRUPT_TEST"
        try:
            (corrupt_dir / "reports").mkdir(parents=True, exist_ok=True)
            (corrupt_dir / "reports" / "vebay18_qa_report.json").write_text("{bad-json", encoding="utf-8")
            res = self.client.get("/api/v1/benchmark18/summary")
            self.assertEqual(res.status_code, 200)
            entry = next(i for i in res.json()["items"] if i["episode_id"] == "VEBAY_BENCH_99_CORRUPT_TEST")
            self.assertTrue(entry["artifact_errors"])
        finally:
            shutil.rmtree(corrupt_dir, ignore_errors=True)
            with api_db() as conn:
                conn.execute("DELETE FROM projects WHERE id=?", ("VEBAY_BENCH_99_CORRUPT_TEST",))

    def test_vo_pause_metric_ignores_leading_and_trailing_silence(self):
        import numpy as np
        from engine.production_pipeline import measure_vo_pause_seconds

        sr = 48000
        vo = np.zeros((2, sr * 5), dtype=np.float32)  # 5s total stereo
        vo[:, sr:sr * 3] = 0.1  # speech from 1.0s to 3.0s; 1s lead-in and 2s trailing outro
        self.assertEqual(measure_vo_pause_seconds(vo, sample_rate=sr), 0.0)

        # Mid-speech 0.6s gap IS measured
        vo_gap = vo.copy()
        vo_gap[:, int(sr * 1.5):int(sr * 2.1)] = 0.0
        self.assertAlmostEqual(measure_vo_pause_seconds(vo_gap, sample_rate=sr), 0.6, places=2)

    def test_multi_shot_preset_compilation_produces_diverse_non_overlapping_layouts(self):
        from tools.benchmark_comparator import _boxes_overlap
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            shots = [
                {
                    "id": f"SHOT_{i:02d}", "start_frame": (i - 1) * 360, "end_frame": i * 360,
                    "voice": f"Giai đoạn {i}: tuyến hàng hải qua {60 + i}% eo biển nối hai lục địa.",
                    "visual": "Bản đồ nổi khối khu vực eo biển.",
                    "popup": f"{60 + i}% TĂNG TỐC",
                    "motion_rule": "earth_reveal, count_up, hold" if i == 1 else "kinetic_headline, count_up, hold",
                    "camera_rule": "wide_reveal" if i == 1 else "overhead_locked",
                    "overlays": [], "sfx": ["whoosh"],
                }
                for i in range(1, 5)
            ]
            tl = {"episode_id": "EP_DIVERSE", "width": 1080, "height": 1920, "fps": 60, "total_frames": 1440, "scene": {"map_layer": {}}, "shots": shots}
            for pname in ("geoglobe", "varykhampha", "mapmath", "vebay_master"):
                styled = apply_preset_to_timeline(tl, load_preset(pname), ep)
                plan_path = ep / "reports" / "benchmarks" / pname / "shot_edit_plan.json"
                plan = json.loads(plan_path.read_text(encoding="utf-8"))
                shot_sigs = []
                rendered_types = set()
                for s in plan["shots"]:
                    items = s["layout"]
                    shot_sigs.append(tuple(it["type"] for it in items if it["type"] not in {"progress_hud", "semantic_caption"}))
                    for idx, a in enumerate(items):
                        rendered_types.add(a["type"])
                        b = a["bounds"]
                        self.assertGreaterEqual(b[0], 0.099)
                        self.assertGreaterEqual(b[1], 0.149)
                        self.assertLessEqual(b[2], 0.901)
                        self.assertLessEqual(b[3], 0.801)
                        for other in items[idx + 1:]:
                            if min(a["end_seconds"], other["end_seconds"]) - max(a["start_seconds"], other["start_seconds"]) > 0.08:
                                self.assertFalse(_boxes_overlap(b, other["bounds"]), f"{pname} {s['id']} {a['type']} vs {other['type']}")
                if pname != "vebay_master":
                    self.assertGreaterEqual(len(set(shot_sigs)), 3, f"{pname} should vary shot layouts")
                self.assertNotIn("semantic_caption", rendered_types, f"{pname} leaked subtitles")
                if pname == "vebay_master":
                    self.assertEqual(load_preset(pname)["overlay_profile"].get("editorial_mode"), "v19_cinematic")
                    self.assertNotIn("meme_asset", rendered_types)
                    self.assertNotIn("radial_stat_gauge", rendered_types)
                    self.assertNotIn("corridor_compare_banner", rendered_types)
                    self.assertTrue(
                        {"editorial_stat_hero", "kinetic_headline", "ocean_depth_profile", "orbital_altitude_diagram", "strait_width_caliper", "river_confluence_diagram"} & rendered_types,
                        f"vebay_master missing V19 editorial primitives: {rendered_types}",
                    )
                else:
                    self.assertIn("map_tape_label", rendered_types)
                required = set(load_preset(pname).get("overlay_profile", {}).get("required_types") or [])
                self.assertTrue(required <= rendered_types, f"{pname} missing required {required - rendered_types}")
                dirs = [s["transition_in"]["direction"] for s in styled["shots"][1:]]
                self.assertEqual(set(dirs), {"left", "right"})

            # Single short shot without digits must still satisfy every preset's required_types
            short_tl = {
                "episode_id": "EP_SHORT_NODIGIT", "width": 1080, "height": 1920, "fps": 60, "total_frames": 180,
                "scene": {"map_layer": {}},
                "shots": [{
                    "id": "SHOT_01", "start_frame": 0, "end_frame": 180,
                    "voice": "Eo biển chiến lược nối liền hai đại dương lớn.",
                    "visual": "Bản đồ đại dương toàn cảnh.",
                    "popup": "EO BIỂN CHIẾN LƯỢC",
                    "motion_rule": "earth_reveal, kinetic_headline, hold",
                    "camera_rule": "wide_reveal",
                    "overlays": [], "sfx": ["whoosh"],
                }],
            }
            for pname in ("geoglobe", "varykhampha", "mapmath", "vebay_master"):
                preset_cfg = load_preset(pname)
                apply_preset_to_timeline(short_tl, preset_cfg, ep)
                plan = json.loads((ep / "reports" / "benchmarks" / pname / "shot_edit_plan.json").read_text(encoding="utf-8"))
                shot_types = {it["type"] for s in plan["shots"] for it in s["layout"]}
                required = set(preset_cfg.get("overlay_profile", {}).get("required_types") or [])
                self.assertTrue(required <= shot_types, f"short {pname} missing required {required - shot_types}")

            # 7-shot non-percentage timeline under vebay_master activates 6-archetype variety,
            # both radial_stat_gauge and data_callout, finale headline, and all 4 transitions.
            seven_shots = [
                {
                    "id": f"SHOT_{i:02d}", "start_frame": (i - 1) * 420, "end_frame": i * 420,
                    "voice": f"Giai đoạn {i}: tuyến hàng hải dài hơn {2000 + i * 150} kilômét nối liền hai đại dương lớn.",
                    "visual": "Bản đồ đại dương toàn cảnh.",
                    "popup": f"CÁCH BỜ {2000 + i * 150} KM" if i < 7 else "NƠI CÔ ĐỘC NHẤT?",
                    "motion_rule": "earth_reveal, border_trace, hold" if i == 1 else "kinetic_headline, count_up, hold",
                    "camera_rule": "wide_reveal" if i == 1 else "overhead_locked",
                    "overlays": [], "sfx": ["whoosh"],
                }
                for i in range(1, 8)
            ]
            seven_tl = {"episode_id": "EP_SEVEN_MASTER", "width": 1080, "height": 1920, "fps": 60, "total_frames": 2940, "scene": {"map_layer": {}}, "shots": seven_shots}
            styled7 = apply_preset_to_timeline(seven_tl, load_preset("vebay_master"), ep)
            plan7 = json.loads((ep / "reports" / "benchmarks" / "vebay_master" / "shot_edit_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(plan7["status"], "PASS")
            all_types7 = {it["type"] for s in plan7["shots"] for it in s["layout"]}
            self.assertTrue({"editorial_stat_hero", "kinetic_headline", "map_tape_label"} <= all_types7)
            self.assertNotIn("radial_stat_gauge", all_types7)
            self.assertNotIn("corridor_compare_banner", all_types7)
            self.assertNotIn("meme_asset", all_types7)
            self.assertNotIn("semantic_caption", all_types7)
            self.assertTrue(any(ov.get("type") == "kinetic_headline" and ov.get("finale") for ov in styled7["shots"][-1]["overlays"]))
            trans7 = {s["transition_in"]["kind"] for s in styled7["shots"][1:]}
            expected_cycle = set(load_preset("vebay_master")["transitions"]["transition_cycle"])
            self.assertGreaterEqual(len(expected_cycle), 3)
            self.assertEqual(trans7, expected_cycle)

    def test_vebay_master_v2_disables_progress_hud_and_enforces_readable_dwell_and_v18_diagrams(self):
        from tools.benchmark_comparator import _boxes_overlap

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            shots_data = [
                ("Vì sao 60% tàu biển qua Malacca?", "60% TÀU BIỂN"),
                ("Hai mảng kiến tạo tách rời ở vùng nứt gãy Đông Phi.", "ĐỨT GÃY ĐÔNG PHI"),
                ("Tàu container 82 km leo thang âu tàu kênh đào Panama.", "82 KM ÂU TÀU"),
                ("Hai đảo cách 3,8 km nhưng múi giờ lệch nhau 21 giờ!", "LỆCH 21 GIỜ"),
                ("Dòng chảy sông Nile dài 6.650 km nuôi sống 95% dân AI CẬP.", "6.650 KM NILE"),
                ("Hành lang thương mại nối Ấn Độ Dương sang Thái Bình Dương.", "NÚT THẮT TỶ ĐÔ"),
                ("Băng tan Bắc Cực mở ra tuyến đường biển mới rút 40% quãng đường.", "BẮC CỰC 40%"),
                ("Tại sao máy bay tránh không bay thẳng qua đỉnh Tây Tạng 5.000 mét?", "TRÁNH TÂY TẠNG"),
                ("Điểm Nemo cách đất liền gần nhất 2.688 km giữa Thái Bình Dương.", "CÁCH BỜ 2.688 KM"),
                ("Đập Tam Hiệp trữ 39 tỷ mét khối nước làm Trái Đất chậm lại?", "39 TỶ M³ NƯỚC"),
                ("Vệ tinh bay 28.000 km/h quanh quỹ đạo Trái Đất ở độ cao 400 km.", "28.000 KM/H"),
                ("Liệu nhân loại có còn giữ được ranh giới tự nhiên này?", "CÂU TRẢ LỜI?"),
            ]
            shots = [
                {
                    "id": f"SHOT_{i:02d}", "start_frame": (i - 1) * 420, "end_frame": i * 420,
                    "voice": v, "visual": "Bản đồ địa lý 3D.", "popup": p,
                    "motion_rule": "earth_reveal, border_trace, hold" if i == 1 else "kinetic_headline, hold",
                    "camera_rule": "wide_reveal" if i == 1 else "overhead_locked",
                    "overlays": [], "sfx": ["whoosh"],
                }
                for i, (v, p) in enumerate(shots_data, start=1)
            ]
            tl = {
                "episode_id": "EP_MASTER_V2_12SHOT", "width": 1080, "height": 1920, "fps": 60,
                "total_frames": 12 * 420, "scene": {"map_layer": {}}, "shots": shots,
            }
            styled = apply_preset_to_timeline(tl, load_preset("vebay_master"), ep)
            plan = json.loads((ep / "reports" / "benchmarks" / "vebay_master" / "shot_edit_plan.json").read_text(encoding="utf-8"))
            self.assertEqual(plan["status"], "PASS")

            # 1) Zero ugly progress_hud elements anywhere
            for sh in styled["shots"]:
                self.assertNotIn("progress", sh)
                self.assertFalse(any(o.get("type") == "progress_hud" for o in sh["overlays"]))
            for sh_plan in plan["shots"]:
                self.assertIsNone(sh_plan.get("progress"))
                for idx, a in enumerate(sh_plan["layout"]):
                    self.assertNotEqual(a["type"], "progress_hud")
                    for b in sh_plan["layout"][idx + 1:]:
                        if min(a["end_seconds"], b["end_seconds"]) - max(a["start_seconds"], b["start_seconds"]) > 0.08:
                            self.assertFalse(_boxes_overlap(a["bounds"], b["bounds"]))

            # 2) Cards remain comfortably readable (>= 2.6s avg, >= 2.2s min)
            dwells = [
                float(it["end_seconds"]) - float(it["start_seconds"])
                for sh_plan in plan["shots"]
                for it in sh_plan["layout"]
            ]
            self.assertTrue(dwells)
            self.assertGreaterEqual(sum(dwells) / len(dwells), 2.6)
            self.assertGreaterEqual(min(dwells), 2.2)

            # 3) Anti-spam SFX budget & semantic v18/v19 diagrams activated automatically
            sfx_events = styled["audio"]["sfx_events"]
            self.assertLessEqual(len(sfx_events), 12)
            self.assertGreaterEqual(len(sfx_events), 6)
            all_types = {it["type"] for sh_plan in plan["shots"] for it in sh_plan["layout"]}
            self.assertTrue({"tectonic_divergence", "canal_lock_diagram", "timezone_calendar_gag", "scientific_flow_field"} <= all_types)
            self.assertNotIn("radial_stat_gauge", all_types)
            self.assertNotIn("corridor_compare_banner", all_types)
            self.assertNotIn("meme_asset", all_types)

            # 4) Duration matrix (3s, 6s, 7s, 9s, 11s): all durations pass gaps & zero-overlap,
            # 3s holds all 3 primary cards >= 2.2s, and >=6s holds 100% of cards >= 2.2s.
            preset = load_preset("vebay_master")
            for dur_sec in (3.0, 6.0, 7.0, 9.0, 11.0):
                frames = int(dur_sec * 60)
                m_shots = [
                    {
                        "id": f"SHOT_{i:02d}", "start_frame": (i - 1) * frames, "end_frame": i * frames,
                        "voice": v, "visual": "Bản đồ 3D.", "popup": p,
                        "motion_rule": "earth_reveal, hold" if i == 1 else "kinetic_headline, hold",
                        "camera_rule": "wide_reveal" if i == 1 else "overhead_locked",
                        "overlays": [], "sfx": [],
                    }
                    for i, (v, p) in enumerate([
                        ("Vì sao 60% tàu biển qua eo biển này?", "60% TÀU BIỂN"),
                        ("Hai mảng kiến tạo tách rời ở Đông Phi tạo vết nứt 3.000 km.", "3.000 KM NỨT GÃY"),
                        ("Kênh đào 82 km nâng tàu qua bậc thang âu tàu nối hai biển.", "82 KM ÂU TÀU"),
                        ("Thương mại quốc tế đi qua tuyến hàng hải mỗi ngày.", "THƯƠNG MẠI TỶ ĐÔ"),
                    ], start=1)
                ]
                m_tl = {"episode_id": f"EP_MATRIX_{int(dur_sec)}", "width": 1080, "height": 1920, "fps": 60, "total_frames": 4 * frames, "scene": {"map_layer": {}}, "shots": m_shots}
                apply_preset_to_timeline(m_tl, preset, ep)
                m_plan = json.loads((ep / "reports" / "benchmarks" / "vebay_master" / "shot_edit_plan.json").read_text(encoding="utf-8"))
                self.assertEqual(m_plan["status"], "PASS", f"dur={dur_sec}s failed: {m_plan['shots']}")
                m_dwells = [it["end_seconds"] - it["start_seconds"] for sh in m_plan["shots"] for it in sh["layout"]]
                for sh in m_plan["shots"]:
                    for idx, a in enumerate(sh["layout"]):
                        for b in sh["layout"][idx + 1:]:
                            if min(a["end_seconds"], b["end_seconds"]) - max(a["start_seconds"], b["start_seconds"]) > 0.08:
                                self.assertFalse(_boxes_overlap(a["bounds"], b["bounds"]), f"dur={dur_sec}s {sh['id']}")
                if dur_sec >= 6.0:
                    self.assertGreaterEqual(min(m_dwells), 2.2, f"dur={dur_sec}s min dwell {min(m_dwells)}")
                else:
                    primary = [
                        it["end_seconds"] - it["start_seconds"]
                        for sh in m_plan["shots"]
                        for it in sh["layout"]
                        if it["type"] in {
                            "editorial_stat_hero", "kinetic_headline", "keyword_badge",
                            "location_data_label", "strait_width_caliper", "tectonic_divergence",
                            "canal_lock_diagram",
                        }
                    ]
                    self.assertTrue(primary)
                    self.assertGreaterEqual(min(primary), 2.2, f"dur={dur_sec}s primary dwell {primary}")

    def test_vebay_master_matches_country_flags_by_label_and_rejects_mismatches(self):
        from PIL import Image
        import build_episode

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            flags_dir = ep / "assets" / "flags"
            flags_dir.mkdir(parents=True, exist_ok=True)
            countries_spec = [
                ("Australia", "Úc", "AUS", "SHOT_01"),
                ("Russia", "Nga", "RUS", "SHOT_04"),
                ("Japan", "Nhật Bản", "JPN", "SHOT_05"),
                ("United States", "Hoa Kỳ", "USA", "SHOT_06"),
                ("Egypt", "Ai Cập", "EGY", "SHOT_02"),
                ("Sudan", "Sudan", "SDN", "SHOT_03"),
            ]
            map_countries = []
            for en, vi, iso3, rev in countries_spec:
                Image.new("RGB", (60, 40), (10, 40, 120)).save(flags_dir / f"{iso3}.png")
                map_countries.append({
                    "name": en, "display_name": vi, "iso_a3": iso3,
                    "flag_path": f"assets/flags/{iso3}.png", "reveal_shot": rev,
                })

            map_layer = {
                "countries": map_countries,
                "routes": [
                    {"id": "R4", "start_label": "Úc", "end_label": "Nga", "reveal_shot": "SHOT_04", "visible_shots": ["SHOT_04"]},
                    {"id": "R5", "start_label": "Nga", "end_label": "Nhật Bản", "reveal_shot": "SHOT_05", "visible_shots": ["SHOT_05"]},
                    {"id": "R6", "start_label": "Nhật Bản", "end_label": "Hoa Kỳ", "reveal_shot": "SHOT_06", "visible_shots": ["SHOT_06"]},
                ],
            }
            for non_country in (
                "ĐIỂM NEMO", "THÁI BÌNH DƯƠNG", "AI CẬP – SUDAN",
                "AI CẬP/SUDAN", "AI CẬP-SUDAN",
                "LÝ DO CHỌN", "NGÃ RẼ LỊCH SỬ", "HÌNH ẢNH VỆ TINH",
            ):
                self.assertIsNone(build_episode._match_country_flag_path(ep, map_layer, non_country), non_country)
            self.assertEqual(build_episode._match_country_flag_path(ep, map_layer, "ÚC"), "assets/flags/AUS.png")
            self.assertEqual(build_episode._match_country_flag_path(ep, map_layer, "NGA"), "assets/flags/RUS.png")
            self.assertEqual(build_episode._match_country_flag_path(ep, map_layer, "MỸ"), "assets/flags/USA.png")

            tl = {
                "episode_id": "EP_FLAG_MATCH", "width": 1080, "height": 1920, "fps": 60, "total_frames": 2520,
                "scene": {"map_layer": map_layer},
                "shots": [
                    {"id": "SHOT_01", "start_frame": 0, "end_frame": 420, "voice": "Khởi đầu tại Úc.", "visual": "map", "popup": "ÚC", "overlays": [], "sfx": []},
                    {"id": "SHOT_02", "start_frame": 420, "end_frame": 840, "voice": "Sông Nile tại Ai Cập.", "visual": "map", "popup": "AI CẬP", "overlays": [], "sfx": []},
                    {"id": "SHOT_03", "start_frame": 840, "end_frame": 1260, "voice": "Chảy qua Sudan.", "visual": "map", "popup": "SUDAN", "overlays": [], "sfx": []},
                    {"id": "SHOT_04", "start_frame": 1260, "end_frame": 1680, "voice": "Từ Úc sang Nga dài hàng nghìn km.", "visual": "map", "popup": "ÚC SANG NGA", "overlays": [], "sfx": []},
                    {"id": "SHOT_05", "start_frame": 1680, "end_frame": 2100, "voice": "Từ Nga qua Nhật Bản.", "visual": "map", "popup": "NGA SANG NHẬT", "overlays": [], "sfx": []},
                    {"id": "SHOT_06", "start_frame": 2100, "end_frame": 2520, "voice": "Từ Nhật Bản vượt Thái Bình Dương tới Hoa Kỳ.", "visual": "map", "popup": "NHẬT TỚI HOA KỲ", "overlays": [], "sfx": []},
                ],
            }
            styled = apply_preset_to_timeline(tl, load_preset("vebay_master"), ep)
            # V19 suppresses unrequested dashboard corridor_compare_banner flag cards.
            for sh in styled["shots"]:
                self.assertFalse(any(o.get("type") in {"corridor_compare_banner", "radial_stat_gauge"} for o in sh["overlays"]))

            enrich = json.loads((ep / "reports" / "benchmarks" / "vebay_master" / "media_enrichment_report.json").read_text(encoding="utf-8"))
            reported = {item["shot_id"]: item["flags"] for item in enrich["flags_attached"]}
            expected_flags: dict[str, list[str]] = {}
            for sh in styled["shots"]:
                seen: list[str] = []
                for ov in sh.get("overlays", []):
                    for fk in ("flag_path", "left_flag_path", "right_flag_path", "path"):
                        if fk == "path" and ov.get("type") != "flag_badge":
                            continue
                        fp = str(ov.get(fk) or "").strip()
                        if fp and fp not in seen:
                            seen.append(fp)
                if seen:
                    expected_flags[sh["id"]] = seen
            self.assertEqual(reported, expected_flags)

    def test_sync_production_manifest_promotes_smoke_test_to_production_release(self):
        import build_episode

        tl_ok = {"scene": {"map_layer": {"effect_data_audit": {"status": "VERIFIED"}}}}
        tl_missing = {"scene": {"map_layer": {"effect_data_audit": {"status": "NEEDS_SOURCED_GEOMETRY"}}}}

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp_fresh:
            ep_fresh = Path(tmp_fresh)
            # Missing manifest + NEEDS_SOURCED_GEOMETRY must initialize SMOKE_TEST (never REGRESSION)
            res_fresh = build_episode._sync_production_manifest(ep_fresh, tl_missing, preview=False, profile=None)
            self.assertEqual(res_fresh["mode"], "SMOKE_TEST")

        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            ep = Path(tmp)
            # Preview writes SMOKE_TEST; subsequent full verified render upgrades to PRODUCTION_RELEASE
            res_prev = build_episode._sync_production_manifest(ep, tl_ok, preview=True)
            self.assertEqual(res_prev["mode"], "SMOKE_TEST")

            res_missing = build_episode._sync_production_manifest(ep, tl_missing, preview=False, profile=None)
            self.assertEqual(res_missing["mode"], "SMOKE_TEST")

            res_prod = build_episode._sync_production_manifest(ep, tl_ok, preview=False, profile=None)
            self.assertEqual(res_prod["mode"], "PRODUCTION_RELEASE")
            self.assertEqual(json.loads((ep / "production_manifest.json").read_text(encoding="utf-8"))["mode"], "PRODUCTION_RELEASE")

            # Downgrade existing PRODUCTION_RELEASE back to SMOKE_TEST under profile A/B or NEEDS_SOURCED_GEOMETRY
            res_b = build_episode._sync_production_manifest(ep, tl_ok, preview=False, profile="B")
            self.assertEqual(res_b["mode"], "SMOKE_TEST")
            self.assertEqual(json.loads((ep / "production_manifest.json").read_text(encoding="utf-8"))["mode"], "SMOKE_TEST")


if __name__ == "__main__":
    unittest.main()
