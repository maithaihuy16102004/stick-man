"""VEBAY V23 QA orchestrator: pack -> artifact visual -> artifact gate -> technical
-> (blind A/B) -> editorial -> validate -> aggregate -> loop guard.

Feature flag: VEBAY_QA_PROTOCOL=v23 (default). Set VEBAY_QA_PROTOCOL=v22 to keep
the legacy flow; this script then refuses to run so the two never mix.

Security / anti-rubber-stamp properties:
  * run_id is regex-validated and strictly contained under reports/qa_runs/;
  * pack manifest SHA-256 is pinned in orchestrator_log.json right after build;
  * blind A/B runs in an isolated temporary directory outside the repo while
    blind_ab_identity.sealed.json and baseline_comparison.json are moved aside;
  * technical QA executes real attested syntax/schema/unittest checks first and
    records technical_execution_record.json, which validate_qa_verdict.py checks.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_v23_common as C  # noqa: E402
if str(C.ROOT) not in sys.path:
    sys.path.insert(0, str(C.ROOT))
from engine.audio_ducking import (  # noqa: E402
    DELIVERY_LUFS_RANGE,
    DELIVERY_TRUE_PEAK_CEILING_DBTP,
    evaluate_delivery_loudness,
)
import validate_qa_verdict as V  # noqa: E402

ROOT = C.ROOT
QA_RUNS_ROOT = (ROOT / "reports" / "qa_runs").resolve()
FALLBACK = ROOT / "scripts" / "codex_fallback.ps1"
PROMPTS = ROOT / "prompts"


def log_event(_store: dict, step: str, **data) -> None:
    _store.setdefault("steps", []).append({"step": step, "at": _dt.datetime.now(_dt.timezone.utc).isoformat(), **data})


def worktree_fingerprint(active_episode_dir: Path | None = None) -> str:
    proc = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=ROOT,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    diff = subprocess.run(["git", "diff", "--no-ext-diff"], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    cached = subprocess.run(["git", "diff", "--cached", "--no-ext-diff"], cwd=ROOT, capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    if proc.returncode != 0 or diff.returncode != 0 or cached.returncode != 0:
        raise RuntimeError("git status/diff failed during worktree_fingerprint")
    active_ep_rel = None
    if active_episode_dir is not None:
        ep_res = active_episode_dir.resolve()
        if C.is_within(ep_res, ROOT):
            active_ep_rel = ep_res.relative_to(ROOT).as_posix() + "/"
    lines = []
    untracked_hashes = []
    for ln in proc.stdout.splitlines():
        norm = ln.replace("\\", "/")
        if "reports/qa_runs/" in norm or ".vebay/" in norm:
            continue
        rel_part = ln[3:].strip().strip('"').replace("\\", "/")
        if rel_part.startswith("episodes/") and (active_ep_rel is None or not rel_part.startswith(active_ep_rel)):
            continue
        lines.append(ln)
        if ln.startswith("?? "):
            full = (ROOT / rel_part).resolve()
            if C.is_within(full, ROOT) and full.is_file():
                st = full.stat()
                sig = C.sha256_file(full) if st.st_size <= 25_000_000 else f"size={st.st_size}:mtime={st.st_mtime_ns}"
                untracked_hashes.append(f"{rel_part}:{sig}")
    payload = "\n".join(lines) + "\n--\n" + "\n".join(sorted(untracked_hashes)) + "\n--\n" + diff.stdout + "\n--\n" + cached.stdout
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def strict_schema_copy(gate: str, target_dir: Path) -> Path:
    schema = C.load_schema(gate)
    schema.pop("$schema", None)
    out = target_dir / "_codex" / f"{gate}.schema.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(schema, ensure_ascii=False), encoding="utf-8")
    return out


def _write_ledger(pack: V.Pack, mutated: bool, exec_record_path: Path | None = None) -> None:
    led_path = C.ledger_path_for(
        pack.run_id, int(pack.iteration),
        allow_test_override=bool(pack.manifest.get("test_mode")),
    )
    payload = {
        "run_id": pack.run_id,
        "iteration": int(pack.iteration),
        "pack_nonce": pack.pack_nonce,
        "video_sha256": pack.video_sha,
        "pack_manifest_sha256": C.sha256_file(pack.manifest_path),
        "execution_record_sha256": C.sha256_file(exec_record_path) if (exec_record_path and exec_record_path.exists()) else None,
        "worktree_mutated_by_reviewer": bool(mutated),
        "recorded_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
    }
    C.write_json(led_path, payload)


def _pack_context_appendix(pack: V.Pack) -> str:
    scene_slim = {k: v for k, v in pack.scene.items() if k not in ("frames", "thresholds")}
    audio = C.load_json(pack.dir / "audio_metrics.json") if (pack.dir / "audio_metrics.json").exists() else {}
    subs = C.load_json(pack.dir / "subtitle_timeline.json") if (pack.dir / "subtitle_timeline.json").exists() else {}
    blanks = pack.events.get("blank_runs", [])
    return (
        "\n## Dữ liệu JSON của pack (đã trích sẵn, không cần gọi tool đọc file)\n"
        f"### safe_zone\n```json\n{json.dumps(pack.manifest.get('safe_zone'), ensure_ascii=False)}\n```\n"
        f"### blank_runs\n```json\n{json.dumps(blanks, ensure_ascii=False)}\n```\n"
        f"### scene_metrics\n```json\n{json.dumps(scene_slim, ensure_ascii=False)}\n```\n"
        f"### audio_metrics\n```json\n{json.dumps(audio, ensure_ascii=False)}\n```\n"
        f"### subtitle_timeline\n```json\n{json.dumps(subs, ensure_ascii=False)}\n```\n"
    )


def _frame_index_appendix(pack: V.Pack, sheet_names: list[str]) -> str:
    lines = ["", "## Thứ tự ảnh đính kèm (dùng đúng tên sheet này trong `vision_canaries` & `images_reviewed`)"]
    for idx, sname in enumerate(sheet_names, start=1):
        lines.append(f"  {idx}. `{sname}`")
    lines.append("")
    lines.append("## Bảng ánh xạ thumbnail -> `(timecode, frame_path)` hợp lệ của pack")
    for fr in pack.scene.get("frames", []):
        tag = f"{'F' if fr['kind'] == 'frame' else 'H'}{fr['index']:04d}"
        lines.append(f"  - {tag} | `{fr['timecode']}` | `{fr['path']}`")
    return "\n".join(lines) + "\n"


def fill(template: str, values: dict) -> str:
    for key, value in values.items():
        template = template.replace(f"<{key}>", str(value))
    return template


def _measure_wav_loudnorm(wav_path: Path) -> tuple[float, float]:
    """Recompute BS.1770 integrated LUFS and true peak directly from WAV using ffmpeg loudnorm."""
    null_out = "NUL" if os.name == "nt" else "/dev/null"
    proc = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-nostats", "-i", str(wav_path),
            "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json",
            "-f", "null", null_out,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    matches = re.findall(r"\{\s*\"input_i\".*?\}", proc.stderr, flags=re.S)
    if not matches:
        raise AssertionError(f"loudnorm JSON missing when inspecting {wav_path}")
    vals = json.loads(matches[-1])
    lufs = float(vals["input_i"])
    tp = float(vals["input_tp"])
    if not (math.isfinite(lufs) and math.isfinite(tp)):
        raise AssertionError(f"Non-finite recomputed LUFS/dBTP from {wav_path}: {vals}")
    return lufs, tp


def _probe_av_durations(video_path: Path) -> tuple[float, float]:
    """Return (video_duration_s, audio_duration_s) via ffprobe."""
    proc = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration:stream=codec_type,duration",
            "-of", "json", str(video_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    probe = json.loads(proc.stdout)
    streams = {s.get("codec_type"): s for s in (probe.get("streams") or []) if isinstance(s, dict)}
    v_st = streams.get("video") or {}
    a_st = streams.get("audio") or {}
    fmt_dur = float((probe.get("format") or {}).get("duration") or 0.0)
    v_dur = float(v_st.get("duration") or fmt_dur or 0.0)
    a_dur = float(a_st.get("duration") or fmt_dur or 0.0)
    if not ("video" in streams and "audio" in streams) or v_dur <= 0.0 or a_dur <= 0.0:
        raise AssertionError(f"Missing video/audio stream duration in {video_path}: {probe}")
    return v_dur, a_dur


def verify_episode_telemetry(episode_dir: Path | str, video_path: Path | str | None = None) -> dict:
    """Fail-closed verification of episode tile readiness, browser telemetry, multi-res HUD, and audio stems."""
    ep = Path(episode_dir).resolve()
    rep = ep / "reports"
    sat_p = rep / "satellite_quality_report.json"
    if not sat_p.is_file():
        raise FileNotFoundError(f"Missing satellite_quality_report.json: {sat_p}")
    sat = C.load_json(sat_p)
    if str(sat.get("status") or "") != "PASS":
        raise AssertionError(f"satellite_quality_report status != PASS: {sat.get('status')}")
    rd = dict(sat.get("readiness") or {})
    if int(rd.get("missing_tile_count") or 0) != 0 or int(rd.get("failed_tile_count") or 0) != 0:
        raise AssertionError(f"Satellite tile readiness failures: {rd}")
    if int(rd.get("loaded_tile_count") or 0) <= 0:
        raise AssertionError(f"No loaded satellite tiles recorded: {rd}")
    overzoom_shots = [s.get("shot_id") for s in (sat.get("shots") or []) if isinstance(s, dict) and s.get("overzoom")]
    if overzoom_shots:
        raise AssertionError(f"Satellite shot overzoom detected: {overzoom_shots}")

    br_p = rep / "cinematic_earth_browser.json"
    ce_rep = rep / "cinematic_earth_report.json"
    if ce_rep.is_file() and not br_p.is_file():
        raise FileNotFoundError(f"Missing cinematic_earth_browser.json beside {ce_rep}")
    browser_frames = 0
    max_collisions = 0
    overzoom_frames = 0
    if br_p.is_file():
        br = C.load_json(br_p)
        if str(br.get("status") or "") != "PASS":
            raise AssertionError(f"cinematic_earth_browser status != PASS: {br.get('status')}")
        if br.get("errors"):
            raise AssertionError(f"cinematic_earth_browser errors: {br.get('errors')}")
        if int(br.get("unloaded_frame_count") or 0) != 0:
            raise AssertionError(f"Unloaded Cesium tile frames: {br.get('unloaded_frame_count')}")
        trace = [f for f in (br.get("camera_trace") or []) if isinstance(f, dict)]
        browser_frames = len(trace)
        if browser_frames == 0:
            raise AssertionError("cinematic_earth_browser camera_trace is empty")
        max_collisions = max(int(f.get("hud_collisions") or 0) for f in trace)
        overzoom_frames = sum(1 for f in trace if bool(f.get("effective_raster_overzoom")))
        if max_collisions != 0:
            raise AssertionError(f"Browser HUD collisions > 0: {max_collisions}")
        if overzoom_frames != 0:
            raise AssertionError(f"Effective raster overzoom frames > 0: {overzoom_frames}")

    stems_rep_p = rep / "audio_stems_report.json"
    duck_rep_p = rep / "audio_ducking_report.json"
    if not stems_rep_p.is_file() or not duck_rep_p.is_file():
        raise FileNotFoundError(f"Missing audio stem/ducking reports in {rep}")
    stems_dir = ep / "audio" / "stems"
    stem_frames: dict[str, int] = {}
    for stem_name in ("VO.wav", "SFX.wav", "AMBIENCE.wav", "MASTER.wav"):
        sp = stems_dir / stem_name
        if not sp.is_file():
            raise FileNotFoundError(f"Missing stereo stem: {sp}")
        with wave.open(str(sp), "rb") as wf:
            nframes = int(wf.getnframes())
            if wf.getnchannels() != 2 or wf.getframerate() != 48000 or nframes <= 0:
                raise AssertionError(
                    f"Invalid stem format {sp.name}: ch={wf.getnchannels()} sr={wf.getframerate()} frames={nframes}"
                )
            stem_frames[stem_name] = nframes
    if not (stem_frames["VO.wav"] == stem_frames["SFX.wav"] == stem_frames["AMBIENCE.wav"]):
        raise AssertionError(f"Audio stem sample-count mismatch across VO/SFX/AMBIENCE: {stem_frames}")
    if abs(stem_frames["MASTER.wav"] - stem_frames["VO.wav"]) > 4800:
        raise AssertionError(f"MASTER.wav duration diverges from VO stem (>0.10s): {stem_frames}")

    duck = C.load_json(duck_rep_p)
    stems_rep = C.load_json(stems_rep_p)
    master_sha = C.sha256_file(stems_dir / "MASTER.wav")
    if str(stems_rep.get("master_sha256") or "") != master_sha:
        raise AssertionError(
            f"Stale audio_stems_report.json master_sha256 mismatch: {stems_rep.get('master_sha256')!r} != {master_sha!r}"
        )
    if str(duck.get("master_sha256") or "") != master_sha:
        raise AssertionError(
            f"Stale audio_ducking_report.json master_sha256 mismatch: {duck.get('master_sha256')!r} != {master_sha!r}"
        )
    if bool(duck.get("sfx_masking_vo", False)):
        raise AssertionError("audio_ducking_report flagged sfx_masking_vo=True")
    if tuple(float(x) for x in (duck.get("loudness_target_lufs") or ())) != DELIVERY_LUFS_RANGE:
        raise AssertionError(f"Ducking report loudness_target_lufs diverges from canonical policy: {duck.get('loudness_target_lufs')}")
    if float(duck.get("true_peak_ceiling_dbtp") or 0.0) != DELIVERY_TRUE_PEAK_CEILING_DBTP:
        raise AssertionError(f"Ducking report true_peak_ceiling_dbtp diverges from canonical policy: {duck.get('true_peak_ceiling_dbtp')}")
    if duck.get("lufs_within_range") is not True or duck.get("true_peak_ok") is not True:
        raise AssertionError(f"Ducking report failed loudness/true_peak flags: lufs_ok={duck.get('lufs_within_range')} tp_ok={duck.get('true_peak_ok')}")

    lufs = duck.get("integrated_lufs") if duck.get("integrated_lufs") is not None else stems_rep.get("integrated_lufs")
    tp = duck.get("true_peak_dbtp") if duck.get("true_peak_dbtp") is not None else stems_rep.get("true_peak_dbtp")
    if lufs is None or tp is None or not (math.isfinite(float(lufs)) and math.isfinite(float(tp))):
        raise AssertionError(f"Unmeasured or non-finite LUFS/dBTP: lufs={lufs!r}, tp={tp!r}")
    rep_eval = evaluate_delivery_loudness(float(lufs), float(tp))
    if not rep_eval["lufs_within_range"]:
        raise AssertionError(f"Integrated LUFS out of target range {list(DELIVERY_LUFS_RANGE)}: {lufs}")
    if not rep_eval["true_peak_ok"]:
        raise AssertionError(f"True peak exceeds {DELIVERY_TRUE_PEAK_CEILING_DBTP} dBTP: {tp}")

    recomp_lufs, recomp_tp = _measure_wav_loudnorm(stems_dir / "MASTER.wav")
    recomp_eval = evaluate_delivery_loudness(recomp_lufs, recomp_tp)
    if not recomp_eval["lufs_within_range"]:
        raise AssertionError(f"Recomputed MASTER.wav LUFS out of range {list(DELIVERY_LUFS_RANGE)}: {recomp_lufs}")
    if not recomp_eval["true_peak_ok"]:
        raise AssertionError(f"Recomputed MASTER.wav true peak exceeds {DELIVERY_TRUE_PEAK_CEILING_DBTP}: {recomp_tp}")
    if abs(recomp_lufs - float(lufs)) > 0.25 or abs(recomp_tp - float(tp)) > 0.25:
        raise AssertionError(
            f"Reported loudness ({lufs}, {tp}) diverges from recomputed MASTER.wav ({recomp_lufs}, {recomp_tp})"
        )

    vid_p = Path(video_path).resolve() if video_path else (ep / "renders" / "animatic_540p30.mp4")
    if not vid_p.is_file():
        raise FileNotFoundError(f"Missing rendered MP4 for A/V duration verification: {vid_p}")
    video_dur_s, mp4_audio_dur_s = _probe_av_durations(vid_p)
    master_dur_s = stem_frames["MASTER.wav"] / 48000.0
    if abs(master_dur_s - video_dur_s) > 0.10 or abs(mp4_audio_dur_s - video_dur_s) > 0.10:
        raise AssertionError(
            f"Audio/video duration mismatch (>0.10s): video={video_dur_s:.3f}s mp4_audio={mp4_audio_dur_s:.3f}s master={master_dur_s:.3f}s"
        )

    node_bin = shutil.which("node")
    if not node_bin:
        raise FileNotFoundError("node binary required for multires HUD check")
    mr_js = (
        "const fs=require('node:fs'), vm=require('node:vm'), path=require('node:path'); "
        "vm.runInThisContext(fs.readFileSync(path.resolve('engine/cinematic_earth_web/entity3d_runtime.js'),'utf8')); "
        "vm.runInThisContext(fs.readFileSync(path.resolve('engine/cinematic_earth_web/lighting_atmosphere.js'),'utf8')); "
        "const rt=globalThis.VebayEntity3DRuntime, oz=globalThis.VebayLightingAtmosphere.evaluateRasterOverzoom; "
        "for (const [w,h] of [[540,960],[720,1280],[1080,1920]]) { "
        "  const ov = rt.solveHudLayout({candidates:[{id:'big',x:w*.5,y:h*.6,width:Math.round(w*.74),height:Math.round(h*.25),priority:100,allowHorizontalShift:false}],widthPx:w,heightPx:h}); "
        "  if (ov.placements.big.visible) throw new Error('oversized 0.74W not rejected at '+w); "
        "  const ok = rt.solveHudLayout({candidates:[{id:'cut',x:w*.5,y:h*.595,width:Math.round(w*.66),height:Math.round(h*.245),priority:100,minYFrac:0.46,maxYFrac:0.745,allowHorizontalShift:false}],widthPx:w,heightPx:h}); "
        "  const p = ok.placements.cut; "
        "  if (!p.visible || ok.collisions !== 0 || p.box.minX < w*0.144 || p.box.maxX > w*0.836 || p.box.minY < h*0.164 || p.box.maxY > h*0.753) throw new Error('safe zone failed at '+w+': '+JSON.stringify(p)); "
        "} "
        "if (!oz({rangeM:2500,latDeg:1.2,fovDeg:44,viewportHeightPx:960,maxNativeZoom:8,activeRasterAlpha:0.85,hasCoastalStage:true,showCoast:true}).effective_raster_overzoom) throw new Error('overzoom failed'); "
        "console.log('MULTIRES_TELEMETRY_OK');"
    )
    mproc = subprocess.run([node_bin, "-e", mr_js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False)
    if mproc.returncode != 0 or "MULTIRES_TELEMETRY_OK" not in mproc.stdout:
        raise AssertionError(f"Multires telemetry check failed: {mproc.stderr or mproc.stdout}")

    return {
        "episode": ep.name,
        "loaded_tiles": int(rd.get("loaded_tile_count") or 0),
        "browser_frames": browser_frames,
        "max_hud_collisions": max_collisions,
        "overzoom_frames": overzoom_frames,
        "integrated_lufs": round(float(recomp_lufs), 2),
        "true_peak_dbtp": round(float(recomp_tp), 2),
        "video_sha256": C.sha256_file(vid_p),
        "audio_master_wav_sha256": master_sha,
        "master_duration_s": round(master_dur_s, 3),
        "video_duration_s": round(video_dur_s, 3),
        "multires_ok": True,
    }


def _validate_dev_manifest(dev: object, expected_run_id: str, expected_iteration: int) -> list[str]:
    errors: list[str] = []
    if not isinstance(dev, dict):
        return ["dev_manifest must be a JSON object"]
    if dev.get("run_id") != expected_run_id or dev.get("iteration") != expected_iteration:
        errors.append(
            f"dev_manifest identity ({dev.get('run_id')!r}, iter={dev.get('iteration')!r}) "
            f"!= active run ({expected_run_id!r}, iter={expected_iteration!r})"
        )
    changed = dev.get("changed_files")
    if not isinstance(changed, list):
        errors.append("dev_manifest.changed_files must be a list")
        return errors
    seen: set[str] = set()
    for raw in changed:
        if not isinstance(raw, str) or not raw.strip() or Path(raw).is_absolute():
            errors.append(f"invalid or absolute path in dev_manifest.changed_files: {raw!r}")
            continue
        cand = (ROOT / raw).resolve()
        if not C.is_within(cand, ROOT) or C.has_reparse_ancestor(cand, ROOT):
            errors.append(f"out-of-repo or symlink path in dev_manifest.changed_files: {raw!r}")
            continue
        if not cand.is_file():
            errors.append(f"missing file in dev_manifest.changed_files: {raw!r}")
            continue
        norm = os.path.normcase(str(cand))
        if norm in seen:
            errors.append(f"duplicate file in dev_manifest.changed_files: {raw!r}")
        seen.add(norm)
    return errors


def run_attested_technical_checks(run_dir: Path, pack: V.Pack) -> dict:
    """Execute mandatory technical checks directly and record attested ground truth."""
    dev = C.load_json(run_dir / "dev_manifest.json")
    manifest_errs = _validate_dev_manifest(dev, pack.run_id, int(pack.iteration))
    raw_changed = [str(p) for p in dev.get("changed_files", []) if isinstance(p, str)] if isinstance(dev, dict) else []
    changed: list[str] = []
    py_files: list[str] = []
    for p in raw_changed:
        cand = (ROOT / p).resolve()
        if C.is_within(cand, ROOT):
            changed.append(p)
            if p.endswith(".py") and cand.is_file():
                py_files.append(str(cand))
    if not py_files:
        py_files = [str(p) for p in (ROOT / "tools").glob("*.py") if "qa" in p.name or "editorial" in p.name]

    commands_record = []
    failed_checks = ["dev_manifest_binding"] if manifest_errs else []

    def _exec_step(check_name: str, cmd: list[str]) -> subprocess.CompletedProcess:
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        combined = proc.stdout + "\n" + proc.stderr
        commands_record.append({
            "check": check_name,
            "command": " ".join(cmd),
            "exit_code": proc.returncode,
            "output_sha256": C.sha256_text(combined),
            "tail": combined[-1200:],
        })
        if proc.returncode != 0:
            failed_checks.append(check_name)
        return proc

    def _parse_unittest_counts(uout: str, returncode: int) -> tuple[int, int, int]:
        m_ran = re.search(r"Ran\s+(\d+)\s+tests?", uout)
        ran_total = int(m_ran.group(1)) if m_ran else 0
        m_summary = re.search(r"(?:FAILED|OK)\s*\(([^)]+)\)", uout)
        n_fail = 0
        n_skip = 0
        if m_summary:
            for tok in re.findall(r"(?:failures|errors|unexpected successes)=(\d+)", m_summary.group(1)):
                n_fail += int(tok)
            for tok in re.findall(r"(?:skipped|expected failures)=(\d+)", m_summary.group(1)):
                n_skip += int(tok)
        if returncode != 0 and n_fail == 0:
            n_fail = max(1, ran_total)
        n_pass = max(0, ran_total - n_fail - n_skip)
        return n_pass, n_fail, n_skip

    _exec_step("syntax_build", [sys.executable, "-m", "py_compile", *py_files])
    _exec_step("schema_sync", [sys.executable, str(ROOT / "tools" / "qa_v23_schemas.py"), "--check"])

    # T003: Attested source_closure verification inside QA runner
    if isinstance(dev, dict) and isinstance(dev.get("source_closure"), dict):
        _exec_step(
            "source_closure",
            [
                sys.executable,
                "-c",
                (
                    "import json, sys; from pathlib import Path; "
                    "from tools.stage_malacca_3d_slice import verify_source_closure_manifest; "
                    "d = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')); "
                    "verify_source_closure_manifest(d['source_closure'], d['changed_files']); "
                    "print('SOURCE_CLOSURE_OK')"
                ),
                str(run_dir / "dev_manifest.json"),
            ],
        )
    elif changed and not C.is_test_mode():
        commands_record.append({
            "check": "source_closure",
            "command": "source_closure required in production dev_manifest",
            "exit_code": 1,
            "output_sha256": C.sha256_text("missing dev_manifest.source_closure"),
            "tail": "dev_manifest missing source_closure object",
        })
        failed_checks.append("source_closure")

    # T004: Attested JS syntax checks for modified/included .js/.mjs files
    js_files = [
        str((ROOT / rel).resolve())
        for rel in changed
        if rel.endswith((".js", ".mjs")) and (ROOT / rel).is_file()
    ]
    if js_files:
        node_bin = shutil.which("node")
        if node_bin:
            _exec_step(
                "js_syntax",
                [
                    node_bin,
                    "-e",
                    (
                        "const {execFileSync}=require('child_process'); "
                        "for (const f of process.argv.slice(1)) "
                        "execFileSync(process.execPath, ['--check', f], {stdio: 'pipe'}); "
                        "console.log('JS_SYNTAX_OK', process.argv.length - 1);"
                    ),
                    *js_files,
                ],
            )
        else:
            commands_record.append({
                "check": "js_syntax",
                "command": "node --check",
                "exit_code": 1,
                "output_sha256": C.sha256_text("node binary unavailable"),
                "tail": "node executable not found on PATH",
            })
            failed_checks.append("js_syntax")

    # T004: Non-mutating frontend TypeScript + Vite build check when frontend/ files are included
    if any(rel.replace("\\", "/").startswith("frontend/") for rel in changed):
        node_bin = shutil.which("node")
        tsc_bin = ROOT / "frontend" / "node_modules" / "typescript" / "bin" / "tsc"
        vite_bin = ROOT / "frontend" / "node_modules" / "vite" / "bin" / "vite.js"
        if node_bin and tsc_bin.is_file() and vite_bin.is_file():
            with tempfile.TemporaryDirectory() as tmp_dist:
                _exec_step(
                    "frontend_build",
                    [
                        node_bin,
                        "-e",
                        (
                            "const {execFileSync}=require('child_process'); "
                            "const [tsc, vite, cfg, fe, out] = process.argv.slice(1); "
                            "execFileSync(process.execPath, [tsc, '-p', cfg, '--noEmit'], {stdio: 'inherit'}); "
                            "execFileSync(process.execPath, [vite, 'build', fe, '--outDir', out, '--emptyOutDir'], {stdio: 'inherit'});"
                        ),
                        str(tsc_bin),
                        str(vite_bin),
                        str(ROOT / "frontend" / "tsconfig.json"),
                        str(ROOT / "frontend"),
                        tmp_dist,
                    ],
                )
        else:
            commands_record.append({
                "check": "frontend_build",
                "command": "tsc + vite build",
                "exit_code": 1,
                "output_sha256": C.sha256_text("frontend build dependencies missing"),
                "tail": "Missing node, typescript, or vite under frontend/node_modules",
            })
            failed_checks.append("frontend_build")

    test_modules = ["tests.test_qa_v23_acceptance", "tests.test_disk_guard"]
    has_backend_changed = False
    for rel in changed:
        norm = rel.replace("\\", "/")
        if norm.startswith("backend/"):
            has_backend_changed = True
        if (norm.startswith("tests/test_") or norm.startswith("backend/test_")) and norm.endswith(".py"):
            mod = norm[:-3].replace("/", ".")
            if mod != "backend.test_local_studio_api" and mod not in test_modules:
                test_modules.append(mod)
    uproc = _exec_step("unit_and_negative_tests", [sys.executable, "-m", "unittest", *test_modules, "-v"])
    passed_count, failed_count, skipped_count = _parse_unittest_counts(uproc.stdout + "\n" + uproc.stderr, uproc.returncode)

    if has_backend_changed and (ROOT / "backend" / "test_local_studio_api.py").is_file():
        bproc = _exec_step("backend_api", [sys.executable, "-m", "unittest", "backend.test_local_studio_api", "-v"])
        bp, bf, bs = _parse_unittest_counts(bproc.stdout + "\n" + bproc.stderr, bproc.returncode)
        passed_count += bp
        failed_count += bf
        skipped_count += bs

    ep_raw = (pack.manifest.get("inputs") or {}).get("episode_dir")
    vid_raw = (pack.manifest.get("video") or {}).get("path") or ""
    if ep_raw and (Path(ep_raw) / "reports" / "satellite_quality_report.json").is_file() and not C.is_test_mode():
        _exec_step(
            "episode_artifact_telemetry",
            [
                sys.executable,
                "-c",
                (
                    "import json, sys; from tools.run_qa_v23 import verify_episode_telemetry; "
                    "print(json.dumps(verify_episode_telemetry(sys.argv[1], sys.argv[2] or None), ensure_ascii=False))"
                ),
                str(ep_raw),
                str(vid_raw),
            ],
        )

    if passed_count <= 0 and "unit_and_negative_tests" not in failed_checks:
        failed_checks.append("unit_and_negative_tests")
    wt_fp = worktree_fingerprint(Path(ep_raw) if ep_raw else None)
    record = {
        "run_id": pack.run_id,
        "iteration": pack.iteration,
        "pack_nonce": pack.pack_nonce,
        "recorded_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "commands": commands_record,
        "tests_passed": passed_count,
        "tests_failed": failed_count,
        "tests_skipped": skipped_count,
        "failed_checks": sorted(set(failed_checks)),
        "worktree_fingerprint_before": wt_fp,
        "worktree_fingerprint_after": wt_fp,
        "worktree_mutated": False,
    }
    C.write_json(run_dir / "technical_execution_record.json", record)
    return record


def _technical_context_appendix(run_dir: Path, exec_record: dict) -> str:
    dev = C.load_json(run_dir / "dev_manifest.json")
    changed = [str(p) for p in dev.get("changed_files", []) if isinstance(p, str)]
    git_stat = subprocess.run(["git", "status", "--short"], cwd=ROOT, capture_output=True, text=True,
                              encoding="utf-8", errors="replace").stdout
    parts = [
        "\n## Bằng chứng thực thi test bắt buộc do Orchestrator ghi nhận (`technical_execution_record.json`)",
        f"```json\n{json.dumps(exec_record, ensure_ascii=False, indent=2)}\n```",
        "\n## Trạng thái thực tế `git status --short` của worktree (đối chiếu chống DEV giấu file ngoài `dev_manifest`)",
        f"```\n{git_stat[-8000:]}\n```",
        "\n## `dev_manifest.json`",
        f"```json\n{json.dumps(dev, ensure_ascii=False, indent=2)}\n```",
    ]
    max_inline_chars = 780_000
    inlined_chars = 0
    for rel in changed[:65]:
        full = (ROOT / rel).resolve()
        if C.is_within(full, ROOT) and full.is_file() and full.stat().st_size <= 120_000:
            try:
                txt = full.read_text(encoding="utf-8")
                numbered = "\n".join(f"{i:4d}: {ln}" for i, ln in enumerate(txt.splitlines(), 1))
                block = f"\n## FILE: `{rel}`\n```\n{numbered}\n```"
                if inlined_chars + len(block) <= max_inline_chars:
                    parts.append(block)
                    inlined_chars += len(block)
                else:
                    parts.append(
                        f"\n## FILE: `{rel}`\n"
                        f"(SHA-256 & size bound in dev_manifest.source_closure; omitted inline to keep prompt < 1M chars — readable directly in workdir.)"
                    )
            except UnicodeDecodeError:
                pass
    return "\n".join(parts) + "\n"


def _sanitize_reviewer_finding_ids(out: Path, gate: str, log: dict) -> None:
    """Dedupe exact identical findings and renumber accidental duplicate finding IDs while keeping schema regex."""
    if gate not in ("technical", "artifact_visual") or not out.exists():
        return
    try:
        data = json.loads(out.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return
    if not isinstance(data, dict):
        return
    findings = data.get("findings")
    if not isinstance(findings, list) or len(findings) <= 1:
        return

    prefix = "T" if gate == "technical" else "V"
    kept: list[dict] = []
    seen_fingerprints: set[tuple] = set()
    removed_dups = 0
    for item in findings:
        if not isinstance(item, dict):
            continue
        fp = (
            str(item.get("severity") or ""),
            str(item.get("file") or ""),
            str(item.get("line_or_symbol") or ""),
            str(item.get("check") or ""),
            str(item.get("timecode") or ""),
            str(item.get("frame_path") or ""),
            str(item.get("root_cause_key") or ""),
            str(item.get("actual") or item.get("evidence") or ""),
        )
        if fp in seen_fingerprints:
            removed_dups += 1
            continue
        seen_fingerprints.add(fp)
        kept.append(dict(item))

    existing_ids = {str(item.get("id") or "").strip() for item in kept if str(item.get("id") or "").strip()}
    seen_ids: set[str] = set()
    disambiguated: list[dict[str, str]] = []
    for item in kept:
        fid = str(item.get("id") or "").strip()
        if fid and fid not in seen_ids:
            seen_ids.add(fid)
            continue
        start_num = 1
        m = re.fullmatch(rf"{prefix}(\d{{3}})", fid)
        if m:
            start_num = int(m.group(1)) + 1
        candidate = None
        for offset in range(1, 1000):
            num = ((start_num - 1 + offset - 1) % 999) + 1
            cand = f"{prefix}{num:03d}"
            if cand not in existing_ids and cand not in seen_ids:
                candidate = cand
                break
        if candidate is None:
            continue
        disambiguated.append({"from": fid or "(empty)", "to": candidate})
        item["id"] = candidate
        existing_ids.add(candidate)
        seen_ids.add(candidate)

    if removed_dups or disambiguated:
        data["findings"] = kept
        C.write_json(out, data)
        log_event(log, f"codex:{gate}:sanitize_finding_ids", removed_exact_dups=removed_dups, renamed=disambiguated)


def run_codex(gate: str, prompt: str, images: list[Path], out: Path, run_dir: Path, args, log: dict,
              sandbox: str = "read-only", timeout_s: int = 1800, workdir: Path | None = None,
              schema_dir: Path | None = None) -> bool:
    schema = strict_schema_copy(gate, schema_dir or run_dir)
    cwd_dir = workdir or ROOT
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(FALLBACK),
           "exec", "--skip-git-repo-check", "--ephemeral", "-C", str(cwd_dir), "-s", sandbox,
           "--disable", "computer_use", "--disable", "in_app_browser", "--disable", "browser_use",
           "-c", 'approval_policy="never"',
           "-c", f"model_reasoning_effort={args.reasoning}", "--output-schema", str(schema), "-o", str(out)]
    if args.model:
        cmd += ["-m", args.model]
    for img in images:
        cmd += ["-i", str(img)]
    raw_log = run_dir / "_codex" / f"{gate}.log"
    raw_log.parent.mkdir(parents=True, exist_ok=True)
    started = time.time()
    try:
        proc = subprocess.run(cmd, input=prompt.encode("utf-8"), capture_output=True, timeout=timeout_s, cwd=cwd_dir)
        raw_log.write_bytes(proc.stdout + b"\n----STDERR----\n" + proc.stderr)
        code = proc.returncode
    except subprocess.TimeoutExpired:
        code = "timeout"
    ok = code == 0 and out.exists()
    if ok:
        try:
            json.loads(out.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError:
            out.rename(out.with_suffix(".raw.txt"))
            ok = False
            code = "non_json_output"
        else:
            _sanitize_reviewer_finding_ids(out, gate, log)
    elif out.exists():
        out.rename(out.with_suffix(".raw.txt"))
    log_event(log, f"codex:{gate}", exit=code, ok=ok, seconds=round(time.time() - started, 1),
              images=len(images), log=str(raw_log))
    return ok


def _atomic_restore_bytes(path: Path, raw: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".restore_tmp")
    tmp.write_bytes(raw)
    os.replace(tmp, path)


def _run_isolated_blind_ab(pack: V.Pack, prompt: str, out: Path, run_dir: Path, args, log: dict) -> bool:
    """Run blind A/B in an isolated temp workspace while sealed/comparison files exist ONLY in Python RAM."""
    ab_sheets = pack.manifest["required_canaries"]["blind_ab"]
    blind_ws = Path(tempfile.mkdtemp(prefix="vebay_ab_ws_"))
    sealed_file = run_dir / pack.manifest["baseline"]["sealed_identity_file"]
    comp_file = pack.dir / "baseline_comparison.json"
    held_in_ram: list[tuple[Path, bytes]] = []
    try:
        for secret_path in (sealed_file, comp_file):
            if secret_path.exists():
                held_in_ram.append((secret_path, secret_path.read_bytes()))
                secret_path.unlink()
        staged_imgs = []
        for idx, rel_sheet in enumerate(ab_sheets, start=1):
            dst_img = blind_ws / f"sheet_{idx:02d}_{Path(rel_sheet).name}"
            shutil.copy2(pack.dir / rel_sheet, dst_img)
            staged_imgs.append(dst_img)
        ws_out = blind_ws / "blind_ab_verdict.json"
        ok = run_codex("blind_ab", prompt, staged_imgs, ws_out, run_dir, args, log,
                       sandbox="read-only", timeout_s=1200, workdir=blind_ws, schema_dir=blind_ws)
        if ws_out.exists():
            shutil.copy2(ws_out, out)
        return ok and out.exists()
    finally:
        for orig_target, payload_bytes in held_in_ram:
            _atomic_restore_bytes(orig_target, payload_bytes)
        shutil.rmtree(blind_ws, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--video", required=True)
    p.add_argument("--baseline")
    p.add_argument("--episode-dir")
    p.add_argument("--no-episode-reason")
    p.add_argument("--run-id")
    p.add_argument("--iteration", type=int, default=1)
    p.add_argument("--dev-manifest", help="DEV self-verify manifest to copy into the iteration")
    p.add_argument("--skip", default="", help="comma list of gates to skip: technical,editorial,artifact_visual")
    p.add_argument("--reasoning", default="high")
    p.add_argument("--model")
    p.add_argument("--expect-mono", action="store_true")
    args = p.parse_args(argv)

    if os.environ.get("VEBAY_QA_PROTOCOL", "v23").lower() == "v22":
        print("VEBAY_QA_PROTOCOL=v22: legacy QA flow selected; V23 orchestrator not run.")
        return 3
    if not 1 <= args.iteration <= C.MAX_ITERATIONS:
        print(f"iteration must be 1..{C.MAX_ITERATIONS}; loop is bounded", file=sys.stderr)
        return 5
    try:
        run_id = C.validate_run_id(args.run_id or f"V23_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}")
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 3

    QA_RUNS_ROOT.mkdir(parents=True, exist_ok=True)
    for existing in QA_RUNS_ROOT.iterdir():
        if existing.is_dir() and existing.name.casefold() == run_id.casefold() and existing.name != run_id:
            print(f"case-insensitive run_id collision with existing {existing.name!r}", file=sys.stderr)
            return 3
    run_root = (QA_RUNS_ROOT / run_id).resolve()
    if not C.is_within(run_root, QA_RUNS_ROOT) or run_root == QA_RUNS_ROOT or C.has_reparse_ancestor(run_root, ROOT):
        print(f"unsafe run_root rejected: {run_root}", file=sys.stderr)
        return 3
    run_dir = run_root / f"iter_{args.iteration:02d}"
    if (run_dir / "final_qa_status.json").exists():
        print(f"{run_dir} already finished; use the next iteration (reports are never overwritten)", file=sys.stderr)
        return 1
    run_dir.mkdir(parents=True, exist_ok=True)
    skip = {s.strip() for s in args.skip.split(",") if s.strip()}
    log: dict = {"run_id": run_id, "iteration": args.iteration, "video": str(Path(args.video).resolve())}

    if args.dev_manifest:
        loaded_dev = C.load_json(args.dev_manifest)
        dev_errs = _validate_dev_manifest(loaded_dev, run_id, args.iteration)
        if dev_errs:
            print("invalid --dev-manifest: " + "; ".join(dev_errs), file=sys.stderr)
            return 3
        C.write_json(run_dir / "dev_manifest.json", loaded_dev)
    elif not (run_dir / "dev_manifest.json").exists():
        C.write_json(run_dir / "dev_manifest.json", {
            "run_id": run_id, "iteration": args.iteration, "changed_files": [], "commands_run": [],
            "tests": {"passed": 0, "failed": 0}, "rendered_artifacts": [str(Path(args.video).resolve())],
            "known_limitations": ["dev_manifest not supplied by DEV; technical QA must inspect git diff itself"]})

    pack_dir = run_dir / "artifact_pack"
    cmd = [sys.executable, str(ROOT / "tools" / "build_editorial_qa_pack.py"), "--video", args.video,
           "--output", str(pack_dir), "--run-id", run_id, "--iteration", str(args.iteration)]
    if args.baseline:
        cmd += ["--baseline", args.baseline]
    if args.episode_dir:
        cmd += ["--episode-dir", args.episode_dir]
    if args.expect_mono:
        cmd.append("--expect-mono")
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    log_event(log, "build_pack", exit=proc.returncode, stdout=proc.stdout[-2000:], stderr=proc.stderr[-2000:])
    if proc.returncode != 0:
        C.write_json(run_dir / "orchestrator_log.json", log)
        print(proc.stderr[-3000:], file=sys.stderr)
        return 3
    pack = V.Pack(pack_dir)
    log["pack_nonce"] = pack.pack_nonce
    log["pack_manifest_sha256"] = C.sha256_file(pack.manifest_path)
    _write_ledger(pack, mutated=False)
    values = {"RUN_ID": run_id, "ITERATION": args.iteration, "RUN_DIR": run_dir, "PACK_DIR": pack_dir,
              "VIDEO_SHA256": pack.video_sha, "PACK_NONCE": pack.pack_nonce}
    subprocess.run([sys.executable, str(ROOT / "tools" / "record_human_review.py"), "--run-dir", str(run_dir),
                    "--pending"], cwd=ROOT, capture_output=True)

    # Artifact visual (vision) + automated artifact gate
    if "artifact_visual" not in skip:
        av_sheets = pack.manifest["required_canaries"]["artifact_visual"]
        images = [pack_dir / s for s in av_sheets]
        prompt = fill((PROMPTS / "codex_artifact_visual_qa_v23.md").read_text(encoding="utf-8"), values)
        prompt += _pack_context_appendix(pack) + _frame_index_appendix(pack, av_sheets)
        run_codex("artifact_visual", prompt, images, run_dir / "artifact_visual_review.json", run_dir, args, log,
                  timeout_s=1200)
    gate_cmd = [sys.executable, str(ROOT / "tools" / "artifact_qa_gate.py"), "--pack", str(pack_dir),
                "--output", str(run_dir / "artifact_verdict.json")]
    if (run_dir / "artifact_visual_review.json").exists():
        gate_cmd += ["--visual-review", str(run_dir / "artifact_visual_review.json")]
    if args.episode_dir:
        gate_cmd += ["--episode-dir", args.episode_dir]
    elif args.no_episode_reason:
        gate_cmd += ["--no-episode-reason", args.no_episode_reason]
    if args.expect_mono:
        gate_cmd.append("--expect-mono")
    proc = subprocess.run(gate_cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    log_event(log, "artifact_gate", exit=proc.returncode, stdout=proc.stdout[-1000:], stderr=proc.stderr[-1000:])

    # Technical QA: orchestrator runs attested mandatory checks first, then Codex reviews in read-only sandbox
    if "technical" not in skip:
        exec_record = run_attested_technical_checks(run_dir, pack)
        log_event(log, "technical_attested_checks", passed=exec_record["tests_passed"],
                  failed=exec_record["tests_failed"], failed_checks=exec_record["failed_checks"])
        ep_for_wt = Path(args.episode_dir) if args.episode_dir else None
        before = worktree_fingerprint(ep_for_wt)
        prompt = fill((PROMPTS / "codex_technical_qa_v23.md").read_text(encoding="utf-8"), values)
        prompt += _technical_context_appendix(run_dir, exec_record)
        run_codex("technical", prompt, [], run_dir / "technical_verdict.json", run_dir, args, log,
                  sandbox="read-only", timeout_s=3600)
        after = worktree_fingerprint(ep_for_wt)
        mutated = before != after
        exec_record["worktree_fingerprint_before"] = before
        exec_record["worktree_fingerprint_after"] = after
        exec_record["worktree_mutated"] = mutated
        exec_rec_path = run_dir / "technical_execution_record.json"
        C.write_json(exec_rec_path, exec_record)
        log["worktree_mutated_by_reviewer"] = mutated
        _write_ledger(pack, mutated=mutated, exec_record_path=exec_rec_path)
        log_event(log, "worktree_check", mutated=mutated)

    # Blind A/B (isolated session outside repo; sealed identity & comparison exist ONLY in Python RAM during run)
    if args.baseline and "editorial" not in skip:
        ab_sheets = pack.manifest["required_canaries"]["blind_ab"]
        blind_values = dict(values, RUN_DIR="(isolated_blind_ws)", PACK_DIR="(isolated_blind_ws)")
        prompt = fill((PROMPTS / "codex_blind_ab_v23.md").read_text(encoding="utf-8"), blind_values)
        prompt += "\n## Thứ tự ảnh đính kèm\n" + "\n".join(
            f"  {idx}. `{sname}`" for idx, sname in enumerate(ab_sheets, start=1)) + "\n"
        _run_isolated_blind_ab(pack, prompt, run_dir / "blind_ab_verdict.json", run_dir, args, log)

    if "editorial" not in skip:
        names = pack.manifest["required_canaries"]["editorial"] + ["waveform.png", "spectrogram.png"]
        soft = [f"{f['id']} {f['code']} @{f['timecode']}: {f['detail']}" for f in pack.flags if f["severity"] == "soft"]
        hard = [f"{f['id']} {f['code']} @{f['timecode']}: {f['detail']}" for f in pack.flags if f["severity"] == "hard"]
        prompt = fill((PROMPTS / "codex_editorial_qa_v23.md").read_text(encoding="utf-8"), values)
        prompt += "\n\n## Guardrail flags của pack này\n- soft (phải trả lời từng cái):\n" + (
            "\n".join(f"  - {s}" for s in soft) or "  - (không có)") + "\n- hard (cấm approve):\n" + (
            "\n".join(f"  - {h}" for h in hard) or "  - (không có)") + "\n"
        prompt += _pack_context_appendix(pack) + _frame_index_appendix(pack, names)
        run_codex("editorial", prompt, [pack_dir / n for n in names], run_dir / "editorial_verdict.json", run_dir,
                  args, log, timeout_s=1800)

    C.write_json(run_dir / "orchestrator_log.json", log)
    results = {}
    for name in ("technical_verdict.json", "artifact_visual_review.json", "artifact_verdict.json",
                 "blind_ab_verdict.json", "editorial_verdict.json", "human_review.json"):
        path = run_dir / name
        if path.exists():
            results[name] = V.validate_file(path, pack_dir).as_dict()
    C.write_json(run_dir / "validation_report.json", results)
    agg = subprocess.run([sys.executable, str(ROOT / "tools" / "aggregate_qa_verdicts.py"), "--run-dir", str(run_dir)],
                         cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(agg.stdout.strip())
    guard = subprocess.run([sys.executable, str(ROOT / "tools" / "qa_loop_guard.py"), "--run-root", str(run_root)],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(guard.stdout.strip())
    return guard.returncode


if __name__ == "__main__":
    raise SystemExit(main())
