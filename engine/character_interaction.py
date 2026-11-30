"""Screen-space two-bone rig driven by a projected world-space contact point."""
from __future__ import annotations

import math


def event_frame(start_frame: int, end_frame: int, at: float) -> int:
    """First timeline frame whose normalized local time reaches an event."""
    return start_frame + math.ceil(float(at) * (end_frame - start_frame) - 1e-9)


def solve_arm(shoulder: tuple[float, float], target: tuple[float, float],
              upper: float, lower: float, bend: int = 1) -> dict:
    if upper <= 0 or lower <= 0:
        raise ValueError("arm segment lengths must be positive")
    dx, dy = target[0] - shoulder[0], target[1] - shoulder[1]
    distance = math.hypot(dx, dy)
    direction = (dx / distance, dy / distance) if distance > 1e-8 else (1.0, 0.0)
    reachable = abs(upper - lower) <= distance <= upper + lower
    clamped = min(upper + lower - 1e-5, max(abs(upper - lower) + 1e-5, distance))
    wrist = (shoulder[0] + direction[0] * clamped,
             shoulder[1] + direction[1] * clamped)
    along = (upper * upper - lower * lower + clamped * clamped) / (2 * clamped)
    height = math.sqrt(max(0.0, upper * upper - along * along))
    elbow = (shoulder[0] + direction[0] * along - bend * direction[1] * height,
             shoulder[1] + direction[1] * along + bend * direction[0] * height)
    return {"shoulder": shoulder, "elbow": elbow, "wrist": wrist,
            "target": target, "error_px": math.dist(wrist, target), "reachable": reachable}
