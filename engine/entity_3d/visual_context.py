"""Shared, evidence-aware scale and context contracts (no episode identifiers)."""
from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass
from typing import Callable

EARTH_RADIUS_M = 6378137.0
CLOSE_ZOOM = 12.5


def meters_per_pixel(latitude: float, zoom: float, tile_size: int = 256) -> float:
    """Web Mercator ground resolution; camera scale is applied separately below."""
    lat = max(-85.05112878, min(85.05112878, float(latitude)))
    return math.cos(math.radians(lat)) * 2 * math.pi * EARTH_RADIUS_M / (tile_size * 2 ** float(zoom))


@dataclass(frozen=True)
class EntityScale:
    mode: str
    size_px: float
    meters_per_pixel: float
    enlarged: bool
    label: str
    blockers: tuple[str, ...] = ()
    elevation_deg: float = 90.0


def resolve_entity_scale(*, zoom: float, latitude: float, frame_width: int,
                         longitude: float = 0.0, physical_span_m: float | None = None,
                         project_fn: Callable | None = None) -> EntityScale:
    """Size the model's longest ground dimension with the local camera Jacobian.

    A 20px/1080 readability floor is explicitly labelled. Unknown dimensions
    remain symbols even at close range and block a true-scale acceptance claim.
    """
    nominal_mpp = meters_per_pixel(latitude, zoom)
    mpp = nominal_mpp
    elevation = 90.0
    if project_fn is not None:
        # Finite differences spanning ten meters suppress floating-point noise.
        step = 10.0
        dlat = math.degrees(step / EARTH_RADIUS_M)
        dlon = dlat / max(.001, math.cos(math.radians(latitude)))
        ex0, ey0 = project_fn(longitude - dlon / 2, latitude)
        ex1, ey1 = project_fn(longitude + dlon / 2, latitude)
        nx0, ny0 = project_fn(longitude, latitude - dlat / 2)
        nx1, ny1 = project_fn(longitude, latitude + dlat / 2)
        a, b = (ex1 - ex0) / step, (nx1 - nx0) / step
        c, d = (ey1 - ey0) / step, (ny1 - ny0) / step
        # Largest singular value measures maximum local footprint scale.
        trace = a*a + b*b + c*c + d*d
        determinant = (a*d - b*c)**2
        px_per_m = math.sqrt(max(0.0, (trace + math.sqrt(max(0.0, trace*trace - 4*determinant))) / 2))
        if math.isfinite(px_per_m) and px_per_m > 1e-8:
            mpp = 1 / px_per_m
            smaller = abs(a*d - b*c) / px_per_m
            elevation = math.degrees(math.asin(max(0.0, min(1.0, smaller / px_per_m))))
        else:
            return EntityScale("locator", frame_width * .065, nominal_mpp, True,
                               "", ("invalid_camera_projection",))
    floor = max(8.0, frame_width * 20 / 1080)
    symbol = frame_width * .065
    if physical_span_m is None or not math.isfinite(float(physical_span_m)) or physical_span_m <= 0:
        return EntityScale("locator", symbol, mpp, True, "",
                           ("physical_span_m",) if zoom >= CLOSE_ZOOM else (), elevation)
    actual = float(physical_span_m) / mpp
    close_size = max(floor, actual)
    if zoom < CLOSE_ZOOM:
        # Continuous at the mode boundary: a locator gently shrinks as we approach
        # close-up. Mode/label stay explicit for the entire regional view.
        blend = max(0.0, min(1.0, zoom - (CLOSE_ZOOM - 1)))
        blend = blend * blend * (3 - 2 * blend)
        size = symbol * (1 - blend) + close_size * blend
        return EntityScale("locator", size, mpp, True, "", elevation_deg=elevation)
    enlarged = actual < floor
    return EntityScale("physical", close_size, mpp, enlarged,
                       "", elevation_deg=elevation)


def bank_for_turn(heading_before: float, heading_after: float, elapsed_s: float) -> float:
    delta = (heading_after - heading_before + 180) % 360 - 180
    return max(-12.0, min(12.0, delta / max(.001, elapsed_s) * .18))


def geo_at_screen_progress(points: list, screen_points: list, progress: float) -> tuple[float, float]:
    """Interpolate geography with the same screen arc-length used by the head."""
    lengths = [math.dist(a, b) for a, b in zip(screen_points, screen_points[1:])]
    remaining = max(0.0, min(1.0, progress)) * sum(lengths)
    for i, length in enumerate(lengths):
        if remaining <= length or i == len(lengths) - 1:
            u = remaining / max(1e-9, length)
            lon, lat = points[i]
            next_lon, next_lat = points[i + 1]
            dlon = (next_lon - lon + 180) % 360 - 180
            return ((lon + dlon * u + 180) % 360 - 180, lat + (next_lat - lat) * u)
        remaining -= length
    return tuple(points[0])


