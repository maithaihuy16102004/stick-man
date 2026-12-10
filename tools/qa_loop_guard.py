"""Bounded DEV/QA loop controller for V23 (max 4 iterations, stop on repeats).

Verifies contiguous iter_01..iter_NN directories, validates every iteration's
final_qa_status.json against schema, and re-runs aggregate_qa_verdicts on real
iteration packs (never trusts a forged development_candidate=true).

Usage:
    python tools/qa_loop_guard.py --run-root reports/qa_runs/<run_id>
Exit codes:
    0 stop_passed                 development candidate reached
    2 continue                    fix findings, render, start iteration N+1
    3 stop_qa_unavailable         a gate is unavailable/blocked/missing/invalid
    4 stop_repeated_root_cause    same root cause in two consecutive iterations
    5 stop_max_iterations         iteration 4 reached without passing
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aggregate_qa_verdicts as A  # noqa: E402
import qa_v23_common as C  # noqa: E402

EXIT = {"stop_passed": 0, "continue": 2, "stop_qa_unavailable": 3,
        "stop_repeated_root_cause": 4, "stop_max_iterations": 5}


def _normalize_cause_token(token: str) -> str:
    # Strip trailing iteration/round/version counters so renaming bug_round1 -> bug_round2 still matches
    return re.sub(r"(?:[_./:-](?:round|iter|iteration|v|attempt|pass)[_-]?\d+|[_-]\d+)$", "", token)


def root_causes(final: dict) -> set[str]:
    keys = set()
    for item in final.get("blocking_findings", []):
        if "|" in item:
            parts = item.split("|")
            tail = _normalize_cause_token(parts[-1])
            keys.add(tail)
            # Deterministic structural anchor for artifact checks & technical file:symbol
            gate = parts[0]
            if gate == "artifact" and len(parts) >= 4 and "@" in parts[3]:
                chk = parts[3].split("@", 1)[0]
                keys.add(f"artifact:check:{chk}")
            elif gate == "technical" and len(parts) >= 4 and ":" in parts[3]:
                fpath, sym = parts[3].split(":", 1)
                if sym and not sym.isdigit():
                    keys.add(f"technical:sym:{fpath}:{sym}")
        elif item.startswith("pack:"):
            code = item.split(":", 2)[2].split("@", 1)[0]
            keys.add(f"metric:{code}")
        elif item.startswith("invalid:"):
            keys.add(item)
        elif ":check:" in item:
            gate, _, check, _status = item.split(":", 3)
            keys.add(f"{gate}:check:{check}")
        else:
            gate = item.split(":", 1)[0]
            m_tc = re.search(r"@[0-9]{2}:[0-5][0-9]\.[0-9]{3}:(.+)$", item)
            tail = _normalize_cause_token(m_tc.group(1) if m_tc else item.rsplit(":", 1)[-1])
            if re.fullmatch(C.ROOT_CAUSE_PATTERN, tail):
                keys.add(f"{gate}:{tail}")
            else:
                keys.add(item)
    return keys


def iteration_entries(run_root: Path) -> list[tuple[int, Path]]:
    dirs = []
    for p in run_root.iterdir():
        m = re.fullmatch(r"iter_(\d+)", p.name)
        if p.is_dir() and m:
            dirs.append((int(m.group(1)), p))
    return sorted(dirs, key=lambda item: item[0])


def _semantic_status_errors(final: dict, expected_iter: int, d: Path) -> list[str]:
    errs = C.validate_schema(final, C.load_schema("final"))
    if errs:
        return errs[:5]
    if final.get("iteration") != expected_iter:
        return [f"{d.name}: final_qa_status iteration {final.get('iteration')} != {expected_iter}"]
    try:
        rid = C.validate_run_id(final.get("run_id"))
    except ValueError as exc:
        return [f"{d.name}: {exc}"]
    if rid.casefold() != d.parent.name.casefold():
        return [f"{d.name}: final_qa_status run_id {rid!r} != run_root {d.parent.name!r}"]
    gates_ok = all(final.get(g) == "approved" for g in ("technical", "artifact", "editorial"))
    human_ok = final.get("human_review") in ("pending", "approved")
    if final.get("publication_approved"):
        if not (final.get("development_candidate") and gates_ok and final.get("human_review") == "approved"
                and not final.get("errors") and final.get("artifact_sha256")):
            return [f"{d.name}: forged publication_approved=true contradicts human_review/gates/errors"]
    if final.get("development_candidate"):
        if not (gates_ok and human_ok and not final.get("errors") and final.get("artifact_sha256")):
            return [f"{d.name}: forged development_candidate=true contradicts gate statuses/errors"]
        if not (d / "artifact_pack" / "manifest.json").exists():
            return [f"{d.name}: development_candidate=true without a verifiable artifact_pack"]
        recomputed = A.aggregate(d)
        if not recomputed.get("development_candidate"):
            return [f"{d.name}: re-aggregation rejected development_candidate ({recomputed.get('errors')[:2]})"]
        if final.get("publication_approved") and not recomputed.get("publication_approved"):
            return [f"{d.name}: re-aggregation rejected publication_approved ({recomputed.get('errors')[:2]})"]
    elif (d / "artifact_pack" / "manifest.json").exists():
        recomputed = A.aggregate(d)
        # Never allow hiding blocking findings in final_qa_status.json when a pack is present
        final["blocking_findings"] = sorted(set(final.get("blocking_findings", [])) | set(recomputed["blocking_findings"]))
        for g in ("technical", "artifact", "editorial", "human_review"):
            final[g] = recomputed[g]
    elif not C.is_test_mode():
        return [f"{d.name}: production iteration missing artifact_pack/manifest.json"]
    return []


def decide(run_root: Path) -> dict:
    entries = iteration_entries(run_root)
    if not entries:
        return {"run_root": str(run_root), "decision": "stop_qa_unavailable",
                "reason": "no iteration directories", "iterations": 0, "next_iteration": None, "history": []}
    nums = [num for num, _ in entries]
    expected_nums = list(range(1, len(nums) + 1))
    if any(num < 1 for num in nums):
        return {"run_root": str(run_root), "decision": "stop_qa_unavailable",
                "reason": f"invalid iteration numbers: {nums}", "iterations": len(nums),
                "next_iteration": None, "history": []}
    if nums != expected_nums:
        return {"run_root": str(run_root), "decision": "stop_qa_unavailable",
                "reason": f"non-contiguous iteration sequence {nums}; expected {expected_nums}",
                "iterations": len(nums), "next_iteration": None, "history": []}

    history = []
    prior_errors: list[str] = []
    seen_run_ids: set[str] = set()
    for num, d in entries:
        status_file = d / "final_qa_status.json"
        if not status_file.exists():
            prior_errors.append(f"{d.name} missing final_qa_status.json")
            history.append({"dir": d.name, "iteration": num, "invalid": "missing final_qa_status.json", "root_causes": []})
            continue
        try:
            final = C.load_json(status_file)
        except json.JSONDecodeError as exc:
            prior_errors.append(f"{d.name} corrupt JSON: {exc}")
            history.append({"dir": d.name, "iteration": num, "invalid": str(exc), "root_causes": []})
            continue
        sem_errs = _semantic_status_errors(final, num, d)
        if sem_errs:
            prior_errors.extend(sem_errs)
            history.append({"dir": d.name, "iteration": num, "invalid": "; ".join(sem_errs), "root_causes": []})
            continue
        if final.get("run_id"):
            seen_run_ids.add(final["run_id"])
        history.append({
            "dir": d.name, "iteration": final.get("iteration"),
            "development_candidate": final.get("development_candidate"),
            "gates": {g: final.get(g) for g in ("technical", "artifact", "editorial", "human_review")},
            "root_causes": sorted(root_causes(final)),
        })

    if len(seen_run_ids) > 1:
        prior_errors.append(f"mixed run_ids across iterations: {sorted(seen_run_ids)}")

    n = len(history)
    latest = history[-1]
    if prior_errors:
        decision, reason = "stop_qa_unavailable", "; ".join(prior_errors[:3])
    elif n > C.MAX_ITERATIONS:
        decision, reason = "stop_max_iterations", f"exceeded max iterations ({n} > {C.MAX_ITERATIONS})"
    elif latest.get("development_candidate"):
        decision, reason = "stop_passed", "development candidate reached (human review still required to publish)"
    elif any(v in ("unavailable", "blocked", "missing", "invalid") for k, v in latest["gates"].items()
             if k != "human_review") or latest["gates"].get("human_review") in ("missing", "invalid"):
        decision, reason = "stop_qa_unavailable", f"gate states {latest['gates']}"
    else:
        repeated = []
        if n >= 2:
            repeated = sorted(set(latest["root_causes"]) & set(history[-2]["root_causes"]))
        if repeated:
            decision, reason = "stop_repeated_root_cause", f"repeated root causes: {repeated}"
        elif not latest["root_causes"]:
            decision, reason = "stop_qa_unavailable", "rejected iteration recorded zero blocking root causes"
        elif n >= C.MAX_ITERATIONS:
            decision, reason = "stop_max_iterations", f"{n} iterations without passing"
        else:
            decision, reason = "continue", f"fix {len(latest['root_causes'])} root cause(s) then run iter_{n + 1:02d}"
    return {"run_root": str(run_root), "decision": decision, "reason": reason, "iterations": n,
            "next_iteration": n + 1 if decision == "continue" else None, "history": history,
            "updated_at": _dt.datetime.now(_dt.timezone.utc).isoformat()}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run-root", required=True)
    args = p.parse_args(argv)
    run_root = Path(args.run_root).resolve()
    if not run_root.is_dir():
        print(json.dumps({"decision": "stop_qa_unavailable", "reason": f"missing {run_root}"}))
        return EXIT["stop_qa_unavailable"]
    state = decide(run_root)
    C.write_json(run_root / "loop_state.json", state)
    print(json.dumps({k: state[k] for k in ("decision", "reason", "iterations", "next_iteration")}, ensure_ascii=False))
    return EXIT[state["decision"]]


if __name__ == "__main__":
    raise SystemExit(main())
