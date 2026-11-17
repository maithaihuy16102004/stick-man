"""TEST C proof — shot set + per-shot camera constancy (Subagent B).

Calls the REAL pipeline: parse + adapt the Ep1 script Mai supplied,
plan_shots, then _render_shot for one shot of each type (1 s / 24
frames each). Shot durations are proof-only fixed timing (0.65 s
per line + beat, truncated to 1.0 s per shot); the camera, staging
and crop behaviour under test does not depend on audio timing.

Measures, per shot: the applied scale, the shot report's camera
movement, sky-band MAD + identical-pixel fraction between the
first and last frame (background-constancy proxy — secondary
evidence, never the sole metric), and full-frame MAD. Expectation
under the CURRENT renderer: scale-1.0 shots show a static
background; head-framing shots show background motion while the
2D crop still follows the live head (the gap the ATLAS crop-freeze
spec closes). The script reports what IS; it never fakes a pass.

Also runs the new Phase C sequence validation over the package's
real F9 shot directives via plan_coverage + validate_camera_sequence.

Outputs under proofs/test_c/: 3 kept frames per shot, a contact
sheet, test_c.mp4 (silent), measurements.json. Per-frame PNGs are
deleted after the MP4 is assembled (disk discipline: the 6.89 GB
frame-PNG trim of 2026-11-12).
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "agent"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image  # noqa: E402

from ai_clip_studio.camera_planner import (  # noqa: E402
    frame_mad,
    plan_coverage,
    sky_band_mad,
    validate_camera_sequence,
)
from ai_clip_studio.product_renderer import _render_shot, plan_shots  # noqa: E402
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from ai_clip_studio.studio_script_v1_adapter import adapt_document  # noqa: E402
from proof_common import contact_sheet, encode_video, write_json  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "test_c"
AGENT = HERE.parents[2] / "agent"

# (shot_type, plan_shots index) — real planned shots, no overrides
# except duration/n_frames truncation to 1 s.
WANTED = [
    ("establishing", 4),
    ("medium", 10),
    ("close_up", 0),
    ("over_the_shoulder", 14),
    ("shot_reverse_shot", 13),
    ("reaction", 15),
    ("tracking", 11),
]


def _identical_fraction(img_a, img_b, box=None):
    a = img_a.convert("RGB")
    b = img_b.convert("RGB")
    if box is not None:
        a = a.crop(box)
        b = b.crop(box)
    pa, pb = a.tobytes(), b.tobytes()
    same = sum(1 for x, y in zip(pa, pb) if x == y)
    return same / max(1, len(pa))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    work = OUT / "_frames"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()
    doc = parse_studio_script_v1(
        (AGENT / "examples/hitler_ep01_munich_1914.studio.md").read_text(
            encoding="utf-8"))
    pkg = adapt_document(doc)
    n_lines = sum(len(sc["lines"]) for sc in pkg["scenes"])
    timeline = [{"line_index": i + 1, "duration": 0.65}
                for i in range(n_lines)]
    shots = plan_shots(pkg, timeline)

    # Phase C sequence validation over the real F9 directives.
    directives = pkg.get("shot_directives") or []
    coverage = plan_coverage(directives)
    sequence = validate_camera_sequence(coverage["entries"])

    measurements = {
        "script": "hitler_ep01_munich_1914.studio.md",
        "timing_note": ("proof-only fixed timing: 0.65 s per line, "
                        "each shot truncated to 1.0 s / 24 frames"),
        "n_directives": len(directives),
        "sequence_validation": sequence,
        "shots": [],
    }
    sheet_paths, sheet_labels = [], []
    all_frames = []
    for order, (want_type, idx) in enumerate(WANTED):
        shot = dict(shots[idx])
        assert shot["shot_type"] == want_type, (
            shot["shot_type"], want_type)
        shot["index"] = order
        shot["duration"] = 1.0
        shot["n_frames"] = 24
        result = _render_shot({"shot": shot, "package": pkg,
                               "out_dir": str(work)})
        frames = [Path(p) for p in result["frames"]]
        assert len(frames) == 24, (want_type, len(frames))
        first = Image.open(frames[0])
        last = Image.open(frames[-1])
        mid = Image.open(frames[12])
        sky_mad = sky_band_mad(first, last)
        full_mad = frame_mad(first, last)
        sky_ident = _identical_fraction(first, last, (0, 0, 1920, 150))
        entry = {
            "shot_type": want_type,
            "plan_index": idx,
            "scene": shot["scene"],
            "kind": shot["kind"],
            "visible": shot.get("visible"),
            "camera_movement_field": result["camera_movement"],
            "applied_scale": result["applied_scale"],
            "violations": result["violations"],
            "n_frames": len(frames),
            "sky_band_mad_f0_f23": round(sky_mad, 3),
            "sky_band_identical_fraction": round(sky_ident, 4),
            "full_frame_mad_f0_f23": round(full_mad, 3),
            "max_jump_px_per_frame": result["max_jump_px_per_frame"],
        }
        measurements["shots"].append(entry)
        print(f"{want_type}: scale={entry['applied_scale']} "
              f"move={entry['camera_movement_field']} "
              f"skyMAD={sky_mad:.2f} skyIdent={sky_ident:.3f} "
              f"fullMAD={full_mad:.2f} viol={result['violations']}")
        # Keep 3 frames per shot; stage all frames for the MP4.
        keep_dir = OUT / f"{want_type}"
        keep_dir.mkdir(exist_ok=True)
        for tag, frame in (("f00", frames[0]), ("f12", frames[12]),
                           ("f23", frames[-1])):
            shutil.copy(frame, keep_dir / f"{tag}.png")
        sheet_paths.append(str(keep_dir / "f12.png"))
        sheet_labels.append(f"{want_type} f12 (scene {shot['scene']})")
        for fi, frame in enumerate(frames):
            staged = work / f"all_{order:02d}_{fi:04d}.png"
            if staged != frame:
                shutil.copy(frame, staged)
            all_frames.append(staged)

    # Assemble the MP4 from staged frames in shot order.
    concat_dir = OUT / "_concat"
    concat_dir.mkdir(exist_ok=True)
    for i, frame in enumerate(all_frames):
        shutil.copy(frame, concat_dir / f"{i:04d}.png")
    encode_video(str(concat_dir), str(OUT / "test_c.mp4"))
    contact_sheet(sheet_paths, sheet_labels,
                  str(OUT / "contact_sheet.png"), cols=4)
    write_json(str(OUT / "measurements.json"), measurements)
    shutil.rmtree(work)
    shutil.rmtree(concat_dir)
    print(f"sequence validation: ok={sequence['ok']} "
          f"issues={len(sequence['issues'])}")
    print("wrote", OUT / "test_c.mp4")


if __name__ == "__main__":
    main()
