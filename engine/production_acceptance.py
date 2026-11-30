"""Evidence-based, episode-agnostic acceptance for VEBAY deliveries."""
from __future__ import annotations

import hashlib
import json
import subprocess
from fractions import Fraction
from pathlib import Path
from typing import Any

MODES = {"SMOKE_TEST", "REGRESSION", "PRODUCTION_RELEASE"}
RELEASE_REPORTS = (
    "contact_sheet", "shot_breakdown", "reference_comparison",
    "asset_manifest", "audio_report", "blender_render_log", "motion_canvas_render_log",
    "visual_qa_report", "regression_report",
)


def _load(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _probe(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
         "-of", "json", str(path)], capture_output=True, text=True,
    )
    if result.returncode:
        return None
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return None


def _resolve(folder: Path, value: str) -> Path:
    path = (folder / value).resolve()
    if not path.is_relative_to(folder):
        raise ValueError(f"asset escapes episode folder: {value}")
    return path


def _evidence_report(path: Path) -> bool:
    data = _load(path)
    return bool(data and data.get("status") == "PASS" and data.get("evidence"))


def _artistic_review(path: Path) -> bool:
    data = _load(path) or {}
    evidence = data.get("evidence") or {}
    return bool(
        data.get("status") == "PASS"
        and evidence.get("acceptance_stage") == "ARTISTIC_REVIEW"
        and evidence.get("artistic_verdict") == "PASS"
        and evidence.get("reviewed_full_video") is True
    )


def _character_identity_verified(path: Path) -> bool:
    data = _load(path) or {}
    rigs = (data.get("evidence") or {}).get("actor_rigs") or []
    return bool(rigs) and all(rig.get("character_sheet_status") == "VERIFIED" for rig in rigs)


def evaluate_episode(folder: Path, mode: str | None = None) -> dict[str, Any]:
    folder = folder.resolve()
    manifest = _load(folder / "production_manifest.json") or {}
    selected_mode = mode or manifest.get("mode")
    if selected_mode not in MODES:
        raise ValueError("production_manifest.json: mode must be SMOKE_TEST, REGRESSION, or PRODUCTION_RELEASE")

    profile = manifest.get("delivery_profile") or {}
    output = _resolve(folder, manifest.get("output", "final_output.mp4"))
    probe = _probe(output)
    streams = {item.get("codec_type"): item for item in (probe or {}).get("streams", [])}
    video = streams.get("video", {})
    duration = float((probe or {}).get("format", {}).get("duration", 0) or 0)
    try:
        fps_ok = Fraction(video.get("r_frame_rate", "0/1")) == Fraction(str(profile.get("fps", 0)))
    except (ValueError, ZeroDivisionError):
        fps_ok = False

    checks = {
        "manifest": bool(manifest),
        "delivery_profile": all(key in profile for key in ("name", "min_duration_seconds", "max_duration_seconds", "width", "height", "fps")),
        "video_probe": probe is not None,
        "duration": bool(profile) and profile.get("min_duration_seconds", 0) <= duration <= profile.get("max_duration_seconds", -1),
        "resolution": (video.get("width"), video.get("height")) == (profile.get("width"), profile.get("height")),
        "frame_rate": fps_ok,
    }

    assets = manifest.get("assets") or []
    asset_rows = []
    for item in assets:
        path = _resolve(folder, str(item.get("path", "")))
        actual = _sha256(path) if path.is_file() else None
        expected = item.get("sha256")
        asset_rows.append({
            "role": item.get("role"), "path": str(path), "exists": path.is_file(),
            "sha256": actual, "hash_match": bool(actual and expected and actual == expected),
            "source": item.get("source"), "license": item.get("license"),
        })

    reports: dict[str, bool] = {}
    if selected_mode == "REGRESSION":
        checks["regression_report"] = _evidence_report(folder / "reports" / "regression_report.json")
    elif selected_mode == "PRODUCTION_RELEASE":
        reports = {name: _evidence_report(folder / "reports" / f"{name}.json") for name in RELEASE_REPORTS}
        checks.update({
            "source_script": any((folder / name).is_file() for name in ("script.json", "script.md")),
            "assets_verified": bool(asset_rows) and all(row["hash_match"] and row["source"] and row["license"] for row in asset_rows),
            "audio_stream": "audio" in streams,
            "blender_execution": reports["blender_render_log"],
            "character_identity": _character_identity_verified(folder / "reports" / "blender_render_log.json"),
            "motion_canvas_execution": reports["motion_canvas_render_log"],
            "audio_validation": reports["audio_report"],
            "visual_review": _artistic_review(folder / "reports" / "visual_qa_report.json"),
            "reports": all(reports.values()),
        })

    passed = all(checks.values())
    acceptance_stage = "PRODUCTION_RELEASE" if passed and selected_mode == "PRODUCTION_RELEASE" else "TECHNICAL_PASS"
    if checks.get("visual_review") and not passed:
        acceptance_stage = "ARTISTIC_REVIEW"
    result = {
        "episode_id": manifest.get("episode_id", folder.name), "mode": selected_mode,
        "acceptance_stage": acceptance_stage,
        "delivery_profile": profile, "status": "PASS" if passed else "FAIL",
        "checks": checks, "assets": asset_rows, "reports": reports,
        "output": str(output), "output_sha256": _sha256(output) if output.is_file() else None,
        "probe": probe, "missing_dependencies": [name for name, ok in checks.items() if not ok],
    }
    logs = folder / "logs"
    logs.mkdir(exist_ok=True)
    (logs / "production_acceptance.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result

