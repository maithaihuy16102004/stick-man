"""TEST D proof — Munich 1914 environment (Subagent B).

Builds the environment from the REAL Ep1 location traits Mai
supplied (LOC_MUNICH_STREET via the V1 parser — no invented
traits), renders it at establishing + medium viewpoints through
render_environment, and measures: attachment validation, layer
counts, FG composition after frustum fit, frustum culling,
daylight luminance, ground-texture presence, and the painted-vs-3D
window-grid unification. Then renders two real pipeline shots in
Munich (an action shot with walk/bend cues + the establishing
line shot, 1 s / 24 frames each via _render_shot) so the
environment is seen with a moving character, not just as stills.

Outputs under proofs/test_d/: viewpoint stills, kept frames,
a contact sheet, test_d.mp4 (silent), measurements.json.
"""
from __future__ import annotations

import hashlib
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "agent"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image  # noqa: E402

from ai_clip_studio.camera_planner import viewpoint_for_shot  # noqa: E402
from ai_clip_studio.environment_v2 import (  # noqa: E402
    build_environment,
    fit_foreground_to_frustum,
    frustum_cull,
    render_environment,
    validate_attachments,
    validate_fg_composition,
)
from ai_clip_studio.lighting import check_day_brightness  # noqa: E402
from ai_clip_studio.paint_textures import paint_plaster  # noqa: E402
from ai_clip_studio.product_renderer import _render_shot, plan_shots  # noqa: E402
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from ai_clip_studio.studio_script_v1_adapter import adapt_document  # noqa: E402
from proof_common import contact_sheet, encode_video, write_json  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "test_d"
AGENT = HERE.parents[2] / "agent"


