"""Validate a V23 QA verdict JSON against its schema AND its semantic approval rules.

Never parses free-text logs. A verdict is only trusted when:
  * it matches the gate schema and carries the pack's per-build pack_nonce;
  * the pack itself passes full structural, file-inventory, and canary-sheet checks;
  * run_id / iteration / video SHA-256 match the artifact pack manifest;
  * vision reviewers proved they saw every required sheet (salted 8-char canaries);
  * every cited frame exists in the pack and matches the frame's decoded PTS;
  * automated artifact checks are re-derived from the pack (never trusted blindly);
  * human approvals carry a valid console HMAC attestation from outside the repo;
  * an "approved" status satisfies every gate rule (fail closed otherwise).

Usage:
    python tools/validate_qa_verdict.py <verdict.json> [--pack DIR] [--json]
Exit codes: 0 = verdict valid (status may be approved/rejected/...), 1 = invalid.
"""
from __future__ import annotations

import argparse
import difflib
import hmac
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_v23_common as C  # noqa: E402

BLOCKING_SEVERITIES = ("P0", "P1", "P2")
ALWAYS_RUN_ARTIFACT_CHECKS = (
    "blank_frames",
    "audio_clipping",
    "audio_channels",
    "vo_presence",
    "duration_sync",
) + C.ARTIFACT_VISUAL_CHECKS


@dataclass
class Result:
    path: str | None
    gate: str | None
    claimed_status: str | None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    details: dict = field(default_factory=dict)

    @property
    def valid(self) -> bool:
        return not self.errors

    @property
    def effective_status(self) -> str:
        if self.errors:
            return "invalid"
        return self.claimed_status or "invalid"

    def as_dict(self) -> dict:
        return {"path": self.path, "gate": self.gate, "claimed_status": self.claimed_status,
                "effective_status": self.effective_status, "valid": self.valid,
                "errors": self.errors, "warnings": self.warnings, "details": self.details}


