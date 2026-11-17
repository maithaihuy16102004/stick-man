"""W9 proof clips, Ep1 part: render the remaining Test 1/2 shot
sequences with the wired code and assemble labeled MP4s.

Clips are SILENT motion proofs: no TTS ran for the probe timings, so
adding audio would be unsynced by construction. The clips carry the
burned-in subtitles the renderer draws. Test 3 (map) is blocked on
the dataset decision and is recorded as a loud failure, not a clip.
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
FRAMES = OUT / "frames"
OUT.mkdir(parents=True, exist_ok=True)
FRAMES.mkdir(parents=True, exist_ok=True)

CLIPS = {
    "test1_street_wallet": [0, 1, 2, 3],
    "test1_office_write": [7, 8, 9, 10],
    "test2_munich_street": [4],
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
    needed = sorted({i for indices in CLIPS.values() for i in indices})
    for idx in needed:
        shot = shots[idx]
        result = _render_shot({"shot": shot, "package": package,
                               "out_dir": str(FRAMES)})
        print(f"shot {idx} ({shot['shot_type']}): "
              f"{len(result.get('frames', []))} frames, "
              f"events={result.get('action_event_ids')}")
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
              manifest[name]["format"]["duration"], "s,",
              manifest[name]["format"]["size"], "bytes")
    (OUT / "ep1_clips_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
