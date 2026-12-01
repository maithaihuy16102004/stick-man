"""Pure geometry helpers for the data-driven geographic map scene.

This module intentionally has no Blender dependency.  It keeps validation and
route timing testable in the normal Python test suite while Blender owns only
the mesh/material construction.
"""
from __future__ import annotations

import math
from collections.abc import Sequence


def smoothstep(value: float) -> float:
    value = max(0.0, min(1.0, float(value)))
    return value * value * (3.0 - 2.0 * value)


def _cubic_bezier_component(t: float, p1: float, p2: float) -> float:
    """One coordinate of a cubic Bezier curve with endpoints 0 and 1."""
    u = 1.0 - t
    return 3.0 * u * u * t * p1 + 3.0 * u * t * t * p2 + t ** 3


def _cubic_bezier_component_derivative(t: float, p1: float, p2: float) -> float:
    u = 1.0 - t
    return 3.0 * u * u * p1 + 6.0 * u * t * (p2 - p1) + 3.0 * t * t * (1.0 - p2)


def cubic_bezier_ease(value: float, x1: float, y1: float, x2: float, y2: float) -> float:
    """Evaluate a CSS-style cubic-bezier easing at ``value`` in 0..1.

    Solves x(t) = value for t (Newton-Raphson with a bisection fallback,
    the standard CSS approach) and returns y(t). ``x1``/``x2`` are clamped
    to 0..1 so x(t) stays monotonic; ``y1``/``y2`` may leave 0..1, which is
    how an overshoot ("back") easing is expressed.
    """
    value = max(0.0, min(1.0, float(value)))
    x1 = max(0.0, min(1.0, float(x1)))
    x2 = max(0.0, min(1.0, float(x2)))
    if value <= 0.0:
        return 0.0
    if value >= 1.0:
        return 1.0
    t = value
    for _ in range(8):
        error = _cubic_bezier_component(t, x1, x2) - value
        if abs(error) < 1e-6:
            break
        slope = _cubic_bezier_component_derivative(t, x1, x2)
        if abs(slope) < 1e-6:
            break
        t -= error / slope
        t = max(0.0, min(1.0, t))
    else:
        t = value
    if abs(_cubic_bezier_component(t, x1, x2) - value) > 1e-4:
        low, high = 0.0, 1.0
        t = value
        for _ in range(24):
            t = 0.5 * (low + high)
            if _cubic_bezier_component(t, x1, x2) < value:
                low = t
            else:
                high = t
    return _cubic_bezier_component(t, y1, y2)


def _parse_bezier_controls(name) -> tuple[float, float, float, float] | None:
    """Return (x1, y1, x2, y2) for a custom-Bezier easing spec, else None.

    Accepted forms: a 4-number sequence, a dict with x1/y1/x2/y2 keys, or
    a string ``"cubic-bezier(x1, y1, x2, y2)"`` / ``"bezier(...)"``.
    """
    if isinstance(name, dict):
        try:
            return (float(name["x1"]), float(name["y1"]),
                    float(name["x2"]), float(name["y2"]))
        except (KeyError, TypeError, ValueError):
            return None
    if isinstance(name, (list, tuple)) and len(name) == 4:
        try:
            return tuple(float(item) for item in name)  # type: ignore[return-value]
        except (TypeError, ValueError):
            return None
    if isinstance(name, str):
        text = name.strip().lower()
        for prefix in ("cubic-bezier(", "bezier("):
            if text.startswith(prefix) and text.endswith(")"):
                try:
                    parts = [float(part) for part in text[len(prefix):-1].split(",")]
                except ValueError:
                    return None
                if len(parts) == 4:
                    return (parts[0], parts[1], parts[2], parts[3])
    return None


def ease_segment(value: float, name=None) -> float:
    """Easing for one camera-path segment (VEBAY 8.4 edit study, P0-1;
    extended in VEBAY 8.5 with Bezier easings).

    ``name`` is linear / ease_out (cubic) / ease_in (cubic) / smoothstep
    (default) / ease_in_out (standard cubic-bezier(0.42, 0, 0.58, 1)) /
    ease_out_cubic (same curve as ease_out) / ease_in_cubic (same curve as
    ease_in) / ease_in_out_cubic (polynomial 4t^3 / 1-(-2t+2)^3/2), or a
    custom cubic Bezier (4 control values — see _parse_bezier_controls).
    Pure function; the waypoint framing interpolator in
    nasa_war_map_layer takes the destination waypoint's easing per segment.
    Legacy names keep exactly their previous curves.
    """
    value = max(0.0, min(1.0, float(value)))
    controls = _parse_bezier_controls(name)
    if controls is not None:
        return cubic_bezier_ease(value, *controls)
    name = str(name or "smoothstep").lower()
    if name == "linear":
        return value
    if name in {"ease_out", "ease_out_cubic"}:
        return 1.0 - (1.0 - value) ** 3
    if name in {"ease_in", "ease_in_cubic"}:
        return value ** 3
    if name == "ease_in_out":
        return cubic_bezier_ease(value, 0.42, 0.0, 0.58, 1.0)
    if name == "ease_in_out_cubic":
        if value < 0.5:
            return 4.0 * value ** 3
        return 1.0 - (-2.0 * value + 2.0) ** 3 / 2.0
    return smoothstep(value)


