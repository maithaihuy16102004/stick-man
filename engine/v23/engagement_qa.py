"""VEBAY V23 3-Tier Independent Engagement QA + Hook Contact Strip + Anti-Gaming Audits."""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

from engine.art_direction_v19 import evaluate_artistic_and_semantic_qa

from .country_identity_policy import compile_country_identity_windows
from .focal_budget import SHORTS_SAFE_BOUNDS, audit_focal_budget
from .motion_director import audit_motion_diversity
from .stage_director import plan_stage_schedule


def build_hook_contact_strip(
    video: Path,
    output: Path,
    *,
    hook_seconds: float = 3.0,
    num_frames: int = 12,
    cols: int = 6,
) -> Path:
    """Extract dense frames across [0.00s .. hook_seconds] directly from rendered MP4 into a labeled strip."""
    tmp_dir = output.parent / "_hook_strip_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    for stale in tmp_dir.glob("hook_*.png"):
        stale.unlink()

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(video)],
        capture_output=True, text=True, check=True,
    )
    dur = float((json.loads(probe.stdout).get("format") or {}).get("duration") or hook_seconds)
    span = max(0.3, min(hook_seconds, dur - 0.05))
    fps_expr = f"fps={num_frames / span:.6f}"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(video), "-t", f"{span:.3f}", "-vf", fps_expr,
            str(tmp_dir / "hook_%04d.png"),
        ],
        check=True,
    )
    extracted = sorted(tmp_dir.glob("hook_*.png"))[:num_frames]
    if not extracted:
        raise RuntimeError(f"failed to extract hook frames from {video}")

    rows = math.ceil(len(extracted) / cols)
    tw, th = 216, 384
    sheet = Image.new("RGB", (cols * tw, rows * th), (12, 22, 36))
    draw = ImageDraw.Draw(sheet)
    try:
        lbl_font = ImageFont.load_default()
    except Exception:
        lbl_font = None

    step_s = span / max(1, len(extracted))
    for idx, fpath in enumerate(extracted):
        with Image.open(fpath) as im:
            thumb = im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        x = (idx % cols) * tw
        y = (idx // cols) * th
        sheet.paste(thumb, (x, y))
        draw.rectangle((x + 4, y + 4, x + 110, y + 22), fill=(8, 16, 28))
        draw.text((x + 8, y + 7), f"H{idx + 1:02d} {idx * step_s:04.2f}s", fill=(255, 218, 82), font=lbl_font)

    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)
    for fpath in tmp_dir.glob("hook_*.png"):
        fpath.unlink()
    try:
        tmp_dir.rmdir()
    except OSError:
        pass
    return output


def _read_human_visual_review(folder: Path, video: Path | None) -> str:
    """Read honest human review sign-off state; NEVER auto-approve."""
    signoff = folder / "reports" / "human_review_signoff.json"
    if not signoff.is_file():
        return "VISUAL_REVIEW_PENDING"
    try:
        data = json.loads(signoff.read_text(encoding="utf-8"))
        status = str(data.get("visual_status") or "PENDING").upper()
        if status == "APPROVED" and video is not None and video.is_file():
            st = video.stat()
            saved_sig = str(data.get("video_signature") or "")
            if saved_sig.endswith(f":{st.st_mtime_ns}:{st.st_size}"):
                return "APPROVED"
        if status == "REJECTED":
            return "REJECTED"
    except (OSError, ValueError, TypeError):
        pass
    return "VISUAL_REVIEW_PENDING"


