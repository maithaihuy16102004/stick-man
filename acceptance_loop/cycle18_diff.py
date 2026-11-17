"""4-script diff: live Cycle-18 proper-name rule vs pre-fix behavior.

Pre-fix behavior is reproduced exactly by monkeypatching
_proper_name_tokens to return an empty set (the guard is inert
without evidence). Prints every event/unsupported delta.
"""
import sys
from pathlib import Path

HOME = Path.home()
sys.path.insert(0, str(HOME / "workspace/agent"))

import ai_clip_studio.action_compiler as ac  # noqa: E402
from ai_clip_studio.studio_script_v1 import parse_studio_script_v1  # noqa: E402
from ai_clip_studio.studio_script_v1_adapter import adapt_document  # noqa: E402

SCRIPTS = {
    "V4": "acceptance_loop/wukong_check/WUKONG_EP001_V4.studio.md",
    "V5": "acceptance_loop/wukong_check/WUKONG_EP001_V5.studio.md",
    "Zeus": "agent/examples/zeus_ep01_fall_of_cronus.studio.md",
    "Ep1": "agent/examples/hitler_ep01_munich_1914.studio.md",
}


def _snapshot(pkg):
    events, unsupported = ac.compile_actions(pkg)
    ev = {e["action_id"]: (e.get("action_type"), e.get("actor_id"),
                           e.get("directive_text")) for e in events}
    un = {u["action_id"]: (u.get("category"), u.get("directive_text"))
          for u in unsupported}
    return ev, un


def main():
    real = ac._proper_name_tokens
    total_deltas = 0
    for label, rel in SCRIPTS.items():
        text = (HOME / "workspace" / rel).read_text(encoding="utf-8")
        pkg = adapt_document(parse_studio_script_v1(text))
        ac._proper_name_tokens = lambda s, c, w: frozenset()
        before_ev, before_un = _snapshot(pkg)
        ac._proper_name_tokens = real
        after_ev, after_un = _snapshot(pkg)
        print(f"== {label}: events {len(before_ev)}->{len(after_ev)}, "
              f"unsupported {len(before_un)}->{len(after_un)}")
        deltas = 0
        for aid in sorted(set(before_ev) | set(after_ev)):
            b, a = before_ev.get(aid), after_ev.get(aid)
            if b != a:
                deltas += 1
                print(f"  EVENT {aid}: {b} -> {a}")
        for aid in sorted(set(before_un) | set(after_un)):
            b, a = before_un.get(aid), after_un.get(aid)
            if b != a:
                deltas += 1
                print(f"  UNSUPP {aid}: {b} -> {a}")
        print(f"  deltas: {deltas}")
        total_deltas += deltas
    print(f"TOTAL DELTAS: {total_deltas}")


if __name__ == "__main__":
    main()