def _hash(img):
    return hashlib.sha256(img.tobytes()).hexdigest()[:12]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    text = (AGENT / "examples/hitler_ep01_munich_1914.studio.md").read_text(
        encoding="utf-8")
    doc = parse_studio_script_v1(text)
    loc = next(l for l in doc.locations
               if (l.get("id") if isinstance(l, dict) else l.id)
               == "LOC_MUNICH_STREET")
    traits = dict(loc) if isinstance(loc, dict) else vars(loc)
    pkg = build_environment(traits, time_of_day="day")
    validation = validate_attachments(pkg)
    prov = pkg["provenance"]

    measurements = {
        "location": "LOC_MUNICH_STREET",
        "archetype": pkg["archetype"],
        "match_score": prov["match_score"],
        "matched_keywords": prov["matched_keywords"],
        "selection_fields": sorted(prov["selection_fields"]),
        "n_elements": len(pkg["elements"]),
        "layers": {k: len(v) for k, v in pkg["layers"].items()},
        "validation": validation,
        "period_errors": pkg["period_errors"],
        "negative_constraints_applied":
            prov["negative_constraints_applied"],
        "negative_constraints_no_match":
            prov["negative_constraints_no_match"],
        "ground": pkg["ground"],
        "light": {k: pkg["light"].get(k) for k in (
            "time_of_day", "mood", "sun_azimuth_deg",
            "sun_elevation_deg")},
    }

    # Window-grid unification: every facade wall's recorded layout
    # must reproduce its 3D window centres exactly.
    unification = {"facades": 0, "windows": 0, "mismatches": []}
    by_id = {e["id"]: e for e in pkg["elements"]}
    for el in pkg["elements"]:
        layout_info = (el.get("extra") or {}).get("window_layout")
        if layout_info is None:
            continue
        unification["facades"] += 1
        layout = layout_info["layout"]
        width = el["size"][0]
        cx = el["center"][0]
        prefix = el["id"][:-5]  # strip "_wall"
        expected = {(round(cx - width / 2 + wx + ww / 2, 6),
                     round(wy + wh / 2, 6))
                    for (wx, wy, ww, wh) in layout["windows"]}
        wins = [e for e in pkg["elements"]
                if e["id"].startswith(prefix + "_win_")]
        actual = {(round(e["center"][0], 6), round(e["center"][1], 6))
                  for e in wins}
        unification["windows"] += len(expected)
        if actual != expected:
            unification["mismatches"].append(el["id"])
    measurements["window_grid_unification"] = unification

    # Painted-vs-3D agreement on one facade: the painted plaster
    # texture with the SAME layout must show glass where the 3D
    # windows are (sampled in the glass quadrant, see unit test).
    wall = next(e for e in pkg["elements"]
                if (e.get("extra") or {}).get("window_layout"))
    info = wall["extra"]["window_layout"]
    layout = info["layout"]
    wm, hm = wall["size"][0], wall["size"][1]
    tex = paint_plaster(wm, hm, wall["color"], seed=11, windows=True,
                        window_layout=layout)
    tex.save(OUT / "facade_texture_sample.png")
    w, h = tex.size
    glass_hits, glass_total = 0, 0
    door = layout["door"]
    for (wx, wy, ww, wh) in layout["windows"]:
        sx, sy = wx + ww / 2 - ww / 8, wy + wh / 2 + wh / 4
        if (door is not None and door[0] <= sx <= door[0] + door[2]
                and door[1] <= sy <= door[1] + door[3]):
            continue
        glass_total += 1
        r, _g, b = tex.getpixel((int(sx / wm * w),
                                 int(h - sy / hm * h)))
        if b > r:
            glass_hits += 1
    measurements["painted_window_glass"] = {
        "hits": glass_hits, "total": glass_total}

    # Viewpoint renders + per-viewpoint measurements.
    sheet_paths, sheet_labels = [], []
    measurements["viewpoints"] = {}
    for name, shot_type in (("establishing", "establishing"),
                            ("medium", "medium")):
        cam = viewpoint_for_shot(shot_type, None, (0, 1.5, 0))
        fit = fit_foreground_to_frustum(pkg, cam, size=(1920, 1080))
        kept, culled, cull_rep = frustum_cull(fit, cam,
                                              size=(1920, 1080))
        fg = validate_fg_composition(fit, cam, size=(1920, 1080))
        img = render_environment(fit, cam, size=(1920, 1080),
                                 textures=True)
        flat = render_environment(fit, cam, size=(1920, 1080),
                                  textures=False)
        bright = check_day_brightness(img)
        path = OUT / f"munich_{name}.png"
        img.save(path)
        sheet_paths.append(str(path))
        sheet_labels.append(f"Munich {name} (P-S2/E, ground painted)")
        measurements["viewpoints"][name] = {
            "camera_position": [round(v, 3) for v in cam.position],
            "camera_target": [round(v, 3) for v in cam.target],
            "fg_fit_moved": fit["provenance"]["fg_fit"]["moved_count"],
            "frustum_kept": len(kept),
            "frustum_culled": len(culled),
            "culled_ids": culled,
            "fg_errors": fg["errors"],
            "fg_warnings": len(fg["warnings"]),
            "day_brightness": bright,
            "textured_differs_from_flat": _hash(img) != _hash(flat),
        }
        print(f"{name}: kept={len(kept)} culled={len(culled)} "
              f"fg_errors={fg['errors']} bright={bright}")

    # Real pipeline shots in Munich with a moving character.
    pkg_doc = adapt_document(doc)
    n_lines = sum(len(sc["lines"]) for sc in pkg_doc["scenes"])
    timeline = [{"line_index": i + 1, "duration": 0.65}
                for i in range(n_lines)]
    shots = plan_shots(pkg_doc, timeline)
    work = OUT / "_frames"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()
    concat = OUT / "_concat"
    concat.mkdir(exist_ok=True)
    frame_no = 0
    measurements["pipeline_shots"] = []
    for order, idx in enumerate((0, 4)):
        shot = dict(shots[idx])
        shot["index"] = order
        shot["duration"] = 1.0
        shot["n_frames"] = 24
        result = _render_shot({"shot": shot, "package": pkg_doc,
                               "out_dir": str(work)})
        frames = [Path(p) for p in result["frames"]]
        keep_dir = OUT / f"shot_{shot['shot_type']}"
        keep_dir.mkdir(exist_ok=True)
        for tag, frame in (("f00", frames[0]), ("f12", frames[12]),
                           ("f23", frames[-1])):
            shutil.copy(frame, keep_dir / f"{tag}.png")
        sheet_paths.append(str(keep_dir / "f12.png"))
        sheet_labels.append(
            f"pipeline {shot['shot_type']} f12 (scene {shot['scene']})")
        for frame in frames:
            shutil.copy(frame, concat / f"{frame_no:04d}.png")
            frame_no += 1
        measurements["pipeline_shots"].append({
            "shot_type": shot["shot_type"], "scene": shot["scene"],
            "kind": shot["kind"], "action_cues": shot["action_cues"],
            "applied_scale": result["applied_scale"],
            "violations": result["violations"],
            "n_frames": len(frames),
        })
        print(f"pipeline {shot['shot_type']}: "
              f"scale={result['applied_scale']} "
              f"viol={result['violations']}")
    encode_video(str(concat), str(OUT / "test_d.mp4"))
    contact_sheet(sheet_paths, sheet_labels,
                  str(OUT / "contact_sheet.png"), cols=2)
    write_json(str(OUT / "measurements.json"), measurements)
    shutil.rmtree(work)
    shutil.rmtree(concat)
    print("wrote", OUT / "test_d.mp4")


if __name__ == "__main__":
    main()
