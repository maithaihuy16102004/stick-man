"""Condition 1 / Step 1 gate test: Blender 5.3 -> GLB -> Blender re-import -> CesiumJS WebGL round-trip."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

BLENDER_EXE = ROOT / "tools" / "blender-portable" / "blender-5.3.0-windows-x64" / "blender.exe"


class BlenderCesiumRoundtripTests(unittest.TestCase):
    def test_blender_to_glb_to_reimport_to_cesium_webgl_roundtrip(self):
        from tools.validate_3d_assets import validate_glb

        self.assertTrue(BLENDER_EXE.is_file(), f"Missing portable Blender 5.3 at {BLENDER_EXE}")
        node = shutil.which("node")
        self.assertTrue(node, "Node.js required on PATH for Chromium CesiumJS round-trip")

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            glb_path = tmp / "calibration_axis_probe.glb"
            atlas_png = tmp / "probe_atlas.png"
            cesium_json = tmp / "cesium_roundtrip.json"
            cesium_shot = tmp / "cesium_roundtrip.png"

            # 1) Author metric calibration vessel + embedded PBR texture & export GLB from Blender 5.3
            b_proc = subprocess.run(
                [
                    str(BLENDER_EXE),
                    "--factory-startup",
                    "-b",
                    "--python-exit-code",
                    "1",
                    "--python",
                    str(ROOT / "tools" / "blender_build_malacca_ship.py"),
                    "--",
                    "--probe",
                    "--output",
                    str(glb_path),
                    "--atlas-png",
                    str(atlas_png),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=90,
            )
            self.assertEqual(b_proc.returncode, 0, f"Blender probe export failed:\n{b_proc.stderr}\n{b_proc.stdout}")
            self.assertTrue(glb_path.is_file())

            # 2) Validate binary GLB + re-import into fresh headless Blender 5.3
            # Bounds in Blender: X=4.0m (beam), Y=10.0m (length +Y forward), Z=3.0m (height, Z_min=0.0m)
            val = validate_glb(
                glb_path,
                expected_dims_m=(4.0, 10.0, 3.0),
                expected_z_min_m=0.0,
                dim_tolerance_m=0.02,
                max_triangles=2000,
                run_blender_reimport=True,
            )
            self.assertTrue(val["valid"], f"GLB validation failed: {val['errors']}")
            self.assertEqual(val["binary"]["missing_uris"], [])
            self.assertTrue(val["binary"]["has_pbr_metallic_roughness"])
            self.assertTrue(val["binary"]["has_embedded_base_color_texture"])
            self.assertEqual(val["reimport"]["unit_system"], "METRIC")
            self.assertAlmostEqual(val["reimport"]["scale_length"], 1.0, places=4)
            self.assertEqual(val["reimport"]["images"][0]["size"], [64, 64])

            # 3) Load and render GLB in real headless Chromium + CesiumJS 1.148.0 WebGL
            n_proc = subprocess.run(
                [
                    node,
                    str(ROOT / "scripts" / "verify_cesium_glb_roundtrip.mjs"),
                    "--glb",
                    str(glb_path),
                    "--out",
                    str(cesium_json),
                    "--screenshot",
                    str(cesium_shot),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
            self.assertEqual(n_proc.returncode, 0, f"Cesium roundtrip failed:\n{n_proc.stderr}\n{n_proc.stdout}")
            report = json.loads(cesium_json.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["browser_errors"], [])
            chosen = report["candidates"][str(report["chosen_heading_offset_deg"])]
            self.assertTrue(chosen["webgl2"])
            self.assertTrue(chosen["forward_north_ok"])
            self.assertTrue(chosen["starboard_east_ok"])
            self.assertTrue(chosen["up_ok"])
            self.assertGreater(chosen["rendered_non_bg_pixels"], 4000)
            self.assertTrue(cesium_shot.is_file())


if __name__ == "__main__":
    unittest.main()
