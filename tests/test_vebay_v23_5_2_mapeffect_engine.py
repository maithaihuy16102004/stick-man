"""Comprehensive VEBAY V23.5.2 Tests: Native mapeffect_engine, VisualHarmonyCoordinator, & 4 Defect Fixes."""
from __future__ import annotations

import hashlib
import json
import struct
import tempfile
import unittest
import wave
import zlib
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from engine.editor_nhieuchuyen.camera_v23_4 import build_cam_v23_4_params, make_trajectory_fn
from engine.editor_nhieuchuyen.canvases_and_widgets import (
    apply_shot_transition,
    compute_cut_safe_text_alpha,
    draw_section_header,
)
from engine.editor_nhieuchuyen.map_tiles_and_osm import (
    _camera_params_at_u,
    _compute_lod_plan,
    compute_zoom_gated_flag_alpha,
    lonlat_to_px,
    prepare_episode_maps,
    render_satellite_map_frame,
    resolve_country_iso_spec,
)
from engine.editor_nhieuchuyen.mapeffect_engine import (
    ACTIVE_MOTION_FX_PRESETS,
    ARROW_3D_STYLES,
    CALLOUT_STYLES,
    CHART_TYPES,
    INTRO_TEMPLATES,
    KINETIC_TEXT_PRESETS,
    MAPEFFECT_18_TOOLBAR_MANIFEST,
    MAPEFFECT_SFX_CATALOG,
    MAPEFFECT_TEMPLATES,
    MAP_STYLE_CATALOG,
    MAP_TEXT_STYLES,
    MAP_UTILITY_TOOLS,
    MOVING_3D_CATALOG,
    PIN_PRESET_CATALOG,
    RADAR_COVERAGE_STYLES,
    STROKE_ICON_CATALOG_100,
    SUPPORTED_3D_EXTENSIONS,
    TAM_NGAM_VARIANTS,
    VN_2025_34_UNITS,
    VN_LEGACY_63_TO_34,
    WEATHER_PRESETS,
    VisualHarmonyCoordinator,
    ZORDER_LAYERS,
    apply_map_style,
    apply_mapeffect_template,
    assert_non_human_asset,
    auto_extract_mapeffect_sfx_events,
    build_attach_country_polygon_spec,
    compute_speech_sync_cues,
    ensure_mapeffect_sfx_wav,
    filter_non_human_assets,
    is_blocked_human_asset,
    list_mapeffect_templates,
    list_stroke_icons_100,
    list_supported_flag_countries,
    load_custom_3d_file,
    load_geojson_or_kml,
    load_media_frame_at_time,
    lookup_admin_zone,
    morph_map_styles,
    rasterize_3d_mesh_sprite,
    remove_media_background,
    render_3d_directional_arrow,
    render_active_motion_fx,
    render_auto_zoning_layer,
    render_callout_layer,
    render_country_flags_layer,
    render_custom_media_layer,
    render_geo_locked_weather_layer,
    render_intro_overlay,
    render_kinetic_text_fx,
    render_map_text_layer,
    render_map_utilities_layer,
    render_media_polygon_zone,
    render_moving_objects_3d_layer,
    render_on_map_chart,
    render_pins_and_markers_layer,
    render_stroke_draw_icon,
    render_stroke_draw_icon_100,
    render_tracked_media_attachment,
    resolve_3d_object_sprite,
    sample_route_pose,
    solve_real_route,
    track_object_in_media_frames,
)
from engine.editor_nhieuchuyen.renderer import _default_nc_plan
from engine.universal_script_parser import parse_script
from tools.import_mapeffect_local_assets import import_mapeffect_local_assets

ROOT = Path(__file__).resolve().parents[1]
BASELINE_FE_BE_COUNT = 126
BASELINE_FE_BE_SHA256 = "3687f66812a46094089e00deb93d10f55a52dc2c267569cc6fcb2539d91fff92"


def _simple_proj(lon: float, lat: float, *, lon0: float = 106.0, lat0: float = 16.0, span: float = 12.0, size: tuple[int, int] = (360, 640)) -> tuple[float, float]:
    w, h = size
    sx = w * 0.5 + ((lon - lon0) / span) * w * 0.65
    sy = h * 0.45 - ((lat - lat0) / span) * h * 0.45
    return sx, sy


class ZeroFrontendBackendTouchTests(unittest.TestCase):
    def test_frontend_and_backend_completely_untouched(self) -> None:
        skip = {"node_modules", "__pycache__", ".pytest_cache"}
        h = hashlib.sha256()
        cnt = 0
        for root_name in ("frontend", "backend"):
            rpath = ROOT / root_name
            for f in sorted(rpath.rglob("*")):
                if f.is_file() and not (skip & set(f.parts)):
                    cnt += 1
                    rel = f.relative_to(ROOT).as_posix()
                    h.update((rel + ":" + hashlib.sha256(f.read_bytes()).hexdigest() + "\n").encode("utf-8"))
        self.assertEqual(cnt, BASELINE_FE_BE_COUNT, "Frontend/backend file count mutated!")
        self.assertEqual(h.hexdigest(), BASELINE_FE_BE_SHA256, "Frontend/backend contents mutated!")


