"""ContextualCountryIdentityPolicy: beat-scoped country highlight windows without persistent flag blankets."""
from __future__ import annotations

from typing import Any

from .beat_schema import IDENTITY_MODES


MODE_VISUAL_RULES: dict[str, dict[str, Any]] = {
    "none": {
        "fill_alpha": 0.0,
        "border_alpha": 0.0,
        "show_badge": False,
        "show_pill": False,
        "show_flag_tex": False,
    },
    "outline": {
        "fill_alpha": 0.0,
        "border_alpha": 0.85,
        "show_badge": False,
        "show_pill": False,
        "show_flag_tex": False,
    },
    "accent_fill": {
        "fill_alpha": 0.22,
        "border_alpha": 0.92,
        "show_badge": False,
        "show_pill": False,
        "show_flag_tex": False,
    },
    "flag_badge": {
        "fill_alpha": 0.14,
        "border_alpha": 0.88,
        "show_badge": True,
        "show_pill": True,
        "show_flag_tex": False,
    },
    "short_reveal": {
        "fill_alpha": 0.24,
        "border_alpha": 0.96,
        "show_badge": True,
        "show_pill": True,
        "show_flag_tex": True,
    },
    "character_skin": {
        "fill_alpha": 0.28,
        "border_alpha": 0.98,
        "show_badge": False,
        "show_pill": False,
        "show_flag_tex": False,
    },
}


