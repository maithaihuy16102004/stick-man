"""Aggregate the V23 gate verdicts of ONE iteration directory into final_qa_status.json.

Fails closed on: missing files, invalid JSON/schema, run_id/iteration mismatch,
video SHA-256 drift (pack vs file on disk vs verdicts), verdicts written before
the artifact pack, reviewer limitations that contradict approval, and any
publication request while human review is not approved.

Usage:
    python tools/aggregate_qa_verdicts.py --run-dir reports/qa_runs/<run_id>/iter_01 [--require-publication]
Exit: 0 = development candidate (or publication approved when required), 2 = not.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_v23_common as C  # noqa: E402
import validate_qa_verdict as V  # noqa: E402

FILES = {
    "technical": "technical_verdict.json",
    "artifact": "artifact_verdict.json",
    "editorial": "editorial_verdict.json",
    "human_review": "human_review.json",
}


def _findings(gate: str, data: dict) -> list[str]:
    """Blocking finding strings: '|'-separated, LAST segment is always the root-cause key."""
    out = []
    if gate == "technical":
        for f in data.get("findings", []):
            if f["severity"] in V.BLOCKING_SEVERITIES:
                out.append(f"technical|{f['id']}|{f['severity']}|{f['file']}:{f['line_or_symbol']}|"
                           f"technical:{f['root_cause_key']}")
        for c in data.get("required_checks", []):
            if c["status"] == "failed":
                out.append(f"technical|check|{c['check']}|failed|technical:check:{c['check']}")
    elif gate == "artifact":
        for f in data.get("findings", []):
            if f["severity"] in V.BLOCKING_SEVERITIES:
                out.append(f"artifact|{f['id']}|{f['severity']}|{f['check']}@{f.get('timecode')}|"
                           f"artifact:{f['root_cause_key']}")
        for c in data.get("checks", []):
            if c["status"] in ("failed", "not_run"):
                out.append(f"artifact|check|{c['check']}|{c['status']}|artifact:check:{c['check']}")
    elif gate == "editorial":
        for b in data.get("hard_blockers", []):
            out.append(f"editorial|blocker|{b['timecode']}|editorial:{b['code']}")
        for o in data.get("timecoded_observations", []):
            if o["severity"] in ("P0", "P1", "P2"):
                key = o.get("root_cause_key") or o["category"]
                out.append(f"editorial|{o['severity']}|{o['category']}@{o['timecode']}|editorial:{key}")
        if data.get("status") == "rejected":
            scores = data.get("scores", {})
            for core_key in C.RUBRIC_CORE:
                if float(scores.get(core_key, 0.0)) < C.EDITORIAL_MIN_CORE:
                    out.append(f"editorial|score|{core_key}={scores.get(core_key)}|editorial:low_core:{core_key}")
            if C.weighted_total(scores) < C.EDITORIAL_MIN_TOTAL and not out:
                weakest = min(C.RUBRIC_WEIGHTS, key=lambda k: float(scores.get(k, 0.0)))
                out.append(f"editorial|score|weighted_total|editorial:low_total:{weakest}")
            for gr in data.get("guardrail_responses", []):
                if gr.get("verdict") == "confirmed_problem":
                    out.append(f"editorial|guardrail|{gr['flag_id']}|editorial:guardrail:{gr['flag_id'].lower()}")
    return out


def aggregate(run_dir: Path, require_publication: bool = False) -> dict:
    run_dir = Path(run_dir).resolve()
    errors: list[str] = []
    blocking: list[str] = []
    statuses = {g: "missing" for g in FILES}
    pack_dir = run_dir / "artifact_pack"
    pack = None
    run_id = iteration = None
    shas: list[str] = []
    try:
        pack = V.Pack(pack_dir)
        run_id, iteration = pack.run_id, pack.iteration
        shas.append(pack.video_sha)
        video_path = Path(pack.manifest["video"]["path"])
        if not video_path.exists():
            errors.append(f"reviewed video no longer exists: {video_path}")
        elif C.sha256_file(video_path) != pack.video_sha:
            errors.append("video on disk changed after the pack was built (SHA-256 drift)")
        errors.extend(pack.integrity_errors())
        for flag in pack.flags:
            if flag["severity"] == "hard":
                blocking.append(f"pack:{flag['id']}:{flag['code']}@{flag['timecode']}")
    except (FileNotFoundError, json.JSONDecodeError, KeyError) as exc:
        errors.append(f"artifact pack unusable: {exc}")

    for gate, filename in FILES.items():
        path = run_dir / filename
        if not path.exists():
            errors.append(f"missing {filename}")
            continue
        result = V.validate_file(path, pack_dir if pack else None, run_id, iteration)
        if result.gate not in (None, gate):
            errors.append(f"{filename} declares gate {result.gate!r}, expected {gate!r}")
            statuses[gate] = "invalid"
            continue
        statuses[gate] = result.effective_status
        if result.errors:
            errors.extend(f"{filename}: {e}" for e in result.errors)
            blocking.append(f"invalid:{gate}")
            continue
        data = C.load_json(path)
        blocking.extend(_findings(gate, data))

    if pack is not None and run_id and iteration is not None:
        is_test_pack = bool(pack.manifest.get("test_mode")) and C.is_test_mode()
        try:
            ledger_file = C.ledger_path_for(run_id, int(iteration), allow_test_override=is_test_pack)
        except ValueError as exc:
            ledger_file = None
            errors.append(str(exc))
        if ledger_file is not None and ledger_file.exists():
            try:
                led = C.load_json(ledger_file)
                if led.get("pack_manifest_sha256") != C.sha256_file(pack.manifest_path):
                    errors.append("out-of-run ledger pack_manifest_sha256 mismatch (pack manifest tampered)")
                if led.get("video_sha256") != pack.video_sha or led.get("pack_nonce") != pack.pack_nonce:
                    errors.append("out-of-run ledger video_sha256/pack_nonce mismatch")
                exec_rec = run_dir / "technical_execution_record.json"
                if led.get("execution_record_sha256") and exec_rec.exists():
                    if led["execution_record_sha256"] != C.sha256_file(exec_rec):
                        errors.append("out-of-run ledger execution_record_sha256 mismatch")
                if led.get("worktree_mutated_by_reviewer"):
                    errors.append("out-of-run ledger reports reviewer mutated worktree")
                    blocking.append("invalid:technical_reviewer_mutation")
            except (OSError, json.JSONDecodeError) as exc:
                errors.append(f"out-of-run ledger unreadable: {exc}")
        elif not is_test_pack:
            errors.append("missing out-of-run QA ledger entry (production runs must execute via run_qa_v23.py)")

    orch = run_dir / "orchestrator_log.json"
    if orch.exists():
        try:
            if C.load_json(orch).get("worktree_mutated_by_reviewer"):
                errors.append("technical reviewer mutated the worktree during review (reviewers must not edit)")
                blocking.append("invalid:technical_reviewer_mutation")
        except json.JSONDecodeError:
            errors.append("orchestrator_log.json is not valid JSON")

    if pack is not None and C.is_test_mode() and not pack.manifest.get("test_mode") and statuses["human_review"] == "approved":
        errors.append("refusing human publication approval on a production pack while VEBAY_QA_TEST_MODE=1")

    machine_ok = all(statuses[g] == "approved" for g in ("technical", "artifact", "editorial"))
    development = machine_ok and statuses["human_review"] in ("pending", "approved") and not errors
    publication = development and statuses["human_review"] == "approved"
    if require_publication and not publication:
        errors.append("publication requested but not every gate (including human review) is approved")
    final = {
        "schema_version": C.SCHEMA_VERSION,
        "run_id": run_id,
        "iteration": iteration,
        "development_candidate": bool(development),
        "publication_approved": bool(publication),
        "technical": statuses["technical"],
        "artifact": statuses["artifact"],
        "editorial": statuses["editorial"],
        "human_review": statuses["human_review"],
        "blocking_findings": sorted(set(blocking)),
        "errors": errors,
        "artifact_sha256": sorted(set(shas)),
        "generated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
    }
    schema_errors = C.validate_schema(final, C.load_schema("final"))
    if schema_errors:
        raise RuntimeError(f"final status violates schema: {schema_errors}")
    return final


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run-dir", required=True, help="iteration directory containing the verdicts and artifact_pack/")
    p.add_argument("--require-publication", action="store_true")
    p.add_argument("--output", help="default: <run-dir>/final_qa_status.json")
    args = p.parse_args(argv)
    final = aggregate(Path(args.run_dir), args.require_publication)
    out = Path(args.output) if args.output else Path(args.run_dir) / "final_qa_status.json"
    C.write_json(out, final)
    print(json.dumps({k: final[k] for k in ("run_id", "iteration", "development_candidate", "publication_approved",
                                            "technical", "artifact", "editorial", "human_review")},
                     ensure_ascii=False))
    for err in final["errors"][:20]:
        print(f"  ERROR {err}")
    ok = final["publication_approved"] if args.require_publication else final["development_candidate"]
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