class Part2FourVisualDefectFixesTests(unittest.TestCase):
    def test_1_country_flag_fill_zoom_cutoff_at_8_to_9_4(self) -> None:
        self.assertAlmostEqual(compute_zoom_gated_flag_alpha(6.5, 0.48), 0.48, places=4)
        self.assertAlmostEqual(compute_zoom_gated_flag_alpha(8.0, 0.48), 0.48, places=4)
        mid_a = compute_zoom_gated_flag_alpha(8.75, 0.48)
        self.assertTrue(0.05 < mid_a < 0.43, f"Expected smooth interpolation at zoom=8.75, got {mid_a}")
        self.assertGreater(compute_zoom_gated_flag_alpha(9.01, 0.48), 0.0)
        self.assertEqual(compute_zoom_gated_flag_alpha(9.4, 0.48), 0.0)
        self.assertEqual(compute_zoom_gated_flag_alpha(11.4, 0.48), 0.0)

        with tempfile.TemporaryDirectory() as td:
            ep = Path(td) / "EP_FLAG_ZOOM_GATE"
            ep.mkdir()
            specs = [q for q in (resolve_country_iso_spec("CHE"),) if q]
            _, osm_polys = prepare_episode_maps(ep, [], specs, render_size=(180, 320))
            mosaic = Image.new("RGB", (512, 512), (96, 118, 134))
            meta = {"zoom": 11, "tx0": 1068, "ty0": 722}
            base_cfg = {
                "center": [8.31, 47.05],
                "end_center": [8.31, 47.05],
                "zoom": 11.2,
                "end_zoom": 11.2,
                "shot_dur_s": 5.0,
                "instant_flag_fill": True,
                "instant_overlays": True,
                "auto_phase_a_push": False,
                "water_specular": False,
                "cas_strength": 0.0,
                "focus_dimming": 0.0,
                "spotlight_retain": 1.0,
                "brightness": 1.0,
                "contrast": 1.0,
                "sat": 1.0,
                "vignette_strength": 0.0,
            }
            no_flag = np.asarray(render_satellite_map_frame((180, 320), mosaic, meta, osm_polys, {**base_cfg, "polygons": []}, 0.5).convert("RGB"))
            with_flag = np.asarray(
                render_satellite_map_frame(
                    (180, 320), mosaic, meta, osm_polys,
                    {**base_cfg, "polygons": [{"id": "CHE", "osm_id": "CHE", "flag_fill": True, "flag_alpha": 0.48, "focus": True}]},
                    0.5,
                ).convert("RGB")
            )
            diff_max = int(np.abs(with_flag.astype(np.int16) - no_flag.astype(np.int16)).max())
            self.assertEqual(diff_max, 0, f"Flag leaked onto zoom=11.2 closeup! max diff={diff_max}")

    def test_2_monotonic_parabolic_fly_to_and_zoom_target_plus_1_lod(self) -> None:
        cam = build_cam_v23_4_params(
            camera_mode="parabolic_fly_to",
            zoom_tier="natural_broad",
            lon=-19.0208,
            lat=64.9631,
            base_zoom=8.4,
            prev_lon=8.3093,
            prev_lat=47.0502,
            prev_zoom=11.4,
            shot_idx=2,
            country_iso="ISL",
            prev_country_iso="CHE",
        )
        self.assertEqual(cam["mid_dip"], 0.0)
        traj = make_trajectory_fn(cam)
        zs = [traj(k / 30.0)[2] for k in range(31)]
        # Strict monotonic descent from 11.4 to 8.4 (zero reversal / double-zoom dip)
        for a, b in zip(zs, zs[1:]):
            self.assertGreaterEqual(a, b - 1e-6, f"Zoom reversed unexpectedly: {zs}")

        lod_plan = _compute_lod_plan(
            {"id": "m1", "center": [174.7633, -36.8485], "zoom": 11.4, "end_zoom": 12.2, "provider": "esri_world"},
            (1080, 1920),
        )
        max_lod_z = max(int(tier[1]) for tier in lod_plan)
        self.assertGreaterEqual(max_lod_z, 14, f"Expected zoom_target+1 (>=14) for end_zoom=12.2, got {lod_plan}")

    def test_3_zero_border_reflect_and_clean_whip_pan_blur(self) -> None:
        reflect_hits = [
            f"{p.relative_to(ROOT).as_posix()}:{idx + 1}"
            for p in (ROOT / "engine" / "editor_nhieuchuyen").rglob("*.py")
            for idx, line in enumerate(p.read_text(encoding="utf-8").splitlines())
            if "BORDER_REFLECT" in line
        ]
        self.assertEqual(reflect_hits, [], f"BORDER_REFLECT remains in engine: {reflect_hits}")

        prev_im = Image.new("RGB", (180, 320), (20, 40, 80))
        next_im = Image.new("RGB", (180, 320), (40, 140, 200))
        arr_p = np.asarray(prev_im).copy()
        arr_p[:, -20:] = (255, 0, 0)  # bright right edge stripe that REFLECT would mirror into left
        out = apply_shot_transition("whip_pan_blur", Image.fromarray(arr_p), next_im, 0.5, direction=(1.0, 0.0))
        self.assertEqual(out.size, (180, 320))
        # Left edge must NOT mirror the bright red right stripe back inward
        self.assertLess(int(np.asarray(out)[:, :10, 0].mean()), 60)

    def test_4_zero_text_ghosting_across_cut_points(self) -> None:
        self.assertEqual(compute_cut_safe_text_alpha(0.0, 5.0, is_first_shot=False, is_last_shot=False, trans_in_s=0.0), 0.0)
        self.assertEqual(compute_cut_safe_text_alpha(0.14 / 5.0, 5.0, is_first_shot=False, is_last_shot=False, trans_in_s=0.0), 0.0)
        self.assertGreater(compute_cut_safe_text_alpha(0.5, 5.0, is_first_shot=False, is_last_shot=False, trans_in_s=0.30), 0.99)
        self.assertEqual(compute_cut_safe_text_alpha(4.86 / 5.0, 5.0, is_first_shot=False, is_last_shot=False), 0.0)
        self.assertEqual(compute_cut_safe_text_alpha(1.0, 5.0, is_first_shot=False, is_last_shot=False), 0.0)

        # Hook cover stays crisp at t=0.0 when is_first_shot=True, fades cleanly to 0 at end
        self.assertEqual(compute_cut_safe_text_alpha(0.0, 5.0, is_first_shot=True, is_last_shot=False), 1.0)
        self.assertEqual(compute_cut_safe_text_alpha(1.0, 5.0, is_first_shot=True, is_last_shot=False), 0.0)

        # draw_section_header produces zero alpha pixels inside cut guard window
        cv = Image.new("RGBA", (360, 640), (10, 14, 22, 255))
        base_arr = np.asarray(cv).copy()
        draw_section_header(
            cv,
            {"headline": "TIÊU ĐỀ SHOT MỚI", "enforce_cut_guard": True, "shot_dur_s": 5.0, "is_first_shot": False, "is_last_shot": False, "trans_in_s": 0.25},
            top_y=140,
            t_shot=0.02,
        )
        self.assertEqual(int(np.abs(np.asarray(cv).astype(np.int16) - base_arr.astype(np.int16)).max()), 0)


