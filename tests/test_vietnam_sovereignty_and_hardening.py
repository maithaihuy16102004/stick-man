"""Acceptance & negative tests for Vietnam Hoàng Sa/Trường Sa sovereignty and V23.2 hardening."""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from engine.editorial_overlays_v18 import compute_equal_area_shapes
from engine.geographic_integrity import (
    audit_geographic_integrity,
    ensure_vietnam_sovereignty_overlays,
)

ROOT = Path(__file__).resolve().parents[1]
NE_COUNTRIES = ROOT / "library" / "maps" / "natural_earth" / "ne_10m_admin_0_countries.geojson"
NE_DISPUTED = ROOT / "library" / "maps" / "natural_earth" / "ne_10m_admin_0_disputed_areas.geojson"


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class VietnamSovereigntyAndHardeningTests(unittest.TestCase):
    def _stage_ne_folder(self, root_dir: Path) -> tuple[dict, str, str]:
        ne_dir = root_dir / "assets" / "natural_earth"
        ne_dir.mkdir(parents=True, exist_ok=True)
        c_dst = ne_dir / "ne_10m_admin_0_countries.geojson"
        d_dst = ne_dir / "ne_10m_admin_0_disputed_areas.geojson"
        shutil.copy2(NE_COUNTRIES, c_dst)
        shutil.copy2(NE_DISPUTED, d_dst)

        flag_dir = root_dir / "assets" / "flags"
        flag_dir.mkdir(parents=True, exist_ok=True)
        flag_p = flag_dir / "VNM.png"
        flag_p.write_bytes(b"PNG_PLACEHOLDER_FOR_SOVEREIGNTY_TEST")

        timeline = {
            "shots": [{"id": "SHOT_01", "start_frame": 0, "end_frame": 90}],
            "scene": {
                "map_layer": {
                    "boundary_dataset": "assets/natural_earth/ne_10m_admin_0_countries.geojson",
                    "boundary_provenance": {
                        "source_url": "https://www.naturalearthdata.com/",
                        "license": "Public domain",
                        "sha256": _sha256(c_dst),
                    },
                    "disputed_areas_dataset": "assets/natural_earth/ne_10m_admin_0_disputed_areas.geojson",
                    "disputed_areas_provenance": {
                        "source_url": "https://www.naturalearthdata.com/",
                        "license": "Public domain",
                        "sha256": _sha256(d_dst),
                    },
                    "countries": [
                        {
                            "name": "Vietnam",
                            "display_name": "Việt Nam",
                            "iso_a3": "VNM",
                            "flag_path": "assets/flags/VNM.png",
                            "flag_sha256": _sha256(flag_p),
                            "reveal_shot": "SHOT_01",
                            "visible_shots": ["SHOT_01"],
                        }
                    ],
                }
            },
        }
        return timeline, str(c_dst), str(d_dst)

    def test_vietnam_sovereignty_unions_paracel_and_spratly_and_blocks_omission(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ep_dir = Path(td)
            tl, c_path, _ = self._stage_ne_folder(ep_dir)

            # Negative check: omitting Hoàng Sa / Trường Sa markers+zones fails closed when strict gate enabled
            bad_tl = copy.deepcopy(tl)
            bad_tl["scene"]["map_layer"]["strict_require_preauthored_sovereignty"] = True
            with self.assertRaises(ValueError) as ctx:
                audit_geographic_integrity(ep_dir, bad_tl)
            self.assertIn("VNM_HOANG_SA", str(ctx.exception))

            # Positive check: ensure_vietnam_sovereignty_overlays injects Hoàng Sa + Trường Sa and unions mask
            ensure_vietnam_sovereignty_overlays(tl)
            rep = audit_geographic_integrity(ep_dir, tl)
            self.assertEqual(rep["status"], "PASS")
            self.assertTrue(rep["checks"]["vietnam_archipelago_sovereignty_verified"])

            mask = json.loads((ep_dir / "assets" / "natural_earth" / "neutral_territory_masks.geojson").read_text(encoding="utf-8"))
            vnm_feats = [f for f in mask["features"] if (f.get("properties") or {}).get("ADM0_A3") == "VNM"]
            self.assertEqual(len(vnm_feats), 1)
            from shapely.geometry import Point, shape
            vnm_geom = shape(vnm_feats[0]["geometry"])
            # Hoang Sa (~112.0E, 16.5N) and Truong Sa islands exist inside unioned bounds
            disp = json.loads((ep_dir / "assets" / "natural_earth" / "ne_10m_admin_0_disputed_areas.geojson").read_text(encoding="utf-8"))
            for df in disp["features"]:
                nm = str((df.get("properties") or {}).get("NAME") or "").lower()
                if "paracel" in nm or "spratly" in nm:
                    dgeom = shape(df["geometry"])
                    self.assertTrue(vnm_geom.intersects(dgeom), f"VNM mask missing {nm}")
                    pt = next(iter(dgeom.geoms), dgeom).representative_point()
                    self.assertTrue(vnm_geom.contains(Point(pt.x, pt.y)), f"VNM mask does not contain {nm} centroid")

            # Equal-area comparison also includes Paracel Is. + Spratly Is. for VNM
            shapes = compute_equal_area_shapes(c_path, "VNM", "VNM")
            self.assertGreater(shapes["VNM"]["area_km2"], 325000.0)


if __name__ == "__main__":
    unittest.main()
