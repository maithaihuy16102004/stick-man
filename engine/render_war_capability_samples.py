"""Render visual evidence for every reusable war-map primitive."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ai_clip_studio.map_renderer import render_map


ROOT = Path(__file__).resolve().parents[1]


def _font(size: int):
    for path in ("C:/Windows/Fonts/arialbd.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _base(raster: Path, boundaries: Path, boundary_manifest: dict) -> dict:
    source_url = (
        "https://assets.science.nasa.gov/content/dam/science/esd/eo/images/bmng/"
        "bmng-base/january/" + raster.name
    )
    return {
        "mode": "nasa_raster",
        "raster_path": str(raster),
        "provenance": {
            "source_url": source_url,
            "credit_line": "NASA Earth Observatory — Blue Marble Next Generation",
            "sha256": _sha(raster),
        },
        "size": [1440, 2560],
        "grade": {"saturation": .86, "contrast": 1.15, "brightness": .78},
        "boundary_dataset_path": str(boundaries),
        "boundary_provenance": {
            "dataset": boundary_manifest["dataset"],
            "source_url": boundary_manifest["source_url"],
            "license": boundary_manifest["license"],
            "sha256": boundary_manifest["files"][0]["sha256"],
        },
        "attribution": "NASA Earth Observatory + Natural Earth 1:10m",
    }


def _spec(index: int, master: Path, proxy: Path, boundaries: Path,
          boundary_manifest: dict) -> tuple[str, dict]:
    base = _base(proxy if index < 2 else master, boundaries, boundary_manifest)
    if index < 2:
        base.update({
            "projection": "globe",
            "center_lon": 128 - index * 2,
            "center_lat": 35 + index,
            "globe_radius": .32 + index * .07,
        })
        return ("NASA globe reveal" if index == 0 else "globe push-in", base)
    t = (index - 2) / 10
    base.update({
        "projection": "equirectangular",
        "framing": {"lon_min": 121.0 + t * 1.2, "lon_max": 134.5 - t * 1.0,
                    "lat_min": 32.0 + t * .8, "lat_max": 44.5 - t * .7},
        "countries": [
            {"iso_a3": "PRK", "color": [216, 66, 58], "alpha": 54,
             "border_color": [255, 186, 145], "border_width": 4},
            {"iso_a3": "KOR", "color": [45, 135, 226], "alpha": 48,
             "border_color": [145, 218, 255], "border_width": 4},
        ],
        "markers": [
            {"lon": 126.978, "lat": 37.5665, "label": "SEOUL", "color": [95, 205, 255]},
            {"lon": 125.7625, "lat": 39.0392, "label": "PYONGYANG", "color": [255, 118, 76]},
        ],
        # Acceptance-only illustrative line. It is not claimed as an
        # authoritative MDL geometry and never enters engine defaults.
        "front_lines": [{
            "id": "illustrative_separation_line",
            "points": [[124.7, 38.1], [126.0, 38.0], [127.2, 38.3], [128.4, 38.55], [129.4, 38.62]],
            "progress_t": max(0, min(1, (index - 2) / 3)),
            "color": [255, 226, 102], "width": 8,
        }],
    })
    label = "country vectors + line reveal"
    if 5 <= index <= 7:
        progress = (index - 5) / 2
        base["routes"] = [{
            "id": "hypothetical_advance", "type": "advance", "smooth": True,
            "points": [[126.0, 40.3], [126.15, 39.6], [126.4, 38.9], [126.75, 38.25]],
            "progress_t": progress, "color": [255, 88, 52], "width": 14,
            "schematic": True,
        }]
        base["territory_spreads"] = [{
            "id": "hypothetical_spread", "fact_status": "hypothetical",
            "polygon": [[125.5, 38.0], [127.3, 37.9], [127.7, 39.2], [126.9, 40.3], [125.7, 40.1]],
            "origin": [126.2, 39.8], "progress_t": progress,
            "color": [232, 66, 48], "alpha": 86,
        }]
        base["military_assets"] = [
            {"id": "tank_a", "kind": "tank", "fact_status": "hypothetical",
             "path": [[126.0, 40.3], [126.2, 39.4], [126.7, 38.3]],
             "progress_t": progress, "color": [255, 201, 95], "size": 34},
            {"id": "troops_a", "kind": "troops", "fact_status": "hypothetical",
             "path": [[125.7, 40.0], [126.0, 39.2], [126.4, 38.45]],
             "progress_t": progress, "color": [255, 238, 174], "size": 30},
        ]
        label = "smooth route + territory spread + ground units"
    elif index >= 8:
        progress = (index - 8) / 3
        base["military_assets"] = [{
            "id": "aircraft_demo", "kind": "aircraft", "fact_status": "hypothetical",
            "path": [[131.8, 42.4], [129.5, 41.0], [127.8, 39.5], [126.6, 38.2]],
            "drop_target": [126.75, 38.25], "release_at": .55,
            "progress_t": progress, "color": [102, 214, 255], "size": 38,
        }]
        base["events"] = [{"id": "hypothetical_alert", "lon": 126.75, "lat": 38.25,
                           "progress_t": max(0, progress - .68) / .32,
                           "color": [255, 174, 54], "radius": .045}]
        label = "aircraft path + bomb drop + event pulse"
    return label, base


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    raster = ROOT / "library/maps/nasa/world.200401.3x21600x10800.jpg"
    proxy = ROOT / "library/maps/nasa/world.200401.3x5400x2700.jpg"
    boundaries = ROOT / "library/maps/natural_earth/ne_10m_admin_0_countries.geojson"
    boundary_manifest = json.loads((boundaries.parent / "source.json").read_text(encoding="utf-8"))
    if not raster.is_file() or not boundaries.is_file():
        raise FileNotFoundError("run local_map_studio.py doctor: map source assets missing")
    frames = []
    audits = []
    for index in range(12):
        label, spec = _spec(index, raster, proxy, boundaries, boundary_manifest)
        image, report = render_map(spec)
        image = image.resize((540, 960), Image.Resampling.LANCZOS)
        draw = ImageDraw.Draw(image, "RGBA")
        draw.rounded_rectangle((18, 18, 522, 92), radius=18, fill=(3, 8, 16, 205))
        draw.text((36, 35), f"{index:02d}  {label}", font=_font(26), fill=(245, 248, 252, 255))
        path = args.output / f"frame_{index:03d}.png"
        image.save(path, optimize=True)
        frames.append(image)
        audits.append(report)
    sheet = Image.new("RGB", (540 * 4, 960 * 3), (3, 7, 14))
    for index, image in enumerate(frames):
        sheet.paste(image, ((index % 4) * 540, (index // 4) * 960))
    sheet_path = args.output / "contact_sheet.png"
    sheet.save(sheet_path, optimize=True)
    checks = {
        "nasa_master_sha256": _sha(raster) == "c2f2c80a352518cfea23d462dad6f6e778375ddd74bbec5786bcfc85cc49c61d",
        "natural_earth_sha256": _sha(boundaries) == boundary_manifest["files"][0]["sha256"],
        "globe_projection": all(audits[i]["projection"] == "globe" for i in (0, 1)),
        "country_vectors": any(len(item.get("countries_drawn", [])) >= 2 for item in audits[2:]),
        "smooth_route": any(any(route.get("smooth") and route.get("render_points", 0) > route.get("authored_points", 0)
                                for route in item.get("routes", [])) for item in audits),
        "territory_spread": any(item.get("territory_spreads") for item in audits),
        "aircraft": any(any(asset.get("kind") == "aircraft" for asset in item.get("military_assets", []))
                        for item in audits),
        "tank": any(any(asset.get("kind") == "tank" for asset in item.get("military_assets", []))
                    for item in audits),
        "blender_map_geometry_disabled": all(item.get("blender_map_geometry") is False for item in audits),
    }
    report = {"status": "TECHNICAL_PASS_ARTISTIC_REVIEW_REQUIRED" if all(checks.values()) else "FAIL",
              "checks": checks, "frames": len(frames), "contact_sheet": str(sheet_path),
              "fact_note": "All military movement in this acceptance sample is explicitly hypothetical.",
              "audits": audits}
    (args.output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": report["status"], "checks": checks,
                      "contact_sheet": str(sheet_path)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

