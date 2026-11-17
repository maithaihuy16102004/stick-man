"""Diff OLD (staging, pre-Phase-2) vs NEW (live) compile_actions output.

Parses + adapts with the LIVE parser/adapter, pickles the package, then
compiles it in two subprocesses: one with the staging tree first on
sys.path (old compiler), one with the live tree (new compiler). Prints
added / removed / type-changed events per script so every count delta
can be judged faithful or a steal.
"""
import json
import pickle
import subprocess
import sys
from pathlib import Path

AGENT = Path("/home/hatch/workspace/agent")
STAGING = Path("/home/hatch/workspace/repo-migration/staging")
OUT = Path("/home/hatch/workspace/acceptance_loop/action_gap")

SCRIPTS = {
    "zeus": AGENT / "examples/zeus_ep01_fall_of_cronus.studio.md",
    "ep1": AGENT / "examples/hitler_ep01_munich_1914.studio.md",
    "fixture_roles": AGENT / "ai_clip_studio/tests/fixtures/unseen_role_resolution.studio.md",
    "fixture_garden": AGENT / "ai_clip_studio/tests/fixtures/unseen_garden_key.studio.md",
}

COMPILE_SNIPPET = """
import pickle, sys, json
pkg = pickle.load(open(sys.argv[1], "rb"))
from ai_clip_studio.action_compiler import compile_actions, resolve_semantic_actions
events, unsupported = compile_actions(pkg)
sem = resolve_semantic_actions(pkg)
def slim(e):
    return {"action_id": e.get("action_id"), "shot_id": e.get("shot_id"),
            "action_type": e.get("action_type"),
            "actor_id": e.get("actor_id"), "target_id": e.get("target_id"),
            "directive_text": (e.get("directive_text") or "").strip()}
json.dump({"events": [slim(e) for e in events],
           "unsupported": [{"shot_id": u.get("shot_id"),
                            "directive_text": (u.get("directive_text") or "").strip(),
                            "category": u.get("category")} for u in unsupported],
           "semantic": len(sem)}, open(sys.argv[2], "w"), ensure_ascii=False)
"""


def main():
    sys.path.insert(0, str(AGENT))
    from ai_clip_studio.studio_script_v1 import parse_studio_script_v1
    from ai_clip_studio.studio_script_v1_adapter import adapt_document

    for name, path in SCRIPTS.items():
        pkg = adapt_document(parse_studio_script_v1(path.read_text(encoding="utf-8")))
        pkl = OUT / f"diff_{name}.pkl"
        pickle.dump(pkg, open(pkl, "wb"))
        results = {}
        for tag, root in (("old", STAGING), ("new", AGENT)):
            out = OUT / f"diff_{name}_{tag}.json"
            env = {"PYTHONPATH": str(root), "PATH": "/usr/bin:/bin"}
            r = subprocess.run([sys.executable, "-c", COMPILE_SNIPPET,
                                str(pkl), str(out)],
                               capture_output=True, text=True, env=env,
                               cwd=str(root))
            if r.returncode != 0:
                print(f"{name} {tag}: COMPILE FAILED\n{r.stderr[-800:]}")
                return
            results[tag] = json.loads(out.read_text(encoding="utf-8"))
        old, new = results["old"], results["new"]
        print(f"\n===== {name}: events {len(old['events'])} -> {len(new['events'])}, "
              f"unsupported {len(old['unsupported'])} -> {len(new['unsupported'])}, "
              f"semantic {old['semantic']} -> {new['semantic']}")
        key = lambda e: (e["shot_id"], e["directive_text"])
        old_by, new_by = {}, {}
        for e in old["events"]:
            old_by.setdefault(key(e), []).append(e)
        for e in new["events"]:
            new_by.setdefault(key(e), []).append(e)
        for k in sorted(set(old_by) | set(new_by)):
            o, n = old_by.get(k, []), new_by.get(k, [])
            o_types = sorted(e["action_type"] for e in o)
            n_types = sorted(e["action_type"] for e in n)
            if o_types == n_types and len(o) == len(n):
                continue
            print(f"  {k[0]} | {k[1][:75]}")
            print(f"    OLD({len(o)}): {o_types}")
            print(f"    NEW({len(n)}): {n_types}")
        # Unsupported delta
        o_u = {(u["shot_id"], u["directive_text"]) for u in old["unsupported"]}
        n_u = {(u["shot_id"], u["directive_text"]) for u in new["unsupported"]}
        for u in sorted(o_u - n_u):
            print(f"  NOW-SUPPORTED: {u[0]} | {u[1][:75]}")
        for u in sorted(n_u - o_u):
            print(f"  NEWLY-UNSUPPORTED: {u[0]} | {u[1][:75]}")


if __name__ == "__main__":
    main()