# ------------------------------------------------------------------- pack
class Pack:
    def __init__(self, pack_dir: Path):
        self.dir = Path(pack_dir).resolve()
        manifest_path = self.dir / "manifest.json"
        if not manifest_path.exists():
            raise FileNotFoundError(f"pack manifest missing: {manifest_path}")
        self.manifest_path = manifest_path
        self.manifest = C.load_json(manifest_path)
        scene_path = self.dir / "scene_metrics.json"
        if not scene_path.exists():
            raise FileNotFoundError(f"scene_metrics.json missing: {scene_path}")
        self.scene = C.load_json(scene_path)
        self.frames = {f["path"]: f for f in self.scene.get("frames", []) if isinstance(f, dict) and "path" in f}
        self.flags = self.scene.get("guardrail_flags", [])
        self.events = C.load_json(self.dir / "visual_events.json") if (self.dir / "visual_events.json").exists() else {}

    @property
    def run_id(self) -> str:
        return self.manifest.get("run_id")

    @property
    def iteration(self) -> int:
        return self.manifest.get("iteration")

    @property
    def pack_nonce(self) -> str:
        return self.manifest.get("pack_nonce")

    @property
    def video_sha(self) -> str:
        return self.manifest.get("video", {}).get("sha256")

    @property
    def mtime(self) -> float:
        return self.manifest_path.stat().st_mtime

    def integrity_errors(self) -> list[str]:
        errors: list[str] = []
        if not re.fullmatch(C.NONCE_PATTERN, str(self.pack_nonce or "")):
            errors.append("pack manifest missing valid pack_nonce")
        if not re.fullmatch(C.SHA_PATTERN, str(self.video_sha or "")):
            errors.append("pack manifest missing valid video.sha256")
        base_req = {"contact_sheet.jpg", "waveform.png", "spectrogram.png",
                    "scene_metrics.json", "audio_metrics.json", "subtitle_timeline.json", "visual_events.json"}
        declared_req = set(self.manifest.get("required_files") or [])
        if not base_req.issubset(declared_req):
            errors.append(f"pack manifest required_files missing core entries: {sorted(base_req - declared_req)}")
        for relpath in sorted(base_req | declared_req):
            if not (self.dir / relpath).exists():
                errors.append(f"pack incomplete: missing {relpath}")

        # Full disk inventory vs file_sha256 (defeats selective deletion/injection)
        disk_files: dict[str, Path] = {}
        for p in sorted(self.dir.rglob("*")):
            if p.is_file() and "_tmp" not in p.parts and p.name != "manifest.json":
                disk_files[p.resolve().relative_to(self.dir).as_posix()] = p
        recorded_hashes = self.manifest.get("file_sha256")
        if not isinstance(recorded_hashes, dict):
            errors.append("pack manifest file_sha256 is missing or invalid")
            recorded_hashes = {}
        unlisted = sorted(set(disk_files) - set(recorded_hashes))
        missing = sorted(set(recorded_hashes) - set(disk_files))
        if unlisted:
            errors.append(f"pack has unrecorded files on disk: {unlisted[:5]}")
        if missing:
            errors.append(f"pack file missing: {missing[:5]}")
        for relpath, digest in recorded_hashes.items():
            if relpath in disk_files and C.sha256_file(disk_files[relpath]) != digest:
                errors.append(f"pack file modified after build: {relpath}")

        # Structural verification of frames, canary sheets, and hard_flag_codes
        full_frames = [k for k in disk_files if k.startswith("frames/") and k.endswith(".jpg")]
        hook_frames = [k for k in disk_files if k.startswith("hook_frames/") and k.endswith(".jpg")]
        pages = sorted(k for k in disk_files if k.startswith("contact_pages/") and k.endswith(".jpg"))
        safe_pages = sorted(k for k in disk_files if k.startswith("safezone_pages/") and k.endswith(".jpg"))
        if not full_frames or not pages or not safe_pages:
            errors.append("pack missing extracted frames, contact_pages, or safezone_pages")
        expected_ed = ["contact_sheet.jpg"] + (["hook_contact_sheet.jpg"] if hook_frames else []) + pages
        req_canaries = self.manifest.get("required_canaries") or {}
        if req_canaries.get("editorial") != expected_ed:
            errors.append("pack manifest required_canaries.editorial does not match sheets on disk")
        if req_canaries.get("artifact_visual") != safe_pages:
            errors.append("pack manifest required_canaries.artifact_visual does not match safezone sheets on disk")
        if self.manifest.get("baseline"):
            ab_sheets = sorted(k for k in disk_files if k.startswith("blind_ab/") and k.endswith("contact_sheet.jpg"))
            if len(ab_sheets) < 2 or req_canaries.get("blind_ab") != ab_sheets:
                errors.append("pack manifest required_canaries.blind_ab does not match blind_ab sheets on disk")
        canary_hashes = self.manifest.get("canary_hashes") or {}
        needed_sheets = set(expected_ed) | set(safe_pages) | set(req_canaries.get("blind_ab") or [])
        for sh in sorted(needed_sheets):
            if not re.fullmatch(C.SHA_PATTERN, str(canary_hashes.get(sh) or "")):
                errors.append(f"pack manifest missing valid canary hash for {sh}")
        if len({canary_hashes.get(sh) for sh in needed_sheets if sh in canary_hashes}) < len(needed_sheets):
            errors.append("pack manifest canary hashes are not distinct across sheets")
        expected_hard = sorted({f["code"] for f in self.flags if isinstance(f, dict) and f.get("severity") == "hard"})
        if self.manifest.get("hard_flag_codes") != expected_hard:
            errors.append("pack manifest hard_flag_codes does not match scene_metrics.guardrail_flags")
        if self.manifest.get("test_mode") and not C.is_test_mode():
            errors.append("pack was built with deterministic test-mode seed; rejected outside VEBAY_QA_TEST_MODE=1")
        if self.run_id and self.iteration is not None:
            try:
                led_path = C.ledger_path_for(self.run_id, int(self.iteration),
                                             allow_test_override=bool(self.manifest.get("test_mode")))
                if led_path.exists():
                    led = C.load_json(led_path)
                    if led.get("pack_manifest_sha256") != C.sha256_file(self.manifest_path):
                        errors.append("pack manifest.json does not match out-of-run ledger SHA-256")
            except (ValueError, OSError, json.JSONDecodeError) as exc:
                errors.append(f"ledger verification failed: {exc}")
        orch = self.dir.parent / "orchestrator_log.json"
        if orch.exists():
            try:
                orch_data = C.load_json(orch)
                pinned = orch_data.get("pack_manifest_sha256")
                if pinned and C.sha256_file(self.manifest_path) != pinned:
                    errors.append("pack manifest.json was modified after orchestrator recorded its SHA-256")
            except json.JSONDecodeError:
                errors.append("orchestrator_log.json is corrupt")
        return errors

    def resolve_frame(self, frame_path: str) -> dict | None:
        if not frame_path:
            return None
        candidate = Path(frame_path)
        if candidate.is_absolute():
            if not C.is_within(candidate, self.dir):
                return None
            key = Path(os.path.realpath(candidate)).relative_to(Path(os.path.realpath(self.dir))).as_posix()
        else:
            key = candidate.as_posix().lstrip("./")
            if key.startswith("artifact_pack/"):
                key = key[len("artifact_pack/"):]
        frame = self.frames.get(key)
        if frame and (self.dir / key).exists():
            return frame
        return None

    def frame_tolerance(self, _frame: dict | None = None) -> float:
        fps = float(self.manifest.get("video", {}).get("fps") or 30.0)
        return max(1.5 / max(fps, 1.0), 0.06)


def find_pack_for(verdict_path: Path | None) -> Path | None:
    if verdict_path is None:
        return None
    candidate = verdict_path.resolve().parent / "artifact_pack"
    return candidate if (candidate / "manifest.json").exists() else None