class Part1AndPart3MapEffectEngineTests(unittest.TestCase):
    def test_visual_harmony_coordinator_7_layers_budget_and_reset(self) -> None:
        self.assertEqual(ZORDER_LAYERS, ("L1", "L2", "L3", "L4", "L5", "L6", "L7"))
        coord = VisualHarmonyCoordinator()
        shot1 = {
            "shot_id": "SHOT_A",
            "map_style": "tuoi_sang",
            "auto_zones": [{"query": "Thụy Sĩ"}],
            "radar_coverages": [{"lon": 8.31, "lat": 47.05, "radius_km": 120.0, "variant": "concentric_pulse"}],
            "moving_objects_3d": [
                {"asset_id": "vebay_char_explorer_presenter", "lon": 8.31, "lat": 47.05},  # MUST be stripped
                {"asset_id": "may_bay", "lon": 8.31, "lat": 47.05},
                {"asset_id": "tau_container", "lon": 8.32, "lat": 47.06},
                {"asset_id": "xe_tang", "lon": 8.33, "lat": 47.07},  # Over max=2 cap
            ],
            "pins_v2": [{"lon": 8.31, "lat": 47.05, "preset": "ghim_hologram", "label": "LUCERNE"}],
            "widget": {"type": "editorial_big_stat", "number": 370},
            "chart": {"title": "SHOULD BE DROPPED OVER BUDGET", "rows": [{"label": "A", "value": 50}]},
            "intro_preset": "satellite_lock_in",
            "text_fx": "word_pop_gold",
            "header": {"headline": "THỤY SĨ", "enforce_cut_guard": True, "is_first_shot": True, "shot_dur_s": 5.0},
        }
        enforced = coord.enforce_shot_budget(shot1)
        self.assertEqual(len(enforced["moving_objects_3d"]), 2)
        self.assertTrue(all(o["asset_id"] != "vebay_char_explorer_presenter" for o in enforced["moving_objects_3d"]))
        self.assertIsNotNone(enforced["widget"])
        self.assertIsNone(enforced["chart"])

        bg = Image.new("RGB", (360, 640), (30, 50, 75))
        rendered = coord.render_coordinated_frame(
            bg,
            lambda ln, lt: _simple_proj(ln, lt, lon0=8.31, lat0=47.05, span=6.0),
            shot1,
            0.55,
            cur_zoom=7.0,
        )
        self.assertEqual(rendered.size, (360, 640))
        self.assertEqual(coord.last_layer_trace, ["L1", "L2", "L3", "L4", "L5", "L6", "L7"])

        # Per-shot reset: subsequent clean shot leaves identical clean background
        clean_out = coord.render_coordinated_frame(bg, lambda ln, lt: (180.0, 320.0), {"shot_id": "SHOT_B"}, 0.5)
        self.assertEqual(coord.active_shot_id, "SHOT_B")
        self.assertEqual(int(np.abs(np.asarray(clean_out.convert("RGB")).astype(np.int16) - np.asarray(bg).astype(np.int16)).max()), 0)

    def test_11_map_styles_and_mid_shot_morph(self) -> None:
        self.assertEqual(len(MAP_STYLE_CATALOG), 11)
        arr = np.full((120, 120, 3), 120, dtype=np.uint8)
        arr[:, :60] = (30, 90, 165)  # ocean blue
        arr[:, 60:] = (75, 130, 82)  # land green
        base = Image.fromarray(arr)

        outs = {}
        for sid in MAP_STYLE_CATALOG:
            styled = apply_map_style(base, sid)
            self.assertEqual(styled.size, (120, 120), sid)
            outs[sid] = np.asarray(styled)
        self.assertGreater(float(np.abs(outs["tuoi_sang"].astype(np.int16) - outs["toi"].astype(np.int16)).mean()), 25.0)
        self.assertGreater(float(np.abs(outs["ban_do_co"].astype(np.int16) - outs["trang_toi_gian"].astype(np.int16)).mean()), 25.0)

        m0 = morph_map_styles(base, None, 0.10, morph_start=0.30, morph_duration=0.30, style_a="tuoi_sang", style_b="toi")
        m_mid = morph_map_styles(base, None, 0.45, morph_start=0.30, morph_duration=0.30, style_a="tuoi_sang", style_b="toi")
        m1 = morph_map_styles(base, None, 0.85, morph_start=0.30, morph_duration=0.30, style_a="tuoi_sang", style_b="toi")
        self.assertEqual(int(np.abs(np.asarray(m0) - outs["tuoi_sang"]).max()), 0)
        self.assertEqual(int(np.abs(np.asarray(m1) - outs["toi"]).max()), 0)
        self.assertGreater(float(m0.convert("L").getextrema()[1]), float(m1.convert("L").getextrema()[1]))
        self.assertGreater(float(np.asarray(m_mid).mean()), float(np.asarray(m1).mean()))

    def test_auto_zoning_196_countries_kml_geojson_and_vn_34_63_provinces(self) -> None:
        self.assertEqual(len(VN_LEGACY_63_TO_34), 63)
        self.assertEqual(len(VN_2025_34_UNITS), 34)

        # Post-1/7/2025 merger mode vs legacy 63-province mode
        hg_34 = lookup_admin_zone("Hà Giang", legacy_vn_2025=False)
        self.assertIsNotNone(hg_34)
        self.assertEqual(hg_34["name"], "Tuyên Quang")
        self.assertEqual(hg_34["unit_count_system"], 34)
        self.assertIn("Hà Giang", hg_34["merged_from"])

        hg_63 = lookup_admin_zone("Hà Giang", legacy_vn_2025=True)
        self.assertIsNotNone(hg_63)
        self.assertEqual(hg_63["name"], "Hà Giang")
        self.assertEqual(hg_63["unit_count_system"], 63)

        # Accent-insensitive country + VNM sovereignty check
        vn = lookup_admin_zone("Việt Nam")
        self.assertIsNotNone(vn)
        self.assertEqual(len(vn.get("sovereign_archipelagos") or []), 2)

        # KML + GeoJSON import
        kml = """<?xml version="1.0" encoding="UTF-8"?>
        <kml><Document><Placemark><name>Vung KML</name>
        <Polygon><outerBoundaryIs><LinearRing><coordinates>106.0,20.5,0 107.0,20.5,0 107.0,21.5,0 106.0,20.5,0</coordinates></LinearRing></outerBoundaryIs></Polygon>
        </Placemark></Document></kml>"""
        kml_feats = load_geojson_or_kml(kml)
        self.assertEqual(len(kml_feats), 1)
        self.assertEqual(kml_feats[0]["name"], "Vung KML")

        cv = Image.new("RGBA", (360, 640), (10, 14, 22, 255))
        render_auto_zoning_layer(cv, (360, 640), lambda ln, lt: _simple_proj(ln, lt, lon0=106.5, lat0=21.0, span=3.0), [{"geometry": kml_feats[0]["geometry"], "color": "gold"}], 0.8)
        self.assertGreater(int(np.asarray(cv).max()), 40)

    def test_18_pins_3_flag_modes_weather_routing_fx(self) -> None:
        self.assertEqual(len(PIN_PRESET_CATALOG), 18)
        self.assertEqual(len(TAM_NGAM_VARIANTS), 5)
        self.assertEqual(len(RADAR_COVERAGE_STYLES), 4)
        self.assertEqual(len(WEATHER_PRESETS), 8)
        self.assertEqual(len(INTRO_TEMPLATES), 6)
        self.assertEqual(len(KINETIC_TEXT_PRESETS), 8)
        self.assertGreaterEqual(len(list_supported_flag_countries()), 190)

        # Render all 18 pin presets cleanly onto RGBA canvas
        cv = Image.new("RGBA", (360, 640), (12, 20, 32, 255))
        base = np.asarray(cv).copy()
        pins = [
            {"lon": 106.0, "lat": 16.0, "preset": pid, "label": pid.upper(), "variant": TAM_NGAM_VARIANTS[0]}
            for pid in PIN_PRESET_CATALOG
        ]
        render_pins_and_markers_layer(cv, (360, 640), pins, lambda ln, lt: (180.0, 320.0), 0.75)
        self.assertGreater(int(np.abs(np.asarray(cv).astype(np.int16) - base.astype(np.int16)).max()), 50)

        # Country flags 3 modes (zoom-gated attach, moving_flag, pin_flag)
        p_attach_low = build_attach_country_polygon_spec("NZL", cur_zoom=7.0)
        p_attach_hi = build_attach_country_polygon_spec("NZL", cur_zoom=10.5)
        self.assertTrue(p_attach_low["flag_fill"])
        self.assertFalse(p_attach_hi["flag_fill"])
        cv_f = Image.new("RGBA", (360, 640), (12, 20, 32, 255))
        render_country_flags_layer(
            cv_f, (360, 640),
            [
                {"mode": "moving_flag", "country_iso": "NZL", "points": [[170.0, -40.0], [174.0, -37.0]]},
                {"mode": "pin_flag", "country_iso": "CHE", "lon": 172.0, "lat": -41.0},
            ],
            lambda ln, lt: _simple_proj(ln, lt, lon0=172.0, lat0=-39.0, span=10.0),
            0.75,
        )
        self.assertGreater(int(np.abs(np.asarray(cv_f).astype(np.int16) - base.astype(np.int16)).max()), 40)

        # Real routing offline across all 5 transport modes + pose
        for mode in ("oto", "xe_may", "di_bo", "duong_bay", "duong_bien"):
            rt = solve_real_route([106.65, 10.81], [107.04, 10.77], mode=mode, allow_network=False)
            self.assertGreaterEqual(len(rt["points"]), 3, mode)
            drawn, _, hxy, h_ang = sample_route_pose(rt["points"], 0.65, lambda ln, lt: _simple_proj(ln, lt, lon0=106.8, lat0=10.8, span=1.5))
            self.assertGreaterEqual(len(drawn), 2, mode)
            self.assertTrue(np.isfinite(hxy[0]) and np.isfinite(h_ang))

        # Geo-locked weather 5 presets x 3 region geometries
        for wkind in WEATHER_PRESETS:
            for rtype in ("point", "circle", "polygon"):
                cv_w = Image.new("RGBA", (360, 640), (12, 20, 32, 255))
                w_item = (
                    {"kind": wkind, "region_type": "polygon", "points": [[105.0, 15.0], [107.0, 15.0], [107.0, 17.0], [105.0, 17.0]]}
                    if rtype == "polygon"
                    else {"kind": wkind, "region_type": rtype, "center": [106.0, 16.0], "radius_km": 90.0}
                )
                render_geo_locked_weather_layer(cv_w, (360, 640), [w_item], lambda ln, lt: _simple_proj(ln, lt), 0.35)
                self.assertGreater(int(np.abs(np.asarray(cv_w).astype(np.int16) - base.astype(np.int16)).max()), 15, f"{wkind}/{rtype}")

        # Motion FX & Typo smoke
        cv_fx = Image.new("RGBA", (360, 640), (12, 20, 32, 255))
        render_intro_overlay(cv_fx, (360, 640), "classified_grid", 0.15)
        render_3d_directional_arrow(cv_fx, (360, 640), [{"from": [104.0, 14.0], "to": [108.0, 18.0]}], lambda ln, lt: _simple_proj(ln, lt), 0.8)
        render_stroke_draw_icon(cv_fx, (360, 640), {"lon": 106.0, "lat": 16.0, "icon": "shield"}, lambda ln, lt: _simple_proj(ln, lt), 0.8)
        render_on_map_chart(cv_fx, {"title": "TEST", "rows": [{"label": "X", "value": 80, "color": "gold"}]}, content_top=160, t_shot=0.8)
        for p_k in KINETIC_TEXT_PRESETS:
            render_kinetic_text_fx(cv_fx, {"headline": "TIÊU ĐỀ", "is_first_shot": True, "shot_dur_s": 5.0}, top_y=130, t_shot=0.5, preset=p_k)
        self.assertGreater(int(np.abs(np.asarray(cv_fx).astype(np.int16) - base.astype(np.int16)).max()), 40)

    def test_36_moving_objects_3d_human_block_sun_shadow_and_local_importer(self) -> None:
        self.assertEqual(len(MOVING_3D_CATALOG), 36)
        for bad_id in ("con_nguoi", "stickman", "vebay_char_explorer_presenter", "vebay_char_worker_engineer.glb", "human", "soldier"):
            self.assertTrue(is_blocked_human_asset(bad_id), bad_id)
            with self.assertRaises(ValueError):
                assert_non_human_asset(bad_id)

        kept = filter_non_human_assets([
            {"asset_id": "vebay_char_explorer_presenter"},
            {"asset_id": "may_bay"},
            {"asset_id": "tau_container"},
        ])
        self.assertEqual([k["asset_id"] for k in kept], ["may_bay", "tau_container"])

        # All 36 non-human 3D assets render crisp non-empty sprites
        for aid in MOVING_3D_CATALOG:
            spr = resolve_3d_object_sprite(aid, heading_deg=45.0, size_px=80)
            self.assertEqual(spr.mode, "RGBA", aid)
            self.assertGreater(int(np.asarray(spr)[..., 3].max()), 80, f"Empty sprite for {aid}")

        # Direct .glb and .obj headless rasterizer + directional sun shadow
        glb_jet = ROOT / "assets" / "3d" / "models" / "vebay_mil_fighter_jet.glb"
        if glb_jet.is_file():
            spr_glb = rasterize_3d_mesh_sprite(glb_jet, size_px=96, heading_deg=30.0)
            self.assertIsNotNone(spr_glb)
            self.assertGreater(int(np.asarray(spr_glb)[..., 3].max()), 100)

        cv = Image.new("RGBA", (360, 640), (14, 24, 40, 255))
        base = np.asarray(cv).copy()
        render_moving_objects_3d_layer(
            cv, (360, 640),
            [{"asset_id": "tau_container", "points": [[174.5, -36.5], [174.76, -36.85]], "duration": 0.7,
              "route_source": "natural_earth_10m_marine_mask", "surface_verified": True}],
            lambda ln, lt: _simple_proj(ln, lt, lon0=174.6, lat0=-36.7, span=1.5),
            0.55, cur_zoom=11.5, tilt_deg=32.0,
        )
        self.assertGreater(int(np.abs(np.asarray(cv).astype(np.int16) - base.astype(np.int16)).max()), 40)

        # Local importer CLI + Markdown tag parser round-trip
        with tempfile.TemporaryDirectory() as td:
            src_d = Path(td) / "local_src"
            dst_d = Path(td) / "local_dst"
            src_d.mkdir()
            (src_d / "ship.obj").write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", encoding="utf-8")
            (src_d / "stickman.obj").write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", encoding="utf-8")
            (src_d / "badge.png").write_bytes(b"PNGDATA")
            (src_d / "preset.json").write_text(json.dumps({"style": "toi"}), encoding="utf-8")

            manifest = import_mapeffect_local_assets(src_d, dest_dir=dst_d)
            self.assertEqual(manifest["counts"]["models"], 1)
            self.assertEqual(manifest["counts"]["icons"], 1)
            self.assertEqual(manifest["counts"]["presets"], 1)
            self.assertEqual(manifest["skipped_blocked_human"], ["stickman.obj"])
            self.assertTrue((dst_d / "models" / "ship.obj").is_file())
            self.assertFalse((dst_d / "models" / "stickman.obj").exists())

            # Parser reads V23.5.2 optional Markdown fields cleanly into nc_plan
            ep = Path(td) / "EP_ME_TAGS_TEST"
            ep.mkdir()
            (ep / "script.md").write_text(
                "EPISODE_ID: EP_ME_TAGS_TEST\nFORMAT: 9:16\nFPS: 60\nSCENE_TYPE: map_studio_stage\n\n"
                "### SHOT 1 (0.0s – 5.5s)\n"
                "- **VO (`hook`, `1.04x`):** Kiểm tra động cơ MapEffect mới tại Việt Nam!\n"
                "- **Địa điểm:** Hà Nội, Việt Nam (`country_iso: VNM`) | `lat: 21.02850`, `lon: 105.85420` | `[ZOOM: CẤP ĐÔ THỊ]`\n"
                "- **MAP_STYLE:** xam_xanh\n"
                "- **PIN_PRESET:** ghim_hologram\n"
                "- **MOVING_3D:** tau_hoa\n"
                "- **TEXT_FX:** word_pop_gold\n"
                "- **POPUP:** HÀ NỘI V23.5.2\n"
                "- **SFX:** sub_boom\n",
                encoding="utf-8",
            )
            tl = parse_script(ep)
            self.assertEqual(tl["shots"][0]["mapeffect_spec"]["map_style"], "xam_xanh")
            plan = _default_nc_plan(tl, ep, preset_name="vebay_signature")
            me_s1 = plan["maps"][0].get("mapeffect_layers") or {}
            self.assertEqual(me_s1.get("map_style"), "xam_xanh")
            self.assertEqual(me_s1["pins_v2"][0]["preset"], "ghim_hologram")
            self.assertEqual(me_s1["moving_objects_3d"][0]["asset_id"], "tau_hoa")


