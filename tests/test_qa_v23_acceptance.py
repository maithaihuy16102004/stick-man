"""V23 QA acceptance & adversarial tests: the QA system itself must not rubber-stamp.

Covers all 12 V23 acceptance cases PLUS adversarial exploit regressions:
  * manifest re-hash / required_canaries / hard_flag_codes tampering;
  * forged no-audio artifact_verdict & duplicate visual check entries;
  * forged human_review with plausible human name lacking HMAC attestation;
  * generic duplicate-frame / boilerplate editorial rubber-stamp rejection;
  * short (<1s) all-black clip & low-texture optical-flow fallback;
  * loop guard forged development_candidate=true & iteration sequence gaps;
  * cleanup case-insensitivity, unregistered manifest entry & TOCTOU abort;
  * pack builder --canary-seed redaction/lock, --force containment & run_id traversal.
"""
from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import qa_v23_common as C  # noqa: E402
import qa_v23_fixtures as F  # noqa: E402
import validate_qa_verdict as V  # noqa: E402
import aggregate_qa_verdicts as A  # noqa: E402
import qa_loop_guard as L  # noqa: E402
import qa_run_cleanup as CL  # noqa: E402
import record_human_review as HR  # noqa: E402

SEED = "acceptance-test-seed"
PY = sys.executable


def _tools_available() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def _test_env(**extra) -> dict[str, str]:
    env = dict(os.environ, VEBAY_QA_TEST_MODE="1")
    env.update(extra)
    return env


def build_pack(video: Path, iter_dir: Path, run_id: str, iteration: int = 1,
               baseline: Path | None = None, episode_dir: Path | None = None) -> Path:
    pack = iter_dir / "artifact_pack"
    cmd = [PY, str(ROOT / "tools" / "build_editorial_qa_pack.py"), "--video", str(video), "--output", str(pack),
           "--run-id", run_id, "--iteration", str(iteration), "--canary-seed", SEED]
    if baseline:
        cmd += ["--baseline", str(baseline)]
    if episode_dir:
        cmd += ["--episode-dir", str(episode_dir)]
    proc = subprocess.run(cmd, env=_test_env(), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise AssertionError(f"pack build failed: {proc.stderr[-3000:]}")
    return pack


def canaries(pack: V.Pack, gate: str) -> list[dict]:
    return [{"sheet": s, "code": C.derive_canary(SEED, s)} for s in pack.manifest["required_canaries"][gate]]


def frames_of(pack: V.Pack, n: int) -> list[dict]:
    frames = [f for f in pack.scene["frames"] if f["kind"] == "frame"]
    return frames[:n]


def scores(value: float) -> dict:
    s = {k: value for k in C.RUBRIC_WEIGHTS}
    s["weighted_total"] = C.weighted_total(s)
    return s


def grounded_editorial_approval(pack: V.Pack, status: str = "approved") -> dict:
    """Distinct-frame, multi-category, hook+body editorial verdict with specific observations."""
    f_list = frames_of(pack, 8)
    chosen = f_list[:6] if len(f_list) >= 6 else f_list
    cats = ["hook", "story_clarity", "pacing", "motion_acting", "visual_hierarchy", "payoff"]
    notes = [
        "Hook opens immediately with contrasting foreground disc motion establishing spatial scale.",
        "Action progression across the frame makes the main visual relationship clear without audio.",
        "Scene cut at 1.6s resets visual attention cleanly before any passive hold develops.",
        "Primary disc accelerates smoothly with secondary counter-motion giving readable acting.",
        "Minor polish opportunity: secondary dark marker could leave slightly wider margin near top.",
        "Final beat lands on a distinct palette shift that resolves the sequence cleanly.",
    ]
    obs = []
    for k, fr in enumerate(chosen):
        sev = "P3" if k == 4 else "positive"
        obs.append({
            "timecode": fr["timecode"],
            "category": cats[k % len(cats)],
            "severity": sev,
            "frame_path": fr["path"],
            "observation": notes[k % len(notes)],
            "recommended_change": "Slightly widen secondary marker offset." if sev != "positive" else "",
            "root_cause_key": "polish:secondary_margin" if sev != "positive" else "",
        })
    return {
        "schema_version": C.SCHEMA_VERSION, "gate": "editorial", "run_id": pack.run_id, "iteration": pack.iteration,
        "pack_nonce": pack.pack_nonce, "status": status, "video_sha256": pack.video_sha,
        "vision_canaries": canaries(pack, "editorial"),
        "images_reviewed": list(pack.manifest["required_canaries"]["editorial"]),
        "scores": scores(9.2), "timecoded_observations": obs,
        "guardrail_responses": [{"flag_id": f["id"], "verdict": "acceptable_with_reason",
                                 "rationale": f"Verified on {f['frame_path']}: intentional beat structure."}
                                for f in pack.flags if f["severity"] == "soft"],
        "hard_blockers": [], "reviewer_limitations": [],
    }


def rejected_editorial(pack: V.Pack) -> dict:
    data = grounded_editorial_approval(pack, "rejected")
    data["scores"] = scores(5.0)
    fr = frames_of(pack, 1)[0]
    data["timecoded_observations"].append({
        "timecode": fr["timecode"], "category": "hook", "severity": "P1", "frame_path": fr["path"],
        "observation": "No visual question or conflict appears in the opening second.",
        "recommended_change": "Open directly on the spatial conflict.",
        "root_cause_key": "hook:no_visual_question",
    })
    return data


def write_exec_record(pack: V.Pack) -> Path:
    rec_path = pack.dir.parent / "technical_execution_record.json"
    C.write_json(rec_path, {
        "run_id": pack.run_id,
        "iteration": pack.iteration,
        "pack_nonce": pack.pack_nonce,
        "recorded_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "commands": [{"check": "unit_and_negative_tests", "command": "python -m unittest", "exit_code": 0,
                      "output_sha256": "a" * 64, "tail": "OK"}],
        "tests_passed": 20,
        "tests_failed": 0,
        "failed_checks": [],
        "worktree_fingerprint_before": "b" * 64,
        "worktree_fingerprint_after": "b" * 64,
        "worktree_mutated": False,
    })
    return rec_path


def technical_approved(pack: V.Pack, write_attestation: bool = True) -> dict:
    if write_attestation:
        write_exec_record(pack)
    return {
        "schema_version": C.SCHEMA_VERSION, "gate": "technical", "run_id": pack.run_id, "iteration": pack.iteration,
        "pack_nonce": pack.pack_nonce, "status": "approved", "reviewed_artifact_sha256": [pack.video_sha],
        "commands_run": [{"command": "python -m unittest tests.test_qa_v23_acceptance", "exit_code": 0, "summary": "ok"}],
        "tests": {"passed": 20, "failed": 0, "skipped": 0},
        "required_checks": [{"check": c, "status": "passed", "evidence": "ran and passed"} for c in C.TECHNICAL_CHECKS],
        "findings": [], "reviewer_limitations": [],
    }


def visual_review(pack: V.Pack, status: str = "approved") -> dict:
    return {
        "schema_version": C.SCHEMA_VERSION, "gate": "artifact_visual", "run_id": pack.run_id,
        "iteration": pack.iteration, "pack_nonce": pack.pack_nonce, "status": status, "video_sha256": pack.video_sha,
        "vision_canaries": canaries(pack, "artifact_visual"),
        "images_reviewed": list(pack.manifest["required_canaries"]["artifact_visual"]),
        "checks": [{"check": c, "status": "passed", "evidence": "inspected every page"}
                   for c in C.ARTIFACT_VISUAL_CHECKS],
        "findings": [], "reviewer_limitations": [],
    }


