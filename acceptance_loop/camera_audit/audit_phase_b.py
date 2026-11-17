"""W8 Phase B: render full frame sequences for Ep1 shots idx 1 (the
v2 anomaly shot), 4 (establishing narration), and 10 (office medium,
furniture staging) with the CURRENT wired code, then measure
within-shot sky-band MAD at every 6th frame plus first/last, and
lower-half MAD. Proves or refutes the v2 within-shot camera move.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/video-16x9-v2")

from PIL import Image  # noqa: E402

from ai_clip_studio.action_compiler import compile_actions  # noqa: E402
from ai_clip_studio.camera_planner import frame_mad, sky_band_mad  # noqa: E402
from ai_clip_studio.product_renderer import _render_shot, plan_shots  # noqa: E402
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from ai_clip_studio.studio_script_v1_adapter import adapt_document  # noqa: E402

REPO = Path("/home/hatch/workspace/video-16x9-v2")
OUT = Path("/home/hatch/workspace/acceptance_loop/camera_audit/sequences")
OUT.mkdir(parents=True, exist_ok=True)
LOWER_HALF = (0, 540, 1920, 1080)


def main() -> None:
    text = (REPO / "examples/hitler_ep01_munich_1914.studio.md").read_text(
        encoding="utf-8")
    package = adapt_document(parse_studio_script_v1(text))
    shots = plan_shots(
        package, [{"line_index": i + 1, "duration": 3.0} for i in range(9)])
    for i, shot in enumerate(shots):
        shot["index"] = i
    spans: dict[str, list] = {}
    for shot in shots:
        did = shot.get("directive_shot_id")
        if did:
            slot = spans.setdefault(str(did),
                                    [shot["start_sec"], shot["start_sec"]])
            slot[1] = shot["start_sec"] + float(shot["duration"])
    events, unsupported = compile_actions(package, timeline={"spans": spans})
    package["compiled_actions"] = {
        "events": events, "unsupported": unsupported,
        "spans_supplied": True, "compile_error": None}

    results = {}
    for idx in (1, 4, 10):
        shot = shots[idx]
        result = _render_shot({"shot": shot, "package": package,
                               "out_dir": str(OUT)})
        frames = [Path(p) for p in result.get("frames", [])]
        print(f"shot {idx} ({shot['shot_type']}): {len(frames)} frames, "
              f"events={result.get('action_event_ids')}")
        imgs = [Image.open(p).convert("RGB") for p in frames]
        first = imgs[0]
        samples = list(range(0, len(imgs), 6)) + [len(imgs) - 1]
        sky_series = [round(sky_band_mad(first, imgs[i]), 3)
                      for i in dict.fromkeys(samples)]
        lower_series = [round(frame_mad(first, imgs[i], LOWER_HALF), 3)
                        for i in dict.fromkeys(samples)]
        results[idx] = {
            "shot_type": shot["shot_type"], "n_frames": len(frames),
            "sky_vs_first": sky_series, "lower_vs_first": lower_series,
            "sky_max": max(sky_series),
            "events": result.get("action_event_ids", []),
            "archetype": result.get("environment_archetype"),
        }
        print(f"  sky vs first: {sky_series}")
        print(f"  lower vs first: {lower_series}")
    (OUT / "phase_b_measurements.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8")
    print("wrote phase_b_measurements.json")


if __name__ == "__main__":
    main()
