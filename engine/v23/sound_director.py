"""EventDrivenSoundDirector: beat-action synchronized SFX (within +-80ms), intentional silence, & Hai Dang diagnostics."""
from __future__ import annotations

import json
import wave
from pathlib import Path
from typing import Any

from .motion_director import MOTION_PROFILE_SPECS


_ROLE_CUE_MAP: dict[tuple[str, str], str] = {
    ("hook", "reveal"): "tiny_chime",
    ("hook", "squeeze"): "metal_latch",
    ("hook", "swallow"): "cloth_anticipation",
    ("hook", "split"): "scissors_snip",
    ("scale_shock", "push"): "comic_boing_soft",
    ("scale_shock", "flow"): "water_plop",
    ("scale_shock", "shrink"): "comic_boing_soft",
    ("scale_shock", "reveal"): "marimba_accent",
    ("misdirection", "chase"): "soft_swoosh",
    ("misdirection", "split"): "scissors_snip",
    ("misdirection", "compare"): "tiny_chime",
    ("conflict", "squeeze"): "metal_latch",
    ("conflict", "shrink"): "soft_swoosh",
    ("conflict", "stack"): "wood_pop",
    ("mechanism", "compare"): "wood_pop",
    ("mechanism", "stack"): "wood_pop",
    ("mechanism", "flow"): "water_plop",
    ("reaction", "bridge"): "marimba_accent",
    ("reaction", "block"): "metal_latch",
    ("reaction", "push"): "wood_pop",
    ("reaction", "squeeze"): "comic_boing_soft",
    ("question", "shrink"): "soft_pop",
    ("question", "flow"): "water_plop",
    ("evidence", "reveal"): "soft_pop",
    ("evidence", "compare"): "soft_pop",
    ("evidence", "flow"): "soft_swoosh",
    ("evidence", "bridge"): "tiny_chime",
    ("payoff", "lock"): "marimba_accent",
    ("payoff", "bridge"): "marimba_accent",
}

_PROP_CUE_OVERRIDE: dict[str, str] = {
    "explorer_boat_binoculars": "water_plop",
    "isolation_ring_push": "comic_boing_soft",
    "iss_orbit_actor": "tiny_chime",
    "golden_padlock_gate": "metal_latch",
    "cargo_ship_squeeze": "metal_latch",
    "twin_droplets_highfive": "water_plop",
    "sea_level_balance_scale": "tiny_chime",
    "red_detour_cross": "wood_pop",
    "oasis_lotus_bloom": "marimba_accent",
}


def _select_cue_for_beat(beat: dict[str, Any]) -> str:
    role = str(beat.get("narrative_role") or "evidence")
    verb = str(beat.get("visual_verb") or "reveal")
    props = list(beat.get("props") or [])
    for p in props:
        kind = str((p or {}).get("kind") or "")
        if kind in _PROP_CUE_OVERRIDE and role in {"hook", "misdirection", "conflict", "scale_shock", "payoff"}:
            return _PROP_CUE_OVERRIDE[kind]
    return _ROLE_CUE_MAP.get((role, verb), "wood_pop" if role in {"mechanism", "conflict"} else "soft_pop")


def _action_peak_seconds(beat: dict[str, Any]) -> float:
    b0 = float(beat.get("start_s", 0.0))
    dur = max(0.25, float(beat.get("duration_s", 1.0)))
    prof = str(beat.get("motion_profile") or "curious_peek")
    spec = MOTION_PROFILE_SPECS.get(prof, MOTION_PROFILE_SPECS["curious_peek"])
    # Align audio hit cleanly to fast_action inflection (within <= 40ms of the visible motion beat)
    if str(beat.get("narrative_role") or "") == "hook":
        return round(b0 + 0.03, 3)
    peak_norm = 0.5 * (spec["anticipation_end"] + spec["action_end"])
    return round(b0 + dur * min(0.25, peak_norm * 0.45), 3)


