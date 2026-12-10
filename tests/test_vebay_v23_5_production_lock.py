"""Comprehensive regression suite for VEBAY V23.5 (Production Lock + Tactical War Pack)."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image
from fastapi.testclient import TestClient

from backend import local_studio_api as studio
from backend.script_preflight import (
    sanitize_authored_script,
    split_multi_episode_markdown,
    validate_script_preflight,
)
from engine.editor_nhieuchuyen.camera_v23_4 import (
    build_cam_v23_4_params,
    classify_geo_feature_type,
    infer_shot_zoom_tier,
    pick_v23_4_camera_mode,
    pick_v23_4_transition,
)
from engine.editor_nhieuchuyen.map_tiles_and_osm import _render_vector_map_overlays
from engine.editor_nhieuchuyen.renderer import _default_nc_plan, _extract_big_stat_spec
from engine.editor_nhieuchuyen.tactical_war_overlays import (
    TACTICAL_FACTION_COLORS,
    detect_tactical_clash_cues,
    draw_live_timeline_bar,
    render_tactical_war_layer,
)
from engine.editor_nhieuchuyen.tokens import (
    SAFE_B_RATIO,
    SAFE_T_RATIO,
    sanitize_card_title,
    summarize_card_caption,
)
from engine.sfx_engine import SFX_GENERATORS
from engine.universal_script_parser import parse_script
from engine.vieneu_provider import (
    _expressive_prosody_params,
    normalize_vietnamese_narration,
    owner_voice_status,
    trim_trailing_silence,
)
from tools.generate_thumbnail_v2 import audit_thumbnail_layout, generate_thumbnail_v2
from tools.qa_release_gate import run_pre_render_qa_gate

ROOT = Path(__file__).resolve().parents[1]


class TacticalWarPackTests(unittest.TestCase):
    def test_four_tactical_modules_sfx_cues_and_per_shot_reset(self) -> None:
        self.assertEqual(
            set(TACTICAL_FACTION_COLORS.keys()),
            {"red", "blue", "gold", "emerald"},
        )
        self.assertIn("sub_hit", SFX_GENERATORS)
        self.assertIn("radar_ping", SFX_GENERATORS)

        tac_cfg = {
            "frontline_fill": [
                {
                    "faction": "red",
                    "mode": "advance",
                    "points": [[106.0, 20.5], [107.0, 20.5], [107.0, 21.4], [106.0, 21.4]],
                }
            ],
            "tactical_arrows": [
                {"faction": "red", "from": [105.8, 20.9], "to": [106.8, 21.0], "curve": 0.16},
                {"faction": "blue", "from": [107.5, 21.2], "to": [106.8, 21.0], "curve": -0.14, "dashed": True},
            ],
            "unit_blocks": [
                {"faction": "red", "unit_type": "armor", "label": "SƯ ĐOÀN 308", "from": [105.9, 20.9], "to": [106.7, 21.0]},
                {"faction": "blue", "unit_type": "air", "label": "PHI ĐỘI A", "from": [107.4, 21.2], "to": [106.9, 21.0]},
            ],
            "clash_pulse": [{"lon": 106.8, "lat": 21.0, "trigger_t": 0.50}],
            "live_timeline_bar": {"start_label": "GIỜ 01", "end_label": "GIỜ 72", "faction": "gold"},
        }

        size = (540, 960)
        def proj(lon: float, lat: float) -> tuple[float, float]:
            sx = (lon - 105.0) / 3.2 * size[0]
            sy = (22.2 - lat) / 2.6 * size[1]
            return sx, sy

        # Blank canvas vs tactical shot render
        shot_war = Image.new("RGBA", size, (10, 14, 24, 255))
        render_tactical_war_layer(shot_war, size, proj, None, tac_cfg, 0.56, shot_dur_s=6.0)
        bar_bottom = draw_live_timeline_bar(shot_war, tac_cfg["live_timeline_bar"], 0.56, size)
        self.assertGreaterEqual(bar_bottom, round(size[1] * SAFE_T_RATIO))
        self.assertLessEqual(bar_bottom, round(size[1] * 0.27))

        base_blank = Image.new("RGBA", size, (10, 14, 24, 255))
        diff = np.abs(np.asarray(shot_war).astype(np.int16) - np.asarray(base_blank).astype(np.int16)).max()
        self.assertGreater(int(diff), 40, "Tactical war pack must visibly draw arrows, frontlines, units, and timeline")

        # Subsequent non-tactical shot must stay 100% clean (zero cross-shot leakage)
        shot_next = Image.new("RGBA", size, (10, 14, 24, 255))
        render_tactical_war_layer(shot_next, size, proj, None, {}, 0.56, shot_dur_s=5.0)
        self.assertEqual(int(np.abs(np.asarray(shot_next) - np.asarray(base_blank)).max()), 0)

        cues = detect_tactical_clash_cues(tac_cfg, 6.0)
        cue_names = {c["cue"] for c in cues}
        self.assertEqual(cue_names, {"sub_hit", "radar_ping"})

    def test_markdown_tactical_block_parses_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ep = Path(td) / "EP_TACTICAL_TEST_V23_5"
            ep.mkdir()
            (ep / "script.md").write_text(
                "EPISODE_ID: EP_TACTICAL_TEST_V23_5\nFORMAT: 9:16\nFPS: 60\nSCENE_TYPE: map_studio_stage\n\n"
                "### SHOT 1 (0.0s – 6.0s)\n"
                "- **VO (`hook`, `1.04x`):** Hai mũi tiến công khép gọng kìm ngay giờ thứ 72!\n"
                "- **Địa điểm:** Hà Nội, Việt Nam (`country_iso: VNM`) | `lat: 21.02850`, `lon: 105.85420` | `[ZOOM: ĐỊA CẦU -> CẤP KHU VỰC]`\n"
                "- **Camera & Transition:** `camera_mode: globe_spin_dive` | `transition_in: globe_arc` | `zoom: 3.5 -> 6.8`\n"
                '- **Tactical:** {"tactical_arrows": [{"faction": "red", "from": [105.2, 20.6], "to": [105.85, 21.03]}], "live_timeline_bar": {"start_label": "GIỜ 01", "end_label": "GIỜ 72"}}\n'
                "- **POPUP:** GỌNG KÌM GIỜ 72\n"
                "- **SFX:** sub_hit\n",
                encoding="utf-8",
            )
            tl = parse_script(ep)
            self.assertIn("tactical_overlays", tl["shots"][0])
            plan = _default_nc_plan(tl, ep, preset_name="vebay_signature")
            self.assertIn("tactical_overlays", plan["shots"]["SHOT_01"])


class V23_5DefectFixesAndAntiZoomReplayTests(unittest.TestCase):
    def test_card_title_caption_summary_and_pin_dedup(self) -> None:
        self.assertEqual(sanitize_card_title("Nguồn: ABS · CẢNG SYDNEY · "), "CẢNG SYDNEY")
        self.assertEqual(sanitize_card_title("CẦN GIỜ — |"), "CẦN GIỜ")

        cap_kw = summarize_card_caption(
            "Đây là một câu thuyết minh rất dài vượt quá bảy từ về siêu cảng biển quốc tế tại miền Nam.",
            title="CẢNG QUỐC TẾ ·",
            card_caption="",
            max_words=7,
        )
        self.assertLessEqual(len(cap_kw.split()), 7)
        self.assertFalse(cap_kw.endswith(("·", "-", "|", "tại", "và")))

        cap_pos = summarize_card_caption("", "POPUP GỌN ĐẸP", "Câu voice dài lê thê không được tràn", max_words=7)
        self.assertEqual(cap_pos, "POPUP GỌN ĐẸP")

        # Duplicate pins on the same frame must render cleanly once
        size = (360, 640)
        canvas = Image.new("RGBA", size, (12, 20, 32, 255))
        scfg = {
            "pins": [
                {"id": "dup_1", "lon": 106.7, "lat": 10.77, "label": "TP.HCM"},
                {"id": "dup_2", "lon": 106.72, "lat": 10.79, "label": "TP.HCM"},
            ]
        }
        coords: dict[str, tuple[float, float]] = {}
        _render_vector_map_overlays(
            canvas, size, lambda ln, lt: (180.0, 320.0), {}, scfg, 1.0, out_pin_coords=coords
        )
        self.assertEqual(len(coords), 1, f"Duplicate pin label must be deduplicated: {coords}")

    def test_five_scale_feature_classification_and_anti_zoom_replay(self) -> None:
        # Natural broad landmarks must NOT over-zoom to 14.8 even if tagged closeup
        for name in ("Hồ muối Eyre, Nam Úc", "Sa mạc Outback khô hạn", "Dãy núi Great Dividing, Australia"):
            ft = classify_geo_feature_type(name, target_name=name, zoom_loc_txt=name, is_facility_closeup=True)
            self.assertEqual(ft, "natural_broad", name)
            tier = infer_shot_zoom_tier("facility_closeup", None, "land", 14.8, True, False, False, False, 2, 8, feature_type=ft)
            self.assertEqual(tier, "natural_broad")
            cam = build_cam_v23_4_params(camera_mode="aerial_orbit_3d", zoom_tier=tier, lon=137.3, lat=-28.4, base_zoom=14.8, country_iso="AUS", feature_type=ft)
            self.assertGreaterEqual(cam["zoom_end"], 7.5)
            self.assertLessEqual(cam["zoom_end"], 10.0)

        # Point facilities keep 13.5..15.5
        ft_fac = classify_geo_feature_type("Đường băng số 1, Sân bay Long Thành", zoom_loc_txt="Sân bay Long Thành, Đồng Nai", zoom_mode="facility_closeup", is_facility_closeup=True)
        self.assertEqual(ft_fac, "point_facility")
        cam_fac = build_cam_v23_4_params(camera_mode="aerial_orbit_3d", zoom_tier="facility_closeup", lon=107.045, lat=10.772, base_zoom=16.0, country_iso="VNM", feature_type=ft_fac)
        self.assertTrue(13.5 <= cam_fac["zoom_end"] <= 15.5)

        # Anti-Zoom-Replay: same-site consecutive shots ban speed_ramp_zoom & keep continuous zoom/bearing
        tr, _, _ = pick_v23_4_transition(
            2,
            prev_state={"center": [107.045, 10.772], "zoom": 14.0, "zoom_tier": "facility_closeup"},
            prev_transition="globe_arc",
            used_transitions={"globe_arc"},
            cur_lon=107.046,
            cur_lat=10.773,
            cur_zoom=14.8,
            cur_tier="facility_closeup",
            country_changed=False,
            camera_mode="aerial_orbit_3d",
            text_all="Mái nhà ga hoa sen Long Thành",
        )
        self.assertNotIn(tr, {"speed_ramp_zoom", "globe_arc"})

        # Domestic short hop (Long Thành -> Gia Bình < 12 deg, same VNM): mid_dip never plunges into outer space (< 5.8)
        cam_hop = build_cam_v23_4_params(
            camera_mode="parabolic_fly_to",
            zoom_tier="urban",
            lon=106.21083,
            lat=21.07389,
            base_zoom=12.8,
            prev_lon=107.04528,
            prev_lat=10.77250,
            prev_zoom=15.5,
            country_iso="VNM",
            prev_country_iso="VNM",
            shot_idx=3,
            explicit_zoom_start=15.5,
            explicit_zoom_mid=5.0,
            explicit_zoom_end=12.8,
        )
        self.assertGreaterEqual(0.5 * (cam_hop["zoom_start"] + cam_hop["zoom_end"]) - cam_hop["mid_dip"], 6.14)

        # Real EP_VIRAL_GEO_05 + EP_AIRPORT_01 compile clean: no 'BẢN ĐỒ TÀI LIỆU', no Finale route leak
        for ep_id in (
            "EP_VIRAL_GEO_05_AUSTRALIA_95_TRONG_50S_V23",
            "EP_AIRPORT_01_LONG_THANH_VS_GIA_BINH_TIEN_DO_50S_V23_4",
        ):
            ep_dir = ROOT / "episodes" / ep_id
            plan = _default_nc_plan(parse_script(ep_dir), ep_dir, preset_name="vebay_signature")
            for a_sh in plan["geo_audit_shots"]:
                self.assertNotIn("BẢN ĐỒ TÀI LIỆU", str(a_sh.get("header_kicker") or "").upper())
            self.assertEqual(plan["geo_audit_shots"][-1]["route_count"], 0, f"Finale route leaked in {ep_id}")

    def test_compound_stat_units_and_non_duplicate_sublabels(self) -> None:
        cases = (
            ("7,7 TR. KM² HOANG VU!", "Úc rộng gần 7,7 triệu km vuông.", "TR. KM²"),
            ("67 TỶ USD SIÊU DỰ ÁN!", "Tổng vốn 67 tỷ USD.", "TỶ USD"),
            ("100 TRIỆU KHÁCH/NĂM", "Công suất 100 triệu khách mỗi năm.", "TRIỆU KHÁCH"),
            ("NẮNG NÓNG 45 °C!", "Nhiệt độ đạt 45 °C ngoài trời.", "°C"),
            ("GIỜ THỨ 72!", "Sau 72 giờ chiến đấu.", "GIỜ"),
            ("350 KM/H XUYÊN VIỆT", "Tàu đạt 350 km/h.", "KM/H"),
        )
        for pop, vo, exp_unit in cases:
            st = _extract_big_stat_spec(pop, vo, headline=pop, shot_dur_s=5.0)
            self.assertIsNotNone(st, pop)
            self.assertEqual(st["unit"], exp_unit, pop)
            self.assertNotEqual(st["caption"].strip().upper(), pop.strip().upper(), pop)


class VoiceV23_5PhoneticsAndThreeRefTests(unittest.TestCase):
    def test_all_v23_5_phonetic_rules_and_source_strip(self) -> None:
        vo_raw = "Nguồn: USGS. Theo báo cáo của cơ quan, Outback, Great Dividing, Canberra, Sydney, Uluru, Eyre, Tasmania, Funan Techo, Hormuz, Changi, ICAO, ACV, CEO đều chuẩn."
        norm = normalize_vietnamese_narration(vo_raw)
        self.assertNotIn("USGS", norm)
        self.assertNotIn("Nguồn", norm)
        self.assertNotIn("Theo báo cáo", norm)
        for expected in (
            "Ao-bắc",
            "Grết Đi-vai-đinh",
            "Can-be-ra",
            "Xít-ni",
            "U-lu-ru",
            "E-ơ",
            "Tát-xơ-ma-ni-a",
            "Phu-nan Tê-chô",
            "Hoóc-mút",
            "Chan-ghi",
            "I-cao",
            "A-xê-vê",
            "xê-ê-ô",
        ):
            self.assertIn(expected, norm)

    def test_single_ref_vs_three_ref_prosody_and_tail_trim(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            vdir = Path(td)
            np.savez(vdir / "owner_v3turbo.npz", speaker_emb=np.ones((4,), dtype=np.float32), codes=np.ones((4,), dtype=np.int64))
            (vdir / "owner_ref_prompt.wav").write_bytes(b"RIFF0000")
            (vdir / "owner_voice.json").write_text(json.dumps({"active": True, "ref_sha256": "abc123"}), encoding="utf-8")
            with mock.patch.dict(os.environ, {"VEBAY_OWNER_VOICE_DIR": str(vdir)}):
                self.assertFalse(owner_voice_status()["three_mood_ready"])
                hk = _expressive_prosody_params("Chấn động!", shot_index=0, total_shots=7)
                st = _expressive_prosody_params("Câu chuyện chính.", shot_index=2, total_shots=7)
                self.assertAlmostEqual(hk["target_active_dbfs"] - st["target_active_dbfs"], 1.5, places=2)
                self.assertEqual(hk["temperature"], 0.64)
                self.assertEqual(hk["top_p"], 0.85)
                self.assertEqual(hk["top_k"], 30)

                (vdir / "ref_hook.wav").write_bytes(b"RIFFh")
                (vdir / "ref_story.wav").write_bytes(b"RIFFs")
                (vdir / "ref_finale.wav").write_bytes(b"RIFFf")
                self.assertTrue(owner_voice_status()["three_mood_ready"])

        sr = 48000
        sig = 0.4 * np.sin(2.0 * np.pi * 220.0 * np.arange(sr // 2) / sr).astype(np.float32)
        trimmed = trim_trailing_silence(np.concatenate([sig, np.zeros(sr // 4, dtype=np.float32)]), sr, fade_out_ms=35.0)
        self.assertLess(abs(float(trimmed[-1])), 1e-4)


class ThumbnailV2ReleaseGateAndStudioImportTests(unittest.TestCase):
    def test_generate_thumbnail_v2_and_negative_audits(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_aus = Path(td) / "aus_thumb.jpg"
            meta_aus = generate_thumbnail_v2(
                ROOT / "episodes" / "EP_VIRAL_GEO_05_AUSTRALIA_95_TRONG_50S_V23",
                out_path=out_aus,
            )
            self.assertTrue(meta_aus["audit"]["passed"], meta_aus["audit"])
            self.assertFalse(meta_aus["sovereignty_shown"])
            self.assertEqual(meta_aus["text_block_count"], 1)
            self.assertLessEqual(meta_aus["word_count"], 7)
            self.assertLess(out_aus.stat().st_size, 1_048_576)

            out_vn = Path(td) / "vn_thumb.jpg"
            meta_vn = generate_thumbnail_v2(
                ROOT / "episodes" / "EP_AIRPORT_01_LONG_THANH_VS_GIA_BINH_TIEN_DO_50S_V23_4",
                out_path=out_vn,
            )
            self.assertTrue(meta_vn["audit"]["passed"], meta_vn["audit"])
            self.assertTrue(meta_vn["sovereignty_shown"])

            # Negative audit checks
            bad_words = {**meta_aus, "headline": "MỘT HAI BA BỐN NĂM SÁU BẢY TÁM", "word_count": 8}
            self.assertFalse(audit_thumbnail_layout(bad_words)["passed"])

            bad_zone = {**meta_aus, "all_text_and_badge_boxes": [[100, 100, 900, 220]]}
            self.assertFalse(audit_thumbnail_layout(bad_zone)["passed"])

            bad_iou = {**meta_aus, "lines": ["DÒNG MỘT", "DÒNG HAI"], "line_count": 2, "line_boxes": [[100, 1200, 800, 1300], [120, 1240, 820, 1340]]}
            self.assertFalse(audit_thumbnail_layout(bad_iou)["passed"])

            bad_sov = {**meta_aus, "sovereignty_leak": True}
            self.assertFalse(audit_thumbnail_layout(bad_sov)["passed"])

    def test_pre_render_release_gate_pass_and_tampered_block(self) -> None:
        pass_aus = run_pre_render_qa_gate(ROOT / "episodes" / "EP_VIRAL_GEO_05_AUSTRALIA_95_TRONG_50S_V23")
        self.assertEqual(pass_aus["status"], "PASS", pass_aus["blocked_reasons"])

        with tempfile.TemporaryDirectory() as td:
            bad_ep = Path(td) / "EP_BAD_TAMPER_V23_5"
            bad_ep.mkdir()
            (bad_ep / "script.md").write_text(
                "EPISODE_ID: EP_BAD_TAMPER_V23_5\nFORMAT: 9:16\nFPS: 60\nSCENE_TYPE: map_studio_stage\n\n"
                "### SHOT 1 (0.0s – 6.0s)\n"
                "- **VO (`hook`):** Bối cảnh tại Canberra nước Úc.\n"
                "- **Địa điểm:** Tokyo, Nhật Bản (`country_iso: AUS`) | `lat: 35.6762`, `lon: 139.6503` | `[ZOOM: ĐỊA CẦU]`\n"
                "- **Camera & Transition:** `camera_mode: globe_spin_dive`\n"
                "- **POPUP:** CANBERRA AUSTRALIA\n"
                "- **SFX:** sub_boom\n",
                encoding="utf-8",
            )
            blocked = run_pre_render_qa_gate(bad_ep)
            self.assertEqual(blocked["status"], "BLOCK")
            self.assertTrue(any("geofence_mismatch" in r or "dialogue_country_mismatch" in r for r in blocked["blocked_reasons"]))

    def test_multi_episode_md_split_and_studio_import_endpoint(self) -> None:
        pack_md = """# TẬP 01: MẪU TẬP MỘT | 20 giây

