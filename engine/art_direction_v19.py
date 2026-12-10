"""VEBAY 19.0 unified art direction, fact deduplication, and semantic QA gates."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any


ART_DIRECTION_V19: dict[str, Any] = {
    "schema": "vebay.art-direction.v19",
    "identity": "cinematic_geographic_documentary",
    "palette": {
        "primary": (248, 250, 252),
        "accent": (242, 201, 107),
        "secondary": (122, 215, 240),
        "alert": (255, 120, 79),
        "surface": (5, 10, 18),
        "muted": (176, 192, 212),
    },
    "typography": {
        "hero_numeral_ratio": 0.105,
        "headline_ratio": 0.044,
        "subtitle_ratio": 0.024,
        "caption_ratio": 0.020,
    },
    "territory": {
        "default_flag_render_mode": "territory_texture",
        "default_territory_alpha": 0.52,
        "max_auto_territory_alpha": 0.65,
    },
    "composition": {
        "max_focal_overlays_per_shot": 2,
        "max_total_overlays_per_shot": 3,
        "default_scrim_alpha": 165,
    },
    "origins": (
        "script_explicit",
        "gemini_editorial",
        "v19_editorial_stat",
        "v19_editorial_headline",
        "v19_scientific_diagram",
        "v19_editorial_photo",
        "compiler_default",
        "preset_injection",
        "automatic_fallback",
    ),
}

DASHBOARD_WIDGET_TYPES = frozenset({
    "radial_stat_gauge",
    "corridor_compare_banner",
    "progress_hud",
    "switch_panel",
})

_OVERLAY_PRIORITY = {
    "ocean_depth_profile": 100,
    "orbital_altitude_diagram": 100,
    "strait_width_caliper": 100,
    "river_confluence_diagram": 100,
    "tectonic_divergence": 95,
    "canal_lock_diagram": 95,
    "equal_area_comparison": 95,
    "timezone_calendar_gag": 95,
    "scientific_flow_field": 88,
    "editorial_stat_hero": 85,
    "documentary_photo_callout": 80,
    "kinetic_headline": 72,
    "map_tape_label": 60,
    "location_data_label": 50,
    "data_callout": 45,
    "keyword_badge": 40,
    "teaser_strip": 35,
    "corridor_compare_banner": 25,
    "radial_stat_gauge": 20,
    "meme_asset": 15,
}

_SCIENTIFIC_FACT_TYPES = frozenset({
    "ocean_depth_profile",
    "orbital_altitude_diagram",
    "strait_width_caliper",
    "river_confluence_diagram",
    "editorial_stat_hero",
    "data_callout",
    "radial_stat_gauge",
    "kinetic_headline",
})


def _fold(text: Any) -> str:
    decomposed = unicodedata.normalize("NFD", str(text or ""))
    no_marks = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return no_marks.replace("đ", "d").replace("Đ", "D").casefold()


def extract_fact_numbers(text: Any) -> set[str]:
    """Extract normalized Arabic and spoken Vietnamese numbers to prevent duplicate fact cards."""
    raw = str(text or "")
    out: set[str] = set()
    for match in re.finditer(r"\d+(?:[.,]\d{3})*(?:[.,]\d+)?\s*%?", raw):
        token = match.group(0).strip()
        is_pct = token.endswith("%")
        num = token.rstrip("%").strip()
        # Normalize thousand dots/commas cleanly while keeping decimals (e.g. 2,8 -> 2.8, 2.688 -> 2688).
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", num):
            norm = num.replace(".", "")
        elif re.fullmatch(r"\d{1,3}(?:,\d{3})+", num):
            norm = num.replace(",", "")
        else:
            norm = num.replace(",", ".")
            if "." in norm:
                norm = norm.rstrip("0").rstrip(".") or "0"
        out.add(f"{norm}%" if is_pct else norm)
    if not out and raw:
        try:
            from engine.editorial_copy import extract_vietnamese_stat

            spoken = extract_vietnamese_stat(raw)
            if spoken:
                out.update(extract_fact_numbers(spoken))
        except ImportError:
            pass
    return out


def _overlay_fact_text(overlay: dict[str, Any]) -> str:
    parts = [
        overlay.get("text"),
        overlay.get("value_text"),
        overlay.get("label"),
        overlay.get("title"),
        overlay.get("subtitle"),
        overlay.get("metric"),
        overlay.get("depth_label"),
        overlay.get("altitude_label"),
        overlay.get("width_label"),
        overlay.get("distance_label"),
    ]
    return " ".join(str(p) for p in parts if p)


def deduplicate_shot_overlays(overlays: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep at most one primary overlay representation per normalized numeric fact."""
    ranked = sorted(
        enumerate(overlays),
        key=lambda pair: (-_OVERLAY_PRIORITY.get(str(pair[1].get("type") or ""), 30), pair[0]),
    )
    claimed_facts: set[str] = set()
    kept_indices: set[int] = set()
    for idx, ov in ranked:
        otype = str(ov.get("type") or "")
        facts = extract_fact_numbers(_overlay_fact_text(ov))
        if facts and otype in _SCIENTIFIC_FACT_TYPES and (facts & claimed_facts):
            # Keep an explicit diagram or editorial hero over duplicate headlines/gauges,
            # and drop lower-priority duplicate fact widgets in the same shot.
            continue
        kept_indices.add(idx)
        if facts and otype in _SCIENTIFIC_FACT_TYPES:
            claimed_facts.update(facts)
    return [ov for idx, ov in enumerate(overlays) if idx in kept_indices]