# ------------------------------------------------------------ rule helpers
def _check_header(data: dict, pack: Pack | None, result: Result,
                  expected_run_id: str | None, expected_iteration: int | None) -> None:
    run_id = expected_run_id or (pack.run_id if pack else None)
    iteration = expected_iteration or (pack.iteration if pack else None)
    if run_id and data.get("run_id") != run_id:
        result.errors.append(f"run_id mismatch: verdict {data.get('run_id')!r} != expected {run_id!r}")
    if iteration and data.get("iteration") != iteration:
        result.errors.append(f"iteration mismatch: verdict {data.get('iteration')!r} != expected {iteration!r}")
    if pack and data.get("gate") != "human_review" and data.get("pack_nonce") != pack.pack_nonce:
        result.errors.append("pack_nonce mismatch: verdict was not generated against this exact pack build")


def _check_freshness(path: Path | None, pack: Pack | None, result: Result) -> None:
    if path is None or pack is None:
        return
    if path.stat().st_mtime + 0.05 < pack.mtime:
        result.errors.append("verdict file is older than the artifact pack (written before the artifact existed)")


def _reject_duplicates(values: list[str], label: str, result: Result) -> None:
    seen: set[str] = set()
    dups: list[str] = []
    for v in values:
        if v in seen and v not in dups:
            dups.append(v)
        seen.add(v)
    if dups:
        result.errors.append(f"duplicate {label} entries: {dups}")


def _check_canaries(data: dict, pack: Pack, gate_key: str, result: Result) -> None:
    required = pack.manifest.get("required_canaries", {}).get(gate_key, [])
    hashes = pack.manifest.get("canary_hashes", {})
    salt = str(pack.manifest.get("canary_salt") or "")
    raw_sheets = [str(item.get("sheet", "")).replace("\\", "/").split("artifact_pack/")[-1]
                  for item in data.get("vision_canaries", [])]
    _reject_duplicates(raw_sheets, "vision_canaries.sheet", result)
    reported = {sh: item.get("code", "") for sh, item in zip(raw_sheets, data.get("vision_canaries", []))}
    missing, wrong = [], []
    for sheet in required:
        if sheet not in reported:
            missing.append(sheet)
        elif C.canary_hash(reported[sheet], salt) != hashes.get(sheet):
            wrong.append(sheet)
    if missing:
        result.errors.append(f"vision proof missing for sheets: {missing}")
    if wrong:
        result.errors.append(f"vision proof wrong (canary code does not match pixels) for sheets: {wrong}")
    result.details["canaries_verified"] = len(required) - len(missing) - len(wrong)
    result.details["canaries_required"] = len(required)
    if "images_reviewed" in data:
        rev_list = [str(p).replace("\\", "/").split("artifact_pack/")[-1] for p in data.get("images_reviewed", [])]
        _reject_duplicates(rev_list, "images_reviewed", result)
        not_listed = [s for s in required if s not in set(rev_list)]
        if not_listed:
            result.errors.append(f"images_reviewed does not include required sheets: {not_listed}")


def _check_frame_refs(items: list[dict], pack: Pack, result: Result, label: str) -> None:
    for k, item in enumerate(items):
        frame = pack.resolve_frame(item.get("frame_path", ""))
        if frame is None:
            result.errors.append(f"{label}[{k}]: frame_path {item.get('frame_path')!r} is not a frame of this pack")
            continue
        try:
            t = C.parse_timecode(item.get("timecode", ""))
        except ValueError as exc:
            result.errors.append(f"{label}[{k}]: {exc}")
            continue
        if abs(t - frame["t"]) > pack.frame_tolerance(frame):
            result.errors.append(
                f"{label}[{k}]: timecode {item.get('timecode')} does not match frame at {frame['timecode']}")


def _limitations(data: dict, result: Result, status: str) -> None:
    blocking = C.blocking_limitations(data.get("reviewer_limitations", []))
    if status == "approved" and blocking:
        result.errors.append(f"approval contradicts blocking reviewer limitations: {blocking}")


