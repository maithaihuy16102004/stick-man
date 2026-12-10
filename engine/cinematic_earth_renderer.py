"""Production bridge for deterministic CesiumJS geographic base frames.

The browser renderer owns the geographic camera, NASA imagery, borders,
markers and routes.  Motion graphics and audio stay in the existing production
pipeline.  Missing WebGL/runtime dependencies are fatal: this module never
falls back to the legacy zoom renderer.
"""
from __future__ import annotations

import json
import hashlib
import shutil
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image

from engine.curious_earth_tokens import load_curious_earth_profile
from engine.nasa_polar_completion import complete_arctic_if_needed

RENDERER_ID = "CINEMATIC_EARTH_CESIUM_V1"


def _safe(folder: Path, relative: str) -> Path:
    target = (folder / relative).resolve()
    if not target.is_relative_to(folder.resolve()):
        raise ValueError(f"cinematic earth asset escapes episode folder: {relative}")
    return target


def _image_size(path: Path) -> tuple[int, int]:
    with Image.open(path) as image:
        return image.size


def _countries(layer: dict[str, Any]) -> list[dict[str, Any]]:
    value = layer.get("countries") or []
    if isinstance(value, dict):
        value = [value]
    return [dict(item) for item in value if isinstance(item, dict)]


def _browser_asset(folder: Path, value: Any, label: str) -> str:
    """Return an episode-local URL after proving the referenced asset exists."""
    if not value:
        return ""
    raw = Path(str(value))
    target = raw.resolve() if raw.is_absolute() else _safe(folder, raw.as_posix())
    if not target.is_relative_to(folder.resolve()):
        raise ValueError(f"Cinematic Earth {label} escapes episode folder: {value}")
    if not target.is_file():
        raise FileNotFoundError(f"Cinematic Earth {label} missing: {target}")
    return "/episode/" + target.relative_to(folder.resolve()).as_posix()


def _runtime_countries(folder: Path, layer: dict[str, Any]) -> list[dict[str, Any]]:
    output = []
    for source in _countries(layer):
        item = dict(source)
        if item.get("flag_path"):
            item["flag_url"] = _browser_asset(folder, item["flag_path"], "country flag")
        output.append(item)
    return output


def _runtime_equipment(folder: Path, layer: dict[str, Any]) -> list[dict[str, Any]]:
    output = []
    for source in layer.get("military_assets") or []:
        if not isinstance(source, dict):
            continue
        item = dict(source)
        if item.get("sprite_path"):
            item["sprite_url"] = _browser_asset(folder, item["sprite_path"], "equipment sprite")
        output.append(item)
    return output