def folded(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(text).casefold())
                   if unicodedata.category(c) != "Mn").replace("đ", "d")


def weather_allowed(config: dict, narration: str) -> tuple[bool, str]:
    kind = str(config.get("kind") or config.get("preset") or "")
    if kind not in {"mua", "nang_mua", "may_giong_set", "may_troi", "tuyet", "suong_mu", "bao_xoay", "lua_khoi", "dong_song", "song_bien"}:
        return False, "unknown_weather_preset"
    has_region = (len(config.get("points") or []) >= 3 or
                  (bool(config.get("center")) or ("lon" in config and "lat" in config))
                  and float(config.get("radius_km") or 0) > 0)
    if not has_region:
        return False, "weather_region_required"
    cues = {
        "mua": r"\b(mưa|bão|lũ|giông|dông)\b", "nang_mua": r"\b(mưa|bão|giông|dông)\b",
        "may_giong_set": r"\b(giông|dông|sét|bão)\b", "may_troi": r"\b(mây|sương|thời tiết|mưa|bão|ẩm)\b",
        "tuyet": r"\b(tuyết|băng giá)\b", "suong_mu": r"\b(sương|tầm nhìn)\b",
        "bao_xoay": r"\b(bão|lốc xoáy)\b",
        "song_bien": r"\b(biển|đảo|bờ|cảng|vịnh|hải|sóng|đại dương|eo biển)\b",
    }
    if kind in cues and not re.search(cues[kind], unicodedata.normalize("NFC", narration).casefold()):
        return False, "weather_not_in_narration"
    if kind in {"may_troi", "may_giong_set", "suong_mu"}:
        if config.get("satellite_clouds_present") is not False:
            return False, "satellite_cloud_clearance_unverified"
    if kind == "song_bien" and config.get("surface") != "water":
        return False, "water_surface_unverified"
    return True, ""


ROUTE_STYLES = {
    "march": {"color": "amber", "dashed": True, "arrow": False},
    "attack": {"color": "red", "dashed": False, "arrow": True},
    "control": {"color": "red", "dashed": True, "arrow": False},
    "flight": {"color": "cyan", "dashed": True, "arrow": True},
}


def validate_route_context(route: dict) -> list[str]:
    if route.get("semantic") not in ROUTE_STYLES:
        return []
    if route.get("scenario") == "hypothetical":
        return []
    missing = [key for key in ("source_url", "effective_date") if not route.get(key)]
    return [f"route_missing_{key}" for key in missing]


def entity_context_errors(entity: dict) -> list[str]:
    errors = []
    if entity.get("aircraft_class") == "unresolved_military":
        errors.append("appropriate_military_aircraft_model_required")
    if entity.get("stationary"):
        verified_site = bool(entity.get("site_identity_verified") is True
                             and entity.get("source_url") and entity.get("model_path"))
        illustrative_site = bool(entity.get("illustrative_model") is True
                                 and entity.get("model_path"))
        if not (verified_site or illustrative_site):
            errors.append("unverified_building_location")
    environment = entity_environment(entity)
    if environment in {"sea", "road", "rail"}:
        schematic = entity.get("scenario") == "hypothetical" and entity.get("schematic") is True
        if not schematic and (not entity.get("route_source") or entity.get("surface_verified") is not True):
            errors.append("route_surface_unverified")
    if entity.get("physical_span_m") and not entity.get("dimensions_source"):
        errors.append("dimensions_source_required")
    return errors


def entity_environment(entity: dict) -> str:
    if entity.get("environment"):
        return str(entity["environment"])
    aid = str(entity.get("asset_id") or entity.get("kind") or "")
    if aid in {"tau_hoa", "mo-hinh-tau-cao-toc"}:
        return "rail"
    if aid.startswith(("tau_", "tau-", "du_thuyen")) and aid != "tau_con_thoi":
        return "sea"
    if aid.startswith(("xe_", "xe-", "o-to", "tank")):
        return "road"
    return "air" if aid.startswith(("may_bay", "may-bay", "tiem_kich", "uav", "ten_lua")) else ""