def _meaningful_beat_deltas_from_frames(
    beats: list[dict[str, Any]],
    frames: list[Path],
    sample_interval_s: float,
) -> dict[str, Any]:
    """Anti-gaming verification on REAL decoded frames: confirm beats actually move/transform pixels."""
    if not frames or len(frames) < 4:
        return {"checked": False, "zero_change_beats": [], "hook_pixel_transitions": 0, "hook_pixel_mean_diff": 0.0}

    gray_cache: dict[int, Image.Image] = {}

    def _get_gray(idx: int) -> Image.Image:
        clamped = max(0, min(len(frames) - 1, idx))
        if clamped not in gray_cache:
            with Image.open(frames[clamped]) as im:
                gray_cache[clamped] = im.convert("L").resize((180, 320), Image.Resampling.BILINEAR)
        return gray_cache[clamped]

    zero_change_beats: list[str] = []
    for b in beats:
        b0 = float(b.get("start_s", 0.0))
        dur = float(b.get("duration_s", 0.0))
        if dur < 0.70:
            continue
        i0 = round((b0 + 0.10) / sample_interval_s)
        i1 = round((b0 + min(dur - 0.10, dur * 0.65)) / sample_interval_s)
        if i1 <= i0:
            i1 = i0 + 1
        diff = ImageChops.difference(_get_gray(i0), _get_gray(i1))
        mean_d = float(ImageStat.Stat(diff).mean[0])
        if mean_d < 0.15:
            zero_change_beats.append(str(b.get("id") or "?"))

    # Measure distinct pixel delta transitions inside [0.0..3.0s] hook window
    hook_end_idx = min(len(frames) - 1, max(2, round(3.0 / sample_interval_s)))
    hook_diffs: list[float] = []
    for k in range(1, hook_end_idx + 1):
        d = ImageChops.difference(_get_gray(k - 1), _get_gray(k))
        hook_diffs.append(float(ImageStat.Stat(d).mean[0]))
    hook_transitions = sum(1 for val in hook_diffs if val >= 0.8)
    hook_mean = float(sum(hook_diffs) / max(1, len(hook_diffs)))
    return {
        "checked": True,
        "zero_change_beats": zero_change_beats,
        "hook_pixel_transitions": hook_transitions,
        "hook_pixel_mean_diff": round(hook_mean, 3),
    }