def build_runtime_config(folder: Path, timeline: dict[str, Any]) -> dict[str, Any]:
    layer = dict(timeline.get("scene", {}).get("map_layer") or {})
    globe_relative = str(layer.get("globe_asset") or layer.get("asset") or "")
    boundary_relative = str(layer.get("boundary_dataset") or "")
    if not globe_relative:
        raise FileNotFoundError("Cinematic Earth requires scene.map_layer.globe_asset")
    if not boundary_relative:
        raise FileNotFoundError("Cinematic Earth requires scene.map_layer.boundary_dataset")
    imagery = _safe(folder, globe_relative)
    boundary = _safe(folder, boundary_relative)
    if not imagery.is_file():
        raise FileNotFoundError(f"Cinematic Earth NASA imagery missing: {imagery}")
    if not boundary.is_file():
        raise FileNotFoundError(f"Cinematic Earth boundary dataset missing: {boundary}")
    render_boundary_relative = str(layer.get("render_boundary_dataset") or boundary_relative)
    render_boundary = _safe(folder, render_boundary_relative)
    if not render_boundary.is_file():
        raise FileNotFoundError(f"Cinematic Earth neutral territory mask missing: {render_boundary}")
    if layer.get("countries") and render_boundary_relative == boundary_relative:
        raise ValueError("Cinematic Earth country overlays require audited neutral territory masks")
    if layer.get("countries"):
        expected_mask_sha = str(layer.get("render_boundary_sha256") or "").lower()
        actual_mask_sha = hashlib.sha256(render_boundary.read_bytes()).hexdigest()
        if not expected_mask_sha or actual_mask_sha != expected_mask_sha:
            raise ValueError("Cinematic Earth neutral territory mask checksum mismatch")
    shot_cameras = dict(layer.get("shots") or {})
    imagery = complete_arctic_if_needed(folder, imagery, shot_cameras)
    width, height = _image_size(imagery)
    center_stage_types = {
        "ocean_depth_profile", "orbital_altitude_diagram", "strait_width_caliper",
        "river_confluence_diagram", "documentary_photo_callout", "canal_lock_diagram",
        "equal_area_comparison", "tectonic_divergence", "timezone_calendar_gag",
    }
    shots = []
    for shot in timeline.get("shots", []):
        cutaway_windows = []
        for ov in shot.get("overlays") or []:
            if not isinstance(ov, dict):
                continue
            otype = str(ov.get("type") or "")
            if otype not in center_stage_types:
                continue
            ov_start = max(0.0, float(ov.get("delay", 0.2)))
            ov_end = min(1.0, float(ov.get("end", 0.94)))
            ov_rev = max(0.04, float(ov.get("reveal", 0.12)))
            if otype == "documentary_photo_callout":
                ox = float(ov.get("x", 0.16))
                oy = float(ov.get("y", 0.44))
                ow = float(ov.get("width", 0.68))
                oh = float(ov.get("box_height", 0.30))
                bounds = [round(ox, 3), round(oy, 3), round(min(0.92, ox + ow), 3), round(min(0.82, oy + oh), 3)]
            else:
                otop = float(ov.get("top", ov.get("y", 0.35)))
                bounds = [0.10, round(otop, 3), 0.90, round(min(0.80, otop + 0.41), 3)]
            cutaway_windows.append({
                "start": round(ov_start, 3),
                "end": round(ov_end, 3),
                "reveal": round(ov_rev, 3),
                "bounds": bounds,
            })
        shots.append({
            "id": str(shot["id"]),
            "start_frame": int(shot["start_frame"]),
            "end_frame": int(shot["end_frame"]),
            "motion_rule": str(shot.get("motion_rule") or ""),
            "map_camera": dict(shot_cameras.get(str(shot["id"])) or {}),
            "cutaway_windows": cutaway_windows,
        })
    if not shots:
        raise ValueError("Cinematic Earth requires at least one compiled shot")
    runtime = dict(layer.get("imagery_runtime") or {})
    cache_root = Path(str(runtime.get("cache_root", "")))
    provider_id = str(runtime.get("provider_id", ""))
    tile_root = cache_root / provider_id if cache_root and provider_id else None
    plans = dict(runtime.get("plans") or {})
    zooms = [int(plan.get("render_zoom", 0)) for plan in plans.values() if plan]
    required = ("lon_min", "lon_max", "lat_min", "lat_max")
    framings = [
        dict(keyframe.get("coverage_framing") or keyframe.get("framing") or {})
        for plan in plans.values() if isinstance(plan, dict)
        for keyframe in (plan.get("keyframes") or []) if isinstance(keyframe, dict)
    ]
    tile_rectangles: list[dict[str, float]] = []
    hd_detail_rectangles: list[dict[str, float]] = []
    for plan in plans.values():
        if not isinstance(plan, dict):
            continue
        zoom = int(plan.get("render_zoom", 5))
        if zoom >= 5:
            p_frames = [
                dict(kf.get("coverage_framing") or kf.get("framing") or {})
                for kf in (plan.get("keyframes") or []) if isinstance(kf, dict)
            ]
            if p_frames and all(all(name in item for name in required) for item in p_frames):
                west = min(float(item["lon_min"]) for item in p_frames)
                east = max(float(item["lon_max"]) for item in p_frames)
                if east - west >= 359.5:
                    west, east = -180.0, 180.0
                south = max(-85.05112878, min(float(item["lat_min"]) for item in p_frames))
                north = min(85.05112878, max(float(item["lat_max"]) for item in p_frames))
                rect = {
                    "west": west,
                    "east": east,
                    "south": south,
                    "north": north,
                    "min_level": zoom,
                    "max_level": zoom,
                }
                if rect not in tile_rectangles:
                    tile_rectangles.append(rect)
        hd_rect = plan.get("hd_detail_rect")
        if isinstance(hd_rect, dict) and all(name in hd_rect for name in ("west", "east", "south", "north", "min_level", "max_level")):
            hd_clean = {
                "west": float(hd_rect["west"]),
                "east": float(hd_rect["east"]),
                "south": float(hd_rect["south"]),
                "north": float(hd_rect["north"]),
                "min_level": int(hd_rect["min_level"]),
                "max_level": int(hd_rect["max_level"]),
            }
            if hd_clean not in hd_detail_rectangles:
                hd_detail_rectangles.append(hd_clean)
    tile_rectangle = None
    if framings and all(all(name in framing for name in required) for framing in framings):
        tile_rectangle = {
            "west": min(float(item["lon_min"]) for item in framings),
            "east": max(float(item["lon_max"]) for item in framings),
            "south": min(float(item["lat_min"]) for item in framings),
            "north": max(float(item["lat_max"]) for item in framings),
        }
    tiles_enabled = bool(tile_root and tile_root.is_dir() and zooms)
    root = Path(__file__).resolve().parents[1]

    def _fp(path: Path, *, hash_small_bytes: int = 2_000_000) -> dict[str, Any]:
        if not path.is_file():
            return {"missing": True}
        st = path.stat()
        info: dict[str, Any] = {"size": int(st.st_size), "mtime_ns": int(st.st_mtime_ns)}
        if st.st_size <= hash_small_bytes:
            info["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        return info

    runtime_countries = _runtime_countries(folder, layer)
    runtime_equipment = _runtime_equipment(folder, layer)
    profile_name = str(
        timeline.get("art_direction_profile")
        or layer.get("art_direction_profile")
        or ""
    ).strip().lower()
    ce_defaults = load_curious_earth_profile() if profile_name in {"curious_earth", "animated_editorial_earth_v23"} else {}
    country_identity = dict(
        timeline.get("country_identity")
        or layer.get("country_identity")
        or ce_defaults.get("country_identity")
        or {}
    )
    map_visuals = dict(
        timeline.get("map_visuals")
        or layer.get("map_visuals")
        or ce_defaults.get("map_visuals")
        or {}
    )
    baloo_bold = root / "assets" / "fonts" / "baloo_2" / "Baloo2-Bold.ttf"
    baloo_extrabold = root / "assets" / "fonts" / "baloo_2" / "Baloo2-ExtraBold.ttf"
    tracked_assets: dict[str, Any] = {
        "runtime_js": _fp(root / "engine" / "cinematic_earth_web" / "runtime.js"),
        "route_motion_js": _fp(root / "engine" / "cinematic_earth_web" / "route_motion.js"),
        "index_html": _fp(root / "engine" / "cinematic_earth_web" / "index.html"),
        "cesium_js": _fp(root / "node_modules" / "cesium" / "Build" / "Cesium" / "Cesium.js", hash_small_bytes=0),
        "font_bold": _fp(root / "assets" / "fonts" / "be_vietnam_pro" / "BeVietnamPro-Bold.ttf", hash_small_bytes=0),
        "imagery": _fp(imagery, hash_small_bytes=0),
        "render_boundary": _fp(render_boundary, hash_small_bytes=0),
        "tile_root_present": bool(tiles_enabled),
    }
    if baloo_bold.is_file():
        tracked_assets["font_baloo_bold"] = _fp(baloo_bold, hash_small_bytes=0)
    if baloo_extrabold.is_file():
        tracked_assets["font_baloo_extrabold"] = _fp(baloo_extrabold, hash_small_bytes=0)
    for c_item in runtime_countries:
        if c_item.get("flag_path"):
            tracked_assets[f"flag:{c_item.get('id') or c_item.get('iso_a3')}"] = _fp(
                _safe(folder, str(c_item["flag_path"]))
            )
    for eq_item in runtime_equipment:
        if eq_item.get("sprite_path"):
            tracked_assets[f"sprite:{eq_item.get('id') or eq_item['sprite_path']}"] = _fp(
                _safe(folder, str(eq_item["sprite_path"]))
            )
    preset_cfg = dict(timeline.get("preset_config") or {})
    enable_3d_entities = bool(preset_cfg.get("enable_3d_entities") or timeline.get("enable_3d_entities", False))
    enable_cinematic_map = bool(preset_cfg.get("enable_cinematic_map") or timeline.get("enable_cinematic_map", False))
    raw_plan = timeline.get("entity3d_plan") if isinstance(timeline.get("entity3d_plan"), dict) else None
    is_map_only_plan = bool(timeline.get("map_only_3d_globe") or (raw_plan and raw_plan.get("map_only_mode")))
    entity3d_plan = raw_plan if (enable_3d_entities or is_map_only_plan) else None
    if enable_3d_entities:
        if not isinstance(entity3d_plan, dict) or not entity3d_plan.get("entities"):
            raise ValueError("enable_3d_entities=true requires a compiled entity3d_plan with >= 1 entity")
    if entity3d_plan is not None:
        for js_name in ("lighting_atmosphere.js", "cinematic_camera_runtime.js", "cinematic_camera.js", "entity3d_runtime.js"):
            tracked_assets[f"js:{js_name}"] = _fp(root / "engine" / "cinematic_earth_web" / js_name)
        for idx, ent in enumerate(entity3d_plan.get("entities") or []):
            for url_key in ("model_url", "low_lod_model_url"):
                u = str(ent.get(url_key) or "")
                if not u:
                    continue
                if not u.startswith("/episode/"):
                    raise ValueError(f"3D entity {ent.get('entity_id')} {url_key} must live under /episode/: {u}")
                rel_p = u[len("/episode/"):]
                resolved_glb = _safe(folder, rel_p)
                if not resolved_glb.is_file():
                    raise FileNotFoundError(f"3D entity GLB missing: {resolved_glb}")
                tracked_assets[f"glb:{idx}:{url_key}"] = _fp(resolved_glb)

    out_cfg = {
        "schema": "vebay.cinematic-earth-runtime.v1",
        "renderer": RENDERER_ID,
        "v23_enabled": bool(preset_cfg.get("enable_v23")),
        "art_direction_profile": profile_name,
        "country_identity": country_identity,
        "map_visuals": map_visuals,
        "episode_root": str(folder.resolve()),
        "width": int(timeline["width"]),
        "height": int(timeline["height"]),
        "fps": int(timeline["fps"]),
        "total_frames": int(timeline["total_frames"]),
        "shots": shots,
        "shot_order": [item["id"] for item in shots],
        "input_fingerprints": tracked_assets,
        "imagery": {"path": str(imagery), "width": width, "height": height,
                    "provenance": layer.get("provenance")},
        "boundary": {"path": str(render_boundary), "source_path": str(boundary),
                     "sha256": layer.get("render_boundary_sha256"),
                     "provenance": layer.get("boundary_provenance")},
        "tiles": {"enabled": tiles_enabled, "root": str(tile_root) if tile_root else "",
                  "extension": str(runtime.get("tile_format", "jpeg")),
                  "full_world_low_zoom": bool(runtime.get("full_world_low_zoom")),
                  "minimum_level": min(zooms) if zooms else 0,
                  "maximum_level": max(
                      [*zooms, *(int(r.get("max_level", 0)) for r in [*tile_rectangles, *hd_detail_rectangles])]
                  ) if zooms else 0,
                  "rectangle": tile_rectangle,
                  "rectangles": tile_rectangles,
                  "hd_detail_rectangles": hd_detail_rectangles,
                  "provider_id": provider_id},
        "map": {"countries": runtime_countries,
                "markers": list(layer.get("markers") or []),
                "routes": list(layer.get("routes") or []),
                "control_zones": list(layer.get("control_zones") or []),
                "front_lines": list(layer.get("front_lines") or []),
                "territory_spreads": list(layer.get("territory_spreads") or []),
                "events": list(layer.get("events") or []),
                "military_assets": [] if enable_3d_entities else runtime_equipment,
                "measurements": list(layer.get("measurements") or [])},
    }
    if enable_3d_entities or enable_cinematic_map or entity3d_plan is not None:
        out_cfg["enable_3d_entities"] = enable_3d_entities
        out_cfg["enable_cinematic_map"] = enable_cinematic_map
        out_cfg["map_only_3d_globe"] = is_map_only_plan
        out_cfg["in_video_attribution"] = bool(preset_cfg.get("in_video_attribution", False))
        if entity3d_plan is not None:
            out_cfg["entity3d"] = entity3d_plan
    return out_cfg


def render_base_frames(folder: Path, timeline: dict[str, Any], frames: Path,
                       *, frame_indices: list[int] | None = None) -> dict[str, Any]:
    root = folder.parents[1]
    node = shutil.which("node")
    if not node:
        raise FileNotFoundError("Cinematic Earth requires Node.js on PATH")
    renderer = root / "scripts" / "render_cinematic_earth.mjs"
    cesium = root / "node_modules" / "cesium" / "Build" / "Cesium" / "Cesium.js"
    playwright = root / "node_modules" / "playwright-core"
    for label, target in (("renderer entry point", renderer), ("CesiumJS runtime", cesium),
                          ("playwright-core", playwright)):
        if not target.exists():
            raise FileNotFoundError(f"Cinematic Earth {label} missing: {target}")
    reports = folder / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    frames.mkdir(parents=True, exist_ok=True)
    config = build_runtime_config(folder, timeline)
    config_path = reports / "cinematic_earth_runtime.json"
    prior = None
    if config_path.is_file():
        try:
            prior = json.loads(config_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            pass
    # The Node driver controls capture/resume; the WebGL runtime and inputs
    # determine pixels.  A driver-only resume fix must not discard a long
    # sequence of otherwise identical geographic frames.
    renderer_inputs = [
        root / "engine" / "cinematic_earth_web" / "runtime.js",
        root / "engine" / "cinematic_earth_web" / "route_motion.js",
        root / "engine" / "cinematic_earth_web" / "index.html",
        cesium,
        root / "assets" / "fonts" / "be_vietnam_pro" / "BeVietnamPro-Bold.ttf",
        Path(config["imagery"]["path"]),
        Path(config["boundary"]["path"]),
    ]
    for extra_font in (
        root / "assets" / "fonts" / "baloo_2" / "Baloo2-Bold.ttf",
        root / "assets" / "fonts" / "baloo_2" / "Baloo2-ExtraBold.ttf",
    ):
        if extra_font.is_file():
            renderer_inputs.append(extra_font)
    for c_item in config.get("map", {}).get("countries") or []:
        if c_item.get("flag_path"):
            renderer_inputs.append(_safe(folder, str(c_item["flag_path"])))
    for eq_item in config.get("map", {}).get("military_assets") or []:
        if eq_item.get("sprite_path"):
            renderer_inputs.append(_safe(folder, str(eq_item["sprite_path"])))
    if config.get("enable_3d_entities") or config.get("enable_cinematic_map"):
        for js_name in ("lighting_atmosphere.js", "cinematic_camera_runtime.js", "cinematic_camera.js", "entity3d_runtime.js"):
            js_file = root / "engine" / "cinematic_earth_web" / js_name
            if js_file.is_file():
                renderer_inputs.append(js_file)
        for ent in (config.get("entity3d") or {}).get("entities") or []:
            for url_key in ("model_url", "low_lod_model_url"):
                u = str(ent.get(url_key) or "")
                if u.startswith("/episode/"):
                    renderer_inputs.append(_safe(folder, u[len("/episode/"):]))
    existing = sorted(frames.glob("frame_*.png"))
    cache_valid = prior == config and bool(existing) and all(
        source.is_file() and source.stat().st_mtime_ns <= existing[0].stat().st_mtime_ns
        for source in renderer_inputs
    )
    if cache_valid:
        for item in existing:
            try:
                with Image.open(item) as image:
                    image.verify()
            except (OSError, ValueError):
                item.unlink(missing_ok=True)
        print(f"EARTH_RESUME {sum(1 for _ in frames.glob('frame_*.png'))}/{timeline['total_frames']}", flush=True)
    else:
        folder_res = folder.resolve()
        frames_res = frames.resolve()
        if not frames_res.is_relative_to(folder_res) or frames_res == folder_res:
            raise ValueError(f"Unsafe frames cleanup directory outside episode root: {frames}")
        for stale in existing:
            if not stale.is_symlink() and stale.resolve().is_relative_to(frames_res):
                stale.unlink()
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    expected = len(frame_indices) if frame_indices else int(timeline["total_frames"])
    target_paths = ([frames / f"frame_{idx:04d}.png" for idx in frame_indices]
                    if frame_indices else None)
    browser_report = reports / "cinematic_earth_browser.json"
    ready_count = (sum(1 for p in target_paths if p.is_file() and p.stat().st_size > 0)
                   if target_paths else sum(1 for _ in frames.glob("frame_*.png")))
    if cache_valid and ready_count == expected and browser_report.is_file():
        state = json.loads(browser_report.read_text(encoding="utf-8"))
        if not state.get("errors") and not state.get("missing_tile_requests"):
            print(f"EARTH_CACHE_HIT {expected}/{expected}", flush=True)
            report = {"schema": "vebay.cinematic-earth-production.v1", "status": "FRAMES_READY",
                      "renderer": RENDERER_ID, "frames": expected,
                      "resolution": [timeline["width"], timeline["height"]], "fps": timeline["fps"],
                      "config": config_path.relative_to(folder).as_posix(),
                      "browser_report": "reports/cinematic_earth_browser.json",
                      "legacy_fallback_used": False, "reused_base_frames": True}
            (reports / "cinematic_earth_report.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            return report
    log_path = folder / "logs" / "cinematic_earth.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    command = [node, str(renderer), "--config", str(config_path), "--frames", str(frames)]
    if frame_indices:
        command.extend(["--frame-indices", ",".join(str(i) for i in frame_indices)])
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, cwd=root, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                   errors="replace", bufsize=1)
        assert process.stdout
        for line in process.stdout:
            log.write(line)
            log.flush()
            print(line, end="", flush=True)
        returncode = process.wait()
    if returncode:
        raise RuntimeError(f"Cinematic Earth render failed ({returncode}); see {log_path}")
    actual = (sum(1 for p in target_paths if p.is_file() and p.stat().st_size > 0)
              if target_paths else sum(1 for item in frames.glob("frame_*.png") if item.stat().st_size > 0))
    if actual != expected:
        raise RuntimeError(f"Cinematic Earth frame count mismatch: expected {expected}, got {actual}")
    _write_camera_reports_if_present(config, reports, browser_report)
    report = {"schema": "vebay.cinematic-earth-production.v1", "status": "FRAMES_READY",
              "renderer": RENDERER_ID, "frames": actual,
              "resolution": [timeline["width"], timeline["height"]], "fps": timeline["fps"],
              "config": config_path.relative_to(folder).as_posix(),
              "browser_report": "reports/cinematic_earth_browser.json",
              "legacy_fallback_used": False}
    (reports / "cinematic_earth_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def _write_camera_reports_if_present(config: dict[str, Any], reports: Path, browser_report: Path) -> None:
    """Persist structured camera_plan.json and per-frame camera_telemetry.json when Camera Director is active."""
    entity3d = config.get("entity3d") if isinstance(config.get("entity3d"), dict) else None
    if not entity3d or not entity3d.get("camera_plan"):
        return
    plan_payload = {
        "schema": "vebay.camera-plan.v1",
        "camera_director_version": entity3d.get("camera_director_version", "v23.2"),
        "episode_id": entity3d.get("episode_id"),
        "domain": entity3d.get("domain"),
        "archetype": entity3d.get("archetype"),
        "map_only_mode": bool(entity3d.get("map_only_mode")),
        "summary": entity3d.get("camera_plan_summary") or {},
        "shots": entity3d.get("camera_plan") or [],
    }
    (reports / "camera_plan.json").write_text(json.dumps(plan_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    if browser_report.is_file():
        try:
            brow = json.loads(browser_report.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            brow = {}
        trace = list(brow.get("camera_trace") or [])
        telemetry_payload = {
            "schema": "vebay.camera-telemetry.v1",
            "episode_id": entity3d.get("episode_id"),
            "domain": entity3d.get("domain"),
            "fps": int(config.get("fps") or 30),
            "resolution": [int(config.get("width") or 540), int(config.get("height") or 960)],
            "frame_count": len(trace),
            "frames": trace,
        }
        (reports / "camera_telemetry.json").write_text(json.dumps(telemetry_payload, ensure_ascii=False, indent=2), encoding="utf-8")
