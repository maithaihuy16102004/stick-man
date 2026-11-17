"""Generate the §11 map package media from the VERIFIED registry extract.

Outputs (into agent/assets/maps/historical/europe_1914/):
  map_preview.png   -- 1920x1080 Europe frame, 4 labeled highlights
  map_animation.mp4 -- 6 s, 24 fps, hard-cut highlight sequence

Both are rendered by ai_clip_studio.map_renderer.render_map from the
pinned boundaries.geojson (checksum-enforced by the registry); every
frame carries the on-frame attribution line (verdict condition). The
animation uses hard cuts between highlight states -- no fake camera
motion, no invented routes. This is a dataset preview, not a story
scene.

Fails loudly if the render report does not show all 35 regions, the
expected highlight matches, or the OpenHistoricalMap attribution.
"""

import json
import subprocess
import sys
from pathlib import Path

AGENT = Path(__file__).resolve().parent.parent.parent / "agent"
sys.path.insert(0, str(AGENT))

from ai_clip_studio.map_renderer import render_map  # noqa: E402

DATASET_DIR = AGENT / "assets" / "maps" / "historical" / "europe_1914"
GEOJSON = DATASET_DIR / "boundaries.geojson"
FRAMING = {"lon_min": -12, "lon_max": 40, "lat_min": 35, "lat_max": 60}
SIZE = (1920, 1080)

HIGHLIGHTS = {
    "French Republic": "Pháp",
    "German Reich": "Đức",
    "Austria-Hungary": "Áo-Hung",
    "Kingdom of Serbia": "Serbia",
}

# (state name, highlighted regions, duration seconds)
STATES = [
    ("base", [], 2.0),
    ("france", ["French Republic"], 1.0),
    ("germany", ["German Reich"], 1.0),
    ("central", ["Austria-Hungary", "Kingdom of Serbia"], 1.0),
    ("all", list(HIGHLIGHTS), 1.0),
]


def _spec(highlight_regions):
    metadata = json.loads((DATASET_DIR / "metadata.json").read_text(
        encoding="utf-8"))
    geo = json.loads(GEOJSON.read_text(encoding="utf-8"))
    return {
        "mode": "historical",
        "year": 1914,
        "dataset_path": str(GEOJSON),
        "provenance": dict(geo.get("provenance") or {}),
        "attribution": metadata["attribution"],
        "framing": dict(FRAMING),
        "size": SIZE,
        "highlight": [{"region": name, "label": HIGHLIGHTS[name]}
                      for name in highlight_regions],
    }


def main() -> None:
    states_dir = Path("/tmp/map_anim_states")
    states_dir.mkdir(exist_ok=True)
    state_pngs = []
    for name, regions, _dur in STATES:
        img, rep = render_map(_spec(regions))
        assert rep["regions_count"] == 35, rep
        assert "OpenHistoricalMap" in rep["attribution"], rep
        matched = {m.lower() for m in rep.get("highlight_matched", [])}
        for region in regions:
            assert region.lower() in matched, (region, rep)
        path = states_dir / f"state_{name}.png"
        img.save(path)
        state_pngs.append(path)
        print(f"state {name}: regions={rep['regions_count']} "
              f"matched={sorted(matched)}")

    # Preview = the final state (all four highlights + labels).
    preview = DATASET_DIR / "map_preview.png"
    preview.write_bytes(state_pngs[-1].read_bytes())
    print(f"preview: {preview} ({preview.stat().st_size} bytes)")

    # Animation: loop each state image for exactly its duration at
    # 24 fps, then concat. (The concat demuxer + vsync cfr padded
    # the tail to 167 frames; looped inputs give exactly 144.)
    out = DATASET_DIR / "map_animation.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for (_name, _regions, dur), png in zip(STATES, state_pngs):
        cmd += ["-framerate", "24", "-loop", "1", "-t", f"{dur:.1f}",
                "-i", str(png)]
    n = len(STATES)
    filt = "".join(f"[{i}:v]" for i in range(n)) + \
        f"concat=n={n}:v=1:a=0[v]"
    cmd += ["-filter_complex", filt, "-map", "[v]", "-r", "24",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
            str(out)]
    subprocess.run(cmd, check=True)
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,r_frame_rate,nb_frames",
         "-show_entries", "format=duration", "-of", "json", str(out)],
        check=True, capture_output=True, text=True).stdout)
    stream = probe["streams"][0]
    assert (stream["width"], stream["height"]) == SIZE, stream
    assert stream["r_frame_rate"] == "24/1", stream
    assert stream["nb_frames"] == "144", stream
    assert abs(float(probe["format"]["duration"]) - 6.0) < 0.05, probe
    print(f"animation: {out} ({out.stat().st_size} bytes, "
          f"144 frames, 6.00 s, 1920x1080, 24 fps)")


if __name__ == "__main__":
    main()