def audit_visual_context(layers: dict) -> list[str]:
    """Audit compiled data, retaining errors when an unsafe overlay is suppressed."""
    errors = []
    narration = str(layers.get("narration") or "")
    conditional = bool(re.search(r"\b(neu|gia dinh|kich ban)\b", folded(narration)))
    pincer = any(e.get("formation") == "pincer_converge" for e in layers.get("moving_objects_3d") or [])
    for idx, weather in enumerate(layers.get("weather") or []):
        ok, reason = weather_allowed(weather, narration)
        if not ok:
            errors.append(f"weather[{idx}]:{reason}")
    for idx, entity in enumerate(layers.get("moving_objects_3d") or []):
        aid = str(entity.get("asset_id") or entity.get("kind") or "")
        entity.setdefault("environment", entity_environment(entity))
        if aid in {"may_bay", "may-bay-phan-luc"} and not entity.get("aircraft_class"):
            if re.search(r"tiep vien|quan su|khong quan|tac chien|tiem kich", folded(narration)):
                entity["aircraft_class"] = "unresolved_military"
            else:
                entity["aircraft_class"] = "civilian"
        if conditional and entity.get("formation") == "pincer_converge":
            entity.update(scenario="hypothetical", schematic=True)
        errors.extend(f"entity[{idx}]:{issue}" for issue in entity_context_errors(entity))
        if not entity.get("physical_span_m") and float(layers.get("max_zoom") or 20) >= CLOSE_ZOOM:
            errors.append(f"entity[{idx}]:missing_physical_span_m")
    for key in ("real_routes", "arrows_3d"):
        for idx, route in enumerate(layers.get(key) or []):
            route["shot_dur_s"] = float(layers.get("shot_dur_s") or 5)
            if pincer and not route.get("semantic"):
                route["semantic"] = "attack"
            if conditional and route.get("semantic") in ROUTE_STYLES:
                route.setdefault("scenario", "hypothetical")
            if key == "arrows_3d" and not route.get("semantic"):
                route["semantic"] = "attack"
            errors.extend(f"{key}[{idx}]:{issue}" for issue in validate_route_context(route))
            if route.get("vehicle"):
                head = {**route, "asset_id": route["vehicle"]}
                errors.extend(f"{key}[{idx}]:{issue}" for issue in entity_context_errors(head))
                if not route.get("physical_span_m") and float(layers.get("max_zoom") or 20) >= CLOSE_ZOOM:
                    errors.append(f"{key}[{idx}]:missing_physical_span_m")
    return errors


def schedule_voice_beats(layers: dict, accent: float, result: float) -> dict:
    """Retiming only; one persistent subject, with no random asset substitution."""
    import copy
    out = copy.deepcopy(layers)
    out["moving_objects_3d"] = [e for e in out.get("moving_objects_3d") or [] if not entity_context_errors(e)]
    out["weather"] = [e for e in out.get("weather") or [] if weather_allowed(e, str(out.get("narration") or ""))[0]]
    out["beat_schedule"] = [{"role": "location", "start": 0.0, "end": accent},
                            {"role": "development", "start": accent, "end": result},
                            {"role": "result", "start": result, "end": 1.0}]
    for route in out.get("real_routes") or []:
        route["delay"] = .02
        route["draw_duration"] = max(.05, accent - .02)
    for obj in out.get("moving_objects_3d") or []:
        obj["delay"] = accent
        obj["duration"] = max(.05, result - accent)
    for key in ("chart", "callout", "template_popup", "historical_stamp", "media_card"):
        if isinstance(out.get(key), dict):
            out[key]["delay"] = accent
            out[key]["end"] = .96
    # Keep a single primary group and its explanatory support. Weather is a
    # subject when present, not a decorative third layer of information.
    primary = next((k for k in ("moving_objects_3d", "weather", "radar_coverages", "arrows_3d") if out.get(k)), None)
    allowed = {primary} | ({"radar_coverages"} if primary == "moving_objects_3d" else set())
    for key in ("moving_objects_3d", "weather", "radar_coverages", "arrows_3d"):
        if key not in allowed:
            out[key] = []
    return out


