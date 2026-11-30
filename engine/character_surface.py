"""Camera-independent facial attachment to an ellipsoidal character head."""
import math


def surface_depth(x: float, z: float, radii: tuple[float, float, float], offset: float = .002) -> float:
    """Depth on the front hemisphere, in the head's local coordinates.

    Invalid anchors fail rather than floating outside the character silhouette.
    """
    rx, ry, rz = radii
    if not all(math.isfinite(v) for v in (x, z, rx, ry, rz, offset)) or min(radii) <= 0:
        raise ValueError('head surface requires finite coordinates and positive radii')
    remaining = 1 - (x / rx) ** 2 - (z / rz) ** 2
    if remaining < 0:
        raise ValueError('facial anchor lies outside head silhouette')
    return ry * math.sqrt(remaining) + offset