def _bezier_ease_derivative(value: float, x1: float, y1: float, x2: float, y2: float) -> float:
    """dy/dx of a cubic-bezier easing at ``value`` (numerical, via the
    solved curve parameter t). Returns 0 where the curve is vertical."""
    value = max(0.0, min(1.0, float(value)))
    x1 = max(0.0, min(1.0, float(x1)))
    x2 = max(0.0, min(1.0, float(x2)))
    t = value
    for _ in range(8):
        error = _cubic_bezier_component(t, x1, x2) - value
        if abs(error) < 1e-6:
            break
        slope = _cubic_bezier_component_derivative(t, x1, x2)
        if abs(slope) < 1e-6:
            break
        t = max(0.0, min(1.0, t - error / slope))
    dx = _cubic_bezier_component_derivative(t, x1, x2)
    if abs(dx) < 1e-9:
        return 0.0
    return _cubic_bezier_component_derivative(t, y1, y2) / dx


def ease_segment_derivative(value: float, name=None) -> float:
    """d(eased)/d(value) of :func:`ease_segment` at ``value`` in 0..1.

    Analytic for the polynomial easings, via the solved Bezier parameter
    for cubic-bezier easings. Used to match camera velocity across segment
    boundaries: two adjacent segments share one velocity when their
    endpoint derivatives, scaled by segment duration, agree.
    """
    value = max(0.0, min(1.0, float(value)))
    controls = _parse_bezier_controls(name)
    if controls is not None:
        return _bezier_ease_derivative(value, *controls)
    name = str(name or "smoothstep").lower()
    if name == "linear":
        return 1.0
    if name in {"ease_out", "ease_out_cubic"}:
        return 3.0 * (1.0 - value) ** 2
    if name in {"ease_in", "ease_in_cubic"}:
        return 3.0 * value ** 2
    if name == "ease_in_out":
        return _bezier_ease_derivative(value, 0.42, 0.0, 0.58, 1.0)
    if name == "ease_in_out_cubic":
        return 12.0 * value ** 2 if value < 0.5 else 12.0 * (1.0 - value) ** 2
    return 6.0 * value * (1.0 - value)


def hermite_ease(value: float, start_slope: float, end_slope: float) -> float:
    """Cubic Hermite easing from 0 to 1 with the given endpoint slopes.

    Slopes are d(eased)/d(value) at the segment ends, clamped to [0, 3]:
    that bound keeps the curve monotonic (Fritsch-Carlson), so the camera
    never moves backwards inside a segment. With slopes (0, 0) this is
    exactly smoothstep; (3, 0) is exactly ease_out; (0, 3) is exactly
    ease_in; (1, 1) is exactly linear — so a Hermite segment reproduces
    any of the legacy cubic easings when its slopes match theirs.
    """
    value = max(0.0, min(1.0, float(value)))
    m0 = max(0.0, min(3.0, float(start_slope)))
    m1 = max(0.0, min(3.0, float(end_slope)))
    u = value
    return ((2.0 * u ** 3 - 3.0 * u ** 2 + 1.0) * 0.0
            + (u ** 3 - 2.0 * u ** 2 + u) * m0
            + (-2.0 * u ** 3 + 3.0 * u ** 2) * 1.0
            + (u ** 3 - u ** 2) * m1)


def velocity_matched_slopes(prev_easing, next_easing,
                            prev_duration: float, next_duration: float,
                            ) -> tuple[float, float]:
    """Endpoint slopes that give two adjacent segments one shared velocity.

    Each segment's eased-progress rate in shot time is
    easing'(boundary) / duration. The shared boundary rate is the mean of
    the two natural rates, converted back to per-segment normalised slopes
    and clamped to the monotone Hermite range [0, 3]. Returns
    (end slope of the previous segment, start slope of the next segment).
    """
    d_prev = max(1e-9, float(prev_duration))
    d_next = max(1e-9, float(next_duration))
    end_rate = ease_segment_derivative(1.0, prev_easing) / d_prev
    start_rate = ease_segment_derivative(0.0, next_easing) / d_next
    rate = 0.5 * (end_rate + start_rate)
    return (max(0.0, min(3.0, rate * d_prev)),
            max(0.0, min(3.0, rate * d_next)))