def build_voice_driven_beat_schedule(
    measured_words: list[dict],
    shot_start_s: float,
    shot_dur_s: float,
    layers: dict | None,
    widget: dict | None = None,
    *,
    max_dead_gap_s: float = 2.5,
) -> dict:
    """Drive Location -> Development -> Result and <=2.5s beat cadence from measured WAV words at 60fps."""
    dur = max(0.5, float(shot_dur_s))
    max_gap_limit = max(0.8, float(max_dead_gap_s))
    words = [dict(w) for w in (measured_words or []) if isinstance(w, dict) and w.get("word")]

    def _rel_t(word_rec: dict, field: str = "start_s") -> float:
        raw = float(word_rec.get(field, word_rec.get("start_s", shot_start_s)))
        return max(0.0, min(dur, raw - float(shot_start_s)))

    if words:
        fact_words = [w for w in words if any(c.isdigit() for c in str(w.get("word") or ""))]
        anchor = fact_words[0] if fact_words else words[max(0, len(words) // 2)]
        accent_frac = round(max(0.05, min(0.82, _rel_t(anchor, "start_s") / dur)), 3)
        end_rel = _rel_t(words[-1], "end_s")
        result_frac = round(max(accent_frac + 0.08, min(0.94, end_rel / dur)), 3)
    else:
        accent_frac = 0.34
        result_frac = 0.78

    out = schedule_voice_beats(dict(layers or {}), accent_frac, result_frac)
    t_acc = round(dur * accent_frac, 3)
    t_res = round(dur * result_frac, 3)

    anchors: list[tuple[float, str, str]] = [
        (0.0, "location", str(words[0].get("word") or "") if words else ""),
        (t_acc, "development", str(anchor.get("word") or "") if words else ""),
        (t_res, "result", str(words[-1].get("word") or "") if words else ""),
    ]
    raw_word_times = sorted(
        (_rel_t(w, "start_s"), str(w.get("word") or ""))
        for w in words
        if 0.15 < _rel_t(w, "start_s") < dur - 0.15
    )

    events: list[dict] = []
    checkpoints = anchors + [(dur, "shot_end", "")]
    for idx in range(len(checkpoints) - 1):
        t0, role0, word0 = checkpoints[idx]
        t1, _role1, _word1 = checkpoints[idx + 1]
        if not events or abs(events[-1]["rel_s"] - t0) > 1e-3:
            events.append({
                "rel_s": round(t0, 3),
                "at_seconds": round(float(shot_start_s) + t0, 3),
                "u": round(min(1.0, max(0.0, t0 / dur)), 3),
                "role": role0,
                "kind": f"nc:voice_beat:{role0}",
                "anchor_word": word0,
                "fps": 60,
            })
        span = t1 - t0
        if span > max_gap_limit:
            n_segs = int(math.ceil(span / max_gap_limit))
            prev_t = t0
            for seg_i in range(1, n_segs):
                ideal_t = t0 + span * (seg_i / float(n_segs))
                upper_safe = min(t1 - 0.15, prev_t + max_gap_limit)
                lower_safe = max(prev_t + 0.25, t1 - (n_segs - seg_i) * max_gap_limit)
                chosen_t = ideal_t
                chosen_w = ""
                if lower_safe <= upper_safe:
                    cands = [(abs(wt - ideal_t), wt, ww) for wt, ww in raw_word_times if lower_safe <= wt <= upper_safe]
                    if cands:
                        _, chosen_t, chosen_w = min(cands)
                    else:
                        chosen_t = max(lower_safe, min(upper_safe, ideal_t))
                events.append({
                    "rel_s": round(chosen_t, 3),
                    "at_seconds": round(float(shot_start_s) + chosen_t, 3),
                    "u": round(min(1.0, max(0.0, chosen_t / dur)), 3),
                    "role": "development_cadence",
                    "kind": "nc:voice_beat:cadence",
                    "anchor_word": chosen_w,
                    "fps": 60,
                })
                prev_t = chosen_t

    existing_fx = out.get("active_motion_fx")
    fx_list = list(existing_fx) if isinstance(existing_fx, (list, tuple)) else ([existing_fx] if existing_fx else [])
    norm_fx: list[dict] = []
    for item in fx_list:
        cfg = {"preset": item} if isinstance(item, str) else dict(item or {})
        cfg.setdefault("delay", accent_frac)
        cfg["fps"] = 60
        norm_fx.append(cfg)
    cadence_beats = [ev for ev in events if ev["role"] == "development_cadence"]
    if not norm_fx and cadence_beats and (layers is not None):
        norm_fx.append({
            "preset": "light_sweep_sheen",
            "delay": cadence_beats[0]["u"],
            "fps": 60,
            "voice_beat_word": cadence_beats[0]["anchor_word"],
        })
    elif norm_fx and cadence_beats:
        norm_fx[0].setdefault("cadence_delays", [ev["u"] for ev in cadence_beats])
        norm_fx[0]["fps"] = 60
    if norm_fx:
        out["active_motion_fx"] = norm_fx[:2]

    times_all = [ev["rel_s"] for ev in events] + [dur]
    max_observed_gap = max((times_all[i + 1] - times_all[i] for i in range(len(times_all) - 1)), default=0.0)
    out["accent_frac"] = accent_frac
    out["result_frac"] = result_frac
    out["widget_delay"] = accent_frac
    out["beat_cadence_fps"] = 60
    out["max_dead_gap_s"] = round(max_observed_gap, 3)
    out["visual_beat_events"] = events
    if isinstance(widget, dict):
        out["has_widget"] = bool(widget.get("type"))
    return out

