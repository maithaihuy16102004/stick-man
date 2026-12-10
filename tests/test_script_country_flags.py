import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import script_country_flags as flags


class ScriptCountryFlagsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        flags._local_flag_hashes.cache_clear()

    def tearDown(self):
        flags._local_flag_hashes.cache_clear()
        self.temp.cleanup()

    def test_local_flag_sha256_integrity_and_atomic_cache_regeneration(self):
        vendor = self.root / "vendor"
        svg_dir = vendor / "flags" / "4x3"
        svg_dir.mkdir(parents=True, exist_ok=True)
        svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 48"><rect width="64" height="48" fill="#da251d"/></svg>'
        (svg_dir / "vn.svg").write_bytes(svg_bytes)
        (vendor / "LICENSE").write_text("The MIT License\n", encoding="utf-8")
        (vendor / "catalog.json").write_text(
            json.dumps({"items": [{"path": "flags/4x3/vn.svg", "sha256": hashlib.sha256(svg_bytes).hexdigest()}]}),
            encoding="utf-8",
        )

        target_svg = self.root / "ep" / "assets" / "flags" / "VNM.svg"
        target_svg.parent.mkdir(parents=True, exist_ok=True)
        # 0-byte cached file must be regenerated cleanly, not trusted.
        target_svg.write_bytes(b"")

        with patch.object(flags, "LOCAL_FLAGS", vendor):
            flags._local_flag_hashes.cache_clear()
            flags._download(f"{flags.FLAG_ICONS_ROOT}/flags/4x3/vn.svg", target_svg)
            self.assertEqual(target_svg.read_bytes(), svg_bytes)
            self.assertEqual(list(target_svg.parent.glob("*.tmp")), [])

            # Corrupt vendor asset fails integrity check even when hash disagrees.
            (svg_dir / "vn.svg").write_bytes(b"<svg>tampered</svg>")
            bad_target = self.root / "ep" / "assets" / "flags" / "BAD.svg"
            with self.assertRaisesRegex(ValueError, "integrity failed"):
                flags._download(f"{flags.FLAG_ICONS_ROOT}/flags/4x3/vn.svg", bad_target)

    def test_network_flag_rejects_non_https_and_oversized_svg(self):
        empty_vendor = self.root / "no_vendor"
        target = self.root / "net" / "EGY.svg"
        with patch.object(flags, "LOCAL_FLAGS", empty_vendor):
            flags._local_flag_hashes.cache_clear()
            with self.assertRaisesRegex(ValueError, "unsupported flag URL scheme"):
                flags._download("http://example.com/eg.svg", target)

            class FakeResponse:
                def __init__(self, body: bytes):
                    self._body = body
                def __enter__(self): return self
                def __exit__(self, *_args): return False
                def read(self, n=-1): return self._body[:n] if n >= 0 else self._body

            oversized = b"<svg>" + (b"x" * 400_050) + b"</svg>"
            with patch("engine.script_country_flags.urllib.request.urlopen", return_value=FakeResponse(oversized)):
                with self.assertRaisesRegex(ValueError, "exceeds 400000 bytes"):
                    flags._download("https://example.com/eg.svg", target)
            self.assertFalse(target.exists())

    def test_rasterize_regenerates_zero_byte_png_atomically(self):
        work = self.root / "raster"
        work.mkdir(parents=True, exist_ok=True)
        svg = work / "EGY.svg"
        png = work / "EGY.png"
        svg.write_bytes(b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 48"><rect width="64" height="48" fill="#ce1126"/></svg>')
        # 0-byte corrupted PNG must trigger real rasterization.
        png.write_bytes(b"")

        out = flags._rasterize(svg)
        self.assertEqual(out, png)
        self.assertGreater(png.stat().st_size, 64)
        self.assertTrue(png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(list(work.glob("*.tmp")), [])

    def test_negated_visual_clause_does_not_activate_country_flag(self):
        ep = self.root / "ep_neg"
        ep.mkdir(parents=True, exist_ok=True)
        boundary = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"ADM0_A3": "EGY", "ISO_A2": "EG", "ADMIN": "Egypt", "NAME": "Egypt", "NAME_VI": "Ai Cập", "LABEL_X": 30.0, "LABEL_Y": 26.0},
                    "geometry": {"type": "Polygon", "coordinates": [[[25.0, 22.0], [35.0, 22.0], [35.0, 31.0], [25.0, 31.0], [25.0, 22.0]]]},
                },
                {
                    "type": "Feature",
                    "properties": {"ADM0_A3": "VNM", "ISO_A2": "VN", "ADMIN": "Vietnam", "NAME": "Vietnam", "NAME_VI": "Việt Nam", "LABEL_X": 106.0, "LABEL_Y": 16.0},
                    "geometry": {"type": "Polygon", "coordinates": [[[102.0, 8.0], [110.0, 8.0], [110.0, 23.0], [102.0, 23.0], [102.0, 8.0]]]},
                },
            ],
        }
        (ep / "boundaries.geojson").write_text(json.dumps(boundary, ensure_ascii=False), encoding="utf-8")

        vendor = self.root / "vendor"
        (vendor / "flags" / "4x3").mkdir(parents=True, exist_ok=True)
        eg_svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 48"><rect width="64" height="48" fill="#1769aa"/></svg>'
        (vendor / "flags" / "4x3" / "eg.svg").write_bytes(eg_svg)
        (vendor / "LICENSE").write_text("The MIT License\n", encoding="utf-8")
        (vendor / "catalog.json").write_text(
            json.dumps({"items": [{"path": "flags/4x3/eg.svg", "sha256": hashlib.sha256(eg_svg).hexdigest()}]}),
            encoding="utf-8",
        )

        layer = {"boundary_dataset": "boundaries.geojson", "countries": []}
        shots = [{
            "id": "SHOT_01",
            "voice": "Kênh đào Suez nằm tại Ai Cập, khác hoàn toàn với Việt Nam.",
            "visual": "Hiển thị lãnh thổ Ai Cập. Không hiển thị Việt Nam.",
            "motion_rule": "border_trace",
        }]
        with patch.object(flags, "LOCAL_FLAGS", vendor):
            flags._local_flag_hashes.cache_clear()
            out_layer = flags.apply_script_country_flags(ep, layer, shots)
        codes = [c["iso_a3"] for c in out_layer["countries"]]
        self.assertEqual(codes, ["EGY"])
        self.assertTrue((ep / "assets" / "flags" / "manifest.json").is_file())
        self.assertEqual(list((ep / "assets" / "flags").glob("*.tmp")), [])

    def test_compound_country_papua_new_guinea_does_not_inject_guinea(self):
        ep = self.root / "ep_png"
        ep.mkdir(parents=True, exist_ok=True)
        boundary = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"ADM0_A3": "PNG", "ISO_A2": "PG", "ADMIN": "Papua New Guinea", "NAME": "Papua New Guinea", "NAME_VI": "Papua New Guinea", "LABEL_X": 144.0, "LABEL_Y": -6.0},
                    "geometry": {"type": "Polygon", "coordinates": [[[141.0, -9.0], [148.0, -9.0], [148.0, -3.0], [141.0, -3.0], [141.0, -9.0]]]},
                },
                {
                    "type": "Feature",
                    "properties": {"ADM0_A3": "GIN", "ISO_A2": "GN", "ADMIN": "Guinea", "NAME": "Guinea", "NAME_VI": "Guinée", "LABEL_X": -11.0, "LABEL_Y": 10.5},
                    "geometry": {"type": "Polygon", "coordinates": [[[-14.0, 8.0], [-8.0, 8.0], [-8.0, 12.0], [-14.0, 12.0], [-14.0, 8.0]]]},
                },
            ],
        }
        (ep / "boundaries.geojson").write_text(json.dumps(boundary, ensure_ascii=False), encoding="utf-8")

        vendor = self.root / "vendor_png"
        (vendor / "flags" / "4x3").mkdir(parents=True, exist_ok=True)
        pg_svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 48"><rect width="64" height="48" fill="#ce1126"/></svg>'
        gn_svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 48"><rect width="64" height="48" fill="#009460"/></svg>'
        (vendor / "flags" / "4x3" / "pg.svg").write_bytes(pg_svg)
        (vendor / "flags" / "4x3" / "gn.svg").write_bytes(gn_svg)
        (vendor / "LICENSE").write_text("The MIT License\n", encoding="utf-8")
        (vendor / "catalog.json").write_text(
            json.dumps({
                "items": [
                    {"path": "flags/4x3/pg.svg", "sha256": hashlib.sha256(pg_svg).hexdigest()},
                    {"path": "flags/4x3/gn.svg", "sha256": hashlib.sha256(gn_svg).hexdigest()},
                ]
            }),
            encoding="utf-8",
        )

        shots = [{
            "id": "SHOT_06",
            "voice": "Con tàu từ Papua New Guinea phải vượt 4.700 km mới tới nơi!",
            "visual": "Hiển thị lãnh thổ Papua New Guinea, gắn huy hiệu cờ tròn Papua New Guinea.",
            "motion_rule": "fly_to, border_trace, territory_fill",
        }]
        with patch.object(flags, "LOCAL_FLAGS", vendor):
            flags._local_flag_hashes.cache_clear()
            out_fresh = flags.apply_script_country_flags(ep, {"boundary_dataset": "boundaries.geojson", "countries": []}, shots)
            self.assertEqual([c["iso_a3"] for c in out_fresh["countries"]], ["PNG"])

            # Even when PNG is already pre-registered in layer['countries'], Guinea (GIN) must NOT slip in!
            seeded_png = {
                "iso_a3": "PNG",
                "iso_a2": "PG",
                "name": "Papua New Guinea",
                "flag_path": out_fresh["countries"][0]["flag_path"],
            }
            out_seeded = flags.apply_script_country_flags(ep, {"boundary_dataset": "boundaries.geojson", "countries": [seeded_png]}, shots)
            self.assertEqual([c["iso_a3"] for c in out_seeded["countries"]], ["PNG"])


if __name__ == "__main__":
    unittest.main()
