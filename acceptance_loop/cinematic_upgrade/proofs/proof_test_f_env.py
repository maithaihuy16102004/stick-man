"""TEST F (environment half) proof — Cyclops forge (Subagent B).

Builds the environment from the REAL Zeus location traits Mai
supplied (LOC_DIVINE_FORGE via the V1 parser — no invented
traits), verifies the FORGE archetype is selected (the T4
"street" hijack must be impossible), renders it at establishing
+ medium viewpoints, and measures validation, layers, FG
composition, culling and luminance. Full TEST F (prop handover
+ narration staging) assembles at ATLAS integration; this proof
covers the environment half only, plus one best-effort pipeline
still through _render_shot to prove the forge renders in the
real pipeline (reported honestly either way).

Outputs under proofs/test_f_env/: viewpoint stills, contact
sheet, measurements.json.
"""
from __future__ import annotations

import hashlib
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "agent"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ai_clip_studio.camera_planner import viewpoint_for_shot  # noqa: E402
from ai_clip_studio.environment_v2 import (  # noqa: E402
    build_environment,
    fit_foreground_to_frustum,
    frustum_cull,
    render_environment,
    validate_attachments,
    validate_fg_composition,
)
from ai_clip_studio.lighting import measure_mean_luminance  # noqa: E402
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from proof_common import contact_sheet, write_json  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "test_f_env"
AGENT = HERE.parents[2] / "agent"


def _hash(img):
    return hashlib.sha256(img.tobytes()).hexdigest()[:12]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    text = (AGENT / "examples/zeus_ep01_fall_of_cronus.studio.md").read_text(
        encoding="utf-8")
    doc = parse_studio_script_v1(text)
    loc = next(l for l in doc.locations
               if (l.get("id") if isinstance(l, dict) else l.id)
               == "LOC_DIVINE_FORGE")
    traits = dict(loc) if isinstance(loc, dict) else vars(loc)
    pkg = build_environment(traits, time_of_day="day")
    prov = pkg["provenance"]

    # The T4 hijack case: the same traits PLUS a defaulted
    # location_keyword "street" must still select FORGE.
    hijack_traits = dict(traits)
    hijack_traits["render_traits"] = dict(
        traits.get("render_traits") or {})
    hijack_traits["render_traits"]["location_keyword"] = "street"
    hijack_pkg = build_environment(hijack_traits, time_of_day="day")

    measurements = {
        "location": "LOC_DIVINE_FORGE",
        "archetype": pkg["archetype"],
        "match_score": prov["match_score"],
        "matched_keywords": prov["matched_keywords"],
        "selection_fields": sorted(prov["selection_fields"]),
        "n_elements": len(pkg["elements"]),
        "layers": {k: len(v) for k, v in pkg["layers"].items()},
        "validation": validate_attachments(pkg),
        "period_errors": pkg["period_errors"],
        "ground": pkg["ground"],
        "light": {k: pkg["light"].get(k) for k in (
            "time_of_day", "mood", "sky_top", "sky_bottom",
            "sun_azimuth_deg", "sun_elevation_deg")},
        "element_kinds": sorted({e["kind"] for e in pkg["elements"]}),
        "hijack_case": {
            "location_keyword": "street",
            "archetype": hijack_pkg["archetype"],
            "location_keyword_ignored":
                hijack_pkg["provenance"]["location_keyword_ignored"],
        },
    }
    assert pkg["archetype"] == "FORGE", pkg["archetype"]
    assert hijack_pkg["archetype"] == "FORGE"

    sheet_paths, sheet_labels = [], []
    measurements["viewpoints"] = {}
    for name, shot_type in (("establishing", "establishing"),
                            ("medium", "medium")):
        cam = viewpoint_for_shot(shot_type, None, (0, 1.5, 0))
        fit = fit_foreground_to_frustum(pkg, cam, size=(1920, 1080))
        kept, culled, _rep = frustum_cull(fit, cam, size=(1920, 1080))
        fg = validate_fg_composition(fit, cam, size=(1920, 1080))
        img = render_environment(fit, cam, size=(1920, 1080),
                                 textures=True)
        flat = render_environment(fit, cam, size=(1920, 1080),
                                  textures=False)
        path = OUT / f"forge_{name}.png"
        img.save(path)
        sheet_paths.append(str(path))
        sheet_labels.append(f"Forge {name}")
        measurements["viewpoints"][name] = {
            "camera_position": [round(v, 3) for v in cam.position],
            "frustum_kept": len(kept),
            "frustum_culled": len(culled),
            "culled_ids": culled,
            "fg_errors": fg["errors"],
            "fg_warnings": len(fg["warnings"]),
            "mean_luminance": round(measure_mean_luminance(img), 2),
            "textured_differs_from_flat": _hash(img) != _hash(flat),
        }
        print(f"{name}: kept={len(kept)} culled={len(culled)} "
              f"fg_errors={fg['errors']} "
              f"lum={measurements['viewpoints'][name]['mean_luminance']}")

    # Best-effort pipeline still: the forge scene through the real
    # _render_shot (proves the environment renders in the pipeline,
    # not just in render_environment).
    still_info = {"attempted": True, "ok": False}
    try:
        from ai_clip_studio.product_renderer import (  # noqa: E402
            _render_shot,
            plan_shots,
        )
        from ai_clip_studio.studio_script_v1_adapter import (  # noqa: E402
            adapt_document,
        )
        pkg_doc = adapt_document(doc)
        n_lines = sum(len(sc["lines"]) for sc in pkg_doc["scenes"])
        timeline = [{"line_index": i + 1, "duration": 0.65}
                    for i in range(n_lines)]
        shots = plan_shots(pkg_doc, timeline)
        forge_scene = next(
            sc["number"] for sc in pkg_doc["scenes"]
            if ((sc.get("location") or {}).get("v1_location") or {}
                ).get("location_id") == "LOC_DIVINE_FORGE")
        target = next(s for s in shots if s["scene"] == forge_scene)
        work = OUT / "_still"
        shot = dict(target)
        shot["index"] = 0
        result = _render_shot({"shot": shot, "package": pkg_doc,
                               "out_dir": str(work), "still_only": True})
        still_path = Path(result["still"])
        dest = OUT / "forge_pipeline_still.png"
        shutil.copy(still_path, dest)
        sheet_paths.append(str(dest))
        sheet_labels.append("Forge pipeline still")
        still_info.update({"ok": True, "scene": forge_scene,
                           "shot_type": shot["shot_type"],
                           "applied_scale": result["applied_scale"],
                           "violations": result["violations"]})
        shutil.rmtree(work)
    except Exception as exc:  # noqa: BLE001 - best effort, reported
        still_info["error"] = f"{type(exc).__name__}: {exc}"[:300]
    measurements["pipeline_still"] = still_info
    print("pipeline still:", still_info)

    contact_sheet(sheet_paths, sheet_labels,
                  str(OUT / "contact_sheet.png"), cols=3)
    write_json(str(OUT / "measurements.json"), measurements)
    print("wrote", OUT / "contact_sheet.png")


if __name__ == "__main__":
    main()
