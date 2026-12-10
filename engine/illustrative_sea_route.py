"""Author disclosed schematic sea routes from explicit WGS84 waypoints.

This is an episode data authoring aid, never a vessel tracker or navigator.
The caller supplies the itinerary; the grid searches water in the episode's
Natural Earth coastline. It does not invent ports, historic tracks or timings.
"""
from __future__ import annotations

import heapq
import json
import math
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=4)
def _land_mask(coastline: str):
    from shapely.geometry import shape
    from shapely.ops import unary_union
    from shapely.prepared import prep

    features = json.loads(Path(coastline).read_text(encoding="utf-8"))["features"]
    return prep(unary_union([shape(feature["geometry"]) for feature in features]))


def smooth_ocean_route(coastline: Path, points: list[list[float]], *,
                       lookahead: int = 12) -> list[list[float]]:
    """Round a disclosed schematic route without letting its stroke cross land.

    Short ocean-only line-of-sight spans remove grid stair steps. Each corner
    is rounded only when the replacement chord is clear in the source land mask.
    This is a visual treatment, never a claimed vessel track.
    """
    from shapely.geometry import LineString

    if len(points) < 3:
        return points
    land = _land_mask(str(coastline.resolve()))
    unwrapped = [[float(points[0][0]), float(points[0][1])]]
    for lon, lat in points[1:]:
        previous = unwrapped[-1][0]
        delta = ((float(lon) - previous + 180) % 360) - 180
        unwrapped.append([previous + delta, float(lat)])

    def clear(a, b):
        x0, y0 = a
        x1, y1 = b
        if abs(x1 - x0) > 180:
            return False
        shift = 360 * math.floor((x0 + 180) / 360)
        x0 -= shift
        x1 -= shift
        if x1 > 180 or x1 < -180:
            edge = 180 if x1 > 180 else -180
            fraction = (edge - x0) / (x1 - x0)
            crossing = y0 + (y1 - y0) * fraction
            wrapped = x1 - 360 if x1 > 180 else x1 + 360
            return (not land.intersects(LineString([(x0, y0), (edge, crossing)]))
                    and not land.intersects(LineString([(-edge, crossing), (wrapped, y1)])))
        return not land.intersects(LineString([(x0, y0), (x1, y1)]))

    simplified = [unwrapped[0]]
    index = 0
    while index < len(unwrapped) - 1:
        farthest = min(len(unwrapped) - 1, index + max(2, lookahead))
        while farthest > index + 1 and not clear(unwrapped[index], unwrapped[farthest]):
            farthest -= 1
        simplified.append(unwrapped[farthest])
        index = farthest

    rounded = [simplified[0]]
    for index in range(1, len(simplified) - 1):
        before, corner, after = simplified[index - 1:index + 2]
        incoming = [before[j] * .28 + corner[j] * .72 for j in (0, 1)]
        outgoing = [corner[j] * .72 + after[j] * .28 for j in (0, 1)]
        if clear(incoming, outgoing):
            rounded.extend((incoming, outgoing))
        else:
            rounded.append(corner)
    rounded.append(simplified[-1])
    return [[round(((lon + 180) % 360) - 180, 6), round(lat, 6)]
            for lon, lat in rounded]


def ocean_route(coastline: Path, waypoints: list[list[float]], *,
                latitude_min: int = 50, latitude_max: int = 84) -> list[list[float]]:
    from shapely.geometry import LineString, Point, shape
    from shapely.ops import unary_union
    from shapely.prepared import prep

    if len(waypoints) < 2:
        raise ValueError("a schematic sea route needs two or more authored waypoints")
    features = json.loads(coastline.read_text(encoding="utf-8"))["features"]
    land = prep(unary_union([shape(feature["geometry"]) for feature in features]))

    def xy(cell):
        return cell[0] - 180, cell[1] + latitude_min

    def cell(point):
        return (round(point[0]) + 180) % 360, round(point[1]) - latitude_min

    @lru_cache(maxsize=None)
    def water(position):
        lon, lat = xy(position)
        return (0 <= position[1] <= latitude_max - latitude_min
                and not land.intersects(Point(lon, lat)))

    @lru_cache(maxsize=None)
    def clear(a, b):
        x1, y1 = xy(a)
        x2, y2 = xy(b)
        if x2 - x1 > 180:
            x2 -= 360
        elif x1 - x2 > 180:
            x2 += 360
        if x2 > 180 or x2 < -180:
            meridian = 180 if x2 > 180 else -180
            crossing_lat = y1 + (y2 - y1) * (meridian - x1) / (x2 - x1)
            other = -meridian
            return (not land.intersects(LineString([(x1, y1), (meridian, crossing_lat)]))
                    and not land.intersects(LineString([(other, crossing_lat),
                                                        (x2 - 360 if x2 > 180 else x2 + 360, y2)])))
        return not land.intersects(LineString([(x1, y1), (x2, y2)]))

    def nearest(point):
        origin = cell(point)
        for radius in range(8):
            candidates = [((origin[0] + dx) % 360, origin[1] + dy)
                          for dx in range(-radius, radius + 1)
                          for dy in range(-radius, radius + 1)]
            candidates = [candidate for candidate in candidates if water(candidate)]
            if candidates:
                return min(candidates, key=lambda candidate:
                           abs(((xy(candidate)[0] - point[0] + 180) % 360) - 180)
                           + abs(xy(candidate)[1] - point[1]))
        raise ValueError(f"no ocean grid point near {point}")

    def distance(a, b):
        ax, ay = xy(a)
        bx, by = xy(b)
        dx = abs(((ax - bx + 180) % 360) - 180)
        return math.hypot((ay - by) * 111, dx * 111 *
                          math.cos(math.radians((ay + by) / 2)))

    def leg(start, goal):
        queue = [(distance(start, goal), 0.0, start)]
        best = {start: 0.0}
        parents = {}
        while queue:
            _, cost, position = heapq.heappop(queue)
            if cost != best.get(position):
                continue
            if position == goal:
                result = [position]
                while position in parents:
                    position = parents[position]
                    result.append(position)
                return list(reversed(result))
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if not (dx or dy):
                        continue
                    candidate = ((position[0] + dx) % 360, position[1] + dy)
                    if not water(candidate) or not clear(position, candidate):
                        continue
                    next_cost = cost + distance(position, candidate)
                    if next_cost < best.get(candidate, float("inf")):
                        best[candidate] = next_cost
                        parents[candidate] = position
                        heapq.heappush(queue, (next_cost + distance(candidate, goal),
                                               next_cost, candidate))
        raise ValueError(f"no water-only schematic leg {xy(start)} to {xy(goal)}")

    anchors = [nearest(point) for point in waypoints]
    path = []
    for start, goal in zip(anchors, anchors[1:]):
        segment = leg(start, goal)
        path.extend(segment if not path else segment[1:])
    return smooth_ocean_route(coastline,
                              [[float(lon), float(lat)] for lon, lat in map(xy, path)])
