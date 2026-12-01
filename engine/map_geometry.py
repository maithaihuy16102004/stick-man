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


def ease_segment(value: float, name: str) -> float:
    """Easing for one camera-path segment (VEBAY 8.4 edit study, P0-1).

    ``name`` is linear / ease_out (cubic) / ease_in (cubic) / smoothstep
    (default). Pure function; the waypoint framing interpolator in
    nasa_war_map_layer takes the destination waypoint's easing per segment.
    """
    value = max(0.0, min(1.0, float(value)))
    name = str(name or "smoothstep").lower()
    if name == "linear":
        return value
    if name == "ease_out":
        return 1.0 - (1.0 - value) ** 3
    if name == "ease_in":
        return value ** 3
    return smoothstep(value)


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