# -------------------------------------------------------------- gate rules
def _technical(data: dict, pack: Pack | None, result: Result, verdict_path: Path | None) -> None:
    status = data["status"]
    if pack and pack.video_sha not in data.get("reviewed_artifact_sha256", []):
        result.errors.append("reviewed_artifact_sha256 does not include the pack video SHA-256")
    _reject_duplicates([c["check"] for c in data.get("required_checks", [])], "required_checks", result)
    _reject_duplicates([f["id"] for f in data.get("findings", [])], "findings.id", result)
    checks: dict[str, list[dict]] = {}
    for item in data.get("required_checks", []):
        checks.setdefault(item["check"], []).append(item)
    findings = data.get("findings", [])
    blocking = [f for f in findings if f["severity"] in BLOCKING_SEVERITIES]
    if verdict_path is not None:
        run_dir = verdict_path.resolve().parent
        exec_rec_path = run_dir / "technical_execution_record.json"
        if exec_rec_path.exists():
            rec = C.load_json(exec_rec_path)
            if rec.get("pack_nonce") != (pack.pack_nonce if pack else data.get("pack_nonce")):
                result.errors.append("technical_execution_record.json pack_nonce mismatch")
            if rec.get("run_id") != data.get("run_id") or rec.get("iteration") != data.get("iteration"):
                result.errors.append("technical_execution_record.json run_id/iteration mismatch")
            if status == "approved":
                if rec.get("tests_failed", 0) != 0 or rec.get("tests_passed", 0) <= 0:
                    result.errors.append("approved contradicts technical_execution_record test counts")
                if rec.get("failed_checks"):
                    result.errors.append(f"approved contradicts failed attested checks: {rec['failed_checks']}")
                if rec.get("worktree_mutated"):
                    result.errors.append("approved contradicts technical_execution_record worktree_mutated=true")
                rec_cmds = rec.get("commands") or []
                if not rec_cmds or any(c.get("exit_code") != 0 for c in rec_cmds):
                    result.errors.append("approved requires technical_execution_record commands with zero exit codes")
                if pack is not None and pack.run_id and pack.iteration is not None:
                    led_p = C.ledger_path_for(pack.run_id, int(pack.iteration),
                                              allow_test_override=bool(pack.manifest.get("test_mode")))
                    if led_p.exists():
                        led_data = C.load_json(led_p)
                        exp_rec_sha = led_data.get("execution_record_sha256")
                        if exp_rec_sha and exp_rec_sha != C.sha256_file(exec_rec_path):
                            result.errors.append("technical_execution_record.json SHA-256 does not match ledger")
        elif status == "approved":
            result.errors.append("technical approval requires technical_execution_record.json attestation")
    if status == "approved":
        tests = data["tests"]
        if tests["failed"] != 0:
            result.errors.append(f"approved with {tests['failed']} failing tests")
        if tests["passed"] <= 0:
            result.errors.append("approved without any passing test evidence")
        if not data.get("commands_run") or any(c["exit_code"] != 0 for c in data.get("commands_run", [])):
            result.errors.append("approved requires non-empty commands_run with zero exit codes")
        if blocking:
            result.errors.append(f"approved with open P0/P1/P2 findings: {[f['id'] for f in blocking]}")
        for check in C.TECHNICAL_CHECKS:
            entries = checks.get(check, [])
            if len(entries) != 1:
                result.errors.append(f"required check {check!r} must appear exactly once (found {len(entries)})")
                continue
            st = entries[0]["status"]
            if st in ("failed", "not_run"):
                result.errors.append(f"approved but required check {check!r} is {st}")
            if check in C.TECHNICAL_MANDATORY_RUN and st != "passed":
                result.errors.append(f"approved but mandatory check {check!r} was not actually run ({st})")
    elif status == "rejected":
        failed_checks = [c for c, e in checks.items() if any(x["status"] == "failed" for x in e)]
        if not blocking and not failed_checks and data["tests"]["failed"] == 0:
            result.errors.append("rejected verdict must cite a P0-P2 finding, a failed check or a failing test")
    _limitations(data, result, status)


def _artifact_visual(data: dict, pack: Pack | None, result: Result) -> None:
    status = data["status"]
    if pack is None:
        result.errors.append("artifact_visual verdict needs the artifact pack to verify")
        return
    if data.get("video_sha256") != pack.video_sha:
        result.errors.append("video_sha256 does not match the pack video")
    _reject_duplicates([c["check"] for c in data.get("checks", [])], "checks.check", result)
    _reject_duplicates([f["id"] for f in data.get("findings", [])], "findings.id", result)
    if status in ("approved", "rejected"):
        _check_canaries(data, pack, "artifact_visual", result)
        _check_frame_refs(data.get("findings", []), pack, result, "findings")
    grouped: dict[str, list[dict]] = {}
    for c in data.get("checks", []):
        grouped.setdefault(c["check"], []).append(c)
    for check in C.ARTIFACT_VISUAL_CHECKS:
        if len(grouped.get(check, [])) != 1:
            result.errors.append(f"visual check {check!r} must appear exactly once")
    blocking = [f for f in data.get("findings", []) if f["severity"] in BLOCKING_SEVERITIES]
    if status == "approved":
        for check in C.ARTIFACT_VISUAL_CHECKS:
            entries = grouped.get(check, [])
            if not entries or entries[0]["status"] != "passed":
                result.errors.append(f"approved but visual check {check!r} is not passed")
        if blocking:
            result.errors.append(f"approved with open P0/P1/P2 findings: {[f['id'] for f in blocking]}")
    if status == "rejected" and not blocking and not any(
            e[0]["status"] == "failed" for e in grouped.values() if e):
        result.errors.append("rejected verdict must cite a P0-P2 finding or a failed check")
    _limitations(data, result, status)


def _recompute_automated_artifact(pack: Pack) -> tuple[dict[str, str], list[dict]]:
    import artifact_qa_gate as AG

    b = AG.Builder(pack)
    ep_raw = (pack.manifest.get("inputs") or {}).get("episode_dir")
    ep_dir = Path(ep_raw) if ep_raw else None
    is_test_pack = bool(pack.manifest.get("test_mode")) and C.is_test_mode()
    no_ep_reason = "test fixture" if (is_test_pack and ep_dir is None) else None
    expect_mono = bool((pack.manifest.get("audio") or {}).get("expect_mono"))
    AG.automated(b, ep_dir, no_ep_reason, expect_mono=expect_mono)
    return {k: v["status"] for k, v in b.checks.items()}, b.findings