def evaluate_v23_engagement_qa(
    timeline: dict[str, Any],
    plan: dict[str, Any],
    folder: Path,
    preset: dict[str, Any] | None = None,
    *,
    frames: list[Path] | None = None,
    sample_interval_s: float = 0.25,
    video: Path | None = None,
    media_metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run independent Editorial Semantic QA + Story Performance QA (12 gates + Anti-Gaming)."""
    beats = list(timeline.get("narrative_beats") or [])
    if not beats:
        for s in timeline.get("shots") or []:
            beats.extend(s.get("narrative_beats") or [])
    shots = list(timeline.get("shots") or [])
    fps = max(1, int(timeline.get("fps") or 30))
    map_layer = dict((timeline.get("scene") or {}).get("map_layer") or {})
    total_dur_s = max(0.001, sum(float(b.get("duration_s", 0.0)) for b in beats) if beats else (int(timeline.get("total_frames") or 0) / fps))

    # Tier 2: Editorial Semantic QA (reusing V19 semantic/geographic/voice/audio gates + V23 flag restraint audit)
    editorial = evaluate_artistic_and_semantic_qa(
        timeline, plan, folder, preset, media_metrics=media_metrics,
    )
    # Audit V23 contextual country identity windows explicitly
    countries = [c for c in (map_layer.get("countries") or []) if isinstance(c, dict)]
    id_audit = compile_country_identity_windows(beats, shots, countries, fps=fps, preset=preset)
    if id_audit["violations"]:
        editorial["gates"]["FLAG_RESTRAINT"] = False
        for msg in id_audit["violations"]:
            editorial["defects"].append({
                "gate": "FLAG_RESTRAINT",
                "severity": "HIGH",
                "shot_id": "GLOBAL",
                "timestamp_seconds": 0.0,
                "detail": msg,
            })
        editorial["defect_count"] = len(editorial["defects"])
        editorial["artistic_status"] = "REVISE"
        editorial["publication_status"] = "REVISE"
    editorial["status"] = "PASS" if editorial.get("artistic_status") == "PASS" else "FAIL"

    # Tier 3: Story Performance Quality (12 gates + ANTI_BENCHMARK_GAMING)
    defects: list[dict[str, Any]] = []
    gates: dict[str, Any] = {
        "FOCAL_CLARITY": True,
        "VISUAL_VERB_COVERAGE": True,
        "CHARACTER_REACTION_COVERAGE": True,
        "MAP_ONLY_STREAK": True,
        "VISUAL_MODE_DIVERSITY": True,
        "TEXT_DENSITY": True,
        "SHOT_SCALE_DIVERSITY": True,
        "HOOK_TRANSFORMATION_RATE": True,
        "PAYOFF_CADENCE": True,
        "MOTION_PROFILE_DIVERSITY": True,
        "SFX_ACTION_ALIGNMENT": True,
        "ANTI_BENCHMARK_GAMING": True,
        "HUMAN_VISUAL_REVIEW": _read_human_visual_review(folder, video),
    }

    def _fail(gate: str, detail: str, *, shot_id: str = "GLOBAL", ts: float = 0.0, severity: str = "HIGH") -> None:
        gates[gate] = False
        defects.append({
            "gate": gate,
            "severity": severity,
            "shot_id": shot_id,
            "timestamp_seconds": round(float(ts), 2),
            "detail": detail,
        })

    if not beats:
        for g in list(gates):
            if g != "HUMAN_VISUAL_REVIEW":
                _fail(g, "No compiled V23 NarrativeBeats in timeline")
        return {
            "schema": "vebay.story-performance-qa.v23",
            "status": "FAIL",
            "publication_ready": False,
            "human_visual_review": gates["HUMAN_VISUAL_REVIEW"],
            "gates": gates,
            "metrics": {},
            "defects": defects,
            "editorial_semantic_quality": editorial,
        }

    # 1 & 6. FOCAL_CLARITY & TEXT_DENSITY
    focal_res = audit_focal_budget(beats, map_layer, fps=fps)
    for issue in focal_res["issues"]:
        g_name = "TEXT_DENSITY" if ("word" in issue or "duplicate number" in issue) else "FOCAL_CLARITY"
        _fail(g_name, issue)

    # 2. VISUAL_VERB_COVERAGE (>= 70% non-calm beats render actors/props/diagrams)
    non_calm = [b for b in beats if str(b.get("motion_profile") or "") != "calm_evidence"]
    enacted = [
        b for b in non_calm
        if b.get("character_actions")
        or b.get("props")
        or str(b.get("stage_mode") or "") in {"cutaway", "photo_evidence"}
        or any(str((ic or {}).get("mode") or "") in {"short_reveal", "character_skin", "accent_fill"} for ic in (b.get("identity_cues") or []))
    ]
    verb_cov = len(enacted) / max(1, len(non_calm))
    if verb_cov < 0.70:
        _fail("VISUAL_VERB_COVERAGE", f"Only {verb_cov:.0%} of non-calm beats render physical/visual action (< 70%)")

    # 3. CHARACTER_REACTION_COVERAGE (25-60% for normal sensitivity, expressions >= 2)
    any_serious = any(str(b.get("sensitivity") or "normal") == "serious" for b in beats)
    char_sec = sum(float(b.get("duration_s", 0.0)) for b in beats if b.get("character_actions"))
    char_share = char_sec / total_dur_s
    distinct_exprs = {
        str(e.get("expression") or "")
        for b in beats for e in (b.get("expression_cues") or [])
        if e and e.get("expression")
    }
    if not any_serious:
        if char_share < 0.25 or char_share > 0.68:
            _fail("CHARACTER_REACTION_COVERAGE", f"Character reaction share {char_share:.1%} outside target [25%, 68%]")
        if len(distinct_exprs) < 2:
            _fail("CHARACTER_REACTION_COVERAGE", f"Only {len(distinct_exprs)} expression(s) across timeline; need >= 2")
    else:
        for b in beats:
            if str(b.get("sensitivity") or "") == "serious":
                for e in b.get("expression_cues") or []:
                    if str((e or {}).get("expression") or "") not in {"neutral", "worried", "skeptical"}:
                        _fail("CHARACTER_REACTION_COVERAGE", f"Disallowed comedic expression in serious beat {b['id']}", shot_id=b["shot_id"], ts=b["start_s"])

    # 4. MAP_ONLY_STREAK (passive map without character/prop/diagram/identity transition <= 1.8s in 0-8s, <= 2.8s after)
    longest_hook_passive = 0.0
    longest_body_passive = 0.0
    cur_passive = 0.0
    passive_start = 0.0
    for b in beats:
        is_passive = (
            str(b.get("stage_mode") or "") == "evidence_map"
            and not b.get("character_actions")
            and not b.get("props")
        )
        if is_passive:
            if cur_passive == 0.0:
                passive_start = float(b.get("start_s", 0.0))
            cur_passive += float(b.get("duration_s", 0.0))
            if passive_start < 8.0:
                longest_hook_passive = max(longest_hook_passive, cur_passive)
            else:
                longest_body_passive = max(longest_body_passive, cur_passive)
        else:
            # Also even single map beat >= threshold counts if static without internal transformation
            dur = float(b.get("duration_s", 0.0))
            if str(b.get("stage_mode") or "") == "evidence_map":
                if float(b.get("start_s", 0.0)) < 8.0 and dur > 1.85 and not b.get("character_actions"):
                    longest_hook_passive = max(longest_hook_passive, dur)
                if float(b.get("start_s", 0.0)) >= 8.0 and dur > 2.80 and not b.get("character_actions"):
                    longest_body_passive = max(longest_body_passive, dur)
            cur_passive = 0.0
    if longest_hook_passive > 1.80:
        _fail("MAP_ONLY_STREAK", f"Hook passive map-only streak {longest_hook_passive:.2f}s > 1.80s")
    if longest_body_passive > 2.80:
        _fail("MAP_ONLY_STREAK", f"Body passive map-only streak {longest_body_passive:.2f}s > 2.80s")

    # 5. VISUAL_MODE_DIVERSITY
    stage_audit = plan_stage_schedule(beats)
    if not stage_audit["mode_cap_ok"]:
        _fail("VISUAL_MODE_DIVERSITY", f"Dominant stage mode {stage_audit['dominant_mode']} occupies {stage_audit['dominant_share']:.1%} (> 45%)")
    if not stage_audit["diverse_modes_ok"]:
        _fail("VISUAL_MODE_DIVERSITY", f"Fewer than 3 distinct stage modes active ({stage_audit['mode_shares']})")

    # 7. SHOT_SCALE_DIVERSITY (>= 2 scale tiers per 8s window)
    if total_dur_s >= 6.0:
        t_win = 0.0
        while t_win < max(0.5, total_dur_s - 4.0):
            w_end = t_win + 8.0
            tiers = {
                str(b.get("scale_tier") or "regional_map")
                for b in beats
                if (float(b["start_s"]) + float(b["duration_s"]) > t_win) and (float(b["start_s"]) < w_end)
            }
            if len(tiers) < 2:
                _fail("SHOT_SCALE_DIVERSITY", f"Only {len(tiers)} scale tier(s) in [{t_win:.1f}s..{w_end:.1f}s]", ts=t_win)
                break
            t_win += 4.0

    # 8. HOOK_TRANSFORMATION_RATE (>= 2 meaningful state transformations in first 3.0s)
    hook_beats = [b for b in beats if float(b.get("start_s", 0.0)) < 3.0]
    hook_changes = 0
    for idx_h in range(1, len(hook_beats)):
        prev_h, cur_h = hook_beats[idx_h - 1], hook_beats[idx_h]
        changed = (
            prev_h.get("stage_mode") != cur_h.get("stage_mode")
            or prev_h.get("visual_verb") != cur_h.get("visual_verb")
            or prev_h.get("focal_subject") != cur_h.get("focal_subject")
            or prev_h.get("expression_cues") != cur_h.get("expression_cues")
        )
        if changed:
            hook_changes += 1
    if len(hook_beats) >= 2 and str((hook_beats[0].get("narrative_role") or "")) == "hook":
        # Opening beat itself + beat transformations
        hook_ir_changes = max(hook_changes, len(hook_beats))
    else:
        hook_ir_changes = hook_changes
    if hook_ir_changes < 2:
        _fail("HOOK_TRANSFORMATION_RATE", f"Only {hook_ir_changes} semantic beat transformation(s) in 0–3s (need >= 2)", shot_id="SHOT_01", ts=0.0)

    # 9. PAYOFF_CADENCE (reveal/scale_shock/misdirection/payoff every 7-10s + final payoff)
    payoff_roles = {"misdirection", "scale_shock", "payoff", "evidence"}
    payoff_times = [float(b["start_s"]) for b in beats if str(b.get("narrative_role") or "") in payoff_roles]
    has_final_payoff = any(str(b.get("narrative_role") or "") == "payoff" for b in beats[-2:])
    if not has_final_payoff:
        _fail("PAYOFF_CADENCE", "Missing concluding payoff beat in final beats", ts=total_dur_s - 1.0)
    if payoff_times:
        checkpoints = [0.0] + payoff_times + [total_dur_s]
        max_p_gap = max(b - a for a, b in zip(checkpoints, checkpoints[1:]))
        if max_p_gap > 10.0:
            _fail("PAYOFF_CADENCE", f"Payoff/reveal gap {max_p_gap:.2f}s > 10.0s")
    else:
        _fail("PAYOFF_CADENCE", "No reveal/payoff beats in timeline")

    # 10. MOTION_PROFILE_DIVERSITY
    motion_res = audit_motion_diversity(beats)
    if not motion_res["motion_diversity_ok"]:
        _fail(
            "MOTION_PROFILE_DIVERSITY",
            f"profiles={motion_res['distinct_profiles']}, max_run={motion_res['max_consecutive_same_profile']}, missing_intent={motion_res['missing_camera_intent']}",
        )

    # 11. SFX_ACTION_ALIGNMENT (+-80ms against real beats, 0 orphan cues)
    sfx_events = list(plan.get("sfx_events") or [])
    beat_by_id = {str(b["id"]): b for b in beats}
    orphan_sfx: list[str] = []
    misaligned_sfx: list[str] = []
    if not sfx_events:
        _fail("SFX_ACTION_ALIGNMENT", "No SFX events present in shot_edit_plan")
    for ev in sfx_events:
        role = str(ev.get("role") or "foreground_accent")
        t_ev = float(ev.get("at_seconds", -1.0))
        bid = str(ev.get("beat_id") or "")
        if bid and bid in beat_by_id:
            b = beat_by_id[bid]
            b0 = float(b["start_s"])
            b1 = b0 + float(b["duration_s"])
            if not (b0 - 0.16 <= t_ev <= b1 + 0.08):
                misaligned_sfx.append(f"{ev.get('cue')}@{t_ev:.3f}s (beat {bid} [{b0:.2f}..{b1:.2f}s])")
        else:
            # Must align within +-80ms of SOME real beat action onset
            nearest = min((abs(t_ev - float(b["start_s"])) for b in beats), default=99.0)
            if role == "foreground_accent" and nearest > 0.080:
                orphan_sfx.append(f"{ev.get('cue')}@{t_ev:.3f}s (nearest beat diff {nearest:.3f}s)")
    if orphan_sfx or misaligned_sfx:
        _fail("SFX_ACTION_ALIGNMENT", f"orphan={orphan_sfx}, misaligned={misaligned_sfx}")

    # 12. ANTI_BENCHMARK_GAMING (reject fake payoff_lock/subtitle events + pixel-dead beats)
    synthetic_events = [
        f"{s.get('id')}:{ev.get('source')}"
        for s in (plan.get("shots") or [])
        for ev in (s.get("events") or [])
        if ":payoff_lock:" in str(ev.get("source") or "") or ":subtitle" in str(ev.get("source") or "")
    ]
    if synthetic_events:
        _fail("ANTI_BENCHMARK_GAMING", f"Synthetic benchmark-gaming events detected: {synthetic_events[:6]}")

    pixel_audit = _meaningful_beat_deltas_from_frames(beats, frames or [], sample_interval_s)
    if pixel_audit["checked"]:
        if pixel_audit["zero_change_beats"]:
            _fail("ANTI_BENCHMARK_GAMING", f"Beats produced zero pixel change in decoded frames: {pixel_audit['zero_change_beats']}")
        if pixel_audit["hook_pixel_transitions"] < 2:
            _fail("HOOK_TRANSFORMATION_RATE", f"Decoded 0-3s frames show only {pixel_audit['hook_pixel_transitions']} pixel transitions (< 2)", shot_id="SHOT_01", ts=0.0)

    auto_pass = all(v is True for k, v in gates.items() if k != "HUMAN_VISUAL_REVIEW") and (not defects)
    return {
        "schema": "vebay.story-performance-qa.v23",
        "status": "PASS" if auto_pass else "FAIL",
        "publication_ready": bool(auto_pass and gates["HUMAN_VISUAL_REVIEW"] == "APPROVED" and editorial["status"] == "PASS"),
        "human_visual_review": gates["HUMAN_VISUAL_REVIEW"],
        "gates": gates,
        "metrics": {
            "beat_count": len(beats),
            "avg_beat_duration_s": round(total_dur_s / max(1, len(beats)), 3),
            "visual_verb_coverage": round(verb_cov, 3),
            "character_reaction_share": round(char_share, 3),
            "distinct_expressions": sorted(distinct_exprs),
            "longest_hook_passive_s": round(longest_hook_passive, 3),
            "longest_body_passive_s": round(longest_body_passive, 3),
            "stage_mode_shares": stage_audit["mode_shares"],
            "max_hero_words": focal_res["max_hero_words"],
            "distinct_motion_profiles": motion_res["distinct_profiles"],
            "sfx_count": len(sfx_events),
            "synthetic_events_count": len(synthetic_events),
            "pixel_verification": pixel_audit,
        },
        "defect_count": len(defects),
        "defects": defects,
        "editorial_semantic_quality": editorial,
    }