def _circular_lon_in_band(lon: float, west: float, east: float) -> bool:
    """Check wrapped longitude containment within [west, east] modulo 360."""
    norm = ((float(lon) + 180.0) % 360.0) - 180.0
    w = ((float(west) + 180.0) % 360.0) - 180.0
    e = ((float(east) + 180.0) % 360.0) - 180.0
    if w <= e:
        return w <= norm <= e
    return norm >= w or norm <= e


_REGION_EXPECTATIONS: tuple[tuple[tuple[str, ...], dict[str, Any]], ...] = (
    (
        ("point nemo", "diem nemo", "nam thai binh duong", "south pacific"),
        {"label": "South Pacific", "lon_band": (140.0, -70.0), "lat_range": (-75.0, 20.0)},
    ),
    (
        ("malacca", "singapore strait", "phillip channel"),
        {"label": "Malacca / Singapore Strait", "lon_band": (90.0, 118.0), "lat_range": (-10.0, 18.0)},
    ),
    (
        ("bab el-mandeb", "bien do", "red sea", "vinh aden", "suez"),
        {"label": "Red Sea / Bab el-Mandeb", "lon_band": (25.0, 62.0), "lat_range": (2.0, 38.0)},
    ),
    (
        ("song nile", "nile trang", "nile xanh", "khartoum", "hop luu nile"),
        {"label": "Nile Basin", "lon_band": (20.0, 46.0), "lat_range": (-8.0, 36.0)},
    ),
)


