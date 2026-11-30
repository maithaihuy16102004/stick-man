"""Data-driven 3D-equipment × NASA satellite acceptance renderer.

The renderer contains no country, war, route or episode constants. All story
facts and timings come from ``story.json`` inside the selected episode.
Blender is used only before this stage to produce three transparent equipment
sprite classes; the actual scene remains the NASA raster compositor.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ai_clip_studio.map_renderer import render_map
from engine.equipment_sprite_assets import ALLOWED_KINDS, sha256
from engine.hybrid_map_assets import provision_episode_map_assets
from engine.map_geometry import equipment_motion_state, smoothstep
from engine.overlay_engine import area_comparison, flag_badge, flag_comparison, reference_photo
from engine.source_credits import write_source_credits


ROOT = Path(__file__).resolve().parents[1]


def _safe(folder: Path, relative: str) -> Path:
    target = (folder / relative).resolve()
    if not target.is_relative_to(folder.resolve()):
        raise ValueError(f"story asset escapes episode folder: {relative}")
    if not target.is_file():
        raise FileNotFoundError(f"story asset missing: {relative}")
    return target


def _font(size: int, bold=False):
    paths = [Path("C:/Windows/Fonts/montserrat-semibold.ttf" if bold else "C:/Windows/Fonts/montserrat-regular.ttf"),
             Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
             Path("C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf")]
    for path in paths:
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def _sha256_text(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _window(seconds: float, start: float, end: float, fade=.25) -> tuple[float, float]:
    phase = (seconds - start) / max(.001, end - start)
    alpha = smoothstep((seconds - start) / fade) * smoothstep((end - seconds) / fade)
    return max(0.0, min(1.0, phase)), alpha


def _camera_state(camera: dict, seconds: float, duration: float) -> tuple[dict, str]:
    """Evaluate an episode-agnostic, purpose-labelled camera shot plan."""
    shots = list(camera.get("shots") or [])
    if shots:
        selected_index = next((index for index, shot in enumerate(shots)
                               if float(shot["active"][0]) <= seconds < float(shot["active"][1])),
                              len(shots) - 1 if seconds >= float(shots[-1]["active"][1]) else 0)
        selected = shots[selected_index]
        start_time, end_time = map(float, selected["active"])
        move_t = smoothstep((seconds - start_time) / max(.001, end_time - start_time))
        start = selected.get("framing_start") or selected["framing"]
        end = selected.get("framing_end") or selected.get("framing") or start
        transition = max(0.0, float(selected.get("transition_seconds", .22)))
        if selected_index > 0 and transition > 0 and seconds < start_time + transition:
            previous = shots[selected_index - 1]
            previous_end = previous.get("framing_end") or previous.get("framing") or previous["framing_start"]
            bridge = smoothstep((seconds - start_time) / transition)
            start = {key: float(previous_end[key]) + (float(start[key]) - float(previous_end[key])) * bridge
                     for key in ("lon_min", "lon_max", "lat_min", "lat_max")}
        framing = {key: float(start[key]) + (float(end[key]) - float(start[key])) * move_t
                   for key in ("lon_min", "lon_max", "lat_min", "lat_max")}
        return framing, str(selected.get("id", "authored_camera_shot"))
    map_t = smoothstep((seconds - float(camera.get("flat_start", 1.2))) /
                       max(.001, duration - float(camera.get("flat_start", 1.2))))
    start, end = camera["framing_start"], camera["framing_end"]
    return ({key: float(start[key]) + (float(end[key]) - float(start[key])) * map_t
             for key in ("lon_min", "lon_max", "lat_min", "lat_max")}, "legacy_continuous")


def _active_camera_shot(camera: dict, seconds: float) -> dict | None:
    return next((shot for shot in camera.get("shots") or []
                 if float(shot["active"][0]) <= seconds < float(shot["active"][1])), None)


def _bed(path: Path, duration: float, rate=48000) -> dict:
    """Create an original restrained documentary bed; never called a voice."""
    t = np.arange(round(duration * rate), dtype=np.float64) / rate
    fade = np.minimum(1.0, np.minimum(t / 1.2, (duration - t) / 1.4))
    chord = (.36 * np.sin(math.tau * 55 * t) + .22 * np.sin(math.tau * 82.5 * t) +
             .13 * np.sin(math.tau * 110 * t))
    pulse = .55 + .45 * np.sin(math.tau * .18 * t) ** 2
    signal = np.clip(chord * pulse * fade * .19, -1, 1)
    pcm = (signal * 32767).astype("<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1); output.setsampwidth(2); output.setframerate(rate); output.writeframes(pcm.tobytes())
    return {"path": path.name, "duration_seconds": duration, "sample_rate": rate,
            "source": "deterministic original synthesis", "voice_content": False,
            "sha256": sha256(path)}


def _load_sources(episode: Path, config: dict) -> tuple[dict, dict, dict, dict]:
    staged = provision_episode_map_assets(episode)
    nasa = _safe(episode, staged["asset"])
    nasa_manifest = json.loads(_safe(episode, staged["provenance"]).read_text(encoding="utf-8"))
    nasa_record = next(item for item in nasa_manifest["files"] if item["path"] == nasa.name)
    globe_proxy = episode / "assets/nasa/globe_proxy_4320.jpg"
    globe_marker = globe_proxy.with_suffix(".source.sha256")
    globe_signature = hashlib.sha256((nasa_record["sha256"] + "4320x2160").encode()).hexdigest()
    if not globe_proxy.is_file() or not globe_marker.is_file() or globe_marker.read_text() != globe_signature:
        previous_limit = Image.MAX_IMAGE_PIXELS
        Image.MAX_IMAGE_PIXELS = None
        try:
            with Image.open(nasa) as opened:
                opened.convert("RGB").resize((4320, 2160), Image.Resampling.LANCZOS).save(
                    globe_proxy, quality=94, optimize=True)
            globe_marker.write_text(globe_signature)
        finally:
            Image.MAX_IMAGE_PIXELS = previous_limit
    proxy_bounds = dict(config.get("regional_proxy_bounds") or {})
    if proxy_bounds:
        proxy = episode / "assets/nasa/regional_proxy.png"
        marker = proxy.with_suffix(".source.sha256")
        signature = hashlib.sha256((nasa_record["sha256"] + json.dumps(proxy_bounds, sort_keys=True)).encode()).hexdigest()
        if not proxy.is_file() or not marker.is_file() or marker.read_text() != signature:
            previous_limit = Image.MAX_IMAGE_PIXELS
            Image.MAX_IMAGE_PIXELS = None
            try:
                with Image.open(nasa) as opened:
                    source = opened.convert("RGB")
                width, height = source.size
                box = (round((float(proxy_bounds["lon_min"]) + 180) / 360 * width),
                       round((90 - float(proxy_bounds["lat_max"])) / 180 * height),
                       round((float(proxy_bounds["lon_max"]) + 180) / 360 * width),
                       round((90 - float(proxy_bounds["lat_min"])) / 180 * height))
                regional = source.crop(box).resize((2400, 3200), Image.Resampling.LANCZOS)
                regional.save(proxy, optimize=True)
                marker.write_text(signature)
            finally:
                Image.MAX_IMAGE_PIXELS = previous_limit
        proxy_record = {"path": proxy, "bounds": proxy_bounds, "sha256": sha256(proxy)}
    else:
        proxy_record = None
    boundaries = _safe(episode, staged["boundary_dataset"])
    boundary_manifest = json.loads((boundaries.parent / "source.json").read_text(encoding="utf-8"))
    boundary_record = next(item for item in boundary_manifest["files"] if item["path"] == boundaries.name)
    equipment_manifest_path = _safe(episode, config["equipment_manifest"])
    equipment_manifest = json.loads(equipment_manifest_path.read_text(encoding="utf-8"))
    equipment = {}
    for record in equipment_manifest["assets"]:
        target = equipment_manifest_path.parent / record["path"]
        if record["kind"] not in ALLOWED_KINDS or sha256(target) != record["sha256"]:
            raise ValueError(f"invalid equipment manifest record: {record.get('id')}")
        equipment[record["kind"]] = {**record, "absolute_path": str(target)}
    imagery = {}
    for record in config.get("imagery_assets") or []:
        target = _safe(episode, record["path"])
        if sha256(target) != str(record.get("sha256", "")).lower():
            raise ValueError(f"imagery checksum mismatch: {record['path']}")
        if not record.get("source_url") or not record.get("credit"):
            raise ValueError(f"imagery provenance incomplete: {record['path']}")
        imagery[str(record["id"])] = {**record, "path": target}
    return ({"path": nasa, "globe_proxy": globe_proxy, "manifest": nasa_manifest,
             "record": nasa_record, "proxy": proxy_record},
            {"path": boundaries, "manifest": boundary_manifest, "record": boundary_record},
            equipment, imagery)


def validate_story(episode: Path, config: dict) -> dict:
    if config.get("schema") != "vebay.equipment-story.v1":
        raise ValueError("story.json schema must be vebay.equipment-story.v1")
    if float(config.get("duration_seconds", 0)) < 12:
        raise ValueError("acceptance story must be at least 12 seconds")
    for item in config.get("equipment") or []:
        if item.get("kind") not in ALLOWED_KINDS:
            raise ValueError(f"equipment kind is not allowed: {item.get('kind')}")
        if item.get("fact_status") not in {"historical", "hypothetical", "illustrative"}:
            raise ValueError(f"equipment {item.get('id')} needs fact_status")
        if item.get("fact_status") == "historical" and not item.get("source_url"):
            raise ValueError(f"historical equipment {item.get('id')} requires source_url")
        maximum_width = float(config["resolution"][0]) * .14
        if float(item.get("asset_width", 0)) <= 0 or float(item["asset_width"]) > maximum_width:
            raise ValueError(
                f"equipment {item.get('id')} asset_width must be >0 and <=14% of map width "
                f"({maximum_width:.1f}px)")
        equipment_motion_state(item, 0.5)
    for flag in config.get("flags") or []:
        target = _safe(episode, flag["path"])
        if sha256(target) != flag["sha256"]:
            raise ValueError(f"flag checksum mismatch: {flag['path']}")
        if not flag.get("source_url") or not flag.get("license"):
            raise ValueError(f"flag provenance incomplete: {flag['path']}")
    for overlay in config.get("overlays") or []:
        if overlay.get("type") not in {"reference_photo", "flag_badge"}:
            continue
        target = _safe(episode, str(overlay.get("path", "")))
        expected = str(overlay.get("sha256", "")).lower()
        if not expected or sha256(target) != expected:
            raise ValueError(f"overlay checksum missing or mismatched: {overlay.get('path')}")
        if not overlay.get("source_url") or not overlay.get("license"):
            raise ValueError(f"overlay provenance incomplete: {overlay.get('path')}")
    _safe(episode, config["voiceover"])
    nasa, boundaries, equipment, imagery = _load_sources(episode, config)
    return {"nasa": nasa, "boundaries": boundaries, "equipment": equipment, "imagery": imagery}


def _flat_spec(config: dict, sources: dict, seconds: float) -> dict:
    duration = float(config["duration_seconds"])
    camera = config["camera"]
    framing, composition_id = _camera_state(camera, seconds, duration)
    equipment_assets, routes = [], []
    for item in config["equipment"]:
        active_start, active_end = map(float, item["active"])
        if seconds < active_start:
            continue
        clock = max(0.0, min(1.0, (seconds - active_start) / max(.001, active_end - active_start)))
        state = equipment_motion_state(item, clock)
        asset = dict(item)
        record = sources["equipment"][item["kind"]]
        asset.update({"lod": "3d_sprite", "sprite_path": record["absolute_path"],
                      "sprite_sha256_verified": True, "motion_clock_t": clock,
                      "progress_t": clock})
        equipment_assets.append(asset)
        route = {"id": f"route_{item['id']}", "points": item["path"], "smooth": True,
                 "progress_t": state["progress"], "type": item.get("route_type", "movement"),
                 "color": item.get("route_color", [255, 205, 85]),
                 "width": item.get("route_width", 5), "schematic": True,
                 "show_plan": seconds >= active_start - .35,
                 "head_marker": False}
        routes.append(route)
    events = []
    spreads = []
    for event in config.get("events") or []:
        start, end = map(float, event["active"])
        progress, alpha = _window(seconds, start, end, .18)
        if alpha > 0:
            events.append({**event, "progress_t": alpha, "pulse_phase": progress})
            if event.get("territory_polygon"):
                spreads.append({"id": f"spread_{event['id']}", "polygon": event["territory_polygon"],
                                "origin": event.get("origin", [event["lon"], event["lat"]]),
                                "progress_t": progress, "fact_status": event["fact_status"],
                                "color": event.get("territory_color", [232, 70, 48]), "alpha": 68})
    nasa, boundaries = sources["nasa"], sources["boundaries"]
    flags = {str(item["id"]).upper(): item for item in config.get("flags") or []}
    countries = []
    for authored in config.get("countries", []):
        country = dict(authored)
        flag = flags.get(str(country.get("flag_id", "")).upper()) if "flag_id" in country else None
        if flag:
            flag_start, flag_end = map(float, country.get("flag_active", [2.0, 3.2]))
            flag_t = smoothstep((seconds - flag_start) / max(.001, flag_end - flag_start))
            visible_until = float(country.get("flag_visible_until", duration + 1))
            if seconds <= visible_until:
                country.update({"flag_path": str(_safe(Path(config["_episode_folder"]), flag["path"])),
                                "flag_sha256_verified": True,
                                "flag_reveal_t": flag_t,
                                "flag_alpha": int(country.get("flag_alpha", 158))})
        countries.append(country)
    raster = nasa.get("proxy")
    active_shot = _active_camera_shot(camera, seconds)
    imagery = sources.get("imagery", {}).get(str((active_shot or {}).get("imagery_id", "")))
    raster_path = imagery["path"] if imagery else (raster["path"] if raster else nasa["path"])
    raster_bounds = imagery.get("bounds") if imagery else (raster["bounds"] if raster else None)
    raster_provenance = ({"source_url": imagery["source_url"], "credit_line": imagery["credit"],
                          "sha256": imagery["sha256"], "source_page": imagery["source_url"]}
                         if imagery else
                         {"source_url": nasa["record"]["source_url"],
                          "credit_line": nasa["manifest"]["credit_line"],
                          "sha256": nasa["record"]["sha256"],
                          "source_page": nasa["manifest"]["source_page"]})
    markers = [marker for marker in config.get("markers", [])
               if not marker.get("active") or float(marker["active"][0]) <= seconds <= float(marker["active"][1])]
    return {"mode": "nasa_raster", "raster_path": str(raster_path),
            "raster_bounds": raster_bounds, "provenance": raster_provenance,
            "size": config["resolution"], "framing": framing,
            "composition_id": composition_id,
            "grade": config.get("grade", {"saturation": .9, "contrast": 1.16, "brightness": .78}),
            "boundary_dataset_path": str(boundaries["path"]),
            "boundary_provenance": {"dataset": boundaries["manifest"]["dataset"],
                                    "source_url": boundaries["manifest"]["source_url"],
                                    "license": boundaries["manifest"]["license"],
                                    "sha256": boundaries["record"]["sha256"]},
            "draw_all_boundaries": True, "countries": countries,
            "markers": markers, "routes": routes,
            "military_assets": equipment_assets, "events": events,
            "territory_spreads": spreads, "attribution": raster_provenance["credit_line"],
            "draw_attribution": config.get("attribution_policy", "metadata") == "on_video"}


def _draw_text_cues(image: Image.Image, cues: list[dict], seconds: float) -> None:
    width, height = image.size
    for cue in cues:
        start, end = map(float, cue["active"])
        phase, alpha = _window(seconds, start, end, float(cue.get("fade", .22)))
        if alpha <= 0:
            continue
        text = str(cue["text"]).upper()
        role = str(cue.get("role", "event_caption"))
        default_sizes = {"headline": .064, "country_title": .052, "location": .038,
                         "date": .033, "important_number": .076,
                         "event_caption": .044, "geographic_callout": .040}
        face = _font(round(width * float(cue.get("size", default_sizes.get(role, .044)))), True)
        text_layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(text_layer, "RGBA")
        extent = draw.textbbox((0, 0), text, font=face)
        tw = extent[2] - extent[0]
        safe_width = width * float(cue.get("max_width", .86))
        if tw > safe_width:
            face = _font(max(18, round(face.size * safe_width / tw)), True)
            extent = draw.textbbox((0, 0), text, font=face)
            tw = extent[2] - extent[0]
        alignment = str(cue.get("align", "center"))
        anchor_x = width * float(cue.get("x", .5))
        x = round(anchor_x - (0 if alignment == "left" else tw if alignment == "right" else tw / 2))
        y = round(height * float(cue.get("y", .82)) + (1 - smoothstep(phase * 4)) * 28)
        accent = tuple(cue.get("color", [255, 211, 92]))
        # Localized editorial field: preserve the satellite image instead of
        # repeatedly laying a full-width grey strip over every cue.
        back = Image.new("RGBA", image.size, (0, 0, 0, 0))
        back_pixels = np.zeros((height, width, 4), dtype=np.uint8)
        band_top = max(0, y - 20); band_bottom = min(height, y + face.size + 30)
        if band_bottom > band_top:
            left = max(0, x - 34); right = min(width, x + tw + 54)
            local_width = max(1, right - left)
            edge = max(1, round(local_width * .18))
            horizontal = np.concatenate((np.linspace(0, 120, edge, dtype=np.uint8),
                                         np.full(max(0, local_width - edge * 2), 120, dtype=np.uint8),
                                         np.linspace(120, 0, edge, dtype=np.uint8)))[:local_width]
            back_pixels[band_top:band_bottom, left:right, 3] = horizontal
            back_pixels[band_top:band_bottom, :, :3] = (2, 7, 13)
        back = Image.fromarray(back_pixels)
        back.putalpha(back.getchannel("A").point(lambda value: round(value * alpha)))
        image.alpha_composite(back)
        accent_x = max(24, x - 20)
        if role in {"headline", "event_caption", "geographic_callout"}:
            draw.rounded_rectangle((accent_x, y + 2, accent_x + 7, y + face.size - 3),
                                   radius=3, fill=accent + (round(240 * alpha),))
        elif role == "important_number":
            draw.line((x, y + face.size + 10, x + tw, y + face.size + 10),
                      fill=accent + (round(230 * alpha),), width=max(3, width // 180))
        draw.text((x, y), text, font=face, fill=(255, 252, 244, round(255 * alpha)),
                  stroke_width=2, stroke_fill=(2, 7, 12, round(225 * alpha)))
        reveal_width = round(width * smoothstep(min(1.0, phase * 4.5)))
        reveal = Image.new("L", image.size, 0)
        ImageDraw.Draw(reveal).rectangle((0, 0, reveal_width, height), fill=255)
        text_layer.putalpha(Image.fromarray(
            np.minimum(np.asarray(text_layer.getchannel("A")), np.asarray(reveal))))
        image.alpha_composite(text_layer)


def render_frame(episode: Path, config: dict, sources: dict, frame: int) -> tuple[Image.Image, dict]:
    fps = int(config["fps"]); seconds = frame / fps
    flat_spec = _flat_spec(config, sources, seconds)
    globe_end = float(config["camera"].get("globe_end", 2.0))
    active_camera = _active_camera_shot(config["camera"], seconds)
    return_to_globe = bool(active_camera and active_camera.get("projection") == "globe")
    if seconds < globe_end or return_to_globe:
        if return_to_globe:
            active_start, active_end = map(float, active_camera["active"])
            phase = smoothstep((seconds - active_start) / max(.001, active_end - active_start))
        else:
            phase = smoothstep(seconds / globe_end)
        globe = dict(flat_spec)
        globe.pop("raster_bounds", None)
        globe.update({"projection": "globe", "raster_path": str(sources["nasa"]["globe_proxy"]),
                      "routes": [], "markers": [], "countries": [],
                      "military_assets": [], "events": [], "territory_spreads": [],
                      "center_lon": float((active_camera or config["camera"]).get("center_lon_start", config["camera"]["globe_lon_start"])) +
                                    (float((active_camera or config["camera"]).get("center_lon_end", config["camera"]["globe_lon_end"])) - float((active_camera or config["camera"]).get("center_lon_start", config["camera"]["globe_lon_start"]))) * phase,
                      "center_lat": float((active_camera or config["camera"]).get("center_lat_start", config["camera"]["globe_lat_start"])) +
                                    (float((active_camera or config["camera"]).get("center_lat_end", config["camera"]["globe_lat_end"])) - float((active_camera or config["camera"]).get("center_lat_start", config["camera"]["globe_lat_start"]))) * phase,
                      "globe_radius": float((active_camera or config["camera"]).get("globe_radius_start", config["camera"].get("globe_radius_start", .34))) +
                                      (float((active_camera or config["camera"]).get("globe_radius_end", config["camera"].get("globe_radius_end", .83))) -
                                       float((active_camera or config["camera"]).get("globe_radius_start", config["camera"].get("globe_radius_start", .34)))) * phase})
        image, audit = render_map(globe)
        blend_start = float(config["camera"].get("flat_start", 1.25))
        if seconds >= blend_start and not return_to_globe:
            flat, flat_audit = render_map(flat_spec)
            blend = smoothstep((seconds - blend_start) / max(.001, globe_end - blend_start))
            image = Image.blend(image.convert("RGB"), flat.convert("RGB"), blend)
            audit["transition_to_flat"] = round(blend, 4)
            audit["flat_audit"] = flat_audit
        if return_to_globe:
            transition_seconds = max(.001, float(active_camera.get("globe_transition_seconds", .6)))
            transition_t = smoothstep((seconds - active_start) / transition_seconds)
            if transition_t < 1:
                flat, flat_audit = render_map(flat_spec)
                # A gentle cross-zoom bridges the flat geographic crop into
                # the globe without a one-frame perspective snap.
                overscan = 1.0 + .035 * math.sin(math.pi * transition_t)
                if overscan > 1:
                    enlarged = flat.resize((round(flat.width * overscan), round(flat.height * overscan)),
                                            Image.Resampling.LANCZOS)
                    left = (enlarged.width - flat.width) // 2
                    top = (enlarged.height - flat.height) // 2
                    flat = enlarged.crop((left, top, left + flat.width, top + flat.height))
                image = Image.blend(flat.convert("RGB"), image.convert("RGB"), transition_t)
                audit["transition_from_flat"] = round(transition_t, 4)
                audit["flat_audit"] = flat_audit
            audit["return_to_globe"] = True
    else:
        image, audit = render_map(flat_spec)
    audit["composition_id"] = flat_spec.get("composition_id", "globe")
    image = image.convert("RGBA")
    for overlay in config.get("overlays") or []:
        start, end = map(float, overlay["active"])
        phase, alpha = _window(seconds, start, end, float(overlay.get("fade", .25)))
        if alpha <= 0:
            continue
        if overlay["type"] == "flag_comparison":
            flag_comparison(image, episode, overlay, phase, alpha)
        elif overlay["type"] == "flag_badge":
            flag_badge(image, episode, overlay, phase, alpha)
        elif overlay["type"] == "area_comparison":
            area_comparison(image, overlay, phase, alpha)
        elif overlay["type"] == "reference_photo":
            clean_overlay = dict(overlay)
            clean_overlay["draw_credit"] = config.get("attribution_policy", "metadata") == "on_video"
            if clean_overlay.get("presentation") == "fullscreen":
                image.alpha_composite(Image.new("RGBA", image.size, (0, 0, 0, round(185 * alpha))))
            reference_photo(image, episode, clean_overlay, phase, alpha)
        else:
            raise ValueError(f"unsupported story overlay: {overlay['type']}")
    _draw_text_cues(image, config.get("text_cues", []), seconds)
    return image.convert("RGB"), audit


def _mix_audio(episode: Path, config: dict, silent: Path, output: Path) -> dict:
    duration = float(config["duration_seconds"])
    voice = _safe(episode, config["voiceover"])
    bgm = episode / "audio/documentary_bed.wav"
    bed_record = _bed(bgm, duration)
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(silent),
               "-i", str(voice), "-i", str(bgm)]
    inputs = []
    for cue in config.get("sfx") or []:
        path = ROOT / "library/audio/original_sfx" / cue["file"]
        if not path.is_file():
            raise FileNotFoundError(f"designed SFX missing: {path}")
        command += ["-i", str(path)]
        inputs.append((len(inputs) + 3, cue, path))
    filters = [
        f"[1:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume=1.0,apad=whole_dur={duration},asplit=2[voice][voice_sc]",
        "[2:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume=0.12[bed]",
        "[bed][voice_sc]sidechaincompress=threshold=0.035:ratio=7:attack=18:release=320[bgm]",
    ]
    mix = ["[voice]", "[bgm]"]
    sfx_records = []
    for input_index, cue, path in inputs:
        delay = round(float(cue["at"]) * 1000)
        label = f"sfx{input_index}"
        volume = float(cue.get("volume", .32))
        pan = .35 if input_index % 2 else -.35
        left = (1 - pan) / 2; right = (1 + pan) / 2
        filters.append(f"[{input_index}:a]aresample=48000,pan=stereo|c0={left:.3f}*c0|c1={right:.3f}*c0,volume={volume},adelay={delay}|{delay}[{label}]")
        mix.append(f"[{label}]")
        sfx_records.append({"file": path.name, "at": cue["at"], "volume": volume, "sha256": sha256(path)})
    filters.append("".join(mix) + f"amix=inputs={len(mix)}:duration=longest:normalize=0,loudnorm=I=-14:LRA=9:TP=-1.0,alimiter=limit=0.94[aout]")
    command += ["-filter_complex", ";".join(filters), "-map", "0:v:0", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-t", str(duration),
                "-movflags", "+faststart", str(output)]
    subprocess.run(command, check=True)
    return {"voice": {"path": config["voiceover"], "sha256": sha256(voice)},
            "bgm": bed_record, "sfx": sfx_records}


def render(episode: Path, frame_only: int | None = None) -> Path:
    config_path = episode / "story.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["_episode_folder"] = str(episode.resolve())
    sources = validate_story(episode, config)
    source_ledger = write_source_credits(episode, config, sources)
    output = episode / str(config.get("output_folder", "renders/equipment_story_acceptance"))
    evidence = output / "evidence_frames"
    output.mkdir(parents=True, exist_ok=True); evidence.mkdir(exist_ok=True)
    if frame_only is not None:
        image, audit = render_frame(episode, config, sources, frame_only)
        target = evidence / f"frame_{frame_only:04d}.png"
        image.save(target)
        (output / f"frame_{frame_only:04d}.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
        (output / "portability_smoke_report.json").write_text(json.dumps({
            "status": "PASS", "episode": episode.name, "story_sha256": _sha256_text(config_path),
            "frame": frame_only, "seconds": round(frame_only / int(config["fps"]), 3),
            "resolution": config["resolution"], "allowed_3d": sorted(ALLOWED_KINDS),
            "terrain_3d": False, "renderer": "engine.equipment_story_renderer",
            "evidence_frame": str(target), "map_audit": audit,
            "source_ledger": str(episode / "metadata/sources.json"),
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        return target
    fps = int(config["fps"]); duration = float(config["duration_seconds"]); total = round(fps * duration)
    silent = output / "silent.mp4"
    process = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                                "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{config['resolution'][0]}x{config['resolution'][1]}",
                                "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264", "-preset", "medium",
                                "-crf", "17", "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    sample_frames = sorted({0, round(total * .18), round(total * .38), round(total * .58), round(total * .78), total - 1})
    audits = []
    workers = min(8, max(2, (os.cpu_count() or 4) - 1))
    def _render_index(frame: int):
        return render_frame(episode, config, sources, frame)
    with ThreadPoolExecutor(max_workers=workers) as pool:
      for frame, (image, audit) in enumerate(pool.map(_render_index, range(total))):
        process.stdin.write(image.tobytes())
        if frame in sample_frames:
            image.save(evidence / f"frame_{frame:04d}.png")
            audits.append({"frame": frame, "seconds": round(frame / fps, 3), "audit": audit})
        if frame == 0 or frame == total - 1 or frame % 60 == 0:
            print(f"STORY_FRAME {frame + 1}/{total}", flush=True)
    process.stdin.close()
    if process.wait():
        raise RuntimeError("ffmpeg silent video encoding failed")
    final = output / str(config.get("output_name", "equipment_story_14s_60fps.mp4"))
    audio = _mix_audio(episode, config, silent, final)
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                      "stream=index,codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames:format=duration,size",
                                      "-of", "json", str(final)], capture_output=True, text=True, check=True).stdout)
    frames = [Image.open(evidence / f"frame_{frame:04d}.png").convert("RGB") for frame in sample_frames]
    thumb_w = 360; thumb_h = round(frames[0].height * thumb_w / frames[0].width)
    sheet = Image.new("RGB", (thumb_w * 3, thumb_h * 2), (4, 8, 14))
    for index, image in enumerate(frames):
        sheet.paste(image.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS), ((index % 3) * thumb_w, (index // 3) * thumb_h))
        image.close()
    sheet.save(output / "contact_sheet.jpg", quality=92)
    report = {"status": "TECHNICAL_PASS_ARTISTIC_REVIEW_REQUIRED", "video": str(final),
              "contact_sheet": str(output / "contact_sheet.jpg"), "story_sha256": _sha256_text(config_path),
              "fps": fps, "frames": total, "duration_seconds": duration,
              "locked_architecture": {"satellite_background": True, "terrain_3d": False,
                                      "allowed_3d": sorted(ALLOWED_KINDS), "motion_graphics_2d": True},
              "audio": audio, "ffprobe": probe, "frame_audits": audits}
    report["source_ledger"] = {"path": str(episode / "metadata/sources.json"),
                               "attribution_policy": source_ledger["attribution_policy"],
                               "sources": len(source_ledger["sources"])}
    (output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": report["status"], "video": report["video"],
                      "contact_sheet": report["contact_sheet"]}, ensure_ascii=False, indent=2))
    return final


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode", type=Path, required=True)
    parser.add_argument("--frame", type=int)
    args = parser.parse_args()
    print(render(args.episode.resolve(), args.frame))


if __name__ == "__main__":
    main()