def _artifact(data: dict, pack: Pack | None, result: Result, verdict_path: Path | None) -> None:
    status = data["status"]
    if pack is None:
        result.errors.append("artifact verdict needs the artifact pack to verify")
        return
    if data.get("video_sha256") != pack.video_sha or pack.video_sha not in data.get("reviewed_artifact_sha256", []):
        result.errors.append("video_sha256 / reviewed_artifact_sha256 do not match the pack video")
    _reject_duplicates([c["check"] for c in data.get("checks", [])], "checks.check", result)
    _reject_duplicates([f["id"] for f in data.get("findings", [])], "findings.id", result)
    checks: dict[str, list[dict]] = {}
    for item in data.get("checks", []):
        checks.setdefault(item["check"], []).append(item)
    for check in C.ARTIFACT_CHECKS:
        if len(checks.get(check, [])) != 1:
            result.errors.append(f"artifact check {check!r} must appear exactly once")
    visual_findings = [f for f in data.get("findings", []) if f.get("frame_path")]
    _check_frame_refs(visual_findings, pack, result, "findings")
    blocking = [f for f in data.get("findings", []) if f["severity"] in BLOCKING_SEVERITIES]
    recomputed, recomputed_findings = _recompute_automated_artifact(pack)
    if status == "approved":
        bad = [c for c, e in checks.items() if e and e[0]["status"] in ("failed", "not_run")]
        if bad:
            result.errors.append(f"approved with failed/not-run artifact checks: {bad}")
        na_illegal = [c for c in ALWAYS_RUN_ARTIFACT_CHECKS
                      if checks.get(c, [{}])[0].get("status") == "not_applicable"]
        if na_illegal:
            result.errors.append(f"approved with illegal not_applicable on mandatory checks: {na_illegal}")
        if not (bool(pack.manifest.get("test_mode")) and C.is_test_mode()):
            for ep_check in ("provenance", "reproducibility_manifest"):
                if checks.get(ep_check, [{}])[0].get("status") != "passed":
                    result.errors.append(f"production approval requires {ep_check}=='passed'")
        if blocking:
            result.errors.append(f"approved with open P0/P1/P2 findings: {[f['id'] for f in blocking]}")
        # Cross-verify automated checks directly from the pack (defeats forged artifact_verdict.json)
        auto_bad = [k for k, st in recomputed.items() if st in ("failed", "not_run")]
        if auto_bad:
            result.errors.append(f"approved contradicts pack automated artifact ground truth (failed/not_run: {auto_bad})")
        auto_p0_p2 = [f["check"] for f in recomputed_findings if f["severity"] in BLOCKING_SEVERITIES]
        if auto_p0_p2:
            result.errors.append(f"approved despite blocking automated artifact findings on pack: {auto_p0_p2}")
        hard_blank = [b for b in pack.events.get("blank_runs", []) if not b.get("likely_intentional")]
        if hard_blank:
            result.errors.append(f"approved although the pack shows {len(hard_blank)} unintended blank-frame run(s)")
        if verdict_path is not None:
            vis_path = verdict_path.resolve().parent / "artifact_visual_review.json"
            if not vis_path.exists():
                result.errors.append("artifact approval requires sibling artifact_visual_review.json with vision proof")
            else:
                vis_res = validate_file(vis_path, pack.dir)
                if vis_res.effective_status != "approved":
                    result.errors.append(
                        f"artifact approval contradicts artifact_visual_review ({vis_res.effective_status}: "
                        f"{vis_res.errors[:2]})")
    _limitations(data, result, status)


def _scores_total_check(scores: dict, result: Result, label: str) -> float:
    computed = C.weighted_total(scores)
    if abs(float(scores.get("weighted_total", -1)) - computed) > C.WEIGHTED_TOTAL_TOLERANCE:
        result.errors.append(f"{label}: weighted_total {scores.get('weighted_total')} != computed {computed}")
    return computed


def evaluate_blind_ab(blind: dict, sealed: dict) -> dict:
    identity = sealed.get("identity", {})
    cand = next((k for k, v in identity.items() if v == "candidate"), None)
    base = next((k for k, v in identity.items() if v == "baseline"), None)
    if not cand or not base:
        return {"ok": False, "reason": "sealed identity map incomplete"}
    cs, bs = blind[f"scores_{cand}"], blind[f"scores_{base}"]
    wins = [k for k in C.RUBRIC_WEIGHTS if cs[k] > bs[k]]
    regress = [k for k in C.AB_NO_REGRESSION if cs[k] < bs[k]]
    cand_total = C.weighted_total(cs)
    base_total = C.weighted_total(bs)
    pref_role = identity.get(blind.get("preferred"), "tie")
    ok = len(wins) >= C.AB_MIN_CATEGORY_WINS and not regress and pref_role == "candidate" and cand_total > base_total
    return {"ok": ok, "candidate_letter": cand, "candidate_wins": wins, "win_count": len(wins),
            "regressions_in_protected": regress, "preferred": blind.get("preferred"),
            "preferred_role": pref_role,
            "candidate_total": cand_total, "baseline_total": base_total}


