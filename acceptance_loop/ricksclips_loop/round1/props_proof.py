import sys
sys.path.insert(0, "/home/hatch/workspace/agent")
from ai_clip_studio.tests.test_prop_holder_round1 import _zeus_package_and_shots
from ai_clip_studio.product_renderer import _render_shot
from pathlib import Path

pkg, shots = _zeus_package_and_shots()
shot = next(s for s in shots if s.get("scene") == 8 and s.get("shot_type") == "medium"
            and "Poseidon" in (s.get("visible") or []))
out = Path("/home/hatch/workspace/acceptance_loop/ricksclips_loop/round1/props_proof")
report = _render_shot({"shot": shot, "package": pkg, "out_dir": str(out), "still_only": True})
kinds = set()
for entry in report.get("grip_telemetry") or []:
    for d in entry.get("draws") or []:
        kinds.add((d.get("kind"), d.get("state"), d.get("holder")))
print("shot", shot["index"], "draws:", sorted(kinds))
print("still:", out / f"shot_{shot['index']:03d}" / "still.png")