def settle_ease(value: float, easing, settle_frac: float,
                start_slope: float | None = None) -> float:
    """Segment easing whose tail decelerates smoothly to a dead stop.

    The first ``1 - settle_frac`` of the segment follows ``easing`` (with
    an optional Hermite ``start_slope`` for velocity matching at the
    segment start); the last ``settle_frac`` blends to 1 on a Hermite tail
    whose end slope is 0. Value and derivative are continuous at the join,
    so the camera glides into the following dwell instead of freezing —
    the "point stop" of the Vary study (§7: slow to <2px/s, then hold).
    ``settle_frac`` <= 0 returns the plain easing.
    """
    value = max(0.0, min(1.0, float(value)))
    settle = max(0.0, min(0.9, float(settle_frac)))
    if settle <= 0.0:
        if start_slope is None:
            return ease_segment(value, easing)
        natural0 = ease_segment_derivative(0.0, easing)
        natural1 = ease_segment_derivative(1.0, easing)
        if abs(float(start_slope) - natural0) < 1e-9:
            return ease_segment(value, easing)
        return hermite_ease(value, float(start_slope), natural1)
    join = 1.0 - settle
    end_value = ease_segment(join, easing)
    end_slope = ease_segment_derivative(join, easing)
    if value <= join:
        if start_slope is None:
            return ease_segment(value, easing)
        natural0 = ease_segment_derivative(0.0, easing)
        if abs(float(start_slope) - natural0) < 1e-9:
            return ease_segment(value, easing)
        if end_value <= 1e-9:
            return ease_segment(value, easing)
        return end_value * hermite_ease(
            value / join,
            float(start_slope) * join / end_value,
            end_slope * join / end_value)
    if 1.0 - end_value <= 1e-9:
        return 1.0
    local = (value - join) / settle
    return end_value + (1.0 - end_value) * hermite_ease(
        local, end_slope * settle / (1.0 - end_value), 0.0)


def anchor_at(anchors: Sequence, progress: float) -> dict[str, float]:
    """Interpolate a moving geographic anchor at shot ``progress``.

    ``anchors`` is a list of ``{"lon", "lat", "at"}`` dicts (``"easing"``
    optional, default linear — a tracked object moves at near-constant
    speed) or ``[lon, lat, at]`` triples. The path is normalised to span
    0..1: a leading gap holds the first anchor, a trailing gap the last.
    Returns ``{"lon": ..., "lat": ...}``.
    """
    points: list[tuple[float, float, float, str]] = []
    for anchor in anchors:
        if isinstance(anchor, dict):
            lon = float(anchor["lon"])
            lat = float(anchor["lat"])
            at = max(0.0, min(1.0, float(anchor.get("at", 0))))
            easing = str(anchor.get("easing", "linear"))
        else:
            lon, lat, at = float(anchor[0]), float(anchor[1]), float(anchor[2])
            at = max(0.0, min(1.0, at))
            easing = "linear"
        points.append((at, lon, lat, easing))
    if not points:
        raise ValueError("anchor_waypoints must not be empty")
    points.sort(key=lambda point: point[0])
    if points[0][0] > 0:
        points.insert(0, (0.0, points[0][1], points[0][2], points[0][3]))
    if points[-1][0] < 1:
        points.append((1.0, points[-1][1], points[-1][2], points[-1][3]))
    progress = max(0.0, min(1.0, float(progress)))
    if progress <= points[0][0]:
        return {"lon": points[0][1], "lat": points[0][2]}
    for (at0, lon0, lat0, _), (at1, lon1, lat1, easing) in zip(points, points[1:]):
        if at1 <= at0:
            continue
        if progress <= at1:
            local = ease_segment((progress - at0) / (at1 - at0), easing)
            return {"lon": lon0 + (lon1 - lon0) * local,
                    "lat": lat0 + (lat1 - lat0) * local}
    return {"lon": points[-1][1], "lat": points[-1][2]}