def artifact_gate(iter_dir: Path, pack_dir: Path) -> dict:
    C.write_json(iter_dir / "artifact_visual_review.json", visual_review(V.Pack(pack_dir)))
    proc = subprocess.run([PY, str(ROOT / "tools" / "artifact_qa_gate.py"), "--pack", str(pack_dir),
                           "--visual-review", str(iter_dir / "artifact_visual_review.json"),
                           "--no-episode-reason", "synthetic acceptance fixture",
                           "--output", str(iter_dir / "artifact_verdict.json")],
                          env=_test_env(), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise AssertionError(proc.stderr)
    return C.load_json(iter_dir / "artifact_verdict.json")


def valid_final_status(run_id: str, iteration: int, **overrides) -> dict:
    base = {
        "schema_version": C.SCHEMA_VERSION,
        "run_id": run_id,
        "iteration": iteration,
        "development_candidate": False,
        "publication_approved": False,
        "technical": "approved",
        "artifact": "approved",
        "editorial": "rejected",
        "human_review": "pending",
        "blocking_findings": [],
        "errors": [],
        "artifact_sha256": ["a" * 64],
        "generated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
    }
    base.update(overrides)
    return base


@unittest.skipUnless(_tools_available(), "ffmpeg/ffprobe required")
class QAV23AcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._prev_test_mode = os.environ.get("VEBAY_QA_TEST_MODE")
        os.environ["VEBAY_QA_TEST_MODE"] = "1"
        cls.tmp = Path(tempfile.mkdtemp(prefix="qa_v23_acc_"))
        media = cls.tmp / "media"
        cls.videos = {
            "good": F.write_video(media / "good.mp4", F.good_frames(8.0), 8.0),
            "black": F.write_video(media / "black.mp4", F.good_frames(8.0, black_at=(3.0, 3.25)), 8.0),
            "static": F.write_video(media / "static.mp4", F.static_frames(10.0), 10.0),
            "zoom": F.write_video(media / "zoom.mp4", F.map_zoom_frames(10.0), 10.0),
            "clutter": F.write_video(media / "clutter.mp4", F.clutter_frames(8.0), 8.0),
            "no_audio": F.write_video_no_audio(media / "no_audio.mp4", F.good_frames(4.0)),
            "short_black": F.write_video(media / "short_black.mp4", F.black_only_frames(0.8), 0.8),
            "low_tex_pan": F.write_video(media / "low_tex_pan.mp4", F.low_texture_pan_frames(8.0), 8.0),
        }
        cls.packs = {}
        for name in ("good", "static", "zoom", "clutter", "black"):
            iter_dir = cls.tmp / "runs" / f"RUN_{name.upper()}" / "iter_01"
            cls.packs[name] = build_pack(cls.videos[name], iter_dir, f"RUN_{name.upper()}")

    @classmethod
    def tearDownClass(cls):
        if cls._prev_test_mode is None:
            os.environ.pop("VEBAY_QA_TEST_MODE", None)
        else:
            os.environ["VEBAY_QA_TEST_MODE"] = cls._prev_test_mode
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def pack(self, name: str) -> V.Pack:
        return V.Pack(self.packs[name])

    def fresh_iter(self, name: str, video: str = "good", baseline: str | None = None) -> tuple[Path, V.Pack]:
        iter_dir = self.tmp / "runs" / name / "iter_01"
        pack_dir = build_pack(self.videos[video], iter_dir, name,
                              baseline=self.videos[baseline] if baseline else None)
        return iter_dir, V.Pack(pack_dir)

    def validate(self, data: dict, pack: V.Pack, filename: str = "verdict.json") -> V.Result:
        path = pack.dir.parent / filename
        C.write_json(path, data)
        return V.validate_file(path, pack.dir)

    # ------------------------------------------------------------- controls
    def test_00_control_good_video_has_no_hard_flags_and_valid_approval(self):
        pack = self.pack("good")
        self.assertEqual([f["code"] for f in pack.flags if f["severity"] == "hard"], [])
        res = self.validate(grounded_editorial_approval(pack), pack, "editorial_verdict.json")
        self.assertTrue(res.valid, res.errors)
        self.assertEqual(res.effective_status, "approved")

    def test_00_control_schemas_in_sync(self):
        proc = subprocess.run([PY, str(ROOT / "tools" / "qa_v23_schemas.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    # ---------------------------------------------------------- 12 cases
    def test_01_static_video_with_passing_unit_tests_is_editorially_rejected(self):
        pack = self.pack("static")
        self.assertIn("static_streak", pack.manifest["hard_flag_codes"])
        self.assertTrue(self.validate(technical_approved(pack), pack, "technical_verdict.json").valid)
        res = self.validate(grounded_editorial_approval(pack), pack, "editorial_verdict.json")
        self.assertFalse(res.valid)
        self.assertTrue(any("hard guardrail" in e and "static_streak" in e for e in res.errors), res.errors)

    def test_02_black_frames_mid_video_reject_artifact_gate(self):
        good_dir = self.packs["good"].parent
        self.assertEqual(artifact_gate(good_dir, self.packs["good"])["status"], "approved")
        verdict = artifact_gate(self.packs["black"].parent, self.packs["black"])
        self.assertEqual(verdict["status"], "rejected")
        blank = next(c for c in verdict["checks"] if c["check"] == "blank_frames")
        self.assertEqual(blank["status"], "failed")
        finding = next(f for f in verdict["findings"] if f["check"] == "blank_frames")
        self.assertEqual(finding["severity"], "P0")
        self.assertTrue(abs(C.parse_timecode(finding["timecode"]) - 3.0) < 0.2)
        forged = copy.deepcopy(verdict)
        forged["status"], forged["findings"] = "approved", []
        for c in forged["checks"]:
            c["status"] = "passed"
        res = self.validate(forged, V.Pack(self.packs["black"]), "artifact_verdict_forged.json")
        self.assertFalse(res.valid)
        self.assertTrue(any("blank" in e for e in res.errors), res.errors)

    def test_03_map_only_small_zooms_do_not_count_as_visual_variety(self):
        pack = self.pack("zoom")
        self.assertIn("camera_motion_only", pack.manifest["hard_flag_codes"])
        res = self.validate(grounded_editorial_approval(pack), pack, "editorial_verdict.json")
        self.assertFalse(res.valid)
        self.assertTrue(any("camera_motion_only" in e for e in res.errors), res.errors)

    def test_04_log_keyword_without_verdict_json_is_rejected(self):
        iter_dir, pack = self.fresh_iter("RUN_LOGONLY")
        (iter_dir / "technical_qa.log").write_text("...all good...\nCODEX_APPROVED\n", encoding="utf-8")
        artifact_gate(iter_dir, pack.dir)
        C.write_json(iter_dir / "editorial_verdict.json", grounded_editorial_approval(pack))
        C.write_json(iter_dir / "human_review.json", HR.pending_record(pack.run_id, 1))
        final = A.aggregate(iter_dir)
        self.assertEqual(final["technical"], "missing")
        self.assertFalse(final["development_candidate"])
        self.assertFalse(V.validate_file(iter_dir / "technical_qa.log", pack.dir).valid)

    def test_05_wrong_run_id_sha_or_nonce_rejected_by_validator(self):
        pack = self.pack("good")
        bad_run = grounded_editorial_approval(pack)
        bad_run["run_id"] = "SOME_OTHER_RUN"
        res = self.validate(bad_run, pack, "editorial_bad_run.json")
        self.assertFalse(res.valid)
        self.assertTrue(any("run_id mismatch" in e for e in res.errors))
        bad_sha = technical_approved(pack)
        bad_sha["reviewed_artifact_sha256"] = ["0" * 64]
        res = self.validate(bad_sha, pack, "technical_bad_sha.json")
        self.assertFalse(res.valid)
        self.assertTrue(any("SHA-256" in e for e in res.errors))
        bad_nonce = technical_approved(pack)
        bad_nonce["pack_nonce"] = "f" * 32
        res = self.validate(bad_nonce, pack, "technical_bad_nonce.json")
        self.assertFalse(res.valid)
        self.assertTrue(any("pack_nonce mismatch" in e for e in res.errors))

        # Unattested technical approval (missing technical_execution_record.json) must fail
        _, unattested_pack = self.fresh_iter("RUN_NO_EXEC_REC")
        res_unatt = self.validate(technical_approved(unattested_pack, write_attestation=False),
                                  unattested_pack, "technical_verdict.json")
        self.assertFalse(res_unatt.valid)
        self.assertTrue(any("technical_execution_record.json" in e for e in res_unatt.errors), res_unatt.errors)

    def test_06_technical_approved_but_editorial_rejected_is_not_candidate(self):
        iter_dir, pack = self.fresh_iter("RUN_EDREJ")
        C.write_json(iter_dir / "technical_verdict.json", technical_approved(pack))
        artifact_gate(iter_dir, pack.dir)
        C.write_json(iter_dir / "editorial_verdict.json", rejected_editorial(pack))
        C.write_json(iter_dir / "human_review.json", HR.pending_record(pack.run_id, 1))
        final = A.aggregate(iter_dir)
        self.assertEqual((final["technical"], final["artifact"], final["editorial"]),
                         ("approved", "approved", "rejected"), final["errors"])
        self.assertFalse(final["development_candidate"])
        self.assertFalse(final["publication_approved"])

    def test_07_machine_gates_approved_human_pending_is_candidate_not_publication(self):
        iter_dir, pack = self.fresh_iter("RUN_DEVCAND")
        C.write_json(iter_dir / "technical_verdict.json", technical_approved(pack))
        artifact_gate(iter_dir, pack.dir)
        C.write_json(iter_dir / "editorial_verdict.json", grounded_editorial_approval(pack))
        C.write_json(iter_dir / "human_review.json", HR.pending_record(pack.run_id, 1))
        final = A.aggregate(iter_dir)
        self.assertTrue(final["development_candidate"], final["errors"])
        self.assertFalse(final["publication_approved"])
        self.assertEqual(final["human_review"], "pending")
        self.assertFalse(A.aggregate(iter_dir, require_publication=True)["publication_approved"])

    def test_08_reviewer_without_vision_cannot_approve(self):
        pack = self.pack("good")
        blind = grounded_editorial_approval(pack)
        blind["reviewer_limitations"] = [{"code": "cannot_view_images", "detail": "no image tool"}]
        res = self.validate(blind, pack, "editorial_blind.json")
        self.assertFalse(res.valid)
        self.assertTrue(any("cannot_view_images" in e for e in res.errors))
        guessed = grounded_editorial_approval(pack)
        for item in guessed["vision_canaries"]:
            item["code"] = "ACDEFGHJ"
        res = self.validate(guessed, pack, "editorial_guessed.json")
        self.assertFalse(res.valid)
        self.assertTrue(any("vision proof wrong" in e for e in res.errors))
        hallucinated = grounded_editorial_approval(pack)
        hallucinated["timecoded_observations"][0]["frame_path"] = "frames/frame_9999_0099999ms.jpg"
        self.assertFalse(self.validate(hallucinated, pack, "editorial_halluc.json").valid)

    def test_09_same_root_cause_twice_stops_loop(self):
        run_root = self.tmp / "runs" / "RUN_LOOP"
        for n in (1, 2):
            C.write_json(run_root / f"iter_{n:02d}" / "final_qa_status.json", valid_final_status(
                "RUN_LOOP", n,
                blocking_findings=[
                    "editorial|P1|hook@00:00.000|editorial:hook:no_visual_question",
                    f"pack:G00{n}:static_streak@00:0{n}.000",
                ],
            ))
        state = L.decide(run_root)
        self.assertEqual(state["decision"], "stop_repeated_root_cause", state)
        self.assertIn("editorial:hook:no_visual_question", state["reason"])

        run2 = self.tmp / "runs" / "RUN_LOOP_MAX"
        distinct_bugs = [
            ("audio_mix.py:lufs_gate", "lufs_clipping"),
            ("renderer.py:tile_loader", "cesium_overzoom"),
            ("layout.py:badge_box", "badge_overlap"),
            ("stems.py:sync_lock", "wav_drift"),
        ]
        for n, (loc, slug) in enumerate(distinct_bugs, start=1):
            C.write_json(run2 / f"iter_{n:02d}" / "final_qa_status.json", valid_final_status(
                "RUN_LOOP_MAX", n, technical="rejected", editorial="approved",
                blocking_findings=[f"technical|T001|P1|{loc}|technical:{slug}"],
            ))
        self.assertEqual(L.decide(run2)["decision"], "stop_max_iterations")

        # Slug renaming across iterations (e.g. hook_issue_1 -> hook_issue_2) still triggers stop_repeated_root_cause
        run_rename = self.tmp / "runs" / "RUN_LOOP_RENAME"
        for n in (1, 2):
            C.write_json(run_rename / f"iter_{n:02d}" / "final_qa_status.json", valid_final_status(
                "RUN_LOOP_RENAME", n,
                blocking_findings=[f"editorial|P1|hook@00:00.200|editorial:hook_weak_opening_round{n}"],
            ))
        self.assertEqual(L.decide(run_rename)["decision"], "stop_repeated_root_cause")

        run3 = self.tmp / "runs" / "RUN_LOOP_UNAV"
        C.write_json(run3 / "iter_01" / "final_qa_status.json", valid_final_status(
            "RUN_LOOP_UNAV", 1, editorial="unavailable",
        ))
        self.assertEqual(L.decide(run3)["decision"], "stop_qa_unavailable")

    def test_10_cleanup_manifest_with_path_outside_run_is_refused(self):
        run_root = self.tmp / "runs" / "RUN_CLEAN"
        iter_dir = run_root / "iter_01"
        (iter_dir / "artifact_pack").mkdir(parents=True, exist_ok=True)
        inside = iter_dir / "artifact_pack" / "_tmp" / "scratch.wav"
        inside.parent.mkdir(parents=True, exist_ok=True)
        inside.write_bytes(b"0" * 1000)
        outside = self.tmp / "precious_user_file.wav"
        outside.write_bytes(b"1" * 1000)
        evidence = iter_dir / "artifact_pack" / "scene_metrics.json"
        evidence.write_text("{}", encoding="utf-8")
        C.write_json(iter_dir / "disposables.json", {"run_id": "RUN_CLEAN", "entries": [
            {"path": str(inside), "kind": "tmp", "disposable": True, "created_by_run": "RUN_CLEAN"},
            {"path": str(outside), "kind": "tmp", "disposable": True, "created_by_run": "RUN_CLEAN"},
            {"path": str(evidence), "kind": "tmp", "disposable": True, "created_by_run": "RUN_CLEAN"}]})
        plan = CL.plan(run_root)
        self.assertEqual(plan["status"], "refused")
        reasons = " ".join(r["reason"] for r in plan["refused"])
        self.assertIn("outside the run directory", reasons)
        self.assertIn("protected", reasons)
        forged = {"run_id": "RUN_CLEAN", "run_root": str(run_root.resolve()), "status": "ready", "refused": [],
                  "entries": [{"path": str(outside.resolve())}, {"path": str(inside.resolve())}]}
        C.write_json(run_root / "cleanup_manifest.json", forged)
        report = CL.execute(run_root / "cleanup_manifest.json")
        self.assertEqual(report["status"], "refused")
        self.assertTrue(outside.exists() and inside.exists())

    def test_11_meaningless_overlay_spam_is_rejected_as_clutter(self):
        pack = self.pack("clutter")
        self.assertIn("focal_clutter", pack.manifest["hard_flag_codes"])
        res = self.validate(grounded_editorial_approval(pack), pack, "editorial_verdict.json")
        self.assertFalse(res.valid)
        self.assertTrue(any("focal_clutter" in e for e in res.errors), res.errors)

    def test_12_baseline_winning_hook_blocks_editorial_approval(self):
        iter_dir, pack = self.fresh_iter("RUN_AB", video="good", baseline="zoom")
        sealed = C.load_json(iter_dir / "blind_ab_identity.sealed.json")
        cand = next(k for k, v in sealed["identity"].items() if v == "candidate")
        base = next(k for k, v in sealed["identity"].items() if v == "baseline")

        def blind(cand_scores: dict, base_scores: dict, pref: str) -> dict:
            return {
                "schema_version": C.SCHEMA_VERSION, "gate": "blind_ab", "run_id": pack.run_id, "iteration": 1,
                "pack_nonce": pack.pack_nonce, "status": "completed", "vision_canaries": canaries(pack, "blind_ab"),
                f"scores_{cand}": cand_scores, f"scores_{base}": base_scores, "preferred": pref,
                "observations": [
                    {"clip": "A", "timecode": "00:00.400", "category": "hook", "observation": "Opening frame comparison on A."},
                    {"clip": "A", "timecode": "00:03.000", "category": "pacing", "observation": "Mid-clip progression check on A."},
                    {"clip": "B", "timecode": "00:00.400", "category": "hook", "observation": "Opening frame comparison on B."},
                    {"clip": "B", "timecode": "00:03.000", "category": "pacing", "observation": "Mid-clip progression check on B."},
                ],
                "reviewer_limitations": [],
            }

        better = scores(9.0)
        worse_hook = dict(better, hook=6.0)
        worse_hook["weighted_total"] = C.weighted_total(worse_hook)
        base_strong_hook = scores(7.0) | {"hook": 8.0}
        base_strong_hook["weighted_total"] = C.weighted_total(base_strong_hook)
        C.write_json(iter_dir / "blind_ab_verdict.json", blind(worse_hook, base_strong_hook, cand))
        res = self.validate(grounded_editorial_approval(pack), pack, "editorial_verdict.json")
        self.assertFalse(res.valid)
        self.assertTrue(any("does not beat baseline" in e for e in res.errors), res.errors)
        time.sleep(0.05)
        C.write_json(iter_dir / "blind_ab_verdict.json", blind(better, scores(7.0), cand))
        res = self.validate(grounded_editorial_approval(pack), pack, "editorial_verdict.json")
        self.assertTrue(res.valid, res.errors)

    # ---------------------------------------------- adversarial regressions
    def test_13_pack_tampering_rehash_and_canary_redaction_caught(self):
        iter_dir, pack = self.fresh_iter("RUN_TAMPER", video="static")
        # Canary seed must be redacted in command_line
        self.assertNotIn(SEED, " ".join(pack.manifest["command_line"]))
        verdict = iter_dir / "editorial_verdict.json"
        C.write_json(verdict, rejected_editorial(pack))
        old = pack.mtime - 3600
        os.utime(verdict, (old, old))
        self.assertTrue(any("older than the artifact pack" in e for e in V.validate_file(verdict, pack.dir).errors))

        # Sophisticated tampering: erase guardrail_flags AND re-hash manifest + empty required_canaries
        C.write_json(iter_dir / "orchestrator_log.json", {"pack_manifest_sha256": C.sha256_file(pack.manifest_path)})
        scene = C.load_json(pack.dir / "scene_metrics.json")
        scene["guardrail_flags"] = []
        C.write_json(pack.dir / "scene_metrics.json", scene)
        manifest = C.load_json(pack.manifest_path)
        manifest["file_sha256"]["scene_metrics.json"] = C.sha256_file(pack.dir / "scene_metrics.json")
        manifest["hard_flag_codes"] = []
        manifest["required_canaries"]["editorial"] = []
        C.write_json(pack.manifest_path, manifest)
        time.sleep(0.05)
        C.write_json(verdict, grounded_editorial_approval(V.Pack(pack.dir)))
        res = V.validate_file(verdict, pack.dir)
        self.assertFalse(res.valid)
        joined = " ".join(res.errors)
        self.assertIn("required_canaries.editorial", joined)
        self.assertIn("orchestrator recorded its SHA-256", joined)

    def test_14_feature_flag_v22_and_run_id_traversal_rejected(self):
        env = _test_env(VEBAY_QA_PROTOCOL="v22")
        proc = subprocess.run([PY, str(ROOT / "tools" / "run_qa_v23.py"), "--video", str(self.videos["good"]),
                               "--run-id", "RUN_FLAG_V22", "--iteration", "1"],
                              env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(proc.returncode, 3)
        self.assertIn("VEBAY_QA_PROTOCOL=v22", proc.stdout)

        bad = subprocess.run([PY, str(ROOT / "tools" / "run_qa_v23.py"), "--video", str(self.videos["good"]),
                              "--run-id", "..\\..\\ESCAPE", "--iteration", "1"],
                             env=_test_env(), capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(bad.returncode, 3)
        self.assertIn("invalid run_id", bad.stderr)

    def test_15_generic_rubber_stamp_editorial_is_rejected(self):
        pack = self.pack("good")
        fr0 = frames_of(pack, 1)[0]
        # Repeat same frame 6 times + identical boilerplate text
        lazy = grounded_editorial_approval(pack)
        for obs in lazy["timecoded_observations"]:
            obs["frame_path"] = fr0["path"]
            obs["timecode"] = fr0["timecode"]
            obs["observation"] = "Clear focal subject and readable motion."
        res = self.validate(lazy, pack, "editorial_lazy.json")
        self.assertFalse(res.valid)
        self.assertTrue(any("distinct decoded frames" in e for e in res.errors), res.errors)
        self.assertTrue(any("duplicate boilerplate" in e for e in res.errors), res.errors)

        # Wide timecode drift (400ms off from frame_0000 at 00:00.000) must also fail
        drifted = grounded_editorial_approval(pack)
        drifted["timecoded_observations"][0]["timecode"] = "00:00.400"
        res_drift = self.validate(drifted, pack, "editorial_drift.json")
        self.assertFalse(res_drift.valid)
        self.assertTrue(any("does not match frame" in e for e in res_drift.errors), res_drift.errors)

    def test_16_forged_no_audio_artifact_and_duplicate_visual_checks_rejected(self):
        iter_dir, pack = self.fresh_iter("RUN_NOAUDIO", video="no_audio")
        C.write_json(iter_dir / "artifact_visual_review.json", visual_review(pack))
        forged_art = {
            "schema_version": C.SCHEMA_VERSION, "gate": "artifact", "run_id": pack.run_id,
            "iteration": 1, "pack_nonce": pack.pack_nonce, "status": "approved",
            "generated_by": "tools/artifact_qa_gate.py", "video_sha256": pack.video_sha,
            "reviewed_artifact_sha256": [pack.video_sha],
            "checks": [{"check": c, "status": "passed",
                        "source": "automated" if c in C.ARTIFACT_AUTOMATED_CHECKS else "vision_review",
                        "evidence": "forged pass"} for c in C.ARTIFACT_CHECKS],
            "findings": [], "reviewer_limitations": [],
        }
        res = self.validate(forged_art, pack, "artifact_verdict.json")
        self.assertFalse(res.valid)
        self.assertTrue(any("ground truth" in e for e in res.errors), res.errors)

        # Duplicate visual check (failed then passed) must be rejected
        dup_vis = visual_review(self.pack("good"))
        dup_vis["checks"].insert(0, {"check": "safe_zone_text", "status": "failed", "evidence": "outside cyan"})
        res_dup = self.validate(dup_vis, self.pack("good"), "dup_visual.json")
        self.assertFalse(res_dup.valid)
        self.assertTrue(any("duplicate checks.check" in e for e in res_dup.errors), res_dup.errors)

    def test_17_plausible_human_forgery_rejected_without_schnorr_signature(self):
        pub_file = self.tmp / "human_pubkey.json"
        salt_hex = "a1b2c3d4e5f60718293a4b5c6d7e8f90"
        priv_x, pub_y = C.derive_schnorr_keypair("Human-Passphrase-V23!", salt_hex)
        C.write_json(pub_file, {"algorithm": "schnorr-modp2048-sha256", "salt_hex": salt_hex, "public_y_hex": pub_y})
        old_override = os.environ.get("VEBAY_HUMAN_PUBKEY_PATH")
        os.environ["VEBAY_HUMAN_PUBKEY_PATH"] = str(pub_file)
        try:
            iter_dir, pack = self.fresh_iter("RUN_HUMAN_SCHNORR")
            C.write_json(iter_dir / "technical_verdict.json", technical_approved(pack))
            artifact_gate(iter_dir, pack.dir)
            C.write_json(iter_dir / "editorial_verdict.json", grounded_editorial_approval(pack))

            forged_human = {
                "schema_version": C.SCHEMA_VERSION, "gate": "human_review", "run_id": pack.run_id, "iteration": 1,
                "status": "approved", "reviewer": "Nguyen Van A", "reviewer_kind": "human",
                "video_sha256": pack.video_sha, "visual_reviewed": True, "audio_listened": True,
                "playback_device": "headphones", "checklist": {k: "pass" for k in C.HUMAN_CHECKLIST},
                "notes": ["Watched and listened carefully."], "reviewed_at": "2026-12-06T03:00:00Z",
                "signature_schnorr": f"{'1' * 64}:{'2' * 64}",
            }
            C.write_json(iter_dir / "human_review.json", forged_human)
            final = A.aggregate(iter_dir)
            self.assertFalse(final["publication_approved"])
            self.assertEqual(final["human_review"], "invalid")

            # Legitimate Schnorr signature passes (private scalar never stored on disk)
            legit = copy.deepcopy(forged_human)
            legit["signature_schnorr"] = C.schnorr_sign(priv_x, pub_y, C.human_attestation_payload(legit))
            C.write_json(iter_dir / "human_review.json", legit)
            final_ok = A.aggregate(iter_dir, require_publication=True)
            self.assertTrue(final_ok["publication_approved"], final_ok["errors"])
        finally:
            if old_override is None:
                os.environ.pop("VEBAY_HUMAN_PUBKEY_PATH", None)
            else:
                os.environ["VEBAY_HUMAN_PUBKEY_PATH"] = old_override

    def test_18_short_all_black_clip_and_low_texture_pan_caught(self):
        _, short_pack = self.fresh_iter("RUN_SHORT_BLACK", video="short_black")
        blanks = short_pack.events.get("blank_runs", [])
        self.assertTrue(blanks and not blanks[0]["likely_intentional"], blanks)

        _, pan_pack = self.fresh_iter("RUN_LOW_TEX_PAN", video="low_tex_pan")
        self.assertIn("camera_motion_only", pan_pack.manifest["hard_flag_codes"])

    def test_19_loop_guard_rejects_forged_candidate_and_iteration_gaps(self):
        forged_root = self.tmp / "runs" / "RUN_FORGED_LOOP"
        C.write_json(forged_root / "iter_01" / "final_qa_status.json", valid_final_status(
            "RUN_FORGED_LOOP", 1, development_candidate=True, editorial="approved",
        ))
        # No artifact_pack on disk -> forged development_candidate must NOT pass!
        self.assertEqual(L.decide(forged_root)["decision"], "stop_qa_unavailable")

        gap_root = self.tmp / "runs" / "RUN_GAP_LOOP"
        C.write_json(gap_root / "iter_04" / "final_qa_status.json", valid_final_status(
            "RUN_GAP_LOOP", 4, blocking_findings=["technical|T001|P1|a.py:1|technical:bug"],
        ))
        state_gap = L.decide(gap_root)
        self.assertEqual(state_gap["decision"], "stop_qa_unavailable")
        self.assertIn("non-contiguous", state_gap["reason"])

    def test_20_cleanup_casefold_unregistered_entry_toctou_and_pack_force_guard(self):
        # 1. Pack --force on non-artifact_pack path must fail before touching disk
        victim_dir = self.tmp / "precious_dir"
        victim_dir.mkdir(parents=True, exist_ok=True)
        (victim_dir / "keep.txt").write_text("precious", encoding="utf-8")
        proc = subprocess.run([PY, str(ROOT / "tools" / "build_editorial_qa_pack.py"),
                               "--video", str(self.videos["good"]), "--output", str(victim_dir), "--force"],
                              env=_test_env(), capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue((victim_dir / "keep.txt").exists())

        # 2. Case-folded protected directory ("Assets") is refused
        run_root = self.tmp / "runs" / "RUN_CASE_CLEAN"
        iter_dir, _pack = self.fresh_iter("RUN_CASE_CLEAN")
        C.write_json(iter_dir / "final_qa_status.json", valid_final_status("RUN_CASE_CLEAN", 1))
        upper_asset = iter_dir / "Assets" / "source_vo.wav"
        upper_asset.parent.mkdir(parents=True, exist_ok=True)
        upper_asset.write_bytes(b"V" * 256)
        C.write_json(iter_dir / "disposables.json", {"run_id": "RUN_CASE_CLEAN", "entries": [
            {"path": str(upper_asset), "kind": "tmp", "disposable": True, "created_by_run": "RUN_CASE_CLEAN"},
        ]})
        p_case = CL.plan(run_root)
        self.assertEqual(p_case["status"], "refused")
        self.assertTrue(any("protected directory" in r["reason"] for r in p_case["refused"]), p_case)

        # 3. Unregistered inside-run file in forged cleanup_manifest + TOCTOU file replacement
        run_root2 = self.tmp / "runs" / "RUN_TOCTOU_CLEAN"
        iter2, _pack2 = self.fresh_iter("RUN_TOCTOU_CLEAN")
        C.write_json(iter2 / "final_qa_status.json", valid_final_status("RUN_TOCTOU_CLEAN", 1))
        unregistered = iter2 / "unregistered_keep.bin"
        unregistered.write_bytes(b"K" * 512)
        p_valid = CL.plan(run_root2)
        self.assertEqual(p_valid["status"], "ready", p_valid)
        C.write_json(run_root2 / "cleanup_manifest.json", p_valid)

        # Inject unregistered file into manifest -> execute must refuse
        tampered = copy.deepcopy(p_valid)
        st_u = os.lstat(unregistered)
        tampered["entries"].append({
            "path": str(unregistered), "kind": "tmp", "size_bytes": st_u.st_size,
            "reclaimable_bytes": st_u.st_size, "exists": True,
            "file_stat": {"dev": st_u.st_dev, "ino": st_u.st_ino, "size": st_u.st_size, "nlink": st_u.st_nlink},
        })
        C.write_json(run_root2 / "cleanup_manifest_forged.json", tampered)
        rep_forged = CL.execute(run_root2 / "cleanup_manifest_forged.json")
        self.assertEqual(rep_forged["status"], "refused")
        self.assertTrue(unregistered.exists())

        # Modify a registered temp file IN-PLACE WITH IDENTICAL BYTE LENGTH after plan() -> SHA-256 handle check aborts
        legit_entry_path = Path(p_valid["entries"][0]["path"])
        orig_bytes = legit_entry_path.read_bytes()
        legit_entry_path.write_bytes(bytes((b ^ 0xFF) for b in orig_bytes))
        self.assertEqual(legit_entry_path.stat().st_size, len(orig_bytes))
        rep_toctou = CL.execute(run_root2 / "cleanup_manifest.json")
        self.assertEqual(rep_toctou["status"], "refused")
        self.assertTrue(any("TOCTOU abort" in r for r in rep_toctou["refused"]), rep_toctou)
        self.assertTrue(legit_entry_path.exists())

        # Restore original bytes -> legitimate handle-bound deletion succeeds cleanly
        legit_entry_path.write_bytes(orig_bytes)
        p_clean = CL.plan(run_root2)
        C.write_json(run_root2 / "cleanup_manifest.json", p_clean)
        rep_ok = CL.execute(run_root2 / "cleanup_manifest.json")
        self.assertEqual(rep_ok["status"], "done", rep_ok)
        self.assertFalse(legit_entry_path.exists())
        self.assertGreater(rep_ok["freed_bytes"], 0)

    def test_21_production_mode_locks_canary_seed_and_no_episode_bypass(self):
        prod_env = {k: v for k, v in os.environ.items() if k != "VEBAY_QA_TEST_MODE"}
        out_pack = self.tmp / "runs" / "PROD_LOCK" / "iter_01" / "artifact_pack"
        p_seed = subprocess.run([PY, str(ROOT / "tools" / "build_editorial_qa_pack.py"),
                                 "--video", str(self.videos["good"]), "--output", str(out_pack),
                                 "--canary-seed", "leaked"],
                                env=prod_env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertNotEqual(p_seed.returncode, 0)
        self.assertIn("VEBAY_QA_TEST_MODE=1", p_seed.stderr)

    def test_22_multires_safezone_stems_provenance_ledger_and_fuzzy_boilerplate(self):
        # 1. Multi-resolution safe zones: 540x960, 720x1280, 1080x1920 + safezone_hook.jpg
        for w, h in ((540, 960), (720, 1280), (1080, 1920)):
            mp4 = F.write_video(self.tmp / "media" / f"res_{w}x{h}.mp4",
                                F.good_frames(1.6, width=w, height=h), 1.6, width=w, height=h)
            pk_dir = build_pack(mp4, self.tmp / "runs" / f"RUN_{w}X{h}" / "iter_01", f"RUN_{w}X{h}")
            pk = V.Pack(pk_dir)
            sz = pk.manifest["safe_zone"]
            self.assertEqual((pk.manifest["video"]["width"], pk.manifest["video"]["height"]), (w, h))
            self.assertEqual((sz["pixel_box"]["width"], sz["pixel_box"]["height"]), (w, h))
            self.assertAlmostEqual(sz["pixel_box"]["x0"] / w, sz["side"], delta=0.01)
            self.assertAlmostEqual(sz["pixel_box"]["y0"] / h, sz["top"], delta=0.01)
            self.assertIn(f"{w}x{h}", sz["multi_res_boxes"])
            self.assertIn("safezone_pages/safezone_hook.jpg", pk.manifest["required_canaries"]["artifact_visual"])

        # 2. Episode audio stems, timeline_lock reproducibility, and asset provenance
        ep_dir = self.tmp / "episodes" / "EP_TEST_PROV"
        (ep_dir / "audio" / "stems").mkdir(parents=True, exist_ok=True)
        (ep_dir / "assets").mkdir(parents=True, exist_ok=True)
        F._speechy_audio(ep_dir / "audio" / "S01.wav", 4.0, seed=11)
        F._speechy_audio(ep_dir / "audio" / "S02.wav", 4.0, seed=12)
        F._speechy_audio(ep_dir / "audio" / "stems" / "VO.wav", 8.0, seed=11)
        F._speechy_audio(ep_dir / "audio" / "stems" / "SFX.wav", 8.0, seed=13)
        prop = ep_dir / "assets" / "ship_hull.glb"
        prop.write_bytes(b"glTF-binary-stub")
        C.write_json(ep_dir / "episode_timeline.json", {
            "fps": F.FPS,
            "total_frames": int(8.0 * F.FPS),
            "shots": [
                {"id": "S01", "start_frame": 0, "end_frame": 96, "scene_type": "character_intro",
                 "characters": [{"id": "host"}]},
                {"id": "S02", "start_frame": 96, "end_frame": 192, "scene_type": "diagram_explain",
                 "characters": [{"id": "host"}]},
            ],
        })
        C.write_json(ep_dir / "audio" / "timeline_lock.json", {
            "fps": F.FPS,
            "locked_total_frames": int(8.0 * F.FPS),
            "shots": [
                {"shot_id": "S01", "voice_seconds": 4.0},
                {"shot_id": "S02", "voice_seconds": 4.0},
            ],
        })
        iter_ep = self.tmp / "runs" / "RUN_EP_PROV" / "iter_01"
        pk_ep = build_pack(self.videos["good"], iter_ep, "RUN_EP_PROV", episode_dir=ep_dir)
        audio_m = C.load_json(pk_ep / "audio_metrics.json")
        self.assertTrue(audio_m.get("stems"), audio_m)
        C.write_json(iter_ep / "artifact_visual_review.json", visual_review(V.Pack(pk_ep)))

        # Unlicensed prop in episode/assets -> provenance MUST fail (status=='rejected')
        proc_bad = subprocess.run(
            [PY, str(ROOT / "tools" / "artifact_qa_gate.py"), "--pack", str(pk_ep),
             "--visual-review", str(iter_ep / "artifact_visual_review.json"),
             "--episode-dir", str(ep_dir), "--output", str(iter_ep / "artifact_verdict_bad.json")],
            env=_test_env(), capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.assertEqual(proc_bad.returncode, 0, proc_bad.stderr)
        bad_v = C.load_json(iter_ep / "artifact_verdict_bad.json")
        self.assertEqual(bad_v["status"], "rejected")
        self.assertEqual(next(c["status"] for c in bad_v["checks"] if c["check"] == "provenance"), "failed")

        # Add valid SHA-256 + URL + license provenance doc -> provenance & reproducibility_manifest both PASS
        C.write_json(ep_dir / "assets" / "provenance.json", {
            "assets": [{
                "file": "ship_hull.glb",
                "sha256": C.sha256_file(prop),
                "license": "CC0-1.0",
                "source_url": "https://polyhaven.com/a/ship_hull",
            }],
        })
        proc_ok = subprocess.run(
            [PY, str(ROOT / "tools" / "artifact_qa_gate.py"), "--pack", str(pk_ep),
             "--visual-review", str(iter_ep / "artifact_visual_review.json"),
             "--episode-dir", str(ep_dir), "--output", str(iter_ep / "artifact_verdict.json")],
            env=_test_env(), capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.assertEqual(proc_ok.returncode, 0, proc_ok.stderr)
        ok_v = C.load_json(iter_ep / "artifact_verdict.json")
        self.assertEqual(ok_v["status"], "approved")
        for ck in ("provenance", "reproducibility_manifest"):
            self.assertEqual(next(c["status"] for c in ok_v["checks"] if c["check"] == ck), "passed")

        # 3. Fuzzy templated boilerplate observation (varied only by trailing index) must fail editorial validation
        pack_good = self.pack("good")
        fuzzy = grounded_editorial_approval(pack_good)
        for idx, obs in enumerate(fuzzy["timecoded_observations"]):
            obs["observation"] = f"The primary subject remains well framed with clear readable contrast in beat {idx}."
        res_fuzzy = self.validate(fuzzy, pack_good, "editorial_fuzzy_boilerplate.json")
        self.assertFalse(res_fuzzy.valid)
        self.assertTrue(any("near-duplicate templated" in e for e in res_fuzzy.errors), res_fuzzy.errors)

        # 4. Out-of-run ledger mismatch rejects tampered pack manifest
        led_dir = self.tmp / "ledger"
        old_led = os.environ.get("VEBAY_QA_LEDGER_DIR")
        os.environ["VEBAY_QA_LEDGER_DIR"] = str(led_dir)
        try:
            led_file = C.ledger_path_for("RUN_EP_PROV", 1, allow_test_override=True)
            C.write_json(led_file, {
                "run_id": "RUN_EP_PROV", "iteration": 1, "pack_nonce": V.Pack(pk_ep).pack_nonce,
                "video_sha256": V.Pack(pk_ep).video_sha, "pack_manifest_sha256": "0" * 64,
                "worktree_mutated_by_reviewer": False,
            })
            self.assertTrue(any("ledger" in e for e in V.Pack(pk_ep).integrity_errors()))
        finally:
            if old_led is None:
                os.environ.pop("VEBAY_QA_LEDGER_DIR", None)
            else:
                os.environ["VEBAY_QA_LEDGER_DIR"] = old_led

    def test_23_round3_regressions_reserved_ext_fake_prov_pub_flag_and_baseline_cleanup(self):
        # 1. Windows reserved device names with extensions must be rejected
        for bad_id in ("CON.txt", "NUL.log", "COM1.qa", "prn.1"):
            with self.assertRaises(ValueError):
                C.validate_run_id(bad_id)

        # 2. Forged publication_approved=True with human_review='pending' is rejected by loop guard
        pub_forge_root = self.tmp / "runs" / "RUN_PUB_FORGE"
        C.write_json(pub_forge_root / "iter_01" / "final_qa_status.json", valid_final_status(
            "RUN_PUB_FORGE", 1, development_candidate=True, publication_approved=True,
            editorial="approved", human_review="pending",
        ))
        self.assertEqual(L.decide(pub_forge_root)["decision"], "stop_qa_unavailable")

        # 3. Baseline pack has no raw A.mp4/B.mp4 leaks and cleanup plan succeeds cleanly
        iter_ab, pack_ab = self.fresh_iter("RUN_AB_CLEAN", video="good", baseline="zoom")
        self.assertEqual(list((pack_ab.dir / "blind_ab").glob("*.mp4")), [])
        C.write_json(iter_ab / "final_qa_status.json", valid_final_status("RUN_AB_CLEAN", 1))
        self.assertEqual(CL.plan(iter_ab.parent)["status"], "ready")

        # 4. Registering an .mp4 in disposables.json is always refused
        mp4_cand = iter_ab / "preview.mp4"
        mp4_cand.write_bytes(b"MP4")
        C.write_json(iter_ab / "disposables.json", {"run_id": "RUN_AB_CLEAN", "entries": [
            {"path": str(mp4_cand), "kind": "tmp", "disposable": True, "created_by_run": "RUN_AB_CLEAN"},
        ]})
        self.assertEqual(CL.plan(iter_ab.parent)["status"], "refused")

        # 5. Fake provenance JSON (wrong hash OR aggregate hashes without per-asset record) is rejected
        ep_fake = self.tmp / "episodes" / "EP_FAKE_HASH"
        (ep_fake / "assets").mkdir(parents=True, exist_ok=True)
        a_glb = ep_fake / "assets" / "model_a.glb"
        b_glb = ep_fake / "assets" / "model_b.glb"
        a_glb.write_bytes(b"real-bytes-a")
        b_glb.write_bytes(b"real-bytes-b")
        C.write_json(ep_fake / "assets" / "provenance.json", {
            "hashes": [C.sha256_file(a_glb), C.sha256_file(b_glb)],
            "license": "CC0", "source_url": "https://example.com/unrelated",
        })
        iter_fk, pk_fk = self.fresh_iter("RUN_FAKE_HASH")
        C.write_json(iter_fk / "artifact_visual_review.json", visual_review(pk_fk))
        subprocess.run(
            [PY, str(ROOT / "tools" / "artifact_qa_gate.py"), "--pack", str(pk_fk.dir),
             "--visual-review", str(iter_fk / "artifact_visual_review.json"),
             "--episode-dir", str(ep_fake), "--output", str(iter_fk / "artifact_verdict.json")],
            env=_test_env(), check=True, capture_output=True, text=True,
        )
        fk_v = C.load_json(iter_fk / "artifact_verdict.json")
        self.assertEqual(next(c["status"] for c in fk_v["checks"] if c["check"] == "provenance"), "failed")

        # 6. Two-phase all-or-nothing cleanup: late TOCTOU on entry #2 must NOT delete entry #1
        run_2p = self.tmp / "runs" / "RUN_TWOPHASE"
        iter_2p, _pk_2p = self.fresh_iter("RUN_TWOPHASE")
        C.write_json(iter_2p / "final_qa_status.json", valid_final_status("RUN_TWOPHASE", 1))
        f1 = iter_2p / "scratch_one.bin"
        f2 = iter_2p / "scratch_two.bin"
        f1.write_bytes(b"AAAA1111")
        f2.write_bytes(b"BBBB2222")
        C.write_json(iter_2p / "disposables.json", {"run_id": "RUN_TWOPHASE", "entries": [
            {"path": str(f1), "kind": "tmp", "disposable": True, "created_by_run": "RUN_TWOPHASE"},
            {"path": str(f2), "kind": "tmp", "disposable": True, "created_by_run": "RUN_TWOPHASE"},
        ]})
        plan_2p = CL.plan(run_2p)
        self.assertEqual(plan_2p["status"], "ready")
        C.write_json(run_2p / "cleanup_manifest.json", plan_2p)
        f2.write_bytes(b"CCCC2222")  # same size, mutated after plan()
        rep_2p = CL.execute(run_2p / "cleanup_manifest.json")
        self.assertEqual(rep_2p["status"], "refused")
        self.assertTrue(f1.exists() and f2.exists(), "entry #1 must remain untouched when entry #2 fails TOCTOU")

        # 7. Stale dev_manifest with mismatched run_id is rejected by run_qa_v23.py
        stale_dm = self.tmp / "stale_dev_manifest.json"
        C.write_json(stale_dm, {"run_id": "WRONG_RUN", "iteration": 1, "changed_files": ["GEMINI.md"]})
        p_dm = subprocess.run(
            [PY, str(ROOT / "tools" / "run_qa_v23.py"), "--video", str(self.videos["good"]),
             "--run-id", "RUN_DM_CHECK", "--iteration", "1", "--dev-manifest", str(stale_dm)],
            env=_test_env(), capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.assertEqual(p_dm.returncode, 3)
        self.assertIn("dev_manifest identity", p_dm.stderr)

    def test_24_reviewer_finding_id_disambiguation_and_boxed_canary_sheet(self):
        import run_qa_v23 as R
        from PIL import Image

        iter_dir, pack = self.fresh_iter("RUN_DUP_FINDING")
        with Image.open(pack.dir / "contact_sheet.jpg") as sheet_im:
            # Boxed canary header raises top strip height to >= 128px with pure white bordered boxes
            self.assertGreaterEqual(sheet_im.height, 400)
            px_white_sample = sheet_im.getpixel((175, 55))
            self.assertGreater(sum(px_white_sample), 600)

        write_exec_record(pack)
        dup_finding_base = {
            "id": "T233", "severity": "P2", "file": "engine/a.py", "line_or_symbol": "L10",
            "evidence": "First issue", "reproduction": "python -m unittest", "expected": "x", "actual": "bad1",
            "suggested_fix": "fix 1", "root_cause_key": "tech:issue_one",
        }
        second_distinct = {
            "id": "T233", "severity": "P2", "file": "engine/b.py", "line_or_symbol": "L20",
            "evidence": "Second distinct issue", "reproduction": "python -m unittest", "expected": "y", "actual": "bad2",
            "suggested_fix": "fix 2", "root_cause_key": "tech:issue_two",
        }
        raw_tech = technical_approved(pack, write_attestation=False)
        raw_tech["status"] = "rejected"
        raw_tech["findings"] = [dup_finding_base, dict(dup_finding_base), second_distinct]
        tech_path = iter_dir / "technical_verdict.json"
        C.write_json(tech_path, raw_tech)

        # Direct validator must STILL reject raw duplicate IDs fail-closed
        raw_res = V.validate_file(tech_path, pack.dir)
        self.assertFalse(raw_res.valid)
        self.assertTrue(any("duplicate findings.id" in e for e in raw_res.errors), raw_res.errors)

        # Orchestrator sanitizer drops exact dup and renumbers second distinct T233 -> T234
        log: dict = {}
        R._sanitize_reviewer_finding_ids(tech_path, "technical", log)
        sanitized = C.load_json(tech_path)
        ids = [f["id"] for f in sanitized["findings"]]
        self.assertEqual(ids, ["T233", "T234"])
        clean_res = V.validate_file(tech_path, pack.dir)
        self.assertTrue(clean_res.valid, clean_res.errors)
        self.assertEqual(clean_res.effective_status, "rejected")

    def test_25_attested_checks_cover_js_syntax_and_tampered_source_closure(self):
        import run_qa_v23 as R
        from tools.stage_malacca_3d_slice import _is_runtime_dep_path, build_source_closure_manifest

        self.assertTrue(_is_runtime_dep_path("backend/local_studio_api.py"))
        self.assertTrue(_is_runtime_dep_path("frontend/src/types.ts"))
        self.assertFalse(_is_runtime_dep_path("frontend/dist/index.html"))

        iter_dir, pack = self.fresh_iter("RUN_ATTEST_JS_CLOSURE")
        changed = ["engine/cinematic_earth_web/runtime.js", "tools/qa_v23_schemas.py"]
        closure = build_source_closure_manifest(changed, root=ROOT)
        closure["changed_files_sha256"]["tools/qa_v23_schemas.py"]["sha256"] = "0" * 64
        C.write_json(iter_dir / "dev_manifest.json", {
            "run_id": pack.run_id,
            "iteration": pack.iteration,
            "changed_files": changed,
            "source_closure": closure,
        })
        orig_runner = R.subprocess.run

        def fast_run(cmd, *args, **kwargs):
            if len(cmd) >= 3 and cmd[1:3] == ["-m", "unittest"]:
                return subprocess.CompletedProcess(cmd, 0, "Ran 1 test in 0.01s\n\nOK\n", "")
            return orig_runner(cmd, *args, **kwargs)

        orig_fn = R.subprocess.run
        R.subprocess.run = fast_run
        try:
            rec = R.run_attested_technical_checks(iter_dir, pack)
        finally:
            R.subprocess.run = orig_fn
        checks_by_name = {c["check"]: c for c in rec["commands"]}
        self.assertIn("js_syntax", checks_by_name)
        self.assertEqual(checks_by_name["js_syntax"]["exit_code"], 0)
        self.assertIn("source_closure", checks_by_name)
        self.assertNotEqual(checks_by_name["source_closure"]["exit_code"], 0)
        self.assertIn("source_closure", rec["failed_checks"])

    def test_26_artifact_qa_gate_accepts_locked_owner_voice_and_audit_report(self):
        import artifact_qa_gate as AG
        import hashlib

        iter_dir, pack = self.fresh_iter("RUN_OWNER_VOICE_QA")
        with tempfile.TemporaryDirectory() as ep_tmp:
            ep_dir = Path(ep_tmp) / "EP_OWNER_QA"
            audio_dir = ep_dir / "audio"
            rep_dir = ep_dir / "reports"
            audio_dir.mkdir(parents=True, exist_ok=True)
            rep_dir.mkdir(parents=True, exist_ok=True)
            ref_sha = hashlib.sha256(b"owner-ref-sample").hexdigest()
            (audio_dir / "voice_config.json").write_text(
                json.dumps({
                    "provider": "vieneu",
                    "mode": "v3turbo",
                    "voice_id": "Phất Bậy",
                    "voice_label": "Giọng chính chủ (Phất Bậy)",
                    "owner_voice_active": True,
                    "voice_profile": "owner_cloned_v3turbo",
                    "phonetic_engine": "v23_2_multipref_presence_pause",
                    "ref_sha256": ref_sha,
                }, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            (audio_dir / "tts_manifest.json").write_text(
                json.dumps({
                    "status": "READY",
                    "provider": "vieneu",
                    "owner_voice_active": True,
                    "voice_profile": "owner_cloned_v3turbo",
                    "phonetic_engine": "v23_2_multipref_presence_pause",
                    "ref_sha256": ref_sha,
                    "config": {"provider": "vieneu", "mode": "v3turbo", "voice_id": "Phất Bậy", "speed": 1.0},
                    "shots": [{"shot_id": "SHOT_01", "provider": "vieneu", "voice_id": "Phất Bậy"}],
                }, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            (rep_dir / "Audit_Report.md").write_text(
                "\n".join([
                    "# VEBAY Production Audit Report",
                    "- owner_voice_active = true",
                    '- voice_profile = "owner_cloned_v3turbo"',
                    '- phonetic_engine = "v23_2_multipref_presence_pause"',
                    f'- ref_sha256 = "{ref_sha}"',
                ]),
                encoding="utf-8",
            )
            b_ok = AG.Builder(pack)
            AG.automated(b_ok, ep_dir, None, expect_mono=False)
            self.assertEqual(b_ok.checks["provenance"]["status"], "passed", b_ok.checks["provenance"])
            self.assertIn("owner_cloned_v3turbo", b_ok.checks["provenance"]["evidence"])
            self.assertIn("owner_voice_active=True", b_ok.checks["provenance"]["evidence"])

            # Negative: mismatched ref_sha256 in Audit_Report.md must fail provenance
            (rep_dir / "Audit_Report.md").write_text(
                "- owner_voice_active = true\n- voice_profile = \"owner_cloned_v3turbo\"\n"
                "- phonetic_engine = \"v23_2_multipref_presence_pause\"\n- ref_sha256 = \"" + ("0" * 64) + "\"\n",
                encoding="utf-8",
            )
            b_bad = AG.Builder(pack)
            AG.automated(b_bad, ep_dir, None, expect_mono=False)
            self.assertEqual(b_bad.checks["provenance"]["status"], "failed")
            self.assertTrue(any(f["root_cause_key"] == "artifact:voice_provenance_invalid" for f in b_bad.findings))


if __name__ == "__main__":
    unittest.main()
