"""Proof render for round-3 system 1: Loop 01 SC01_SH01 through
_render_shot with the new package -- three distinct jackets and
Bé Nam visibly shorter. Output: round2/palette_proof/."""
import tempfile
from pathlib import Path

from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.product_renderer import _render_shot, plan_shots
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
from ai_clip_studio.studio_script_v1_adapter import adapt_document

OUT = Path.home() / "workspace/acceptance_loop/ricksclips_loop/round2/palette_proof"
OUT.mkdir(parents=True, exist_ok=True)

text = Path("examples/loop_test_01_fire_stone.studio.md").read_text(encoding="utf-8")
package = adapt_document(parse_studio_script_v1(text))
shots = plan_shots(package, [{"line_index": i + 1, "duration": 3.0}
                             for i in range(7)])
for i, s in enumerate(shots):
    s["index"] = i
spans = {}
clock = 0.0
for s in shots:
    did = s.get("directive_shot_id")
    if did:
        span = spans.setdefault(str(did), [clock, clock])
        span[1] = clock + float(s["duration"])
    clock += float(s["duration"])
events, _unsupported = compile_actions(package, timeline={"spans": spans})
package["compiled_actions"] = {
    "events": events, "unsupported": _unsupported,
    "spans_supplied": True, "compile_error": None,
}

for did, fname in (("SC01_SH01", "sc01_sh01_mid.png"),
                   ("SC02_SH01", "sc02_sh01_mid.png")):
    target = next(s for s in shots if s.get("directive_shot_id") == did)
    with tempfile.TemporaryDirectory() as tmp:
        result = _render_shot({"shot": target, "package": package,
                               "out_dir": tmp})
        frames = sorted(Path(tmp).rglob("*.png"))
        print(did, "frames:", len(frames))
        mid = frames[len(frames) // 2]
        dest = OUT / fname
        dest.write_bytes(mid.read_bytes())
        print("saved", dest)