def _build_minimal_binary_fbx_bytes() -> bytes:
    """Construct a valid Kaydara FBX Binary 7400 file containing a pyramid mesh."""
    verts = np.array([0.0, 1.0, 0.0, -1.0, -1.0, -1.0, 1.0, -1.0, -1.0, 0.0, -1.0, 1.0], dtype="<f8")
    pidx = np.array([0, 1, ~2, 0, 2, ~3, 0, 3, ~1, 1, 3, ~2], dtype="<i4")

    def _arr_prop(tc: bytes, arr: np.ndarray) -> bytes:
        raw = arr.tobytes()
        comp = zlib.compress(raw)
        return tc + struct.pack("<3I", len(arr), 1, len(comp)) + comp

    def _node(name: bytes, prop_bytes: bytes = b"", num_props: int = 0, children: bytes = b"", start_off: int = 27) -> bytes:
        hdr_len = 13 + len(name)
        total = hdr_len + len(prop_bytes) + len(children)
        if children:
            total += 13  # trailing null sentinel inside non-empty node list
        end_off = start_off + total
        body = struct.pack("<3IB", end_off, num_props, len(prop_bytes), len(name)) + name + prop_bytes + children
        if children:
            body += b"\x00" * 13
        return body

    p_v = _arr_prop(b"d", verts)
    n_v = _node(b"Vertices", p_v, 1, start_off=27)
    p_i = _arr_prop(b"i", pidx)
    n_i = _node(b"PolygonVertexIndex", p_i, 1, start_off=27 + len(n_v))
    hdr = b"Kaydara FBX Binary  \x00\x1a\x00" + struct.pack("<I", 7400)
    return hdr + n_v + n_i + (b"\x00" * 13)


