"""VEBAY 22.0 Curious Earth art direction, independent round flag badges, and episode tests."""
from __future__ import annotations

import json
import unittest
import wave
from pathlib import Path

from PIL import Image, ImageDraw
import numpy as np


ROOT = Path(__file__).resolve().parents[1]


class Vebay22CuriousEarthTests(unittest.TestCase):
    def test_curious_earth_tokens_fonts_and_presets_contract(self):
        from engine.curious_earth_tokens import is_curious_earth, load_curious_earth_profile, soft_pop_scale
        from engine.editorial_policy import list_presets, load_preset
        from engine.overlay_engine import font

        # Track A compatibility: top-level list_presets() stays exact
        self.assertEqual(set(list_presets()), {"vebay_master", "geoglobe", "varykhampha", "mapmath"})
        master = load_preset("vebay_master")
        ce = load_preset("curious_earth")
        self.assertEqual(master.get("art_direction_profile"), "curious_earth")
        self.assertEqual(master["overlay_profile"].get("editorial_mode"), "v19_cinematic")
        self.assertEqual(master["map_visuals"].get("cinematic_grade"), "curious_earth")
        self.assertTrue(is_curious_earth(master))
        self.assertTrue(is_curious_earth(ce))
        self.assertTrue(master["country_identity"]["show_round_flag_badge"])
        self.assertTrue(master["country_identity"]["show_polygon_flag_texture"])
        self.assertEqual(master["country_identity"]["flag_render_mode"], "territory_texture")
        self.assertFalse(master["country_identity"]["show_territory_fill"])

        # Damped spring pop curve: 0.15 -> overshoot ~1.12 -> settle ~0.96 -> 1.0
        self.assertAlmostEqual(soft_pop_scale(0.0), 0.15, places=3)
        self.assertAlmostEqual(soft_pop_scale(0.45), 1.12, places=3)
        self.assertAlmostEqual(soft_pop_scale(0.78), 0.96, places=3)
        self.assertAlmostEqual(soft_pop_scale(1.0), 1.0, places=3)

        # SIL OFL Baloo 2 font files + webfonts stage + Vietnamese glyph test
        baloo_dir = ROOT / "assets" / "fonts" / "baloo_2"
        for fname in ("Baloo2-ExtraBold.ttf", "Baloo2-Bold.ttf", "Baloo2-Regular.ttf", "OFL.txt", "source.json"):
            self.assertTrue((baloo_dir / fname).is_file(), f"Missing Baloo 2 asset: {fname}")
        self.assertTrue((ROOT / "engine" / "cinematic_earth_web" / "webfonts" / "Baloo2-ExtraBold.ttf").is_file())
        display_font = font(42, bold=True, display=True)
        self.assertIn("Baloo2", Path(str(getattr(display_font, "path", ""))).name)
        img = Image.new("RGBA", (840, 120), (255, 253, 245, 255))
        draw = ImageDraw.Draw(img)
        draw.text((10, 12), "Xa đất liền đến mức nào? 23,7% · Kênh Đào Xuy-ê", font=display_font, fill=(32, 59, 83, 255))
        ink = np.asarray(img)[..., :3].sum(axis=2)
        self.assertGreater(int((ink < 600).sum()), 2500)

        prof = load_curious_earth_profile()
        self.assertEqual(prof["palette"]["ocean_deep"], "#1769AA")
        self.assertEqual(prof["palette"]["ink_navy"], "#203B53")

    def test_playful_sfx_library_v4_cues_48khz_stereo(self):
        from engine.sfx_engine import SFX_SYNTH_VERSION, ensure_sfx_library

        self.assertGreaterEqual(SFX_SYNTH_VERSION, 4)
        manifest = ensure_sfx_library(ROOT)
        cues = {item["id"]: item for item in manifest["items"]}
        for cue in ("soft_pop", "marimba_accent", "water_plop", "tiny_chime", "soft_swoosh"):
            self.assertIn(cue, cues)
            wav_path = ROOT / "assets" / "sfx" / f"{cue}.wav"
            self.assertTrue(wav_path.is_file())
            with wave.open(str(wav_path), "rb") as w_in:
                self.assertEqual(w_in.getframerate(), 48000)
                self.assertEqual(w_in.getnchannels(), 2)
                self.assertGreater(w_in.getnframes(), 3000)

    def test_runtime_js_decouples_round_flag_badge_from_subtle_outline(self):
        runtime = (ROOT / "engine" / "cinematic_earth_web" / "runtime.js").read_text(encoding="utf-8")
        index_html = (ROOT / "engine" / "cinematic_earth_web" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Baloo2", index_html)
        self.assertIn("buildRoundFlagGroupCanvas", runtime)
        self.assertIn("showRoundBadge", runtime)
        self.assertIn("softPopScale", runtime)
        self.assertIn("EllipsoidalOccluder", runtime)
        self.assertIn("boat:", runtime)
        # Verify old bug condition that blocked round flags under subtle_outline is gone
        self.assertNotIn("!['badge_only','territory_texture','subtle_outline'].includes(spec.flag_render_mode)", runtime)

    def test_curious_earth_vectors_and_diagrams_safe_contrast_multi_res(self):
        from engine.curious_earth_vectors import (
            draw_blue_whale,
            draw_cargo_pictogram_grid,
            draw_cargo_ship,
            draw_eiffel_mini,
            draw_explorer_boat,
            draw_mini_astronaut,
            draw_oasis_trees_and_houses,
            draw_water_droplet,
        )
        from engine.editorial_overlays_v18 import (
            editorial_stat_hero,
            ocean_depth_profile,
            orbital_altitude_diagram,
            river_confluence_diagram,
            strait_width_caliper,
        )
        from engine.editorial_policy import load_preset
        from engine.overlay_engine import apply_map_depth_grade, kinetic_headline

        preset = load_preset("vebay_master")
        for w, h in ((270, 480), (540, 960), (1080, 1920)):
            base = Image.new("RGBA", (w, h), (35, 118, 185, 255))
            graded = apply_map_depth_grade(base, preset["map_visuals"], progress=0.5, frame_idx=15, fps=30)
            self.assertEqual(graded.size, (w, h))
            # Ocean gets brighter azure under curious_earth (no dark top scrim)
            arr_in = np.asarray(base.convert("RGB"), dtype=np.float32)
            arr_out = np.asarray(graded.convert("RGB"), dtype=np.float32)
            self.assertGreater(float(arr_out[: h // 8, ..., 2].mean()), float(arr_in[: h // 8, ..., 2].mean()))

            # Vector primitives render visibly without spilling outside canvas
            vec_canvas = Image.new("RGBA", (w, h), (23, 105, 170, 255))
            draw_mini_astronaut(vec_canvas, w * 0.3, h * 0.3, w * 0.04, wave_phase=0.3)
            draw_explorer_boat(vec_canvas, w * 0.5, h * 0.4, w * 0.04, bob_phase=0.2)
            draw_blue_whale(vec_canvas, w * 0.4, h * 0.5, w * 0.04, swim_phase=0.4)
            draw_cargo_ship(vec_canvas, w * 0.6, h * 0.5, w * 0.04, bob_phase=0.1)
            draw_water_droplet(vec_canvas, w * 0.3, h * 0.6, w * 0.03, tint="mint")
            draw_eiffel_mini(vec_canvas, w * 0.2, h * 0.7, max(16.0, h * 0.05))
            draw_oasis_trees_and_houses(vec_canvas, w * 0.7, h * 0.6, w * 0.03)
            draw_cargo_pictogram_grid(vec_canvas, (round(w * 0.2), round(h * 0.72), round(w * 0.8), round(h * 0.78)), 0.237)
            diff = np.abs(np.asarray(vec_canvas)[..., :3].astype(np.int16) - np.array([23, 105, 170])).sum(axis=2)
            self.assertGreater(int((diff > 20).sum()), w)

            # Safe-zone bounds invariant for Sentence-case headline + stat hero + all 4 Curious Earth diagrams
            safe_l, safe_t = round(w * 0.10), round(h * 0.15)
            safe_r, safe_b = round(w * 0.90) - 1, round(h * 0.80) - 1
            for fn, ov in (
                (kinetic_headline, {"text": "Xa đất liền đến mức nào?", "top": 0.16, "preserve_case": True, "art_direction": "curious_earth"}),
                (editorial_stat_hero, {"value_text": "23,7%", "subtitle": "Thương mại biển", "pictogram_share": 0.237, "top": 0.155, "art_direction": "curious_earth", "preserve_case": True}),
                (ocean_depth_profile, {"depth_label": "4.000 M", "top": 0.35, "art_direction": "curious_earth"}),
                (orbital_altitude_diagram, {"top": 0.35, "art_direction": "curious_earth"}),
                (strait_width_caliper, {"width_label": "PHILLIP CHANNEL · HẸP 2,8 KM", "top": 0.35, "art_direction": "curious_earth"}),
                (river_confluence_diagram, {"top": 0.35, "art_direction": "curious_earth"}),
            ):
                blank = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                fn(blank, ov, 0.95, 1.0, preset)
                alpha_ch = np.asarray(blank)[..., 3]
                ys, xs = np.where(alpha_ch > 4)
                self.assertGreater(len(xs), 100, f"{fn.__name__} drew nothing at {w}x{h}")
                self.assertGreaterEqual(int(xs.min()), safe_l)
                self.assertLessEqual(int(xs.max()), safe_r)
                self.assertGreaterEqual(int(ys.min()), safe_t)
                self.assertLessEqual(int(ys.max()), safe_b)

    def test_four_curious_earth_episodes_preflight_overzoom_and_round_flags(self):
        from shapely.geometry import Point, shape
        from engine.satellite_imagery import plan_camera_path, provider

        prov = provider("nasa_gibs_blue_marble")
        expected_flags = {
            "EP_V19_PREVIEW_A_POINT_NEMO": ["CHL", "NZL"],
            "EP_V19_PREVIEW_B_MALACCA": ["SGP", "MYS", "IDN"],
            "EP_V19_PREVIEW_C_NILE": ["EGY", "SDN", "ETH"],
            "EP_V22_GENERALIZATION_SUEZ": ["EGY"],
        }
        for ep_name, isos in expected_flags.items():
            ep = ROOT / "episodes" / ep_name
            self.assertTrue((ep / "script.md").is_file())
            md = json.loads((ep / "map_data.json").read_text(encoding="utf-8"))
            countries = md.get("layers", {}).get("countries") or []
            self.assertEqual([c["iso_a3"] for c in countries], isos)
            if countries:
                gj = json.loads((ep / "assets" / "natural_earth" / "ne_10m_admin_0_countries.geojson").read_text(encoding="utf-8"))
                by_iso = {f["properties"]["ADM0_A3"]: shape(f["geometry"]) for f in gj["features"] if f.get("properties")}
                for c in countries:
                    self.assertTrue(c.get("show_round_flag_badge"), f"{ep_name} {c['iso_a3']} missing show_round_flag_badge")
                    self.assertTrue(c.get("show_polygon_flag_texture"), f"{ep_name} {c['iso_a3']} missing show_polygon_flag_texture")
                    self.assertEqual(c.get("flag_render_mode"), "territory_texture")
                    self.assertTrue((ep / str(c.get("flag_path") or "")).is_file())
                    self.assertTrue(by_iso[c["iso_a3"]].contains(Point(float(c["label_lon"]), float(c["label_lat"]))))
            for sid, ov in (md.get("shot_overrides") or {}).items():
                if str(ov.get("projection") or "").lower() == "globe":
                    continue
                p540 = plan_camera_path(prov, [ov["framing_start"], ov["framing_end"]], 540, 960)
                self.assertFalse(p540.get("overzoom"), f"{ep_name} {sid} triggered overzoom")


if __name__ == "__main__":
    unittest.main()
