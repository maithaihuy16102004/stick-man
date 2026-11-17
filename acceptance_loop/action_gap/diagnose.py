"""Action-gap diagnosis: compile Wukong + Zeus, dump unsupported
entries grouped by reason with their directive texts, plus per-shot
event counts. Read-only analysis; drives the classifier expansion."""
import json
from collections import Counter, defaultdict
from pathlib import Path

from ai_clip_studio.action_compiler import compile_actions
from ai_clip_studio.studio_script_v1_adapter import resolve_v1_plan

BASE = Path("/home/hatch/workspace/agent/examples")
OUT = Path("/home/hatch/workspace/acceptance_loop/action_gap")
OUT.mkdir(parents=True, exist_ok=True)

for name in ("wukong_ep001", "zeus_ep01_fall_of_cronus"):
    text = (BASE / f"{name}.studio.md").read_text(encoding="utf-8")
    pkg, _label, _detail = resolve_v1_plan(text)
    events, unsupported = compile_actions(pkg)
    by_reason = Counter()
    texts = defaultdict(list)
    for u in unsupported:
        reason = u.get("reason") or u.get("classification") or "?"
        by_reason[str(reason)] += 1
        texts[str(reason)].append(u.get("directive_text")
                                  or u.get("text") or "?")
    per_shot = Counter()
    for e in events:
        per_shot[e.get("shot_id")] += 1
    shots = [s for sc in pkg["scenes"] for s in sc.get("shots", [])]
    # shot ids in package scenes use directive ids; count shots with
    # zero events by matching event shot_id values.
    print(f"== {name}: {len(events)} events, "
          f"{len(unsupported)} unsupported, "
          f"{len(shots)} script shots, "
          f"{len(per_shot)} shots with >=1 event")
    print("   reasons:", dict(by_reason))
    (OUT / f"{name}_unsupported.json").write_text(json.dumps(
        {"events": len(events), "unsupported": len(unsupported),
         "reasons": dict(by_reason),
         "by_reason_texts": {k: sorted(set(v)) for k, v in texts.items()},
         "event_shot_ids": sorted(per_shot)},
        indent=2, ensure_ascii=False), encoding="utf-8")