def _editorial(data: dict, pack: Pack | None, result: Result, verdict_path: Path | None) -> None:
    status = data["status"]
    if pack is None:
        result.errors.append("editorial verdict needs the artifact pack to verify")
        return
    if data.get("video_sha256") != pack.video_sha:
        result.errors.append("video_sha256 does not match the pack video")
    observations = data.get("timecoded_observations", [])
    _reject_duplicates([g["flag_id"] for g in data.get("guardrail_responses", [])], "guardrail_responses.flag_id", result)
    if status in ("approved", "rejected"):
        _check_canaries(data, pack, "editorial", result)
        _check_frame_refs(observations, pack, result, "timecoded_observations")
        _check_frame_refs(data.get("hard_blockers", []), pack, result, "hard_blockers")
    scores = data["scores"]
    computed = _scores_total_check(scores, result, "scores")
    result.details["computed_weighted_total"] = computed
    flag_ids = {f["id"]: f for f in pack.flags}
    responses = {}
    for item in data.get("guardrail_responses", []):
        if item["flag_id"] not in flag_ids:
            result.errors.append(f"guardrail response for unknown flag {item['flag_id']}")
        responses[item["flag_id"]] = item
    if status == "rejected" and not (data.get("hard_blockers") or any(
            o["severity"] in ("P0", "P1", "P2") for o in observations) or computed < C.EDITORIAL_MIN_TOTAL):
        result.errors.append("rejected verdict must cite a blocker, a P0-P2 observation or a sub-threshold score")
    if status != "approved":
        _limitations(data, result, status)
        return
    if computed < C.EDITORIAL_MIN_TOTAL:
        result.errors.append(f"approved with weighted total {computed} < {C.EDITORIAL_MIN_TOTAL}")
    for key in C.RUBRIC_CORE:
        if float(scores[key]) < C.EDITORIAL_MIN_CORE:
            result.errors.append(f"approved with core score {key}={scores[key]} < {C.EDITORIAL_MIN_CORE}")
    if data.get("hard_blockers"):
        result.errors.append("approved while listing hard blockers")
    serious = [o for o in observations if o["severity"] in ("P0", "P1")]
    if serious:
        result.errors.append(f"approved with {len(serious)} open P0/P1 observation(s)")
    if len(observations) < C.EDITORIAL_MIN_OBSERVATIONS:
        result.errors.append(f"approval needs >= {C.EDITORIAL_MIN_OBSERVATIONS} timecoded observations")
    if not any(o["severity"] == "positive" for o in observations) or \
            not any(o["severity"] != "positive" for o in observations):
        result.errors.append("approval needs both positive and critical timecoded observations")

    # Anti-rubber-stamp checks: >= 5 distinct decoded frame_index, non-templated texts, category & temporal breadth
    resolved_frame_indices = {
        (pack.resolve_frame(o.get("frame_path", "")) or {}).get("frame_index")
        for o in observations if pack.resolve_frame(o.get("frame_path", "")) is not None
    }
    resolved_frame_indices.discard(None)
    if len(resolved_frame_indices) < C.EDITORIAL_MIN_OBSERVATIONS:
        result.errors.append(
            f"rubber-stamp rejected: approval requires >= {C.EDITORIAL_MIN_OBSERVATIONS} distinct decoded frames "
            f"(got {len(resolved_frame_indices)})")
    obs_texts = [re.sub(r"\s+", " ", (o.get("observation") or "").strip().lower()) for o in observations]
    if any(len(txt) < 25 for txt in obs_texts):
        result.errors.append("rubber-stamp rejected: every observation on an approved verdict must be >= 25 chars")
    if len(set(obs_texts)) < len(obs_texts):
        result.errors.append("rubber-stamp rejected: duplicate boilerplate observation text")
    for idx_a in range(len(obs_texts)):
        for idx_b in range(idx_a + 1, len(obs_texts)):
            if difflib.SequenceMatcher(None, obs_texts[idx_a], obs_texts[idx_b]).ratio() >= 0.78:
                result.errors.append("rubber-stamp rejected: near-duplicate templated observation texts")
                break
    rubric_cats = {o["category"] for o in observations if o["category"] in C.RUBRIC_WEIGHTS}
    if len(rubric_cats) < 4 or "hook" not in rubric_cats:
        result.errors.append(
            f"rubber-stamp rejected: observations must span >= 4 rubric categories including 'hook' (got {sorted(rubric_cats)})")
    vid_dur = float(pack.manifest.get("video", {}).get("duration_s") or 0.0)
    hook_dur = float(pack.manifest.get("params", {}).get("hook_duration") or 3.0)
    if vid_dur >= hook_dur + 1.0:
        obs_times = []
        for o in observations:
            try:
                obs_times.append(C.parse_timecode(o["timecode"]))
            except ValueError:
                pass
        if obs_times and (not any(t <= hook_dur for t in obs_times) or not any(t > hook_dur for t in obs_times)):
            result.errors.append("rubber-stamp rejected: observations must cover both hook and post-hook body")

    hard_flags = [f for f in pack.flags if f["severity"] == "hard"]
    if hard_flags:
        result.errors.append("approved although the pack has hard guardrail flags: "
                             + ", ".join(f"{f['id']}:{f['code']}@{f['timecode']}" for f in hard_flags))
    for flag in pack.flags:
        if flag["severity"] != "soft":
            continue
        resp = responses.get(flag["id"])
        if resp is None:
            result.errors.append(f"approved without responding to guardrail flag {flag['id']} ({flag['code']})")
        elif resp["verdict"] == "confirmed_problem":
            result.errors.append(f"approved although reviewer confirmed guardrail problem {flag['id']} ({flag['code']})")
        elif len((resp.get("rationale") or "").strip()) < 25:
            result.errors.append(
                f"rubber-stamp rejected: guardrail {flag['id']} acceptable_with_reason rationale must be >= 25 chars")
    if pack.manifest.get("baseline"):
        run_dir = pack.dir.parent
        sealed_path = run_dir / pack.manifest["baseline"]["sealed_identity_file"]
        blind_path = (verdict_path.parent if verdict_path else run_dir) / "blind_ab_verdict.json"
        if not sealed_path.exists() or C.sha256_file(sealed_path) != pack.manifest["baseline"]["sealed_identity_sha256"]:
            result.errors.append("baseline A/B required but sealed identity map is missing or was modified")
        elif not blind_path.exists():
            result.errors.append("baseline A/B required but blind_ab_verdict.json is missing")
        else:
            blind_result = validate_file(blind_path, pack.dir)
            if blind_result.effective_status != "completed":
                result.errors.append(f"blind A/B verdict not usable: {blind_result.errors[:3]}")
            else:
                sealed_data = C.load_json(sealed_path)
                if sealed_data.get("pack_nonce") != pack.pack_nonce:
                    result.errors.append("sealed identity map pack_nonce mismatch")
                ab = evaluate_blind_ab(C.load_json(blind_path), sealed_data)
                result.details["blind_ab"] = ab
                if not ab["ok"]:
                    result.errors.append(
                        f"candidate does not beat baseline in blind A/B (wins {ab.get('win_count')}/8, "
                        f"preferred={ab.get('preferred_role')}, regressions={ab.get('regressions_in_protected')})")
    _limitations(data, result, status)


