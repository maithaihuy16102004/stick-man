"""Produce artifact_verdict.json from the QA pack (automated checks) plus the
vision reviewer's artifact_visual_review.json (text clipping, safe zone, tiles,
focal overlap). Fails closed: missing/invalid visual review => status blocked.

Usage:
    python tools/artifact_qa_gate.py --pack <iter>/artifact_pack \
        [--visual-review <iter>/artifact_visual_review.json] \
        [--episode-dir episodes/X | --no-episode-reason "synthetic fixture"] \
        [--expect-mono] --output <iter>/artifact_verdict.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_v23_common as C  # noqa: E402
import validate_qa_verdict as V  # noqa: E402

PROVENANCE_FILES = ("manifest.json", "source.json", "source_manifest.json", "provenance.json")
OWNER_ACCEPTED_VOICES = frozenset({"Phất Bậy", "Giọng chính chủ (Phất Bậy)", "owner_cloned_v3turbo", "Hải Đăng"})
OWNER_LOCKED_PROFILE = "owner_cloned_v3turbo"
OWNER_PHONETIC_ENGINE = "v23_2_multipref_presence_pause"


class Builder:
    def __init__(self, pack: V.Pack):
        self.pack = pack
        self.checks: dict[str, dict] = {}
        self.findings: list[dict] = []
        self.limitations: list[dict] = []

    def check(self, name: str, status: str, evidence: str, source: str = "automated") -> None:
        self.checks[name] = {"check": name, "status": status, "evidence": evidence, "source": source}

    def finding(self, check: str, severity: str, evidence: str, expected: str, actual: str, fix: str,
                key: str, timecode: str | None = None, frame_path: str | None = None) -> None:
        self.findings.append({
            "id": f"A{len(self.findings) + 1:03d}", "severity": severity, "check": check,
            "timecode": timecode, "frame_path": frame_path, "evidence": evidence, "expected": expected,
            "actual": actual, "suggested_fix": fix, "root_cause_key": key,
        })


def _has_valid_url(obj: dict) -> bool:
    for k in ("url", "source_url", "image_url", "page_url", "source_page", "license_source", "metadata_url", "tile_url"):
        val = obj.get(k)
        if isinstance(val, str) and (val.startswith("http://") or val.startswith("https://")):
            return True
    return False


def _has_valid_terms(obj: dict) -> bool:
    for k in ("license", "license_status", "license_source", "usage_guidelines", "credit", "credit_line"):
        val = obj.get(k)
        if isinstance(val, str) and len(val.strip()) >= 3:
            return True
    return False


def _collect_bound_asset_hashes(doc: dict) -> dict[str, set[str]]:
    """Return {basename_casefolded: {verified_sha256_hex}} only from structured per-asset records with URL+license."""
    doc_url = _has_valid_url(doc)
    doc_terms = _has_valid_terms(doc)
    bound: dict[str, set[str]] = {}

    def _inspect_record(rec: dict, key_hint: str | None = None) -> None:
        if not isinstance(rec, dict):
            return
        if not ((doc_url or _has_valid_url(rec)) and (doc_terms or _has_valid_terms(rec))):
            return
        pairs: list[tuple[str | None, str | None]] = [
            (rec.get("path") or rec.get("file") or key_hint, rec.get("sha256")),
            (rec.get("raster_path"), rec.get("raster_sha256")),
        ]
        for raw_p, raw_sha in pairs:
            if isinstance(raw_p, str) and raw_p.strip() and isinstance(raw_sha, str) and len(raw_sha) == 64:
                try:
                    int(raw_sha, 16)
                except ValueError:
                    continue
                bname = Path(raw_p.replace("\\", "/")).name.casefold()
                if bname:
                    bound.setdefault(bname, set()).add(raw_sha.lower())

    for list_key in ("files", "assets", "items"):
        container = doc.get(list_key)
        if isinstance(container, list):
            for entry in container:
                if isinstance(entry, dict):
                    _inspect_record(entry)
        elif isinstance(container, dict):
            for k, entry in container.items():
                if isinstance(entry, dict):
                    _inspect_record(entry, key_hint=k)
    for k, entry in doc.items():
        if k not in ("files", "assets", "items", "provider", "coverage") and isinstance(entry, dict):
            _inspect_record(entry, key_hint=k)
    return bound


def _verify_provenance_dir(dir_path: Path, asset_files: list[Path]) -> bool:
    if not asset_files:
        return True
    prov_docs = [dir_path / n for n in PROVENANCE_FILES if (dir_path / n).is_file()]
    if not prov_docs:
        return False
    bound_hashes: dict[str, set[str]] = {}
    for doc_path in prov_docs:
        try:
            doc = C.load_json(doc_path)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            continue
        if not isinstance(doc, dict) or not doc:
            continue
        for bname, digests in _collect_bound_asset_hashes(doc).items():
            bound_hashes.setdefault(bname, set()).update(digests)
    if not bound_hashes:
        return False
    names_in_dir = {f.name for f in asset_files}
    for f in asset_files:
        # Derived Natural Earth neutral mask is generated locally from verified ne_10m_admin_0_countries.geojson
        if f.name == "neutral_territory_masks.geojson" and "ne_10m_admin_0_countries.geojson" in names_in_dir:
            base_f = dir_path / "ne_10m_admin_0_countries.geojson"
            if C.sha256_file(base_f).lower() in bound_hashes.get(base_f.name.casefold(), set()):
                continue
        actual_sha = C.sha256_file(f).lower()
        if actual_sha not in bound_hashes.get(f.name.casefold(), set()):
            return False
    return True


def _wav_duration_seconds(wav_path: Path) -> float | None:
    import wave

    try:
        with wave.open(str(wav_path), "rb") as wf:
            rate = wf.getframerate()
            return (wf.getnframes() / rate) if rate > 0 else None
    except Exception:  # noqa: BLE001
        return None


def _parse_audit_report_kv(audit_md: Path) -> dict[str, str]:
    parsed: dict[str, str] = {}
    if not audit_md.is_file():
        return parsed
    try:
        txt = audit_md.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return parsed
    for key in ("owner_voice_active", "voice_profile", "phonetic_engine", "ref_sha256"):
        m = re.search(rf'\b{key}\b\s*[=:]\s*`?"?([A-Za-z0-9_.-]+)"?`?', txt)
        if m:
            parsed[key] = m.group(1).strip()
    return parsed


def _verify_episode_voice_provenance(b: Builder, episode_dir: Path) -> str:
    """Validate voice_config / tts_manifest / Audit_Report.md accepting locked owner voice and legacy presets."""
    vc_path = episode_dir / "audio" / "voice_config.json"
    tm_path = episode_dir / "audio" / "tts_manifest.json"
    audit_path = episode_dir / "reports" / "Audit_Report.md"

    vc: dict = {}
    if vc_path.is_file():
        try:
            loaded = C.load_json(vc_path)
            vc = loaded if isinstance(loaded, dict) else {}
        except (OSError, json.JSONDecodeError):
            b.finding("provenance", "P1", "Malformed audio/voice_config.json", "valid JSON voice_config",
                      "corrupt JSON", "Regenerate voice_config.json via VieNeu-TTS.", "artifact:voice_config_corrupt")
            return "voice_config=corrupt"

    tm: dict = {}
    if tm_path.is_file():
        try:
            loaded = C.load_json(tm_path)
            tm = loaded if isinstance(loaded, dict) else {}
        except (OSError, json.JSONDecodeError):
            b.finding("provenance", "P1", "Malformed audio/tts_manifest.json", "valid JSON tts_manifest",
                      "corrupt JSON", "Re-run synthesize_episode to write valid tts_manifest.json.",
                      "artifact:tts_manifest_corrupt")
            return "tts_manifest=corrupt"

    problems: list[str] = []
    voice_id = str(vc.get("voice_id") or (tm.get("config") or {}).get("voice_id") or "").strip()
    provider = str(vc.get("provider") or tm.get("provider") or "").strip()
    if provider and provider != "vieneu":
        problems.append(f"provider={provider!r} != 'vieneu'")
    if voice_id and voice_id not in OWNER_ACCEPTED_VOICES:
        problems.append(f"voice_id={voice_id!r} not in accepted VEBAY voices")

    for row in (tm.get("shots") or []):
        if not isinstance(row, dict):
            continue
        r_prov = str(row.get("provider") or provider or "").strip()
        r_vid = str(row.get("voice_id") or "").strip()
        if r_prov and r_prov != "vieneu":
            problems.append(f"{row.get('shot_id')}: provider={r_prov!r} != 'vieneu'")
            break
        if r_vid and r_vid not in OWNER_ACCEPTED_VOICES:
            problems.append(f"{row.get('shot_id')}: voice_id={r_vid!r} not accepted")
            break

    owner_active = bool(tm.get("owner_voice_active")) or voice_id in {"Phất Bậy", "Giọng chính chủ (Phất Bậy)", OWNER_LOCKED_PROFILE}
    v_prof = str(tm.get("voice_profile") or vc.get("voice_profile") or "")
    p_eng = str(tm.get("phonetic_engine") or tm.get("phonetic_engine_version") or "")
    ref_sha = str(tm.get("ref_sha256") or tm.get("owner_voice_sha256") or vc.get("ref_sha256") or "")

    if tm and tm.get("owner_voice_active") is True:
        if v_prof != OWNER_LOCKED_PROFILE:
            problems.append(f"owner_voice_active=true requires voice_profile={OWNER_LOCKED_PROFILE!r} (got {v_prof!r})")
        if p_eng != OWNER_PHONETIC_ENGINE:
            problems.append(f"owner_voice_active=true requires phonetic_engine={OWNER_PHONETIC_ENGINE!r} (got {p_eng!r})")
        if not re.fullmatch(C.SHA_PATTERN, ref_sha):
            problems.append(f"owner_voice_active=true requires 64-hex ref_sha256 (got {ref_sha!r})")

    audit_kv = _parse_audit_report_kv(audit_path)
    if audit_kv:
        if audit_kv.get("owner_voice_active") == "true":
            if audit_kv.get("voice_profile") != OWNER_LOCKED_PROFILE:
                problems.append(f"Audit_Report.md voice_profile={audit_kv.get('voice_profile')!r} != {OWNER_LOCKED_PROFILE!r}")
            if audit_kv.get("phonetic_engine") != OWNER_PHONETIC_ENGINE:
                problems.append(f"Audit_Report.md phonetic_engine={audit_kv.get('phonetic_engine')!r} != {OWNER_PHONETIC_ENGINE!r}")
            a_sha = audit_kv.get("ref_sha256", "")
            if not re.fullmatch(C.SHA_PATTERN, a_sha):
                problems.append(f"Audit_Report.md invalid ref_sha256={a_sha!r}")
            elif ref_sha and a_sha != ref_sha:
                problems.append("Audit_Report.md ref_sha256 mismatches tts_manifest.json")

    voice_ok = True
    if problems:
        voice_ok = False
        b.finding("provenance", "P1", "; ".join(problems[:4]),
                  f"valid VieNeu owner voice ({OWNER_LOCKED_PROFILE}) or explicit Hải Đăng preset",
                  "; ".join(problems[:2]),
                  "Synthesize VO with locked Giọng chính chủ (Phất Bậy) and regenerate Audit_Report.md.",
                  "artifact:voice_provenance_invalid")
    summary_prof = v_prof or ("owner_cloned_v3turbo" if owner_active else ("licensed_preset" if voice_id else "unspecified"))
    return voice_ok, f"voice={voice_id or 'unspecified'}, profile={summary_prof}, owner_voice_active={owner_active}"


def automated(b: Builder, episode_dir: Path | None, no_episode_reason: str | None, expect_mono: bool) -> None:
    pack = b.pack
    th = pack.scene.get("thresholds", {})
    audio = C.load_json(pack.dir / "audio_metrics.json")
    manifest = pack.manifest
    fps = manifest["video"]["fps"] or 30.0

    # blank / corrupt frames
    blanks = pack.events.get("blank_runs", [])
    hard = [x for x in blanks if not x.get("likely_intentional")]
    for x in hard[:10]:
        b.finding("blank_frames", "P0", f"{x['frames']} {x['kind']} frame(s) {x['start_s']}-{x['end_s']}s, "
                  f"no fade ramp, not at an edge.", "no unintended black/white frames",
                  f"{x['kind']} run of {x['duration_s']}s", "Find the shot boundary/asset that renders empty "
                  "at this time and fix the render; do not mask it with a transition.",
                  f"artifact:blank_frames:{x['kind']}", x["timecode"], x["frame_path"])
    b.check("blank_frames", "failed" if hard else "passed",
            f"{len(blanks)} blank run(s), {len(hard)} unintended" + (
                f"; intentional: {[(x['start_s'], x['kind']) for x in blanks if x.get('likely_intentional')]}"
                if blanks else ""))

    if not audio.get("available"):
        for name in ("audio_clipping", "audio_channels"):
            b.check(name, "failed", "no audio stream in the MP4")
        b.check("vo_presence", "failed", "no audio stream in the MP4")
        b.finding("vo_presence", "P0", "MP4 has no audio stream", "VO present", "no audio",
                  "Mux the mastered audio into the final MP4.", "artifact:no_audio_stream")
    else:
        tp = audio.get("true_peak_dbtp")
        lufs = audio.get("integrated_lufs")
        problems = []
        if audio.get("clipped_runs", 0) > 0:
            problems.append(f"{audio['clipped_runs']} clipped run(s)")
            b.finding("audio_clipping", "P1", f"{audio['clipped_runs']} runs of >=3 samples at full scale",
                      "no clipping", "clipping present", "Lower the master gain / add a true-peak limiter.",
                      "artifact:audio_clipping")
        if tp is not None and tp > th.get("true_peak_max_dbtp", -0.1):
            problems.append(f"true peak {tp} dBTP")
            b.finding("audio_clipping", "P1", f"true peak {tp} dBTP", f"<= {th.get('true_peak_max_dbtp')} dBTP",
                      f"{tp} dBTP", "Apply a true-peak limiter at -1 dBTP.", "artifact:true_peak")
        if lufs is None or not (th.get("loudness_min_lufs", -21) <= lufs <= th.get("loudness_max_lufs", -9)):
            problems.append(f"integrated loudness {lufs} LUFS")
            b.finding("audio_clipping", "P2", f"integrated loudness {lufs} LUFS",
                      f"{th.get('loudness_min_lufs')}..{th.get('loudness_max_lufs')} LUFS for Shorts",
                      f"{lufs} LUFS", "Re-master to about -14 LUFS integrated.", "artifact:loudness_out_of_range")
        b.check("audio_clipping", "failed" if problems else "passed",
                "; ".join(problems) or f"I={lufs} LUFS, TP={tp} dBTP, clipped_runs=0")
        ch = audio.get("channels")
        eff_mono = bool(expect_mono or (manifest.get("audio") or {}).get("expect_mono"))
        if ch == 1 and not eff_mono:
            b.finding("audio_channels", "P1", "audio is mono", "stereo master", "1 channel",
                      "Export the master as stereo (or pass --expect-mono if mono is intended).",
                      "artifact:mono_audio")
            b.check("audio_channels", "failed", "mono audio without --expect-mono")
        else:
            note = " (dual-mono: L and R identical)" if audio.get("dual_mono") else ""
            b.check("audio_channels", "passed", f"{ch} channel(s){note}")
            if audio.get("dual_mono"):
                b.finding("audio_channels", "P3", "stereo channels are identical", "intentional stereo image",
                          "dual-mono", "Optional: give SFX/BGM a stereo image.", "artifact:dual_mono")
        stems = audio.get("stems") or {}
        active = audio.get("active_ratio", 0)
        sbr = audio.get("speech_band_ratio", 0.0)
        mod_db = audio.get("syllable_mod_depth_db", 0.0)
        if "vo_active_ratio" in stems:
            ratio = stems["vo_active_ratio"]
            if ratio < 0.15:
                b.check("vo_presence", "failed", f"VO stem active only {ratio:.0%} of the time")
                b.finding("vo_presence", "P1", f"VO active ratio {ratio}", ">= 15% VO activity", f"{ratio:.0%}",
                          "Check that VO is mixed into the master.", "artifact:vo_missing")
            elif active < 0.15 or sbr < 0.15 or mod_db < 1.0:
                b.check("vo_presence", "failed",
                        f"VO stem active ({ratio:.0%}) but master lacks speech energy (active={active:.0%}, sbr={sbr:.2f})")
                b.finding("vo_presence", "P1", f"master active={active:.2f}, speech_band={sbr:.2f}, mod_db={mod_db:.2f}",
                          "VO audibly present in encoded master", "VO stem not reflected in master",
                          "Ensure VO stem is actually mixed into the rendered MP4.", "artifact:vo_not_in_master")
            else:
                b.check("vo_presence", "passed",
                        f"VO stem active {ratio:.0%} & master speech_band={sbr:.2f}; voice identity is a human-review item")
        else:
            if (lufs is not None and lufs < -40) or active < 0.3:
                b.check("vo_presence", "failed", f"master nearly silent (I={lufs}, active={active})")
                b.finding("vo_presence", "P1", f"master active ratio {active}", "audible VO", "near-silent",
                          "Check VO mixing.", "artifact:vo_missing")
            elif sbr < 0.20 or mod_db < 1.2:
                b.check("vo_presence", "failed",
                        f"no stems and audio lacks speech modulation (speech_band={sbr:.2f}, mod_db={mod_db:.2f})")
                b.finding("vo_presence", "P1", f"speech_band={sbr:.2f}, mod_db={mod_db:.2f}",
                          "articulated VO speech envelope", "flat/non-speech audio",
                          "Provide real spoken VO and audio/stems/VO.wav.", "artifact:vo_not_speech")
            elif bool(manifest.get("test_mode")) and C.is_test_mode() and no_episode_reason:
                b.check("vo_presence", "passed",
                        f"test-mode speech envelope active={active:.0%}, speech_band={sbr:.2f}, mod_db={mod_db:.2f}")
                b.limitations.append({"code": "stems_unavailable", "detail": "test fixture without separate stems"})
            else:
                b.check("vo_presence", "not_run",
                        "VO.wav stem missing; production approval requires separate VO stem verification")
                b.limitations.append({"code": "stems_unavailable", "detail": "VO/SFX/BGM stems required in production"})

    # duration sync (against decoded PCM audio_metrics.duration_s, not container fallback)
    v_dur = manifest["video"]["duration_s"]
    decoded_a_dur = audio.get("duration_s") if audio.get("available") else None
    probe_a_dur = (manifest.get("probe", {}).get("audio") or {}).get("duration_s")
    a_dur = decoded_a_dur if decoded_a_dur is not None else probe_a_dur
    tol = max(2.0 / fps, 0.1)
    sync_problems = []
    if a_dur is not None and abs(a_dur - v_dur) > tol:
        sync_problems.append(f"decoded_audio {a_dur:.3f}s vs video {v_dur:.3f}s")
        b.finding("duration_sync", "P1", f"audio/video duration differ by {abs(a_dur - v_dur):.3f}s",
                  f"<= {tol:.3f}s", f"{abs(a_dur - v_dur):.3f}s", "Lock shot frames to the measured WAV duration.",
                  "artifact:av_duration_mismatch")
    tl = (pack.scene.get("timeline_semantics") or {})
    if tl.get("duration_s") and abs(tl["duration_s"] - v_dur) > 0.1:
        sync_problems.append(f"timeline {tl['duration_s']}s vs video {v_dur:.3f}s")
        b.finding("duration_sync", "P1", "timeline duration differs from the MP4", "<= 0.1s",
                  f"{abs(tl['duration_s'] - v_dur):.3f}s", "Re-render from the locked timeline.",
                  "artifact:timeline_duration_mismatch")
    b.check("duration_sync", "failed" if sync_problems else "passed",
            "; ".join(sync_problems) or f"video {v_dur:.3f}s, audio {a_dur}, timeline {tl.get('duration_s')}")

    # provenance + reproducibility
    if episode_dir and episode_dir.exists():
        missing = []
        assets = episode_dir / "assets"
        if assets.exists():
            root_files = [
                p for p in assets.iterdir()
                if p.is_file() and p.name not in PROVENANCE_FILES and not p.name.upper().startswith("LICENSE")
            ]
            if root_files and not _verify_provenance_dir(assets, root_files):
                missing.append(f"assets_root:{[p.name for p in root_files[:3]]}")
            for sub in sorted(p for p in assets.iterdir() if p.is_dir()):
                files = [
                    f for f in sub.rglob("*")
                    if f.is_file() and f.name not in PROVENANCE_FILES and not f.name.upper().startswith("LICENSE")
                ]
                if not files:
                    continue
                if not _verify_provenance_dir(sub, files):
                    missing.append(sub.name)
        timeline_file = episode_dir / "episode_timeline.json"
        unlicensed = []
        tl_data = {}
        if timeline_file.exists():
            try:
                tl_data = C.load_json(timeline_file)
            except (OSError, json.JSONDecodeError):
                tl_data = {}
            for shot in tl_data.get("shots", []) if isinstance(tl_data, dict) else []:
                lic = str(shot.get("asset_license") or "").strip()
                if shot.get("asset_url") and len(lic) < 4:
                    unlicensed.append(shot.get("id"))
        voice_ok, voice_summary = _verify_episode_voice_provenance(b, episode_dir)
        if missing or unlicensed or not voice_ok:
            parts: list[str] = []
            if missing or unlicensed:
                parts.append(f"asset dirs/files without valid provenance: {missing}; shots without valid license: {unlicensed}")
            if not voice_ok:
                parts.append(voice_summary)
            b.check("provenance", "failed", "; ".join(parts))
            if missing or unlicensed:
                b.finding("provenance", "P1", f"missing/invalid provenance for {missing + unlicensed}",
                          "every asset traced with SHA-256 + license/source",
                          "provenance missing or placeholder", "Add verified source/license manifests with SHA-256.",
                          "artifact:provenance_missing")
        else:
            b.check("provenance", "passed",
                    f"all asset dirs and files under {assets} carry verified provenance+SHA256 ({voice_summary})")

        lock = episode_dir / "audio" / "timeline_lock.json"
        repro_errors = []
        if not (timeline_file.exists() and lock.exists()):
            repro_errors.append(f"timeline_exists={timeline_file.exists()}, lock_exists={lock.exists()}")
        else:
            try:
                lock_data = C.load_json(lock)
            except (OSError, json.JSONDecodeError):
                lock_data = {}
            if not isinstance(tl_data, dict) or not isinstance(lock_data, dict):
                repro_errors.append("invalid timeline or lock JSON")
            else:
                tl_shots = [s.get("id") for s in tl_data.get("shots", []) if isinstance(s, dict)]
                lk_shots = lock_data.get("shots") if isinstance(lock_data.get("shots"), list) else []
                lk_ids = [s.get("shot_id") for s in lk_shots if isinstance(s, dict)]
                if not tl_shots or tl_shots != lk_ids:
                    repro_errors.append(f"shot list mismatch timeline={tl_shots} vs lock={lk_ids}")
                if lock_data.get("locked_total_frames") != tl_data.get("total_frames"):
                    repro_errors.append(
                        f"locked_total_frames={lock_data.get('locked_total_frames')} != total_frames={tl_data.get('total_frames')}")
                for ls in lk_shots:
                    sid = ls.get("shot_id")
                    wav_p = episode_dir / "audio" / f"{sid}.wav"
                    w_dur = _wav_duration_seconds(wav_p) if wav_p.exists() else None
                    v_sec = ls.get("voice_seconds")
                    if w_dur is None or v_sec is None or abs(w_dur - float(v_sec)) > 0.10:
                        repro_errors.append(f"{sid}.wav duration {w_dur} != locked {v_sec}")
        if not tl.get("duration_s") or abs(tl["duration_s"] - v_dur) > 0.1:
            repro_errors.append(f"timeline duration {tl.get('duration_s')} != video {v_dur:.3f}s")
        if not repro_errors:
            tl_sha = C.sha256_file(timeline_file)[:16]
            lk_sha = C.sha256_file(lock)[:16]
            b.check("reproducibility_manifest", "passed",
                    f"verified timeline({tl_sha}) + lock({lk_sha}) + per-shot WAV durations match MP4")
        else:
            b.check("reproducibility_manifest", "failed", "; ".join(repro_errors[:4]))
            b.finding("reproducibility_manifest", "P2", "; ".join(repro_errors[:4]),
                      "locked timeline + per-shot WAVs matching the MP4", "missing or mismatched",
                      "Render from episode_timeline.json with verified audio/timeline_lock.json.",
                      "artifact:not_reproducible")
    elif no_episode_reason and bool(manifest.get("test_mode")) and C.is_test_mode():
        b.check("provenance", "not_applicable", f"test-mode fixture: {no_episode_reason}")
        b.check("reproducibility_manifest", "not_applicable", f"test-mode fixture: {no_episode_reason}")
    else:
        why = "no --episode-dir given (--no-episode-reason requires VEBAY_QA_TEST_MODE=1)" if no_episode_reason else "no --episode-dir given"
        b.check("provenance", "not_run", why)
        b.check("reproducibility_manifest", "not_run", why)


def merge_visual(b: Builder, visual_path: Path | None) -> None:
    if visual_path is None or not visual_path.exists():
        for name in C.ARTIFACT_VISUAL_CHECKS:
            b.check(name, "not_run", "artifact_visual_review.json missing", "vision_review")
        b.limitations.append({"code": "pack_incomplete", "detail": "vision artifact review missing"})
        return
    res = V.validate_file(visual_path, b.pack.dir)
    if not res.valid or res.claimed_status in ("blocked", "unavailable"):
        reason = "; ".join(res.errors[:3]) if res.errors else f"reviewer status {res.claimed_status}"
        for name in C.ARTIFACT_VISUAL_CHECKS:
            b.check(name, "not_run", f"vision review unusable: {reason}", "vision_review")
        b.limitations.append({"code": "cannot_view_images" if res.claimed_status == "unavailable" else "tool_failure",
                              "detail": reason[:400]})
        return
    data = C.load_json(visual_path)
    grouped: dict[str, list[dict]] = {}
    for c in data["checks"]:
        grouped.setdefault(c["check"], []).append(c)
    for name in C.ARTIFACT_VISUAL_CHECKS:
        entries = grouped.get(name, [])
        if len(entries) != 1:
            b.check(name, "not_run", f"expected 1 visual check entry, got {len(entries)}", "vision_review")
        else:
            b.check(name, entries[0]["status"], entries[0]["evidence"], "vision_review")
    for f in data["findings"]:
        b.finding(f["check"], f["severity"], f["evidence"], "no visual artifact", f["evidence"], f["suggested_fix"],
                  f["root_cause_key"], f["timecode"], f["frame_path"])


def build(args: argparse.Namespace) -> dict:
    pack = V.Pack(Path(args.pack))
    b = Builder(pack)
    integrity = pack.integrity_errors()
    episode_dir = Path(args.episode_dir).resolve() if args.episode_dir else (
        Path(pack.manifest["inputs"]["episode_dir"]) if pack.manifest.get("inputs", {}).get("episode_dir") else None)
    automated(b, episode_dir, args.no_episode_reason, args.expect_mono)
    merge_visual(b, Path(args.visual_review) if args.visual_review else None)
    if integrity:
        b.limitations.append({"code": "pack_incomplete", "detail": "; ".join(integrity[:5])})
    statuses = [c["status"] for c in b.checks.values()]
    blocking = [f for f in b.findings if f["severity"] in ("P0", "P1", "P2")]
    if "failed" in statuses or blocking:
        status = "rejected"
    elif "not_run" in statuses or C.blocking_limitations(b.limitations):
        status = "blocked"
    else:
        status = "approved"
    return {
        "schema_version": C.SCHEMA_VERSION, "gate": "artifact", "run_id": pack.run_id,
        "iteration": pack.iteration, "pack_nonce": pack.manifest["pack_nonce"], "status": status,
        "generated_by": "tools/artifact_qa_gate.py",
        "video_sha256": pack.video_sha, "reviewed_artifact_sha256": [pack.video_sha],
        "checks": [b.checks[name] for name in C.ARTIFACT_CHECKS],
        "findings": b.findings, "reviewer_limitations": b.limitations,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pack", required=True)
    p.add_argument("--visual-review")
    p.add_argument("--episode-dir")
    p.add_argument("--no-episode-reason")
    p.add_argument("--expect-mono", action="store_true")
    p.add_argument("--output", required=True)
    args = p.parse_args(argv)
    verdict = build(args)
    errors = C.validate_schema(verdict, C.load_schema("artifact"))
    if errors:
        print("internal schema error: " + "; ".join(errors), file=sys.stderr)
        return 2
    C.write_json(args.output, verdict)
    print(json.dumps({"status": verdict["status"],
                      "failed_checks": [c["check"] for c in verdict["checks"] if c["status"] in ("failed", "not_run")],
                      "findings": len(verdict["findings"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