class CompleteProMax18ToolbarTests(unittest.TestCase):
    def test_manifest_and_100_stroke_icons_and_no_human(self) -> None:
        self.assertEqual(len(MAPEFFECT_18_TOOLBAR_MANIFEST), 18)
        icons = list_stroke_icons_100()
        self.assertEqual(len(icons), 100)
        for ic in icons:
            self.assertFalse(is_blocked_human_asset(ic), f"Human asset leaked into 100 icons: {ic}")

        # Verify progressive drawing on multiple sample icons across categories
        base_cv = Image.new("RGBA", (360, 640), (10, 18, 32, 255))
        base_arr = np.asarray(base_cv).copy()
        for sample_ic in icons[::10]:
            cv = base_cv.copy()
            render_stroke_draw_icon_100(
                cv, (360, 640),
                {"icon": sample_ic, "lon": 106.0, "lat": 16.0, "label": sample_ic},
                lambda ln, lt: _simple_proj(ln, lt),
                0.75,
            )
            self.assertGreater(int(np.abs(np.asarray(cv).astype(np.int16) - base_arr.astype(np.int16)).max()), 40, sample_ic)

    def test_custom_3d_fbx_ascii_binary_glb_obj(self) -> None:
        self.assertEqual(SUPPORTED_3D_EXTENSIONS, (".glb", ".fbx", ".obj"))
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            ascii_fbx = d / "custom_jet.fbx"
            ascii_fbx.write_text(
                "Objects: {\nGeometry: 1, \"Geometry::M\", \"Mesh\" {\n"
                "Vertices: *12 {\na: 0,1,0,-1,-1,-1,1,-1,-1,0,-1,1\n}\n"
                "PolygonVertexIndex: *12 {\na: 0,1,-3,0,2,-4,0,3,-2,1,3,-3\n}\n}\n}\n",
                encoding="utf-8",
            )
            spr_ascii = load_custom_3d_file(ascii_fbx, size_px=96, heading_deg=25.0)
            self.assertIsNotNone(spr_ascii)
            self.assertGreater(int(np.asarray(spr_ascii)[..., 3].max()), 150)

            bin_fbx = d / "custom_radar.fbx"
            bin_fbx.write_bytes(_build_minimal_binary_fbx_bytes())
            spr_bin = load_custom_3d_file(bin_fbx, size_px=96, heading_deg=45.0)
            self.assertIsNotNone(spr_bin)
            self.assertGreater(int(np.asarray(spr_bin)[..., 3].max()), 150)

            human_fbx = d / "stickman_walk.fbx"
            human_fbx.write_bytes(bin_fbx.read_bytes())
            with self.assertRaises(ValueError):
                load_custom_3d_file(human_fbx)

    def test_media_tools_import_remove_bg_zone_and_optical_flow_tracker(self) -> None:
        # 1. Remove Background (chroma + auto border + grabcut) on bright object over solid/green backdrop
        src = Image.new("RGB", (180, 140), (16, 210, 48))
        ImageDraw.Draw(src).rounded_rectangle((55, 35, 125, 105), radius=12, fill=(220, 48, 36))
        for method in ("chroma", "auto", "grabcut"):
            cut = remove_media_background(src, method=method, feather_px=1.0)
            arr = np.asarray(cut)
            self.assertLess(int(arr[5, 5, 3]), 10, f"Corner not transparent in {method}")
            self.assertGreater(int(arr[70, 90, 3]), 240, f"Center foreground lost in {method}")

        # 2. Polygon Zoning on media (Khoanh vùng trên media)
        zoned = render_media_polygon_zone(
            src, [{"points": [[0.25, 0.25], [0.75, 0.25], [0.75, 0.75], [0.25, 0.75]], "label": "MỤC TIÊU", "spotlight_dim": 0.45}], 0.85
        )
        self.assertGreater(int(np.abs(np.asarray(zoned.convert("RGB")).astype(np.int16) - np.asarray(src).astype(np.int16)).max()), 30)

        # 3. Real video import + Object Tracking (Bám theo vật thể media) within <= 6px accuracy
        frames: list[Image.Image] = []
        expected_centers: list[tuple[float, float]] = []
        with tempfile.TemporaryDirectory() as td:
            mp4 = Path(td) / "target_convoy.mp4"
            vw = cv2.VideoWriter(str(mp4), cv2.VideoWriter_fourcc(*"mp4v"), 10.0, (240, 180))
            for k in range(6):
                cx = 60 + k * 18
                cy = 90 + (k % 2) * 4
                expected_centers.append((cx / 240.0, cy / 180.0))
                frm = Image.new("RGB", (240, 180), (18, 32, 54))
                d = ImageDraw.Draw(frm)
                d.rectangle((cx - 16, cy - 12, cx + 16, cy + 12), fill=(250, 204, 21), outline=(255, 255, 255), width=2)
                d.rectangle((cx - 6, cy - 6, cx + 6, cy + 6), fill=(239, 68, 68))
                frames.append(frm)
                vw.write(cv2.cvtColor(np.asarray(frm), cv2.COLOR_RGB2BGR))
            vw.release()

            loaded_f = load_media_frame_at_time(mp4, t_sec=0.3)
            self.assertIsNotNone(loaded_f)
            self.assertEqual(loaded_f.size, (240, 180))

        tracked = track_object_in_media_frames(frames, (60 / 240.0, 90 / 180.0, 36 / 240.0, 28 / 180.0))
        self.assertEqual(len(tracked), len(frames))
        for (tcx, tcy, _, _), (ecx, ecy) in zip(tracked, expected_centers):
            err_px = ((tcx - ecx) * 240.0) ** 2 + ((tcy - ecy) * 180.0) ** 2
            self.assertLessEqual(err_px ** 0.5, 6.0)

        trk_img = render_tracked_media_attachment(frames[-1], {"bbox": tracked[-1], "label": "XE MỤC TIÊU"}, 0.8)
        self.assertEqual(trk_img.size, (240, 180))

    def test_charts_templates_arrows_text_callout_weather_utilities_audio(self) -> None:
        base_cv = Image.new("RGBA", (360, 640), (10, 18, 32, 255))
        base_arr = np.asarray(base_cv).copy()

        # 4 chart types
        rows = [{"label": "A", "value": 45}, {"label": "B", "value": 90}, {"label": "C", "value": 65}]
        for ct in CHART_TYPES:
            cv = base_cv.copy()
            render_on_map_chart(cv, {"chart_type": ct, "title": ct.upper(), "rows": rows}, content_top=140, t_shot=0.8)
            self.assertGreater(int(np.abs(np.asarray(cv).astype(np.int16) - base_arr.astype(np.int16)).max()), 50, ct)

        # 12 templates + coordinated 7-layer render
        self.assertEqual(len(list_mapeffect_templates()), 12)
        coord = VisualHarmonyCoordinator()
        out_tpl = coord.render_coordinated_frame(
            base_cv,
            lambda ln, lt: _simple_proj(ln, lt),
            {
                "shot_id": "S_TPL",
                "template": "military_tactical_brief",
                "active_motion_fx": ACTIVE_MOTION_FX_PRESETS[:2],
                "arrows_3d": [{"from": [104.0, 14.0], "targets": [[108.0, 18.0], [109.0, 14.0]], "style": "multi_branch_split"}],
                "map_texts": [{"text": "MỤC TIÊU", "style": "3d_extruded", "x": 0.12, "y": 0.36}],
                "callout": {"style": "magnifier_zoom_lens", "lon": 106.0, "lat": 16.0, "label": "SOI CẬN"},
                "utilities": [{"kind": "compass_3d"}, {"kind": "scale_telemetry_hud"}],
                "header": {"headline": "KIỂM TRA ĐỦ 18 CÔNG CỤ", "is_first_shot": True, "shot_dur_s": 5.0},
            },
            t_shot=0.55,
            cur_zoom=7.5,
            bearing_deg=25.0,
        )
        self.assertEqual(coord.last_layer_trace, list(ZORDER_LAYERS))
        self.assertGreater(int(np.abs(np.asarray(out_tpl).astype(np.int16) - base_arr.astype(np.int16)).max()), 60)

        # Verify all 8 WEATHER, 6 ARROW_3D, 6 MAP_TEXT, 5 CALLOUT, 10 ACTIVE_MOTION_FX, 3 UTILITIES
        self.assertEqual(len(WEATHER_PRESETS), 8)
        for st in ARROW_3D_STYLES:
            cv = base_cv.copy()
            render_3d_directional_arrow(cv, (360, 640), [{"from": [104.0, 14.0], "to": [108.0, 18.0], "style": st}], lambda ln, lt: _simple_proj(ln, lt), 0.85)
            self.assertGreater(int(np.abs(np.asarray(cv).astype(np.int16) - base_arr.astype(np.int16)).max()), 30, st)
        for mfx in ACTIVE_MOTION_FX_PRESETS:
            cv = base_cv.copy()
            render_active_motion_fx(cv, (360, 640), mfx, 0.5)
            self.assertGreater(int(np.abs(np.asarray(cv).astype(np.int16) - base_arr.astype(np.int16)).max()), 1, mfx)
        for ts in MAP_TEXT_STYLES:
            cv = base_cv.copy()
            render_map_text_layer(cv, [{"text": "DEMO", "style": ts, "is_first_shot": True}], 0.5)
            self.assertGreater(int(np.abs(np.asarray(cv).astype(np.int16) - base_arr.astype(np.int16)).max()), 40, ts)
        for cs in CALLOUT_STYLES:
            cv = base_cv.copy()
            render_callout_layer(cv, {"style": cs, "anchor_x": 0.4, "anchor_y": 0.5, "title": "CALL"}, project_fn=None, content_top=140, t_shot=0.7)
            self.assertGreater(int(np.abs(np.asarray(cv).astype(np.int16) - base_arr.astype(np.int16)).max()), 35, cs)
        cv_u = base_cv.copy()
        render_map_utilities_layer(cv_u, (360, 640), [{"kind": "distance_ruler", "from": [104.0, 14.0], "to": [108.0, 18.0]}, {"kind": "compass_3d"}, {"kind": "scale_telemetry_hud"}], lambda ln, lt: _simple_proj(ln, lt), 0.85)
        self.assertGreater(int(np.abs(np.asarray(cv_u).astype(np.int16) - base_arr.astype(np.int16)).max()), 35)

        # Speech sync + 16 SFX WAV assets (48kHz stereo)
        cues = compute_speech_sync_cues("Thụy Sĩ có 370.000 hầm trú ẩn hạt nhân!", 6.0)
        self.assertGreaterEqual(len(cues["number_cues"]), 1)
        self.assertEqual(len(MAPEFFECT_SFX_CATALOG), 16)
        wav_p = ensure_mapeffect_sfx_wav("radar_ping")
        self.assertTrue(wav_p.is_file())
        with wave.open(str(wav_p), "rb") as wf:
            self.assertEqual(wf.getframerate(), 48000)
            self.assertEqual(wf.getnchannels(), 2)
        evts = auto_extract_mapeffect_sfx_events({"stroke_icons": [{"icon": "bunker_fort"}], "sound_fx": ["sub_boom"]})
        self.assertGreaterEqual(len(evts), 2)

    def test_cross_country_parabolic_fly_lod_coverage_no_texel_failure(self) -> None:
        # Exact Switzerland -> Iceland zoom 7.6..8.4 flight must maintain >= 1.0 texel ratio & bounded tile budget
        cam = build_cam_v23_4_params(
            camera_mode="parabolic_fly_to",
            zoom_tier="natural_broad",
            lon=-19.0208,
            lat=64.9631,
            base_zoom=8.4,
            prev_lon=8.3093,
            prev_lat=47.0502,
            prev_zoom=11.6,
            shot_idx=2,
            country_iso="ISL",
            explicit_zoom_start=7.6,
            explicit_zoom_end=8.4,
            explicit_pitch=48.0,
            explicit_bearing_start=12.0,
            explicit_bearing_end=12.0,
        )
        spec = {
            "id": "sig_map_shot_03_test",
            "center": cam["center"],
            "end_center": cam["end_center"],
            "zoom": cam["zoom_start"],
            "end_zoom": cam["zoom_end"],
            "cam_v23_4": cam,
            "trajectory_fn": make_trajectory_fn(cam),
        }
        tiers = _compute_lod_plan(spec, (1080, 1920))
        unique_tiles = {
            (mz_t, tx, ty)
            for _, mz_t, _, tx0, ty0, tx1, ty1 in tiers
            for tx in range(tx0, tx1 + 1)
            for ty in range(ty0, ty1 + 1)
        }
        self.assertLessEqual(len(tiers), 10, f"Approach span created excessive tiers: {tiers}")
        self.assertLessEqual(len(unique_tiles), 1200, f"Approach span blew unique tile budget: {len(unique_tiles)}")
        min_ratio = 99.0
        for s_i in range(17):
            u = s_i / 16.0
            cur_lon, cur_lat, cur_zoom, _, _ = _camera_params_at_u(spec, u)
            best_z = int(tiers[0][1])
            for _, mz_t, (t_a, t_b), tx0, ty0, tx1, ty1 in tiers:
                px_w, py_w = lonlat_to_px(cur_lon, cur_lat, mz_t)
                in_x = (tx0 * 256.0) <= px_w <= ((tx1 + 1) * 256.0)
                in_y = (ty0 * 256.0) <= py_w <= ((ty1 + 1) * 256.0)
                if (t_a - 0.02) <= u <= (t_b + 0.02) and in_x and in_y and mz_t > best_z:
                    best_z = mz_t
            min_ratio = min(min_ratio, 2.0 ** (best_z - cur_zoom))
        self.assertGreaterEqual(min_ratio, 1.0, f"Low texel ratio on approach flight: {min_ratio}")


