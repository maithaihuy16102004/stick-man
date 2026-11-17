"""Product-path probe: Loop 01 shots through _render_shot with the
PRODUCTION line durations, verifying the worn traits (bun, scarf,
grey hair, beard, orange hat) reach rendered pixels."""
import json, tempfile
from pathlib import Path
from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot, plan_shots
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

JOB = Path.home() / "workspace/agent/jobs/req_af4eb4e4edcc"
tl = json.loads((JOB / "timeline.json").read_text(encoding="utf-8"))
lines = [{"line_index": ln["line_index"], "duration": ln["duration"]}
         for ln in tl["lines"]]
text = Path("examples/loop_test_01_fire_stone.studio.md").read_text(encoding="utf-8")
package = adapt_document(parse_studio_script_v1(text))
for c in package["characters"]:
    print(c["name"], {k: c.get(k) for k in ("hair_style", "hair_color", "beard_style", "beard_color", "hat", "hat_color", "scarf_color")})
shots = plan_shots(package, lines)
for i, s in enumerate(shots):
    s["index"] = i
spans = {s["directive_shot_id"]: (s["start_sec"], s["start_sec"] + s["duration"])
         for s in shots if s.get("directive_shot_id")}
events, unsupported = compile_actions(package, timeline={"spans": spans})
package["compiled_actions"] = {"events": events, "unsupported": unsupported,
                               "spans_supplied": True, "compile_error": None}
out = Path.home() / "workspace/acceptance_loop/ricksclips_loop/round2/worn_traits_proof"
out.mkdir(parents=True, exist_ok=True)
wanted = {("SC01_SH01", "establishing"): "establishing",
          ("SC02_SH01", "establishing"): "forge",
          ("SC03_SH01", "over_the_shoulder"): "ots"}
for shot in shots:
    key = (shot.get("directive_shot_id"), shot["shot_type"])
    if key in wanted:
        with tempfile.TemporaryDirectory() as tmp:
            res = _render_shot({"shot": shot, "package": package, "out_dir": tmp})
            frames = sorted(Path(tmp).rglob("*.png"))
            mid = frames[len(frames) // 2]
            target = out / f"{key[0]}_{wanted[key]}.png"
            target.write_bytes(mid.read_bytes())
            print("saved", target, "frames:", len(frames))