def equipment_motion_state(asset: dict, clock: float) -> dict[str, float | bool]:
    """Evaluate reusable stop/start motion without embedding episode logic.

    ``motion_keyframes`` are monotonic ``{"at": 0..1, "progress": 0..1}``
    records. Equal adjacent progress values create an intentional hold. The
    moving spans use smooth acceleration/deceleration and return an estimated
    normalized speed for wake, blur and audit decisions.
    """
    clock = max(0.0, min(1.0, float(clock)))
    keyframes = list(asset.get("motion_keyframes") or [])
    if not keyframes:
        return {"progress": clock, "speed": 1.0 if 0 < clock < 1 else 0.0,
                "stopped": clock <= 0 or clock >= 1}
    points = [(float(item["at"]), float(item["progress"])) for item in keyframes]
    if len(points) < 2 or points[0][0] != 0 or points[-1][0] != 1:
        raise ValueError("motion_keyframes must contain at least two points spanning at=0 to at=1")
    for (at0, p0), (at1, p1) in zip(points, points[1:]):
        if not 0 <= at0 < at1 <= 1 or not 0 <= p0 <= p1 <= 1:
            raise ValueError("motion_keyframes must be ordered and progress must be monotonic in 0..1")
    if clock >= 1:
        return {"progress": points[-1][1], "speed": 0.0, "stopped": True}
    for (at0, p0), (at1, p1) in zip(points, points[1:]):
        if at0 <= clock <= at1:
            phase = (clock - at0) / max(1e-9, at1 - at0)
            eased = smoothstep(phase)
            delta = p1 - p0
            speed = delta / (at1 - at0) * 6.0 * phase * (1.0 - phase)
            return {"progress": p0 + delta * eased, "speed": speed,
                    "stopped": abs(delta) < 1e-8 or speed < 1e-4}
    return {"progress": points[-1][1], "speed": 0.0, "stopped": True}


def polygon_area(points: Sequence[Sequence[float]]) -> float:
    """Return signed XY area; zero means the outline cannot form a region."""
    return 0.5 * sum(
        float(points[index][0]) * float(points[(index + 1) % len(points)][1])
        - float(points[(index + 1) % len(points)][0]) * float(points[index][1])
        for index in range(len(points))
    )


def validate_map_config(config: dict) -> None:
    regions = config.get("regions", [])
    routes = config.get("routes", [])
    markers = config.get("markers", [])
    if not regions:
        raise ValueError("geographic_map_3d requires map.regions")
    ids: set[str] = set()
    for category, items in (("region", regions), ("route", routes), ("marker", markers)):
        for index, item in enumerate(items):
            identifier = str(item.get("id", "")).strip()
            if not identifier:
                raise ValueError(f"map {category} {index} requires id")
            if identifier in ids:
                raise ValueError(f"duplicate map object id: {identifier}")
            ids.add(identifier)
    for region in regions:
        points = region.get("polygon", [])
        if len(points) < 3 or any(len(point) < 2 for point in points):
            raise ValueError(f"map region {region['id']} needs at least three XY points")
        if abs(polygon_area(points)) < 1e-4:
            raise ValueError(f"map region {region['id']} polygon has zero area")
        if float(region.get("elevation", 0.35)) <= 0:
            raise ValueError(f"map region {region['id']} elevation must be positive")
    for route in routes:
        points = route.get("points", [])
        if len(points) < 2 or any(len(point) < 2 for point in points):
            raise ValueError(f"map route {route['id']} needs at least two XY points")
        start = float(route.get("reveal_start", 0.0))
        end = float(route.get("reveal_end", 1.0))
        if not 0 <= start < end <= 1:
            raise ValueError(f"map route {route['id']} reveal range must satisfy 0 <= start < end <= 1")


def route_reveal(route: dict, shot_id: str, shot_ids: Sequence[str], local_t: float) -> float:
    """Resolve a route's reveal across shots without episode-specific logic."""
    reveal_shot = str(route.get("reveal_shot", "")).strip()
    if not reveal_shot:
        return 1.0
    if reveal_shot not in shot_ids:
        raise ValueError(f"map route {route.get('id', '')} references missing shot: {reveal_shot}")
    current_index = shot_ids.index(shot_id)
    reveal_index = shot_ids.index(reveal_shot)
    if current_index < reveal_index:
        return 0.0
    if current_index > reveal_index:
        return 1.0
    start = float(route.get("reveal_start", 0.0))
    end = float(route.get("reveal_end", 1.0))
    return smoothstep((float(local_t) - start) / max(1e-6, end - start))


def point_on_polyline(points: Sequence[Sequence[float]], progress: float) -> tuple[list[float], list[float]]:
    """Sample a 3D point and unit tangent by travelled distance, not point index."""
    xyz = [[float(point[0]), float(point[1]), float(point[2]) if len(point) > 2 else 0.0]
           for point in points]
    lengths = [math.dist(left, right) for left, right in zip(xyz, xyz[1:])]
    total = sum(lengths)
    if total <= 1e-8:
        raise ValueError("route points must not all overlap")
    target = max(0.0, min(1.0, float(progress))) * total
    travelled = 0.0
    for index, length in enumerate(lengths):
        if target <= travelled + length or index == len(lengths) - 1:
            phase = (target - travelled) / max(1e-8, length)
            left, right = xyz[index], xyz[index + 1]
            point = [a + (b - a) * phase for a, b in zip(left, right)]
            tangent = [(b - a) / length for a, b in zip(left, right)]
            return point, tangent
        travelled += length
    raise RuntimeError("unreachable polyline sample")