def evaluate_artistic_and_semantic_qa(
    timeline: dict[str, Any],
    plan: dict[str, Any],
    folder: Path,
    preset: dict[str, Any] | None = None,
    *,
    media_metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate semantic geographic alignment, voice identity, camera choreography, clutter, audio, and publish state."""
    overlay_prof = dict((preset or {}).get("overlay_profile") or {})
    editorial_mode = str(overlay_prof.get("editorial_mode") or "v18_legacy")
    is_v19 = editorial_mode in {"v19_cinematic", "v23_story_performance"}
    fps = max(1, int(timeline.get("fps") or 60))
    map_layer = dict((timeline.get("scene") or {}).get("map_layer") or {})
    map_shots = dict(map_layer.get("shots") or {})
    countries = [c for c in (map_layer.get("countries") or []) if isinstance(c, dict)]

    defects: list[dict[str, Any]] = []
    gates = {
        "SEMANTIC_GEOGRAPHIC_ALIGNMENT": True,
        "CAMERA_CHOREOGRAPHY": True,
        "FACT_DEDUPLICATION": True,
        "FLAG_RESTRAINT": True,
        "DASHBOARD_CLUTTER": True,
        "NO_UNRESEARCHED_MEMES": True,
        "SCIENTIFIC_MECHANISM_MATCH": True,
        "PHOTO_COMPOSITING": True,
        "VOICE_IDENTITY_HAIDANG": True,
        "AUDIO_BALANCE": True,
    }

    # Global episode region context fallback for macro-geographic checks.
    episode_folded = _fold(
        " ".join(f"{s.get('voice', '')} {s.get('visual', '')}" for s in (timeline.get("shots") or []))
    )

    for shot in timeline.get("shots") or []:
        sid = str(shot.get("id") or "")
        start_sec = round(float(shot.get("start_frame", 0)) / fps, 2)
        end_sec = round(float(shot.get("end_frame", shot.get("start_frame", 0))) / fps, 2)
        voice_raw = str(shot.get("voice") or "")
        visual_raw = str(shot.get("visual") or "")
        shot_folded = _fold(f"{voice_raw} {visual_raw}")
        overlays = list(shot.get("overlays") or [])

        # 1) Fact deduplication across widgets in the same shot.
        seen_facts: dict[str, list[str]] = {}
        for ov in overlays:
            otype = str(ov.get("type") or "")
            if otype not in _SCIENTIFIC_FACT_TYPES:
                continue
            for num in extract_fact_numbers(_overlay_fact_text(ov)):
                seen_facts.setdefault(num, []).append(otype)
        for num, types in seen_facts.items():
            if len(types) >= 2:
                gates["FACT_DEDUPLICATION"] = False
                defects.append({
                    "gate": "FACT_DEDUPLICATION",
                    "severity": "HIGH",
                    "shot_id": sid,
                    "timestamp_seconds": start_sec,
                    "detail": f"Fact {num!r} duplicated across {types}",
                })

        # 2) Dashboard clutter & unresearched meme audit.
        for ov in overlays:
            otype = str(ov.get("type") or "")
            origin = str(ov.get("origin") or "unspecified")
            if is_v19 and otype in DASHBOARD_WIDGET_TYPES and origin != "script_explicit":
                gates["DASHBOARD_CLUTTER"] = False
                defects.append({
                    "gate": "DASHBOARD_CLUTTER",
                    "severity": "HIGH",
                    "shot_id": sid,
                    "timestamp_seconds": start_sec,
                    "detail": f"Dashboard widget {otype!r} injected with origin={origin!r}",
                })
            if otype == "meme_asset" and origin != "script_explicit":
                gates["NO_UNRESEARCHED_MEMES"] = False
                defects.append({
                    "gate": "NO_UNRESEARCHED_MEMES",
                    "severity": "HIGH",
                    "shot_id": sid,
                    "timestamp_seconds": start_sec,
                    "detail": f"Unresearched meme_asset found (origin={origin!r})",
                })
            if otype == "scientific_flow_field":
                mode = str(ov.get("mode") or "")
                if mode in {"el_nino", "sea_ice"} and any(
                    tok in shot_folded for tok in ("song ", "river", "hop luu", "do sau", "mat cat", "tram vu tru")
                ):
                    gates["SCIENTIFIC_MECHANISM_MATCH"] = False
                    defects.append({
                        "gate": "SCIENTIFIC_MECHANISM_MATCH",
                        "severity": "HIGH",
                        "shot_id": sid,
                        "timestamp_seconds": start_sec,
                        "detail": f"scientific_flow_field(mode={mode}) misapplied to non-ocean/ice mechanism",
                    })
            if otype == "documentary_photo_callout" and ov.get("asset_role") == "illustrative_image":
                label_txt = _fold(f"{ov.get('role_badge', '')} {ov.get('caption', '')}")
                if not ov.get("needs_illustrative_label") and "minh hoa" not in label_txt and "illustrative" not in label_txt:
                    defects.append({
                        "gate": "SEMANTIC_GEOGRAPHIC_ALIGNMENT",
                        "severity": "MEDIUM",
                        "shot_id": sid,
                        "timestamp_seconds": start_sec,
                        "detail": "Illustrative photo missing visible 'ẢNH MINH HỌA' disclosure label",
                    })
            if otype == "documentary_photo_callout" and ("pin_x" in ov or "pin_y" in ov):
                if str(ov.get("geolocation_class") or "") != "EXACT_GEOLOCATED_EVIDENCE":
                    gates["PHOTO_COMPOSITING"] = False
                    defects.append({
                        "gate": "PHOTO_COMPOSITING",
                        "severity": "HIGH",
                        "shot_id": sid,
                        "timestamp_seconds": start_sec,
                        "detail": (
                            f"Documentary photo pin attached without verified EXACT_GEOLOCATED_EVIDENCE "
                            f"(geolocation_class={ov.get('geolocation_class')!r})"
                        ),
                    })
            if is_v19 and otype == "documentary_photo_callout":
                cstyle = str(ov.get("compose_style") or "")
                if cstyle not in {"editorial_masked", "cutout_composite"}:
                    gates["PHOTO_COMPOSITING"] = False
                    defects.append({
                        "gate": "PHOTO_COMPOSITING",
                        "severity": "HIGH",
                        "shot_id": sid,
                        "timestamp_seconds": start_sec,
                        "detail": f"Unmasked rectangular documentary_photo_callout (compose_style={cstyle!r})",
                    })
                elif cstyle == "editorial_masked":
                    rel_photo = str(ov.get("path") or "").strip()
                    if not rel_photo or not (folder / rel_photo).is_file():
                        gates["PHOTO_COMPOSITING"] = False
                        defects.append({
                            "gate": "PHOTO_COMPOSITING",
                            "severity": "HIGH",
                            "shot_id": sid,
                            "timestamp_seconds": start_sec,
                            "detail": f"Missing documentary photo file for editorial_masked verification ({rel_photo!r})",
                        })
                    else:
                        try:
                            import numpy as _np
                            from PIL import Image
                            from .editorial_overlays_v18 import documentary_photo_callout

                            tw, th = 270, 480
                            probe_canvas = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
                            probe_ov = {
                                **ov,
                                "caption": "",
                                "credit": "",
                                "role_badge": "",
                                "needs_illustrative_label": False,
                                "_lifetime_t": 0.6,
                            }
                            documentary_photo_callout(probe_canvas, folder, probe_ov, 1.0, 1.0)
                            pad_p = max(3, round(tw * 0.004))
                            footer_p = max(22, round(tw * 0.030))
                            max_bh_p = round(th * float(ov.get("box_height", 0.18)))
                            cw_p = max(48, min(round(tw * 0.90) - round(tw * 0.10) - pad_p * 2, round(tw * float(ov.get("width", 0.44)))))
                            ch_p = max(32, min(round(cw_p * float(ov.get("aspect", 0.58))), max_bh_p - footer_p - pad_p * 2))
                            x_p = max(round(tw * 0.10) + pad_p, min(round(tw * 0.90) - cw_p - pad_p - 1, round(tw * float(ov.get("x", 0.46)))))
                            y_p = max(round(th * 0.15) + pad_p, min(round(th * 0.80) - ch_p - footer_p - pad_p - 1, round(th * float(ov.get("y", 0.44)))))
                            arr = _np.asarray(probe_canvas).astype(_np.float32)
                            luma = (arr[..., 3] / 255.0) * (0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2])
                            c_sz = max(4, min(8, cw_p // 10, ch_p // 8))
                            corner_means = [
                                float(_np.mean(luma[y_p:y_p + c_sz, x_p:x_p + c_sz])),
                                float(_np.mean(luma[y_p:y_p + c_sz, x_p + cw_p - c_sz:x_p + cw_p])),
                                float(_np.mean(luma[y_p + ch_p - c_sz:y_p + ch_p, x_p:x_p + c_sz])),
                                float(_np.mean(luma[y_p + ch_p - c_sz:y_p + ch_p, x_p + cw_p - c_sz:x_p + cw_p])),
                            ]
                            top_h = max(6, ch_p // 8)
                            top_strip_luma = float(_np.mean(luma[y_p:y_p + top_h, x_p:x_p + cw_p]))
                            band_lo = y_p + max(6, ch_p // 8)
                            band_hi = max(band_lo + 2, y_p + ch_p // 3)
                            upper_band_luma = float(_np.mean(luma[band_lo:band_hi, x_p + cw_p // 5:x_p + (4 * cw_p) // 5]))
                            if max(corner_means) > 18.0 or top_strip_luma > 48.0 or upper_band_luma > 145.0:
                                gates["PHOTO_COMPOSITING"] = False
                                defects.append({
                                    "gate": "PHOTO_COMPOSITING",
                                    "severity": "HIGH",
                                    "shot_id": sid,
                                    "timestamp_seconds": start_sec,
                                    "detail": (
                                        f"Photo composite still shows rectangular corners/bright sky strip "
                                        f"(max_corner_luma={max(corner_means):.1f}, top_strip_luma={top_strip_luma:.1f}, "
                                        f"upper_band_luma={upper_band_luma:.1f})"
                                    ),
                                })
                        except Exception as exc:
                            gates["PHOTO_COMPOSITING"] = False
                            defects.append({
                                "gate": "PHOTO_COMPOSITING",
                                "severity": "HIGH",
                                "shot_id": sid,
                                "timestamp_seconds": start_sec,
                                "detail": f"Failed PHOTO_COMPOSITING verification: {exc}",
                            })

        if is_v19 and len(overlays) > int(ART_DIRECTION_V19["composition"]["max_total_overlays_per_shot"]):
            gates["DASHBOARD_CLUTTER"] = False
            defects.append({
                "gate": "DASHBOARD_CLUTTER",
                "severity": "MEDIUM",
                "shot_id": sid,
                "timestamp_seconds": start_sec,
                "detail": f"{len(overlays)} overlays stacked in one beat (max 3)",
            })

        # 3) Semantic geographic alignment (camera vs narrated region & narrow-strait zoom check).
        cam_cfg = dict(map_shots.get(sid) or {})
        framing = dict(cam_cfg.get("framing_end") or cam_cfg.get("framing") or {})
        if framing and all(k in framing for k in ("lon_min", "lon_max", "lat_min", "lat_max")):
            lon_min = float(framing["lon_min"])
            lon_max = float(framing["lon_max"])
            lat_min = float(framing["lat_min"])
            lat_max = float(framing["lat_max"])
            lon_span = abs(lon_max - lon_min) if lon_max >= lon_min else (lon_max - lon_min) % 360.0
            c_lon = 0.5 * (lon_min + lon_max)
            c_lat = 0.5 * (lat_min + lat_max)
            # Narrow strait / local corridor check: do not pull out to global framing when claiming < 20 km width.
            is_narrow_claim = bool(
                re.search(r"\b(?:1?\d(?:[.,]\d+)?)\s*(?:km|kilomet)\b", shot_folded)
                and any(k in shot_folded for k in ("eo bien", "strait", "hep", "chieu rong", "kenh dao", "phillip"))
                and "cach bo" not in shot_folded
                and "vong them" not in shot_folded
            )
            if is_narrow_claim and lon_span > 22.0:
                gates["SEMANTIC_GEOGRAPHIC_ALIGNMENT"] = False
                defects.append({
                    "gate": "SEMANTIC_GEOGRAPHIC_ALIGNMENT",
                    "severity": "HIGH",
                    "shot_id": sid,
                    "timestamp_seconds": start_sec,
                    "detail": f"Globe pullback (lon_span={lon_span:.1f}deg) during narrow width measurement",
                })
            # Check regional continuity against macro topic when shot lacks explicit outside region justification.
            check_text = shot_folded if any(
                any(alias in shot_folded for alias in aliases) for aliases, _ in _REGION_EXPECTATIONS
            ) else episode_folded
            for aliases, spec in _REGION_EXPECTATIONS:
                if any(alias in check_text for alias in aliases):
                    # Allow explicit outside-region mention only if that outside region is named in this shot.
                    outside_mentions = any(
                        ext in shot_folded for ext in ("nga", "russia", "hoa ky", "united states", "nam phi", "south africa", "an do", "india")
                    )
                    if not outside_mentions and not (
                        _circular_lon_in_band(c_lon, *spec["lon_band"])
                        and spec["lat_range"][0] <= c_lat <= spec["lat_range"][1]
                    ):
                        gates["SEMANTIC_GEOGRAPHIC_ALIGNMENT"] = False
                        defects.append({
                            "gate": "SEMANTIC_GEOGRAPHIC_ALIGNMENT",
                            "severity": "HIGH",
                            "shot_id": sid,
                            "timestamp_seconds": start_sec,
                            "detail": (
                                f"Camera ({c_lat:.1f}, {c_lon:.1f}) drifted outside expected {spec['label']} "
                                f"window ({start_sec}s–{end_sec}s)"
                            ),
                        })
                    break

    # 3b) Camera choreography check: local chokepoint/close-up shots must not pull wider than opening regional frame.
    shot_list = list(timeline.get("shots") or [])
    if is_v19 and len(shot_list) >= 2:
        def _framing_span(shot_id: str, end_key: bool = True) -> float | None:
            cam = dict(map_shots.get(shot_id) or {})
            fr = dict(
                (cam.get("framing_end") or cam.get("framing") or {})
                if end_key
                else (cam.get("framing_start") or cam.get("framing") or {})
            )
            if not all(k in fr for k in ("lon_min", "lon_max", "lat_min", "lat_max")):
                return None
            lo0, lo1 = float(fr["lon_min"]), float(fr["lon_max"])
            la0, la1 = float(fr["lat_min"]), float(fr["lat_max"])
            lon_d = abs(lo1 - lo0) if lo1 >= lo0 else (lo1 - lo0) % 360.0
            lat_d = abs(la1 - la0)
            return max(lon_d, lat_d)

        s1_id = str(shot_list[0].get("id") or "")
        s1_proj = str((map_shots.get(s1_id) or {}).get("projection") or "").lower()
        s1_span = _framing_span(s1_id, end_key=True)
        for s_idx, sh in enumerate(shot_list[1:], start=1):
            sh_id = str(sh.get("id") or "")
            sh_span = _framing_span(sh_id, end_key=True)
            sh_fold = _fold(f"{sh.get('voice', '')} {sh.get('visual', '')} {sh.get('camera_rule', '')}")
            local_intent = any(k in sh_fold for k in ("close_push", "can canh", "hop luu", "eo bien hep", "phillip channel"))
            if (
                s1_span is not None
                and sh_span is not None
                and s1_proj != "globe"
                and local_intent
                and sh_span > s1_span * 1.15
            ):
                gates["CAMERA_CHOREOGRAPHY"] = False
                defects.append({
                    "gate": "CAMERA_CHOREOGRAPHY",
                    "severity": "HIGH",
                    "shot_id": sh_id,
                    "timestamp_seconds": round(float(sh.get("start_frame", 0)) / fps, 2),
                    "detail": f"Close/local shot widened instead of tightening framing ({sh_span:.1f}deg > SHOT_01 {s1_span:.1f}deg)",
                })

    # 4) Country flag polygon restraint check.
    if is_v19:
        for c in countries:
            rmode = str(c.get("flag_render_mode") or "subtle_outline")
            alpha = float(c.get("flag_territory_alpha") or 0.0)
            explicit_flag = bool(c.get("explicit_flag_mask"))
            if rmode == "territory_texture" and alpha > 0.65 and not explicit_flag:
                gates["FLAG_RESTRAINT"] = False
                defects.append({
                    "gate": "FLAG_RESTRAINT",
                    "severity": "MEDIUM",
                    "shot_id": str(c.get("reveal_shot") or "GLOBAL"),
                    "timestamp_seconds": 0.0,
                    "detail": f"Full-polygon territory flag blanket on {c.get('iso_a3') or c.get('name')} (alpha={alpha:.2f})",
                })

    # 4b) Mandatory Owner Voice (Phất Bậy) or explicit VieNeuAI preset identity check when episode audio provenance exists.
    from engine.vieneu_provider import BUILTIN_PRESET_VOICE, OWNER_VOICE_ALIASES, OWNER_VOICE_ID, is_owner_voice_id

    voice_cfg_path = folder / "audio" / "voice_config.json"
    tts_manifest_path = folder / "audio" / "tts_manifest.json"
    required_voice = str(((preset or {}).get("voice") or {}).get("enforce_voice_id") or OWNER_VOICE_ID)
    accepted_voices = (
        set(OWNER_VOICE_ALIASES) if is_owner_voice_id(required_voice) else {required_voice, BUILTIN_PRESET_VOICE}
    )
    audio_wavs = sorted((folder / "audio").glob("SHOT_*.wav")) if (folder / "audio").is_dir() else []
    if audio_wavs and not voice_cfg_path.is_file() and (((preset or {}).get("voice") or {}).get("enforce_voice_id")):
        gates["VOICE_IDENTITY_HAIDANG"] = False
        defects.append({
            "gate": "VOICE_IDENTITY_HAIDANG",
            "severity": "HIGH",
            "shot_id": "GLOBAL",
            "timestamp_seconds": 0.0,
            "detail": f"Spoken shot WAV files present without audio/voice_config.json provenance for mandatory {required_voice!r}",
        })
    if voice_cfg_path.is_file():
        try:
            vcfg = json.loads(voice_cfg_path.read_text(encoding="utf-8"))
            if str(vcfg.get("provider") or "") != "vieneu" or str(vcfg.get("voice_id") or "") not in accepted_voices:
                gates["VOICE_IDENTITY_HAIDANG"] = False
                defects.append({
                    "gate": "VOICE_IDENTITY_HAIDANG",
                    "severity": "HIGH",
                    "shot_id": "GLOBAL",
                    "timestamp_seconds": 0.0,
                    "detail": f"voice_config uses provider={vcfg.get('provider')!r}, voice_id={vcfg.get('voice_id')!r}; must be vieneu / {required_voice!r}",
                })
        except (OSError, ValueError):
            gates["VOICE_IDENTITY_HAIDANG"] = False
            defects.append({
                "gate": "VOICE_IDENTITY_HAIDANG",
                "severity": "HIGH",
                "shot_id": "GLOBAL",
                "timestamp_seconds": 0.0,
                "detail": "Malformed audio/voice_config.json",
            })
    if tts_manifest_path.is_file():
        try:
            tm = json.loads(tts_manifest_path.read_text(encoding="utf-8"))
            for row in tm.get("shots") or []:
                if str(row.get("provider") or "") != "vieneu" or str(row.get("voice_id") or "") not in accepted_voices:
                    gates["VOICE_IDENTITY_HAIDANG"] = False
                    defects.append({
                        "gate": "VOICE_IDENTITY_HAIDANG",
                        "severity": "HIGH",
                        "shot_id": str(row.get("shot_id") or "GLOBAL"),
                        "timestamp_seconds": 0.0,
                        "detail": f"Shot TTS synthesized with voice_id={row.get('voice_id')!r}; mandatory VieNeuAI voice {required_voice!r} required",
                    })
                    break
        except (OSError, ValueError):
            pass

    # 5) Audio balance, stereo delivery & human listening gate check.
    stems_path = folder / "reports" / "audio_stems_report.json"
    listening_status = "AUDIO_LISTENING_PENDING"
    audio_metrics: dict[str, Any] = {}
    if stems_path.is_file():
        try:
            stems_rep = json.loads(stems_path.read_text(encoding="utf-8"))
            raw_ls = str(stems_rep.get("listening_status") or "").strip().upper()
            listening_status = raw_ls or "AUDIO_LISTENING_PENDING"
            audio_metrics = {
                "vo_rms_dbfs": stems_rep.get("vo_rms_dbfs"),
                "sfx_rms_dbfs": stems_rep.get("sfx_rms_dbfs"),
                "sfx_to_vo_rms_db": stems_rep.get("sfx_to_vo_rms_db"),
            }
            rel_db = stems_rep.get("sfx_to_vo_rms_db")
            if rel_db is not None and float(rel_db) > -6.0:
                gates["AUDIO_BALANCE"] = False
                defects.append({
                    "gate": "AUDIO_BALANCE",
                    "severity": "HIGH",
                    "shot_id": "GLOBAL",
                    "timestamp_seconds": 0.0,
                    "detail": f"SFX active level too loud vs VO (sfx_to_vo_rms_db={rel_db:+.2f} dB; must be <= -6.0 dB)",
                })
        except (OSError, ValueError):
            pass
    if isinstance(media_metrics, dict):
        ch = media_metrics.get("audio_channels")
        if ch is not None and int(ch) != 2:
            gates["AUDIO_BALANCE"] = False
            defects.append({
                "gate": "AUDIO_BALANCE",
                "severity": "HIGH",
                "shot_id": "GLOBAL",
                "timestamp_seconds": 0.0,
                "detail": f"Encoded audio must be stereo (2 channels), found audio_channels={ch}",
            })
        if media_metrics.get("lufs_ok") is False:
            gates["AUDIO_BALANCE"] = False
            defects.append({
                "gate": "AUDIO_BALANCE",
                "severity": "HIGH",
                "shot_id": "GLOBAL",
                "timestamp_seconds": 0.0,
                "detail": f"Integrated loudness {media_metrics.get('integrated_lufs')} LUFS outside [-15.0, -13.0] LUFS",
            })
        if media_metrics.get("true_peak_ok") is False:
            gates["AUDIO_BALANCE"] = False
            defects.append({
                "gate": "AUDIO_BALANCE",
                "severity": "HIGH",
                "shot_id": "GLOBAL",
                "timestamp_seconds": 0.0,
                "detail": f"True peak {media_metrics.get('true_peak_dbtp')} dBTP exceeds -1.0 dBTP",
            })

    high_or_med = [d for d in defects if d["severity"] in {"HIGH", "MEDIUM"}]
    artistic_status = "PASS" if (all(gates.values()) and not high_or_med) else "REVISE"
    if artistic_status != "PASS":
        publication_status = "REVISE"
    elif listening_status in {"LISTENING_REJECTED", "REJECTED", "FAILED", "REVISE"}:
        publication_status = "REVISE"
    elif listening_status == "LISTENING_APPROVED":
        publication_status = "PRODUCTION_RELEASE"
    else:
        publication_status = "PENDING_LISTENING_REVIEW"

    return {
        "schema": "vebay.artistic-qa.v19",
        "editorial_mode": editorial_mode,
        "artistic_status": artistic_status,
        "publication_status": publication_status,
        "listening_status": listening_status,
        "audio_metrics": audio_metrics,
        "gates": gates,
        "defect_count": len(defects),
        "defects": defects,
    }