**Mã tập:** `EP_STUDIO_IMP_01_V23_5`

### SHOT 1 (`0.0s – 5.5s`) — HOOK
- **VO (`hook`, `1.04x`):** Thử nghiệm nhập kịch bản Hà Nội chuẩn V23.5!
- **Địa điểm:** Hà Nội, Việt Nam (`country_iso: VNM`) | `lat: 21.0285`, `lon: 105.8542` | `[ZOOM: CẤP KHU VỰC]`
- **POPUP:** THỬ NGHIỆM HÀ NỘI
- **SFX:** `sub_boom` + `whoosh`

---

# TẬP 02: MẪU TẬP HAI | 20 giây

EPISODE_ID: EP_STUDIO_IMP_02_V23_5

### SHOT 1 (`0.0s – 5.5s`) — HOOK
- **VO (`hook`, `1.04x`):** Thử nghiệm nhập kịch bản Sydney nước Úc!
- **Địa điểm:** Sydney, Úc (`country_iso: AUS`) | `lat: -33.8688`, `lon: 151.2093` | `[ZOOM: CẤP ĐÔ THỊ]`
- **POPUP:** SYDNEY AUSTRALIA
- **SFX:** `ping`
"""
        chunks = split_multi_episode_markdown(pack_md)
        self.assertEqual([c["episode_id"] for c in chunks], ["EP_STUDIO_IMP_01_V23_5", "EP_STUDIO_IMP_02_V23_5"])
        cleaned_rich, _ = sanitize_authored_script(chunks[0]["markdown"], "EP_STUDIO_IMP_01_V23_5", root=ROOT, auto_fix=True)
        self.assertIn("- **Địa điểm:**", cleaned_rich)

        with tempfile.TemporaryDirectory() as td:
            ep_root = Path(td) / "episodes"
            st_root = Path(td) / "state"
            ep_root.mkdir()
            st_root.mkdir()
            pf = validate_script_preflight(ep_root / "EP_STUDIO_IMP_01_V23_5", cleaned_rich, root=ROOT, auto_fix=False)
            self.assertEqual(pf["status"], "READY", pf.get("errors"))

            with (
                mock.patch.object(studio, "EPISODES", ep_root),
                mock.patch.object(studio, "STATE", st_root),
                mock.patch.object(studio, "DB_PATH", st_root / "studio.sqlite3"),
            ):
                studio.initialize()
                with TestClient(studio.app) as client:
                    res = client.post("/api/v1/scripts/import-md", json={"filename": "multi.md", "markdown": pack_md})
                    self.assertEqual(res.status_code, 200, res.text)
                    body = res.json()
                    self.assertEqual(body["count"], 2)
                    self.assertEqual(body["imported"][0]["project_id"], "EP_STUDIO_IMP_01_V23_5")
                    self.assertTrue((ep_root / "EP_STUDIO_IMP_01_V23_5" / "script.md").is_file())
                    rg = client.get("/api/v1/projects/EP_STUDIO_IMP_01_V23_5/release-gate")
                    self.assertEqual(rg.status_code, 200)
                    self.assertEqual(rg.json()["status"], "PENDING")

    def test_rich_v23_5_director_table_intl_and_thumbnail_spec(self) -> None:
        from tools.qa_release_gate import run_pre_render_qa_gate

        ep_dir = ROOT / "episodes" / "EP_WW3_02_3_NOI_AN_TOAN_NHAT_TRAI_DAT_V23_5"
        self.assertTrue((ep_dir / "script.md").is_file())
        tl = parse_script(ep_dir)
        self.assertEqual(len(tl["shots"]), 7)
        self.assertEqual(tl["shots"][0]["v23_4_vo"].get("mood"), "hook")
        self.assertEqual(tl["shots"][0]["v23_4_vo"].get("gain_offset_db"), 1.5)
        self.assertIn("heavy_lock", tl["shots"][1]["sfx"])
        self.assertEqual(tl["shots"][3]["v23_4_spec"]["count_up_card"].get("prefix"), "TOP")
        self.assertEqual(tl["shots"][3]["v23_4_spec"]["count_up_card"].get("number"), 5.0)
        tspec = (tl.get("editorial") or {}).get("thumbnail_v2_spec") or {}
        self.assertEqual(tspec.get("lines"), ["NẾU THẾ CHIẾN III NỔ RA", "3 NƠI AN TOÀN NHẤT"])
        self.assertEqual(tspec.get("line_colors"), ["#EF4444", "#FACC15"])

        # Pre-render QA gate must PASS with strict INTL isolation and 6/5 variety
        gate = run_pre_render_qa_gate(ep_dir)
        self.assertEqual(gate["status"], "PASS", gate.get("blocked_reasons"))
        cam_rep = gate["camera_report"]
        self.assertEqual(len(cam_rep["camera_modes_used"]), 6)
        self.assertEqual(len(cam_rep["transitions_used"]), 5)
        for sh_r in cam_rep["shots"]:
            self.assertNotEqual(sh_r["country_iso"], "VNM")
            self.assertEqual(sh_r["sovereignty_status"], "PASS_ISOLATED")

        # Verify V23.5 caption integrity, SHOT_01 Bắc Bán Cầu label, and Thumbnail V2 layout
        self.assertEqual(
            summarize_card_caption("", title="ĐỊA NHIỆT ICELAND", card_caption="Tự chủ điện · Biệt lập đại dương", max_words=7),
            "Tự chủ điện · Biệt lập đại dương",
        )
        self.assertEqual(
            summarize_card_caption("", title="ĐIỂM YẾU CHUỖI CUNG ỨNG", card_caption="Phụ thuộc nhiên liệu · Linh kiện nhập khẩu", max_words=7),
            "Phụ thuộc nhiên liệu · Linh kiện nhập khẩu",
        )
        plan_ww3 = _default_nc_plan(tl, ep_dir, preset_name="vebay_signature")
        s1_globe = plan_ww3["globes"][0]
        self.assertEqual(s1_globe["pins"][0]["label"], "BẮC BÁN CẦU")
        with tempfile.TemporaryDirectory() as td_th:
            th_meta = generate_thumbnail_v2(ep_dir, out_path=Path(td_th) / "ww3_thumb.jpg")
            self.assertTrue(th_meta["audit"]["passed"], th_meta["audit"])
            self.assertEqual(th_meta["badge_count"], 0)

        # TOP 5 prefix count-up renders cleanly without error
        from engine.editor_nhieuchuyen.canvases_and_widgets import render_widget
        cv = Image.new("RGBA", (360, 640), (10, 18, 30, 255))
        render_widget(
            cv,
            {
                "type": "editorial_big_stat",
                "prefix": "TOP",
                "number": 5,
                "decimals": 0,
                "unit": "",
                "caption": "QUỐC ĐẢO SINH TỒN CAO NHẤT",
                "y": 0.50,
            },
            content_top=140,
            t_shot=0.85,
            photos={},
        )

    def test_country_flag_fill_mask_per_shot_reset_sovereignty_and_brightness(self) -> None:
        from engine.editor_nhieuchuyen.map_tiles_and_osm import (
            prepare_episode_maps,
            render_globe_3d_frame,
            render_satellite_map_frame,
            resolve_country_iso_spec,
        )

        # 1. Generalized ISO-3 country lookup works across any ISO-3 without hardcoding
        for code in ("POL", "CHE", "ISL", "NZL", "AUS", "OMN", "EGY", "SGP", "VNM"):
            spec = resolve_country_iso_spec(code)
            self.assertIsNotNone(spec, code)
            if code == "VNM":
                self.assertTrue(spec.get("include_sovereign_archipelagos"))
        self.assertIsNone(resolve_country_iso_spec("INTL"))

        # 2. Mask isolation, global assets/flags/{ISO}.png cache, and per-shot reset on 2.5D map + 3D globe
        with tempfile.TemporaryDirectory() as td:
            tmp_ep = Path(td) / "EP_FLAG_MASK_TEST"
            tmp_ep.mkdir()
            specs = [q for q in (resolve_country_iso_spec("CHE"), resolve_country_iso_spec("ISL")) if q]
            _, osm_polys = prepare_episode_maps(tmp_ep, [], specs, render_size=(540, 960))
            self.assertIn("CHE", osm_polys)
            self.assertTrue((ROOT / "assets" / "flags" / "CHE.png").is_file())
            self.assertTrue((ROOT / "assets" / "flags" / "ISL.png").is_file())

            mosaic = Image.new("RGB", (512, 512), (96, 118, 134))
            meta = {"zoom": 7, "tx0": 66, "ty0": 44}
            base_cfg = {
                "center": [8.31, 47.05],
                "end_center": [8.31, 47.05],
                "zoom": 7.5,
                "end_zoom": 7.5,
                "shot_dur_s": 5.0,
                "instant_flag_fill": True,
                "instant_overlays": True,
                "auto_phase_a_push": False,
                "water_specular": False,
                "cas_strength": 0.0,
                "focus_dimming": 0.0,
                "spotlight_retain": 0.66,
                "brightness": 1.15,
                "contrast": 1.08,
                "sat": 1.08,
                "vignette_strength": 0.16,
                "polygons": [],
            }
            no_flag_cfg = {
                **base_cfg,
                "spotlight_retain": 1.0,
                "focus_dimming": 0.0,
                "polygons": [{"id": "CHE", "osm_id": "CHE", "flag_fill": False, "fill_alpha": 0.0, "focus": True, "color": "red", "glow": True}],
            }
            arr_no_flag = np.asarray(render_satellite_map_frame((180, 320), mosaic, meta, osm_polys, no_flag_cfg, 0.8).convert("RGB"))
            flag_cfg = {
                **base_cfg,
                "spotlight_retain": 1.0,
                "focus_dimming": 0.0,
                "polygons": [{"id": "CHE", "osm_id": "CHE", "flag_fill": True, "flag_alpha": 0.48, "focus": True, "color": "red", "glow": True}],
            }
            arr_che_flag = np.asarray(render_satellite_map_frame((180, 320), mosaic, meta, osm_polys, flag_cfg, 0.8).convert("RGB"))
            # Inside Switzerland (center ~[8.31, 47.05]) flag overlay shifts RGB noticeably,
            # while far outer ocean/corner pixels stay completely unmasked and unbled.
            center_diff = float(np.abs(arr_che_flag[130:190, 60:120].astype(np.int16) - arr_no_flag[130:190, 60:120].astype(np.int16)).mean())
            corner_diff = float(np.abs(arr_che_flag[:24, :24].astype(np.int16) - arr_no_flag[:24, :24].astype(np.int16)).mean())
            self.assertGreater(center_diff, 12.0)
            self.assertLess(corner_diff, 1.0)
            spot_cfg = {**flag_cfg, "spotlight_retain": 0.66}
            arr_spot = np.asarray(render_satellite_map_frame((180, 320), mosaic, meta, osm_polys, spot_cfg, 0.8).convert("RGB"))
            spot_ratio = float(arr_spot[:24, :24].mean()) / max(1.0, float(arr_che_flag[:24, :24].mean()))
            self.assertTrue(0.58 <= spot_ratio <= 0.74, f"spotlight_retain=0.66 yielded ratio={spot_ratio:.3f}")

            # 3D globe next shot reset: CHE globe frame vs clean polygons=[] globe frame shows zero flag leak
            g_base = {
                "center": [8.31, 47.05],
                "end_center": [8.31, 47.05],
                "zoom": 3.5,
                "end_zoom": 3.5,
                "range_km": 9800.0,
                "end_range_km": 9800.0,
                "instant_flag_fill": True,
                "brightness": 1.15,
                "contrast": 1.08,
                "sat": 1.08,
                "polygons": [],
            }
            g_che = {**g_base, "polygons": [{"id": "CHE", "osm_id": "CHE", "flag_fill": True, "flag_alpha": 0.48, "focus": True, "color": "red"}]}
            im_g_clean = np.asarray(render_globe_3d_frame((180, 320), osm_polys, g_base, 0.6).convert("RGB"))
            im_g_che = np.asarray(render_globe_3d_frame((180, 320), osm_polys, g_che, 0.6).convert("RGB"))
            im_g_next_reset = np.asarray(render_globe_3d_frame((180, 320), osm_polys, g_base, 0.6).convert("RGB"))
            self.assertGreater(int(np.abs(im_g_che.astype(np.int16) - im_g_clean.astype(np.int16)).max()), 20)
            self.assertEqual(int(np.abs(im_g_next_reset.astype(np.int16) - im_g_clean.astype(np.int16)).max()), 0)

        # 3. EP_WW3_02 plan enables flag_fill on CHE/ISL/AUS/NZL, retains brightness, and isolates from VNM
        ep_ww3 = ROOT / "episodes" / "EP_WW3_02_3_NOI_AN_TOAN_NHAT_TRAI_DAT_V23_5"
        plan = _default_nc_plan(parse_script(ep_ww3), ep_ww3, preset_name="vebay_signature")
        s2_map = next(m for m in plan["maps"] if "shot_02" in m["id"])
        self.assertTrue(s2_map["polygons"][0]["flag_fill"])
        self.assertAlmostEqual(float(s2_map["spotlight_retain"]), 0.66, places=2)
        self.assertAlmostEqual(float(s2_map["brightness"]), 1.15, places=2)
        self.assertAlmostEqual(float(s2_map["sat"]), 1.08, places=2)
        self.assertEqual(s2_map["polygons"][0]["osm_id"], "CHE")
        for obj in [*plan["maps"], *plan["globes"]]:
            for ps in obj.get("polygons") or []:
                self.assertNotEqual(str(ps.get("osm_id") or ps.get("id")), "VNM")


if __name__ == "__main__":
    unittest.main()