def _blind_ab(data: dict, pack: Pack | None, result: Result) -> None:
    if pack is None:
        result.errors.append("blind_ab verdict needs the artifact pack to verify")
        return
    if data["status"] == "completed":
        _check_canaries(data, pack, "blind_ab", result)
        tot_a = _scores_total_check(data["scores_A"], result, "scores_A")
        tot_b = _scores_total_check(data["scores_B"], result, "scores_B")
        obs = data.get("observations", [])
        a_obs = [o for o in obs if o.get("clip") == "A"]
        b_obs = [o for o in obs if o.get("clip") == "B"]
        if len(obs) < 4 or len(a_obs) < 2 or len(b_obs) < 2:
            result.errors.append("blind_ab completed requires >= 4 observations (>= 2 for clip A and >= 2 for clip B)")
        base_meta = pack.manifest.get("baseline") or {}
        clip_durs = base_meta.get("clip_durations") or {}
        clip_ftimes = base_meta.get("clip_frame_times") or {}
        for k, item in enumerate(obs):
            try:
                t = C.parse_timecode(item.get("timecode", ""))
            except ValueError as exc:
                result.errors.append(f"observations[{k}]: {exc}")
                continue
            clip_key = item.get("clip")
            max_d = clip_durs.get(clip_key)
            if max_d is not None and t > float(max_d) + 0.25:
                result.errors.append(f"observations[{k}]: timecode {item['timecode']} exceeds clip {clip_key} duration {max_d}s")
            ftimes = clip_ftimes.get(clip_key) or []
            if ftimes and min(abs(t - float(ft)) for ft in ftimes) > pack.frame_tolerance():
                result.errors.append(
                    f"observations[{k}]: timecode {item['timecode']} does not match any sampled thumbnail on clip {clip_key}")
        pref = data.get("preferred")
        if pref == "A" and tot_a + 1.0 < tot_b:
            result.errors.append(f"preferred='A' contradicts weighted totals (A={tot_a} < B={tot_b})")
        elif pref == "B" and tot_b + 1.0 < tot_a:
            result.errors.append(f"preferred='B' contradicts weighted totals (B={tot_b} < A={tot_a})")
        elif pref == "tie" and abs(tot_a - tot_b) > 2.5:
            result.errors.append(f"preferred='tie' contradicts large score gap (A={tot_a}, B={tot_b})")
    _limitations(data, result, "approved" if data["status"] == "completed" else data["status"])