class ShowcaseGiaLam2026IntegrationTests(unittest.TestCase):
    def test_showcase_script_parse_compile_qa_gate_and_media_fx(self) -> None:
        from engine.editor_nhieuchuyen.mapeffect_engine.media_tools import remove_media_background
        from engine.editor_nhieuchuyen.mapeffect_engine.motion_fx_and_typo import render_callout_layer, render_on_map_chart
        from engine.editor_nhieuchuyen.mapeffect_engine.moving_objects_3d import MOVING_3D_CATALOG
        from engine.editor_nhieuchuyen.renderer import _default_signature_nc_plan
        from engine.universal_script_parser import parse_script
        from engine.vieneu_provider import normalize_vietnamese_narration
        from tools.qa_release_gate import run_pre_render_qa_gate

        ep_dir = ROOT / "episodes" / "EP_SHOWCASE_V23_5_2_FULL_MAPEFFECT_GIA_LAM_2026"
        self.assertTrue((ep_dir / "script.md").is_file())
        tl = parse_script(ep_dir)
        self.assertNotIn("*", str(tl.get("title") or ""))
        thumb_spec = (tl.get("editorial") or {}).get("thumbnail_v2_spec") or {}
        self.assertIn("hội tụ", str(thumb_spec.get("backdrop_hint") or "").lower())
        self.assertNotIn("*", str(thumb_spec.get("backdrop_hint") or ""))
        self.assertEqual(len(tl["shots"]), 10)

        plan = _default_signature_nc_plan(tl, ep_dir)
        pre_gate = run_pre_render_qa_gate(ep_dir)
        self.assertTrue(pre_gate["gates"]["geo_accuracy_and_sovereignty"]["passed"], json.dumps(pre_gate, ensure_ascii=False, indent=2))
        self.assertTrue(pre_gate["gates"]["safe_zone_and_camera_diversity"]["passed"], json.dumps(pre_gate, ensure_ascii=False, indent=2))
        self.assertIn("claim_source_table", pre_gate)
        self.assertFalse(any("forbidden_source_attribution" in e for e in pre_gate["blocked_reasons"]), pre_gate["blocked_reasons"])

        shots = [plan["shots"][f"SHOT_{i:02d}"] for i in range(1, 11)]
        for sh_chk in shots:
            self.assertNotRegex(sh_chk["header"]["headline"], r"\d{2}:\d{2}\)|STRESS-TEST|WHIP_PAN_BLUR")
        photo_ids = {str(p.get("id") or "") for p in (plan.get("photos") or []) if isinstance(p, dict)}

        # SHOT_01: 3D Globe + 3 attach_countries + moving flags + planes + tactical_globe_lock
        me1 = shots[0]["mapeffect_layers"]
        self.assertEqual(me1.get("attach_countries"), ["VNM", "USA", "RUS"])
        self.assertTrue(any(f.get("mode") == "moving_flag" for f in (me1.get("country_flags") or [])))
        self.assertTrue(all(len(mo.get("points") or []) >= 2 for mo in (me1.get("moving_objects_3d") or [])))
        g1 = plan["globes"][0]
        self.assertTrue(any(p.get("id") == "VNM" and p.get("show_sovereign_archipelagos") for p in g1["polygons"]))

        # SHOT_02: 34 post-2025 VN provinces + Hà Nội pin_flag + map_morph
        me2 = shots[1]["mapeffect_layers"]
        self.assertEqual(len(me2.get("auto_zones") or []), 34)
        self.assertEqual(me2["auto_zones"][-1].get("name"), "Hà Nội")
        self.assertTrue(any(f.get("mode") == "pin_flag" and f.get("country_iso") == "VNM" for f in (me2.get("country_flags") or [])))

        # SHOT_03: Real route + distance_ruler + bound xe_khach + clean distilled headline
        me3 = shots[2]["mapeffect_layers"]
        self.assertTrue(len(me3.get("real_routes") or []) >= 1 and len(me3["real_routes"][0].get("points") or []) >= 2)
        self.assertTrue(any(u.get("kind") == "distance_ruler" for u in (me3.get("utilities") or [])))
        self.assertTrue(len((me3.get("moving_objects_3d") or [{}])[0].get("points") or []) >= 2)
        self.assertNotIn("VÀ", shots[2]["header"]["headline"].split()[-1:])

        # SHOT_04: 7 nested subzones + 3D pavilions + intact dot in SÂN BAY GIA LÂM · 123.800 M²
        me4 = shots[3]["mapeffect_layers"]
        self.assertEqual(len(me4["auto_zones"][0].get("nested_subzones") or []), 7)
        self.assertIn("SÂN BAY GIA LÂM · 123.800 M²", [p.get("label") for p in (me4.get("pins_v2") or [])])

        # SHOT_05: Su-30 + military UAV (not space satellite) + polygon weather may_troi + ghim_neon
        me5 = shots[4]["mapeffect_layers"]
        self.assertEqual(MOVING_3D_CATALOG["uav"]["sheet_type"], "proc_uav")
        self.assertEqual(me5["weather"][0]["region_type"], "polygon")
        self.assertEqual(me5["pins_v2"][0]["preset"], "ghim_neon")

        # SHOT_06: Magnifier lens callout + cutout tank photo + optical tracking + 2 stroke icons + strictly 1 L6 card
        me6 = shots[5]["mapeffect_layers"]
        self.assertIsNone(shots[5].get("widget"))
        self.assertEqual(me6["callout"]["style"], "magnifier_zoom_lens")
        self.assertIn(me6["callout"].get("photo_id"), photo_ids)
        self.assertTrue(me6["callout"]["remove_bg"]["preserve_thin_structures"])
        self.assertEqual([ic.get("icon") for ic in (me6.get("stroke_icons") or [])], ["tank_armor", "sea_wave"])

        # SHOT_07: Biển Đông VNM sovereignty + tau_ngam + tam_ngam + storm
        s7_map = next(m for m in plan["maps"] if m["id"] == shots[6]["map_id"])
        self.assertTrue(any(p.get("id") == "VNM" and p.get("show_sovereign_archipelagos") for p in s7_map["polygons"]))
        self.assertEqual(shots[6]["mapeffect_layers"]["pins_v2"][0]["preset"], "tam_ngam")

        # SHOT_08: 360 km radar + ghim_hologram + 3d_ribbon_arc arrows + ten_lua + radar_quet
        me8 = shots[7]["mapeffect_layers"]
        self.assertEqual(me8["radar_coverages"][0]["radius_km"], 360.0)
        self.assertEqual(me8["pins_v2"][0]["label"], "RADAR RV-02 · 360 KM")
        self.assertEqual(len(me8.get("arrows_3d") or []), 2)

        # SHOT_09: Column chart is sole L6 item + 2 gold metallic pins + callout_vang
        me9 = shots[8]["mapeffect_layers"]
        self.assertIsNone(shots[8].get("widget"))
        self.assertEqual(me9["chart"]["type"], "column")
        pin9_lbls = [p.get("label") for p in (me9.get("pins_v2") or [])]
        self.assertIn("HIMARS MỸ · PANTSIR NGA", pin9_lbls)
        self.assertIn("KHU MỸ · 3.000 M²", pin9_lbls)

        # SHOT_10: Orbital pullout + ghim_loe_vang + huy_hieu_luc_giac
        me10 = shots[9]["mapeffect_layers"]
        pin10_presets = [p.get("preset") for p in (me10.get("pins_v2") or [])]
        self.assertIn("huy_hieu_luc_giac", pin10_presets)

        # Textured outdoor thin-structure GrabCut test (synthetic tank with long barrel on textured sky/ground backdrop)
        rng = np.random.default_rng(7)
        bg = rng.integers(105, 160, size=(180, 280, 3), dtype=np.uint8)
        bg[..., 0] = rng.integers(110, 150, size=(180, 280), dtype=np.uint8)
        bg[:75, :, :] = rng.integers(150, 220, size=(75, 280, 3), dtype=np.uint8)
        bg_im = Image.fromarray(bg)
        bg_drw = ImageDraw.Draw(bg_im)
        bg_drw.rectangle((70, 75, 195, 130), fill=(52, 68, 48))
        bg_drw.rectangle((100, 52, 165, 80), fill=(68, 86, 62))
        bg_drw.rectangle((165, 62, 260, 68), fill=(72, 92, 64))  # long olive-steel gun barrel against bright sky
        cut = remove_media_background(bg_im, method="auto", preserve_thin_structures=True)
        cut_arr = np.asarray(cut)
        self.assertGreater(int(cut_arr[65, 235, 3]), 150, "Horizontal tank barrel alpha was clipped")
        self.assertLess(int(cut_arr[6, 6, 3]), 80, "Textured outdoor corner sky should be removed")

        # Column chart & Magnifier lens render smoke with photo + anchor_xy
        ch_cv = Image.new("RGBA", (540, 960), (14, 22, 38, 255))
        render_on_map_chart(ch_cv, me9["chart"], content_top=260, t_shot=0.8)
        self.assertGreater(int(np.asarray(ch_cv).std()), 5)
        render_callout_layer(ch_cv, {**me6["callout"], "anchor_xy": (180.0, 440.0)}, project_fn=None, content_top=260, t_shot=0.8, photos={me6["callout"]["photo_id"]: cut})

        # Phonetic rules for showcase terms
        phon = normalize_vietnamese_narration("Tổ hợp S-125-VT, XTC-03, TN-03, RV-02, Su-30, UAV, HIMARS và Pantsir")
        for term in ("ét", "ích tê xê", "tê en-nờ", "rờ vê", "xu ba mươi", "u a vê", "hai-mát", "pan-xơ"):
            self.assertIn(term, phon.lower())


if __name__ == "__main__":
    unittest.main()