def compile_country_identity_windows(
    beats: list[dict[str, Any]],
    shots: list[dict[str, Any]],
    countries: list[dict[str, Any]],
    *,
    fps: int = 30,
    preset: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compile per-country beat-scoped identity_windows obeying V23 restraint rules."""
    ci_cfg = dict((preset or {}).get("country_identity") or {})
    min_short_s = float(ci_cfg.get("short_reveal_min_seconds", 0.60))
    max_short_s = float(ci_cfg.get("short_reveal_max_seconds", 1.30))
    max_accent_alpha = 0.28

    shot_bounds = {
        str(s["id"]): (
            int(s.get("start_frame", 0)) / max(1, fps),
            max(int(s.get("start_frame", 0)) + 1, int(s.get("end_frame", 1))) / max(1, fps),
        )
        for s in shots
    }

    by_iso: dict[str, list[dict[str, Any]]] = {
        str(c.get("iso_a3") or "").upper(): []
        for c in countries
        if c.get("iso_a3")
    }
    violations: list[str] = []

    for beat in beats:
        sid = str(beat.get("shot_id") or "")
        if sid not in shot_bounds:
            continue
        sh0, sh1 = shot_bounds[sid]
        sh_dur = max(0.001, sh1 - sh0)
        b0 = float(beat.get("start_s", sh0))
        b_dur = max(0.05, float(beat.get("duration_s", 0.5)))
        b1 = b0 + b_dur
        l0 = max(0.0, min(1.0, (b0 - sh0) / sh_dur))
        l1 = max(l0 + 0.01, min(1.0, (b1 - sh0) / sh_dur))
        stage_mode = str(beat.get("stage_mode") or "evidence_map")
        reason = str(beat.get("editorial_reason") or "").strip()

        cue_map = {
            str(item.get("iso_a3") or "").upper(): dict(item)
            for item in (beat.get("identity_cues") or [])
            if isinstance(item, dict) and item.get("iso_a3")
        }

        for iso in by_iso:
            cue = cue_map.get(iso)
            if cue is None:
                mode = "none" if stage_mode in {"cutaway", "photo_evidence"} else "outline"
                fill_alpha = 0.0
            else:
                mode = str(cue.get("mode") or "outline")
                if mode not in IDENTITY_MODES:
                    mode = "outline"
                # Clamp short_reveal and character_skin strictly inside [0.6s..1.3s]
                rule = MODE_VISUAL_RULES[mode]
                raw_alpha = cue.get("fill_alpha")
                fill_alpha = float(raw_alpha) if raw_alpha is not None else float(rule["fill_alpha"])
                if mode == "accent_fill":
                    fill_alpha = max(0.12, min(max_accent_alpha, fill_alpha))
                else:
                    fill_alpha = max(0.0, min(0.32, fill_alpha))

            rule = MODE_VISUAL_RULES[mode]
            eff_l1 = l1
            if mode in {"short_reveal", "character_skin"} and not reason:
                win_dur = (l1 - l0) * sh_dur
                if win_dur > max_short_s:
                    # Show badge/skin cleanly inside the allowed burst window, then relax to outline
                    mid_l = min(l1, l0 + (max_short_s / sh_dur))
                    by_iso[iso].append({
                        "shot_id": sid,
                        "beat_id": beat["id"],
                        "local_start": round(l0, 4),
                        "local_end": round(mid_l, 4),
                        "mode": mode,
                        "fill_alpha": round(fill_alpha, 3),
                        "border_alpha": rule["border_alpha"],
                        "show_badge": bool(rule["show_badge"]),
                        "show_pill": bool(cue.get("show_pill", rule["show_pill"]) if cue else rule["show_pill"]),
                        "show_flag_tex": bool(cue.get("show_flag_tex", False) if cue else False),
                        "editorial_reason": reason,
                    })
                    tail_rule = MODE_VISUAL_RULES["outline"]
                    by_iso[iso].append({
                        "shot_id": sid,
                        "beat_id": beat["id"],
                        "local_start": round(mid_l, 4),
                        "local_end": round(l1, 4),
                        "mode": "outline",
                        "fill_alpha": 0.0,
                        "border_alpha": tail_rule["border_alpha"],
                        "show_badge": False,
                        "show_pill": False,
                        "show_flag_tex": False,
                        "editorial_reason": "",
                    })
                    continue
                elif win_dur < min_short_s and not cue:
                    mode = "flag_badge" if mode == "short_reveal" else "accent_fill"

            show_flag_tex = bool(cue.get("show_flag_tex", False) if cue else False)
            show_badge = bool(cue.get("show_badge", rule["show_badge"]) if cue else rule["show_badge"])
            show_pill = bool(cue.get("show_pill", rule["show_pill"]) if cue else rule["show_pill"])
            # Ban simultaneous flag_tex + round_badge + pill triple stacking unless editorial_reason exists.
            if show_flag_tex and show_badge and show_pill and not reason:
                show_flag_tex = False

            by_iso[iso].append({
                "shot_id": sid,
                "beat_id": beat["id"],
                "local_start": round(l0, 4),
                "local_end": round(eff_l1, 4),
                "mode": mode,
                "fill_alpha": round(fill_alpha, 3),
                "border_alpha": rule["border_alpha"],
                "show_badge": show_badge,
                "show_pill": show_pill,
                "show_flag_tex": show_flag_tex,
                "editorial_reason": reason,
            })

    # Audit duration of full-polygon textures / triple stacks
    for iso, wins in by_iso.items():
        for w in wins:
            sh0, sh1 = shot_bounds[w["shot_id"]]
            dur = (float(w["local_end"]) - float(w["local_start"])) * max(0.001, sh1 - sh0)
            if w["show_flag_tex"] and w["show_badge"] and w["show_pill"] and not w["editorial_reason"]:
                violations.append(f"{iso}@{w['beat_id']}: triple stack flag_tex+badge+pill without editorial_reason")
            if w["mode"] in {"short_reveal", "character_skin"} and dur > max_short_s + 0.05 and not w["editorial_reason"]:
                violations.append(f"{iso}@{w['beat_id']}: {w['mode']} lasts {dur:.2f}s (> {max_short_s}s)")
            if w["show_flag_tex"] and w["fill_alpha"] > 0.35 and not w["editorial_reason"]:
                violations.append(f"{iso}@{w['beat_id']}: prolonged polygon flag blanket alpha={w['fill_alpha']}")

    return {
        "schema": "vebay.v23.country-identity-windows.v1",
        "windows_by_iso": by_iso,
        "violations": violations,
    }
