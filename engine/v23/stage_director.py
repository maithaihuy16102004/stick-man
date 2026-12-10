"""AdaptiveStageDirector: 4-mode stage planner and unified story_stage world grade."""
from __future__ import annotations

from typing import Any

import numpy as np
from PIL import Image, ImageFilter

from .beat_schema import STAGE_MODES


MAX_SINGLE_MODE_SHARE = 0.45


def plan_stage_schedule(beats: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute stage mode distribution, cap compliance, and continuity anchors across beats."""
    mode_seconds: dict[str, float] = {m: 0.0 for m in STAGE_MODES}
    scale_windows: list[dict[str, Any]] = []
    total_s = 0.0

    for idx, beat in enumerate(beats):
        dur = max(0.0, float(beat.get("duration_s", 0.0)))
        mode = str(beat.get("stage_mode") or "evidence_map")
        if mode not in STAGE_MODES:
            mode = "evidence_map"
        mode_seconds[mode] = mode_seconds.get(mode, 0.0) + dur
        total_s += dur
        focal = dict(beat.get("focal_subject") or {})
        prev_focal = dict((beats[idx - 1].get("focal_subject") or {}) if idx > 0 else {})
        beat["continuity_anchor"] = {
            "geo_or_screen": focal.get("anchor") or prev_focal.get("anchor") or [0.5, 0.48],
            "accent_color": str((beat.get("text_cue") or {}).get("accent_color") or "#FFCB45"),
            "prev_mode": str(beats[idx - 1].get("stage_mode") or mode) if idx > 0 else mode,
        }
        scale_windows.append({
            "beat_id": beat["id"],
            "start_s": float(beat["start_s"]),
            "end_s": float(beat["start_s"]) + dur,
            "scale_tier": str(beat.get("scale_tier") or "regional_map"),
            "stage_mode": mode,
        })

    shares = {
        m: round(sec / max(1e-6, total_s), 4)
        for m, sec in mode_seconds.items()
        if sec > 0
    }
    dominant = max(shares.items(), key=lambda kv: kv[1]) if shares else ("evidence_map", 0.0)
    has_override = any(
        bool(b.get("editorial_reason"))
        for b in beats
        if str(b.get("stage_mode")) == dominant[0]
    )
    cap_ok = (dominant[1] <= MAX_SINGLE_MODE_SHARE + 1e-4) or has_override
    diverse_ok = sum(1 for v in shares.values() if v > 0.05) >= 3
    return {
        "mode_seconds": {k: round(v, 3) for k, v in mode_seconds.items() if v > 0},
        "mode_shares": shares,
        "dominant_mode": dominant[0],
        "dominant_share": dominant[1],
        "mode_cap_ok": cap_ok,
        "diverse_modes_ok": diverse_ok,
        "scale_windows": scale_windows,
    }


def apply_story_stage_grade(
    canvas: Image.Image,
    *,
    mix_strength: float = 0.28,
    focal_xy: tuple[float, float] | None = None,
    vignette_strength: float = 0.14,
) -> Image.Image:
    """Stylize satellite imagery during story_stage beats so 2D vector actors live in one cohesive world.

    Reduces high-frequency satellite grain/noise cleanly (~25-30%), softens contrast into
    a warm-cerulean storybook matte palette, and adds a gentle focus glow/vignette around focal_xy.
    """
    strength = max(0.0, min(1.0, float(mix_strength)))
    if strength <= 0.01 or canvas.width < 16 or canvas.height < 16:
        return canvas
    w, h = canvas.size
    rgba = canvas.convert("RGBA")

    # Multi-scale matte blur knocks down crisp photography grain while keeping coastlines crisp.
    sw, sh = max(24, round(w * 0.42)), max(24, round(h * 0.42))
    matte = (
        rgba.resize((sw, sh), Image.Resampling.BILINEAR)
        .filter(ImageFilter.GaussianBlur(radius=1.2))
        .resize((w, h), Image.Resampling.BILINEAR)
    )
    src_arr = np.asarray(rgba, dtype=np.float32)
    mat_arr = np.asarray(matte, dtype=np.float32)

    # Subtle cel quantization blended gently over the softened base for unified editorial cohesion.
    cel_arr = np.round(mat_arr[..., :3] / 14.0) * 14.0
    unified_rgb = mat_arr[..., :3] * 0.72 + cel_arr * 0.28

    # Gentle warm highlight lift on land + bright cerulean coherence on ocean.
    is_ocean = (unified_rgb[..., 2] > unified_rgb[..., 0] + 6.0)
    ocean_w = is_ocean.astype(np.float32)[..., None]
    land_w = 1.0 - ocean_w
    ocean_tinted = unified_rgb * np.array([0.92, 1.03, 1.09], dtype=np.float32) + np.array([6.0, 14.0, 20.0], dtype=np.float32)
    land_tinted = unified_rgb * np.array([1.03, 1.02, 0.94], dtype=np.float32) + np.array([10.0, 8.0, 4.0], dtype=np.float32)
    styled_rgb = np.clip(ocean_tinted * ocean_w + land_tinted * land_w, 0.0, 255.0)

    blended_rgb = src_arr[..., :3] * (1.0 - strength) + styled_rgb * strength

    if vignette_strength > 0.005:
        fx, fy = focal_xy if focal_xy is not None else (0.5, 0.46)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        dx = (xx / max(1.0, float(w))) - float(fx)
        dy = ((yy / max(1.0, float(h))) - float(fy)) * 0.85
        dist = np.sqrt(dx * dx + dy * dy)
        vig = 1.0 - np.clip((dist - 0.28) / 0.65, 0.0, 1.0) ** 1.5 * float(vignette_strength) * (strength / max(0.28, strength))
        blended_rgb *= vig[..., None]

    out_arr = src_arr.copy()
    out_arr[..., :3] = np.clip(blended_rgb, 0.0, 255.0)
    return Image.fromarray(out_arr.astype(np.uint8), "RGBA")
