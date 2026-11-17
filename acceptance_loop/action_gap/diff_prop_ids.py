"""Diff OLD (staging, pre-prop-ID-fix) vs NEW (live) compile_actions
output, INCLUDING prop_id -- the stock diff_old_new.py slim record
omits prop_id, so the PROP_nnn resolution fix is invisible to it.

Parses + adapts with the LIVE parser/adapter, pickles the package,
then compiles it in two subprocesses: staging tree first on
sys.path (old compiler) vs live tree (new compiler). Prints every
event whose type/actor/target/prop changed, plus unsupported
deltas. One-off diagnostic for the 2026-11-17 prop-ID fix.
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
    "wukong_v4": Path("/home/hatch/workspace/acceptance_loop/wukong_check/"
                      "WUKONG_EP001_V4.studio.md"),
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
            "prop_id": e.get("prop_id"),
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
        pkg = adapt_document(parse_studio_script_v1(
            path.read_text(encoding="utf-8")))
        pkl = OUT / f"diffprop_{name}.pkl"
        pickle.dump(pkg, open(pkl, "wb"))
        results = {}
        for tag, root in (("old", STAGING), ("new", AGENT)):
            out = OUT / f"diffprop_{name}_{tag}.json"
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
        print(f"\n===== {name}: events {len(old['events'])} -> "
              f"{len(new['events'])}, unsupported "
              f"{len(old['unsupported'])} -> {len(new['unsupported'])}, "
              f"semantic {old['semantic']} -> {new['semantic']}")
        key = lambda e: e["action_id"]
        old_by = {key(e): e for e in old["events"]}
        new_by = {key(e): e for e in new["events"]}
        for k in sorted(set(old_by) | set(new_by)):
            o, n = old_by.get(k), new_by.get(k)
            if o is None:
                print(f"  ADDED {k}: {n['action_type']} "
                      f"prop={n['prop_id']}")
                continue
            if n is None:
                print(f"  REMOVED {k}: {o['action_type']} "
                      f"prop={o['prop_id']}")
                continue
            diffs = [f for f in ("action_type", "actor_id",
                                 "target_id", "prop_id")
                     if o[f] != n[f]]
            if diffs:
                print(f"  {k} | {(o['directive_text'] or '')[:70]}")
                for f in diffs:
                    print(f"    {f}: {o[f]!r} -> {n[f]!r}")
        o_u = {(u["shot_id"], u["directive_text"], u["category"])
               for u in old["unsupported"]}
        n_u = {(u["shot_id"], u["directive_text"], u["category"])
               for u in new["unsupported"]}
        for u in sorted(o_u - n_u):
            print(f"  NOW-SUPPORTED: {u[0]} | {u[1][:70]}")
        for u in sorted(n_u - o_u):
            print(f"  NEWLY-UNSUPPORTED: {u[0]} | {u[1][:70]}")


if __name__ == "__main__":
    main()
