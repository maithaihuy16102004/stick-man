"""Generate evidence-backed release reports from an actual encoded episode.

The module never invents missing evidence: a report is PASS only when its
source media, manifest, or command result exists and satisfies the checks.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageChops, ImageStat


ROOT = Path(__file__).resolve().parents[1]


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_report(folder: Path, name: str, status: bool, evidence: dict) -> dict:
    result = {"status": "PASS" if status else "FAIL", "evidence": evidence}
    reports = folder / "reports"
    reports.mkdir(exist_ok=True)
    (reports / f"{name}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return result


def probe(path: Path) -> dict:
    completed = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
         "-of", "json", str(path)], capture_output=True, text=True,
    )
    if completed.returncode:
        raise RuntimeError(completed.stderr.strip() or f"ffprobe failed: {path}")
    return json.loads(completed.stdout)


def extract_samples(folder: Path, video: Path, duration: float, count: int = 12) -> list[dict]:
    sample_dir = folder / "renders" / "qa_samples"
    sample_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for index in range(count):
        timestamp = duration * (index + .5) / count
        target = sample_dir / f"sample_{index + 1:02d}_{timestamp:06.2f}s.jpg"
        completed = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", f"{timestamp:.3f}",
             "-i", str(video), "-frames:v", "1", "-q:v", "2", str(target)],
            capture_output=True, text=True,
        )
        if completed.returncode or not target.is_file():
            raise RuntimeError(completed.stderr.strip() or f"frame extraction failed at {timestamp}")
        rows.append({"timestamp_seconds": round(timestamp, 3), "path": str(target.relative_to(folder))})
    return rows


def build_contact_sheet(folder: Path, samples: list[dict]) -> Path:
    opened = [Image.open(folder / row["path"]).convert("RGB") for row in samples]
    try:
        cell_w = 480
        cell_h = round(cell_w * opened[0].height / opened[0].width)
        cols = 4
        rows = math.ceil(len(opened) / cols)
        sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (10, 12, 15))
        for index, source in enumerate(opened):
            sheet.paste(source.resize((cell_w, cell_h), Image.Resampling.LANCZOS),
                        ((index % cols) * cell_w, (index // cols) * cell_h))
        target = folder / "renders" / "contact_sheet.jpg"
        sheet.save(target, quality=92)
        return target
    finally:
        for source in opened:
            source.close()


def image_metrics(folder: Path, samples: list[dict]) -> dict:
    luma_means: list[float] = []
    luma_stddev: list[float] = []
    adjacent_differences: list[float] = []
    previous: Image.Image | None = None
    for row in samples:
        with Image.open(folder / row["path"]) as source:
            current = source.convert("L").resize((320, 180), Image.Resampling.BILINEAR)
            stat = ImageStat.Stat(current)
            luma_means.append(stat.mean[0])
            luma_stddev.append(stat.stddev[0])
            if previous is not None:
                adjacent_differences.append(ImageStat.Stat(ImageChops.difference(previous, current)).mean[0])
            previous = current.copy()
    return {
        "sample_count": len(samples),
        "luma_mean_range": [round(min(luma_means), 2), round(max(luma_means), 2)],
        "minimum_luma_stddev": round(min(luma_stddev), 2),
        "minimum_adjacent_frame_difference": round(min(adjacent_differences), 2),
        "not_blank": min(luma_stddev) >= 8,
        "exposure_in_range": min(luma_means) >= 12 and max(luma_means) <= 243,
        "shots_visibly_change": min(adjacent_differences) >= .6,
    }


def generate(folder: Path, manual_visual_pass: bool, reviewer: str) -> dict:
    manifest = load(folder / "production_manifest.json")
    package_path = folder / "motioncanvas_package.json"
    package = load(package_path)
    output = folder / manifest.get("output", "final_output.mp4")
    media_probe = probe(output)
    duration = float(media_probe["format"]["duration"])
    samples = extract_samples(folder, output, duration)
    sheet = build_contact_sheet(folder, samples)

    contact = write_report(folder, "contact_sheet", True, {
        "source_video": str(output.relative_to(folder)),
        "source_sha256": sha256(output),
        "contact_sheet": str(sheet.relative_to(folder)),
        "samples": samples,
    })

    shots = package.get("shots") or []
    contiguous = bool(shots) and float(shots[0]["time_range"][0]) == 0
    for left, right in zip(shots, shots[1:]):
        contiguous = contiguous and abs(float(left["time_range"][1]) - float(right["time_range"][0])) < .001
    contiguous = contiguous and abs(float(shots[-1]["time_range"][1]) - duration) < .08
    shot_report = write_report(folder, "shot_breakdown", contiguous, {
        "package": str(package_path.relative_to(folder)),
        "package_sha256": sha256(package_path),
        "encoded_duration_seconds": duration,
        "contiguous": contiguous,
        "shots": shots,
    })

    assets = []
    for item in manifest.get("assets") or []:
        path = folder / item["path"]
        assets.append({**item, "exists": path.is_file(),
                       "actual_sha256": sha256(path) if path.is_file() else None,
                       "hash_match": path.is_file() and sha256(path) == item.get("sha256")})
    asset_ok = bool(assets) and all(row["hash_match"] and row.get("source") and row.get("license") for row in assets)
    asset_report = write_report(folder, "asset_manifest", asset_ok, {"assets": assets})

    reference_sheets = sorted((ROOT / "docs" / "reference_evidence").rglob("*.contact.jpg"))
    reference_ok = len(reference_sheets) >= 9 and (ROOT / "docs" / "REFERENCE_RESEARCH.md").is_file()
    reference_report = write_report(folder, "reference_comparison", reference_ok, {
        "research_report": "../../docs/REFERENCE_RESEARCH.md",
        "representative_contact_sheets": [str(path.relative_to(ROOT)) for path in reference_sheets],
        "video_count": len(reference_sheets),
    })

    metrics = image_metrics(folder, samples)
    automated_ok = all(metrics[key] for key in ("not_blank", "exposure_in_range", "shots_visibly_change"))
    visual_report = write_report(folder, "visual_qa_report", automated_ok and manual_visual_pass, {
        "source_video_sha256": sha256(output),
        "contact_sheet": str(sheet.relative_to(folder)),
        "automated_metrics": metrics,
        "manual_review": {"passed": manual_visual_pass, "reviewer": reviewer},
        "limitation": "Automated image statistics do not prove acting, anatomy, continuity, or reference parity.",
    })

    regression = subprocess.run(
        ["python", "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=ROOT, capture_output=True, text=True,
    )
    regression_report = write_report(folder, "regression_report", regression.returncode == 0, {
        "command": "python -m unittest discover -s tests -v",
        "exit_code": regression.returncode,
        "stdout": regression.stdout,
        "stderr": regression.stderr,
    })

    return {
        "contact_sheet": contact,
        "shot_breakdown": shot_report,
        "asset_manifest": asset_report,
        "reference_comparison": reference_report,
        "visual_qa_report": visual_report,
        "regression_report": regression_report,
        "probe": media_probe,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("episode", type=Path)
    parser.add_argument("--manual-visual-pass", action="store_true")
    parser.add_argument("--reviewer", default="UNREVIEWED")
    args = parser.parse_args()
    result = generate(args.episode.resolve(), args.manual_visual_pass, args.reviewer)
    print(json.dumps(result, ensure_ascii=False, indent=2))
