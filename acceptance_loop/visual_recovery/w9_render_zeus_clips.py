"""W9 proof clips, Zeus part (engine proofs only — NOT the episode):
Test 4: forge shots (Zeus + Cyclopes narration, bolt handover).
Test 5: palace establishing + medium (Zeus + 1.8x Cronus scale).
Clips are SILENT motion proofs (no TTS for probe timings). Test 5
also measures the rendered height ratio from the still's joints.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/video-16x9-v2")

from ai_clip_studio.action_compiler import compile_actions  # noqa: E402
from ai_clip_studio.product_renderer import _render_shot, plan_shots  # noqa: E402
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from ai_clip_studio.studio_script_v1_adapter import adapt_document  # noqa: E402

REPO = Path("/home/hatch/workspace/video-16x9-v2")
OUT = Path("/home/hatch/workspace/acceptance_loop/visual_recovery/"
           "proof_clips")
FRAMES = OUT / "frames_zeus"
OUT.mkdir(parents=True, exist_ok=True)
FRAMES.mkdir(parents=True, exist_ok=True)

CLIPS = {
    "test4_zeus_forge": [40, 41],
    "test5_zeus_cronus_palace": [0, 3],
}


def assemble(clip_name: str, shot_indices: list[int]) -> Path:
    concat = OUT / f"{clip_name}_concat.txt"
    with open(concat, "w", encoding="utf-8") as fh:
        for idx in shot_indices:
            for frame in sorted((FRAMES / f"shot_{idx:03d}").glob("f*.png")):
                fh.write(f"file '{frame}'\n")
    mp4 = OUT / f"{clip_name}.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
         "-r", "24", "-i", str(concat), "-c:v", "libx264",
         "-pix_fmt", "yuv420p", "-crf", "18", str(mp4)],
        check=True)
    return mp4


def main() -> None:
    text = (REPO / "examples/zeus_ep01_fall_of_cronus.studio.md").read_text(
        encoding="utf-8")
    package = adapt_document(parse_studio_script_v1(text))
    shots = plan_shots(
        package, [{"line_index": i + 1, "duration": 3.0} for i in range(40)])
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
    print(f"compiled: {len(events)} events, {len(unsupported)} unsupported")
    needed = sorted({i for indices in CLIPS.values() for i in indices})
    for idx in needed:
        shot = shots[idx]
        result = _render_shot({"shot": shot, "package": package,
                               "out_dir": str(FRAMES)})
        print(f"shot {idx} (scene {shot.get('scene')}, "
              f"{shot['shot_type']}): {len(result.get('frames', []))} "
              f"frames, archetype={result.get('environment_archetype')}, "
              f"events={result.get('action_event_ids')}")

    # Test 5 scale measurement: still of shot 3, joints per character.
    still = _render_shot({"shot": shots[3], "package": package,
                          "out_dir": str(FRAMES), "still_only": True})
    joints = still.get("joints_last_frame") or {}
    heights = {}
    for name, joints_now in joints.items():
        if not isinstance(joints_now, dict):
            continue
        head = joints_now.get("head")
        feet = [joints_now.get("foot_l"), joints_now.get("foot_r")]
        feet = [f for f in feet if f]
        if head and feet:
            foot_y = max(f[1] for f in feet)
            heights[name] = round(foot_y - head[1], 1)
    print("rendered head-to-foot heights (px):", heights)
    if "Zeus" in heights and "Cronus" in heights and heights["Zeus"]:
        print("Cronus/Zeus ratio:",
              round(heights["Cronus"] / heights["Zeus"], 3),
              "(declared 1.8)")

    manifest = {}
    for name, indices in CLIPS.items():
        mp4 = assemble(name, indices)
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "format=duration,size", "-show_entries",
             "stream=width,height,r_frame_rate,codec_name",
             "-of", "json", str(mp4)],
            capture_output=True, text=True, check=True)
        manifest[name] = json.loads(probe.stdout)
        print(name, "->", mp4.name,
              manifest[name]["format"]["duration"], "s")
    manifest["scale_heights_px"] = heights
    (OUT / "zeus_clips_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
