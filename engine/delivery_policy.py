"""Single source of truth for VEBAY encoded frame cadence."""

# The project is a motion-heavy satellite-map format.  Preview and production
# intentionally share one cadence so motion timing, easing and QA are identical
# between approval and final export.
DELIVERY_FPS = 60
PREVIEW_FPS = DELIVERY_FPS


def fps_override_reason(requested_fps: int) -> str | None:
    if int(requested_fps) == DELIVERY_FPS:
        return None
    return f"global VEBAY delivery policy locks all outputs to {DELIVERY_FPS}fps"