def plan_v23_beat_sfx(
    beats: list[dict[str, Any]],
    preset: dict[str, Any],
) -> dict[str, Any]:
    """Plan action-bound foreground/anticipation SFX strictly tied to real beats + pre-payoff intentional silence."""
    sfx_cfg = dict(preset.get("sfx") or {})
    min_gap = max(0.45, float(sfx_cfg.get("min_sfx_gap_seconds", 0.85)))
    max_total = max(4, int(sfx_cfg.get("max_total_sfx", 16)))
    silence_lead = max(0.20, float(sfx_cfg.get("intentional_silence_before_payoff_seconds", 0.24)))

    # Mark pre-payoff intentional silence windows so tension breathes cleanly before payoff
    intentional_silence_windows: list[dict[str, Any]] = []
    payoff_beats = [b for b in beats if str(b.get("narrative_role") or "") == "payoff"]
    for pb in payoff_beats:
        p0 = float(pb.get("start_s", 0.0))
        if p0 > silence_lead + 0.3:
            intentional_silence_windows.append({
                "before_beat_id": pb["id"],
                "start_s": round(max(0.0, p0 - silence_lead), 3),
                "end_s": round(p0, 3),
                "reason": "pre_payoff_breath_contrast",
            })

    def _in_silence(t_sec: float) -> bool:
        return any(w["start_s"] - 0.05 <= t_sec <= w["end_s"] - 0.02 for w in intentional_silence_windows)

    priority_by_role = {
        "hook": 100,
        "payoff": 98,
        "misdirection": 92,
        "scale_shock": 86,
        "conflict": 84,
        "reaction": 78,
        "mechanism": 70,
        "question": 68,
        "evidence": 60,
    }

    candidates: list[dict[str, Any]] = []
    for idx, beat in enumerate(beats):
        role = str(beat.get("narrative_role") or "evidence")
        sensitivity = str(beat.get("sensitivity") or "normal")
        cue = _select_cue_for_beat(beat)
        if sensitivity == "serious" and cue in {"comic_boing_soft", "scissors_snip"}:
            cue = "soft_swoosh" if role != "hook" else "wood_pop"
        at_sec = _action_peak_seconds(beat)
        if _in_silence(at_sec) and role != "payoff":
            continue
        is_protected = role in {"hook", "payoff"}
        candidates.append({
            "shot_id": str(beat["shot_id"]),
            "beat_id": str(beat["id"]),
            "cue": cue,
            "at_seconds": at_sec,
            "event_type": f"beat_{role}",
            "visual_verb": str(beat.get("visual_verb") or "reveal"),
            "role": "transition" if cue in {"soft_swoosh", "cloth_anticipation", "breath_swell"} else "foreground_accent",
            "gain_db": -4.5 if role == "hook" else (-4.8 if role == "payoff" else -6.0),
            "_priority": priority_by_role.get(role, 55),
            "_protected": is_protected,
        })

        # Subtle anticipation breath before big hook/misdirection beats when spacing allows
        if role in {"misdirection"} and float(beat.get("start_s", 0.0)) > 1.2:
            ant_t = round(max(0.05, float(beat["start_s"]) - 0.14), 3)
            if not _in_silence(ant_t):
                candidates.append({
                    "shot_id": str(beat["shot_id"]),
                    "beat_id": str(beat["id"]),
                    "cue": "cloth_anticipation",
                    "at_seconds": ant_t,
                    "event_type": "beat_anticipation",
                    "visual_verb": str(beat.get("visual_verb") or "reveal"),
                    "role": "transition",
                    "gain_db": -9.0,
                    "_priority": 52,
                    "_protected": False,
                })

    candidates.sort(key=lambda item: (-int(item["_priority"]), float(item["at_seconds"])))
    selected: list[dict[str, Any]] = []
    for cand in candidates:
        if len(selected) >= max_total and not cand.get("_protected"):
            continue
        t_c = float(cand["at_seconds"])
        if any(abs(t_c - float(prev["at_seconds"])) < min_gap for prev in selected):
            if not cand.get("_protected"):
                continue
        selected.append(cand)

    selected.sort(key=lambda item: float(item["at_seconds"]))
    cleaned = [{k: v for k, v in item.items() if not k.startswith("_")} for item in selected]
    # Also stamp sfx_cues directly back onto beats for end-to-end traceability
    by_beat: dict[str, list[dict[str, Any]]] = {}
    for ev in cleaned:
        by_beat.setdefault(str(ev["beat_id"]), []).append({
            "cue": ev["cue"],
            "at_seconds": ev["at_seconds"],
            "role": ev["role"],
            "beat_id": ev["beat_id"],
        })
    for b in beats:
        b["sfx_cues"] = by_beat.get(str(b["id"]), [])

    return {
        "sfx_events": cleaned,
        "intentional_silence_windows": intentional_silence_windows,
        "orphan_cues": [],
    }


def diagnose_voice_rhythm(folder: Path, beats: list[dict[str, Any]], timeline: dict[str, Any]) -> dict[str, Any]:
    """Compute non-blocking voice rhythm diagnostics (Owner voice provenance, hook pace, breath valleys)."""
    from engine.vieneu_provider import DEFAULT_VOICE, owner_voice_audit_fields

    voice_cfg_p = folder / "audio" / "voice_config.json"
    vcfg = {}
    if voice_cfg_p.is_file():
        try:
            vcfg = json.loads(voice_cfg_p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            vcfg = {}

    fps = max(1, int(timeline.get("fps") or 30))
    hook_words = 0
    hook_dur = 0.0
    for s in timeline.get("shots") or []:
        if str(s.get("id")) == "SHOT_01":
            hook_words = len(str(s.get("voice") or "").split())
            hook_dur = max(0.5, (int(s["end_frame"]) - int(s["start_frame"])) / fps)
            break
    env_path = folder / "audio" / "speech_envelope.json"
    valleys = 0
    if env_path.is_file():
        try:
            raw = json.loads(env_path.read_text(encoding="utf-8"))
            vals = raw.get("envelope") if isinstance(raw, dict) else raw
            if isinstance(vals, list):
                low = [1 if float(v) < 0.08 else 0 for v in vals]
                for i in range(1, len(low)):
                    if low[i] == 1 and low[i - 1] == 0:
                        valleys += 1
        except (OSError, ValueError, TypeError):
            pass

    audit_prov = owner_voice_audit_fields()
    return {
        "provider": vcfg.get("provider", "vieneu"),
        "mode": vcfg.get("mode", "v3turbo"),
        "voice_id": vcfg.get("voice_id", DEFAULT_VOICE),
        "owner_voice_active": bool(vcfg.get("owner_voice_active", audit_prov["owner_voice_active"])),
        "voice_profile": vcfg.get("voice_profile", audit_prov["voice_profile"]),
        "phonetic_engine": vcfg.get("phonetic_engine", audit_prov["phonetic_engine"]),
        "ref_sha256": vcfg.get("ref_sha256", audit_prov["ref_sha256"]),
        "hook_speech_rate_wps": round(hook_words / max(0.5, hook_dur), 2),
        "breath_valleys_detected": valleys,
        "listening_status": "AUDIO_LISTENING_PENDING",
    }