def _human(data: dict, pack: Pack | None, result: Result) -> None:
    if data["status"] != "approved":
        return
    name = (data.get("reviewer") or "").strip()
    if data.get("reviewer_kind") != "human" or not name:
        result.errors.append("human approval requires reviewer_kind=human and a reviewer name")
    tokens = {t for t in "".join(ch.lower() if ch.isalnum() else " " for ch in name).split()}
    if tokens & C.AGENT_REVIEWER_NAMES:
        result.errors.append(f"human approval reviewer {name!r} looks like an agent/automation")
    if pack and data.get("video_sha256") != pack.video_sha:
        result.errors.append("human review video_sha256 does not match the pack video")
    if not (data.get("visual_reviewed") and data.get("audio_listened")):
        result.errors.append("human approval requires visual_reviewed and audio_listened = true")
    if data.get("playback_device") == "none":
        result.errors.append("human approval requires a real playback device")
    failing = [k for k, v in data.get("checklist", {}).items() if v != "pass"]
    if failing:
        result.errors.append(f"human approval with checklist items not passed: {failing}")
    if not any((n or "").strip() for n in data.get("notes", [])):
        result.errors.append("human approval requires at least one note")
    if not data.get("reviewed_at"):
        result.errors.append("human approval requires reviewed_at")
    sig = data.get("signature_schnorr")
    allow_override = bool(pack and pack.manifest.get("test_mode"))
    pub_path = C.human_pubkey_path(allow_test_override=allow_override)
    if not sig or not pub_path.exists():
        result.errors.append(
            "human approval lacks verified Schnorr public-key signature (must run record_human_review.py interactively)")
    else:
        try:
            pub_doc = C.load_json(pub_path)
            pub_y = str(pub_doc.get("public_y_hex") or "")
        except (OSError, json.JSONDecodeError):
            pub_y = ""
        if not C.schnorr_verify(pub_y, C.human_attestation_payload(data), sig):
            result.errors.append("human approval signature_schnorr verification failed against registered public key")


# ------------------------------------------------------------------ entry
def validate_data(data: Any, pack_dir: Path | None = None, verdict_path: Path | None = None,
                  expected_run_id: str | None = None, expected_iteration: int | None = None) -> Result:
    result = Result(str(verdict_path) if verdict_path else None, None, None)
    if not isinstance(data, dict):
        result.errors.append("verdict is not a JSON object")
        return result
    gate = data.get("gate")
    result.gate = gate
    result.claimed_status = data.get("status")
    if gate not in C.SCHEMA_FILES or gate == "final":
        result.errors.append(f"unknown gate {gate!r}")
        return result
    schema_errors = C.validate_schema(data, C.load_schema(gate))
    if schema_errors:
        result.errors.extend(f"schema: {e}" for e in schema_errors[:25])
        return result
    pack = None
    if pack_dir is not None:
        try:
            pack = Pack(pack_dir)
        except (FileNotFoundError, json.JSONDecodeError) as exc:
            result.errors.append(f"pack unreadable: {exc}")
            return result
        result.errors.extend(pack.integrity_errors())
    elif gate != "human_review" or data.get("status") == "approved":
        result.errors.append("no artifact pack available to verify this verdict")
    _check_header(data, pack, result, expected_run_id, expected_iteration)
    _check_freshness(verdict_path, pack, result)
    if gate == "technical":
        _technical(data, pack, result, verdict_path)
    elif gate == "artifact_visual":
        _artifact_visual(data, pack, result)
    elif gate == "artifact":
        _artifact(data, pack, result, verdict_path)
    elif gate == "editorial":
        _editorial(data, pack, result, verdict_path)
    elif gate == "blind_ab":
        _blind_ab(data, pack, result)
    elif gate == "human_review":
        _human(data, pack, result)
    return result


def validate_file(path: Path, pack_dir: Path | None = None, expected_run_id: str | None = None,
                  expected_iteration: int | None = None) -> Result:
    path = Path(path)
    if not path.exists():
        res = Result(str(path), None, None)
        res.errors.append(f"verdict file missing: {path}")
        return res
    try:
        data = C.load_json(path)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        res = Result(str(path), None, None)
        res.errors.append(f"verdict is not valid JSON: {exc}")
        return res
    pack_dir = Path(pack_dir) if pack_dir else find_pack_for(path)
    return validate_data(data, pack_dir, path, expected_run_id, expected_iteration)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("verdict")
    parser.add_argument("--pack", help="artifact_pack directory (default: sibling artifact_pack/)")
    parser.add_argument("--run-id")
    parser.add_argument("--iteration", type=int)
    parser.add_argument("--json", action="store_true", help="print full JSON result")
    args = parser.parse_args(argv)
    result = validate_file(Path(args.verdict), Path(args.pack) if args.pack else None, args.run_id, args.iteration)
    if args.json:
        print(json.dumps(result.as_dict(), ensure_ascii=False, indent=2))
    else:
        print(f"{result.gate}: claimed={result.claimed_status} effective={result.effective_status}")
        for err in result.errors:
            print(f"  ERROR {err}")
        for warn in result.warnings:
            print(f"  warn  {warn}")
    return 0 if result.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
