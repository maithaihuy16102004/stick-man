"""Single source of truth for VEBAY encoded frame cadence."""

import hashlib
from pathlib import Path

# The project is a motion-heavy satellite-map format.  Preview and production
# intentionally share one cadence so motion timing, easing and QA are identical
# between approval and final export.
DELIVERY_FPS = 60
DELIVERY_POLICY_VERSION = "voice_led_fullhd60_shared_v23_6_2"
DELIVERY_LUFS = -14.0
DELIVERY_LUFS_TOLERANCE = 0.2
DELIVERY_LRA_RANGE = (3.8, 4.5)
DELIVERY_TRUE_PEAK = -1.5
DELIVERY_TAIL_DBFS = -90.0
PREVIEW_FPS = DELIVERY_FPS


def compute_code_sha256(root: Path | None = None) -> str:
    """Compute a deterministic SHA-256 across shared engine/**/*.py and tools/*.py modules."""
    base = Path(root).resolve() if root is not None else Path(__file__).resolve().parents[1]
    digest = hashlib.sha256()
    py_files: list[Path] = []
    engine_dir = base / "engine"
    tools_dir = base / "tools"
    if engine_dir.is_dir():
        py_files.extend(
            p for p in engine_dir.rglob("*.py")
            if "__pycache__" not in p.parts and p.is_file()
        )
    if tools_dir.is_dir():
        py_files.extend(
            p for p in tools_dir.glob("*.py")
            if "__pycache__" not in p.parts and p.is_file()
        )
    seen: set[str] = set()
    for p in sorted(py_files, key=lambda item: item.relative_to(base).as_posix()):
        rel = p.relative_to(base).as_posix()
        if rel in seen:
            continue
        seen.add(rel)
        digest.update(rel.encode("utf-8") + b"\0" + p.read_bytes() + b"\0")
    return digest.hexdigest()


def fps_override_reason(requested_fps: int) -> str | None:
    if int(requested_fps) == DELIVERY_FPS:
        return None
    return f"global VEBAY delivery policy locks all outputs to {DELIVERY_FPS}fps"
