"""Render proof frames for the procedural top-down military asset system."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ai_clip_studio.map_renderer import render_map


ROOT = Path(__file__).resolve().parents[1]
ASSETS = [
    ("tank", "XE TĂNG", "tank_modern"),
    ("apc", "THIẾT GIÁP 8×8", "apc_8x8"),
    ("rocket_artillery", "PHÁO PHẢN LỰC", "rocket_truck"),
    ("artillery", "PHÁO KÉO", "towed_howitzer"),
    ("aircraft", "TIÊM KÍCH", "fighter_swept"),
    ("helicopter", "TRỰC THĂNG", "attack_helicopter"),
    ("warship", "TÀU CHIẾN", "guided_destroyer"),
]


def _font(size: int):
    for path in ("C:/Windows/Fonts/arialbd.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    raster = ROOT / "library/maps/nasa/world.200401.3x21600x10800.jpg"
    boundaries = ROOT / "library/maps/natural_earth/ne_10m_admin_0_countries.geojson"
    boundary_manifest = json.loads(
        (boundaries.parent / "source.json").read_text(encoding="utf-8")
    )
    frames = []
    audits = []
    for index, (kind, label, design) in enumerate(ASSETS):
        image, report = render_map({
            "mode": "nasa_raster",
            "raster_path": str(raster),
            "provenance": {
                "source_url": "https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/",
                "credit_line": "NASA Earth Observatory — Blue Marble Next Generation",
                "sha256": "locked by library/maps/nasa/source.json",
            },
            "size": [900, 1600],
            "projection": "equirectangular",
            "framing": {"lon_min": 122.0, "lon_max": 132.5,
                        "lat_min": 33.0, "lat_max": 43.5},
            "grade": {"saturation": .84, "contrast": 1.15, "brightness": .76},
            "boundary_dataset_path": str(boundaries),
            "boundary_provenance": {
                "dataset": boundary_manifest["dataset"],
                "source_url": boundary_manifest["source_url"],
                "license": boundary_manifest["license"],
                "sha256": boundary_manifest["files"][0]["sha256"],
            },
            "countries": [
                {"iso_a3": "PRK", "color": [214, 64, 54], "alpha": 26,
                 "border_color": [255, 155, 118], "border_width": 3},
                {"iso_a3": "KOR", "color": [48, 132, 220], "alpha": 24,
                 "border_color": [132, 210, 255], "border_width": 3},
            ],
            "military_assets": [{
                "id": f"topdown_{index}", "kind": kind, "design": design,
                "path": [[123.8, 41.3], [126.0, 39.5], [129.0, 36.2]],
                "progress_t": .48, "fact_status": "hypothetical",
                "lod": "topdown", "asset_width": 330,
                "body_color": [72, 92, 64], "accent_color": [246, 194, 72],
                "animation_phase": .18,
            }],
            "markers": [
                {"lon": 126.978, "lat": 37.5665, "label": "SEOUL", "color": [92, 204, 255]},
                {"lon": 125.7625, "lat": 39.0392, "label": "PYONGYANG", "color": [255, 112, 72]},
            ],
            "attribution": "NASA Earth Observatory + Natural Earth 1:10m",
        })
        draw = ImageDraw.Draw(image, "RGBA")
        draw.rounded_rectangle((28, 28, 872, 164), radius=26, fill=(2, 7, 16, 226),
                               outline=(246, 194, 72, 220), width=3)
        draw.text((52, 48), label, font=_font(42), fill=(250, 248, 237, 255))
        draw.text((52, 106), f"TOP-DOWN VECTOR  •  {design}", font=_font(23),
                  fill=(158, 215, 245, 255))
        frame_path = args.output / f"frame_{index:02d}_{kind}.png"
        image.save(frame_path, optimize=True)
        frames.append(image.resize((450, 800), Image.Resampling.LANCZOS))
        audits.append(report["military_assets"][0])

    sheet = Image.new("RGB", (450 * 4, 800 * 2), (3, 7, 14))
    for index, frame in enumerate(frames):
        sheet.paste(frame, ((index % 4) * 450, (index // 4) * 800))
    sheet_path = args.output / "contact_sheet.png"
    sheet.save(sheet_path, optimize=True)
    checks = {
        "all_topdown": all(item["render_mode"] == "procedural_topdown" for item in audits),
        "all_designs_unique": len({item["design"] for item in audits}) == len(ASSETS),
        "asset_count": len(audits) == len(ASSETS),
    }
    result = {
        "status": "TECHNICAL_PASS_ARTISTIC_REVIEW_REQUIRED" if all(checks.values()) else "FAIL",
        "checks": checks,
        "contact_sheet": str(sheet_path.resolve()),
        "audits": audits,
        "note": "All movements are illustrative hypothetical QA paths.",
    }
    (args.output / "report.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
