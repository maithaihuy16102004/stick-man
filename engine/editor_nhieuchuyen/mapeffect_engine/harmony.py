"""VisualHarmonyCoordinator — Strict 7-Layer Z-Order, Per-Shot Budgets, & Zero Cross-Shot Leakage across All 18 PRO MAX Tools."""
from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Callable

from PIL import Image

from .auto_zoning import render_auto_zoning_layer
from .country_flags import render_country_flags_layer
from .geo_locked_weather import render_geo_locked_weather_layer
from .map_styles import apply_map_style, morph_map_styles
from .media_tools import render_custom_media_layer
from .motion_fx_and_typo import (
    render_3d_directional_arrow,
    render_active_motion_fx,
    render_callout_layer,
    render_historical_stamp_template,
    render_intro_overlay,
    render_kinetic_text_fx,
    render_map_text_layer,
    render_on_map_chart,
    render_template_popup_layer,
)
from .moving_objects_3d import filter_non_human_assets, is_blocked_human_asset, render_moving_objects_3d_layer
from .pins_and_markers import render_map_utilities_layer, render_pins_and_markers_layer, render_radar_coverage_layer
from .real_routing import render_real_route_layer
from .stroke_icons_100 import render_stroke_draw_icon_100
from .templates_pro import apply_mapeffect_template

ZORDER_LAYERS: tuple[str, ...] = ("L1", "L2", "L3", "L4", "L5", "L6", "L7")


@dataclass
class ShotVisualBudget:
    """Enforce hard per-shot framing budgets so frames stay cinematic and uncluttered."""

    max_cards_per_shot: int = 1
    max_moving_3d_per_shot: int = 2


class VisualHarmonyCoordinator:
    """Central per-shot coordinator enforcing L1..L7 Z-Order, asset safety, budgets, and 100% per-shot reset."""

    def __init__(self, budget: ShotVisualBudget | None = None) -> None:
        self.budget = budget or ShotVisualBudget()
        self.active_shot_id: str = ""
        self.last_layer_trace: list[str] = []

    def begin_shot(self, shot_id: str) -> None:
        """Reset all per-shot transient state before composing a shot frame."""
        self.active_shot_id = str(shot_id or "")
        self.last_layer_trace = []

    def enforce_shot_budget(self, shot_layers: dict[str, Any]) -> dict[str, Any]:
        """Return shallow-cloned, template-hydrated, budget-enforced, human-free layer config for one shot only."""
        clean = apply_mapeffect_template(shot_layers)

        # Propagate arrow_style template override into 3D arrows without deep-copying static points/geojson
        if clean.get("arrow_style") and isinstance(clean.get("arrows_3d"), list):
            clean["arrows_3d"] = [
                ({**arr, "style": clean["arrow_style"]} if (isinstance(arr, dict) and not arr.get("style")) else arr)
                for arr in clean["arrows_3d"]
            ]

        # L4: filter banned humans & cap simultaneous 3D objects to <= 2 (unless allow_formation=True)
        raw_objs = list(clean.get("moving_objects_3d") or [])
        safe_objs = filter_non_human_assets(raw_objs)
        allow_formation = bool(clean.get("allow_formation", False))
        if not allow_formation:
            safe_objs = safe_objs[: self.budget.max_moving_3d_per_shot]
        clean["moving_objects_3d"] = safe_objs

        raw_media = list(clean.get("custom_media") or [])
        clean["custom_media"] = [
            m for m in raw_media
            if isinstance(m, dict) and (bool(m.get("allow_human")) or not is_blocked_human_asset(str(m.get("path") or m.get("label") or "")))
        ]

        # L6: strictly max 1 card / chart / callout / media_card / big-stat per shot
        cards: list[dict[str, Any]] = []
        for k in ("widget", "chart", "callout", "media_card"):
            if isinstance(clean.get(k), dict) and clean[k]:
                cards.append({"kind": k, "payload": clean[k]})
        if len(cards) > self.budget.max_cards_per_shot:
            kept_kinds = {c["kind"] for c in cards[: self.budget.max_cards_per_shot]}
            for k in ("widget", "chart", "callout", "media_card"):
                if k not in kept_kinds:
                    clean[k] = None

        return clean

    def apply_l1_style_and_morph(
        self,
        base_canvas: Image.Image,
        layer_cfg: dict[str, Any],
        t_shot: float,
        *,
        secondary_frame: Image.Image | None = None,
    ) -> Image.Image:
        """Execute L1: optional map style LUT or mid-shot map_style_morph."""
        style_a = str(layer_cfg.get("map_style") or "").strip()
        morph = layer_cfg.get("map_morph") if isinstance(layer_cfg.get("map_morph"), dict) else None
        if morph:
            out = morph_map_styles(
                base_canvas,
                secondary_frame,
                t_shot,
                morph_start=float(morph.get("start", 0.28)),
                morph_duration=float(morph.get("duration", 0.20)),
                style_a=str(morph.get("from_style") or style_a or "tuoi_sang"),
                style_b=str(morph.get("to_style") or "toi"),
            )
        elif style_a:
            out = apply_map_style(base_canvas, style_a, intensity=float(layer_cfg.get("map_style_intensity", 1.0)))
        else:
            out = base_canvas
        self.last_layer_trace.append("L1")
        return out

    def render_overlays_l2_to_l5(
        self,
        canvas: Image.Image,
        size: tuple[int, int],
        project_fn: Callable[[float, float], tuple[float, float]],
        layer_cfg: dict[str, Any],
        t_shot: float,
        *,
        cur_zoom: float = 8.0,
        pitch_deg: float = 35.0,
        bearing_deg: float = 0.0,
        visible_fn: Callable[[float, float], bool] | None = None,
        pin_top_min_y: int = 0,
        occlude_box: tuple[int, int, int, int] | None = None,
        out_object_boxes: list[tuple[int, int, int, int]] | None = None,
    ) -> list[dict[str, Any]]:
        """Execute L2 -> L3 -> L4 -> L5 strictly in order inside the map/globe coordinate frame."""
        eff = self.enforce_shot_budget(layer_cfg)
        w, h = size
        title_box = (0, round(h * 0.12), w, max(round(h * 0.22), int(pin_top_min_y or 0)))

        # L2: Auto-zoning / KML / GeoJSON / VN 34-63 progressive glow fills (flag_fill already L2 zoom-gated)
        if eff.get("auto_zones"):
            render_auto_zoning_layer(canvas, size, project_fn, list(eff["auto_zones"]), t_shot, visible_fn=visible_fn)
        self.last_layer_trace.append("L2")

        # L3: Real routes + Radar coverage + 3D directional arrows + Geo-locked weather + Distance ruler
        route_poses: list[dict[str, Any]] = []
        if eff.get("real_routes"):
            route_poses = render_real_route_layer(canvas, size, list(eff["real_routes"]), project_fn, t_shot, visible_fn=visible_fn)
        if eff.get("radar_coverages"):
            render_radar_coverage_layer(canvas, size, list(eff["radar_coverages"]), project_fn, t_shot, cur_zoom=cur_zoom, visible_fn=visible_fn)
        if eff.get("arrows_3d"):
            render_3d_directional_arrow(canvas, size, list(eff["arrows_3d"]), project_fn, t_shot, visible_fn=visible_fn)
        if eff.get("weather"):
            protected = [
                (0, h * .10, w, max(h * .25, pin_top_min_y)),
                title_box,
            ]
            if occlude_box is not None:
                protected.append(occlude_box)
            for pin in eff.get("pins_v2") or []:
                if "lon" in pin and "lat" in pin:
                    px, py = project_fn(float(pin["lon"]), float(pin["lat"]))
                    protected.append((px - w*.06, py - h*.035, px + w*.06, py + h*.035))
            render_geo_locked_weather_layer(canvas, size, list(eff["weather"]), project_fn,
                                            t_shot, visible_fn=visible_fn,
                                            narration=str(eff.get("narration") or ""),
                                            protected_boxes=protected)
        rulers = [u for u in (eff.get("utilities") or []) if isinstance(u, dict) and str(u.get("kind") or u.get("tool") or "").lower() == "distance_ruler"]
        if rulers:
            render_map_utilities_layer(canvas, size, rulers, project_fn, t_shot, cur_zoom=cur_zoom, bearing_deg=bearing_deg, visible_fn=visible_fn)
        self.last_layer_trace.append("L3")

        # L4: Moving/stationary 3D objects + moving_flag + geo-pinned custom media
        cap = 99 if bool(eff.get("allow_formation", False)) else self.budget.max_moving_3d_per_shot
        route_poses_capped = route_poses[: max(0, cap - len(eff.get("moving_objects_3d") or []))]
        has_primary_id_label = bool(
            isinstance(eff.get("callout"), dict)
            or isinstance(eff.get("chart"), dict)
            or occlude_box is not None
            or any(isinstance(p, dict) and str(p.get("label") or "").strip() for p in (eff.get("pins_v2") or []))
        )
        glb_boxes: list[tuple[int, int, int, int]] = []
        render_moving_objects_3d_layer(
            canvas,
            size,
            list(eff.get("moving_objects_3d") or []),
            project_fn,
            t_shot,
            cur_zoom=cur_zoom,
            tilt_deg=pitch_deg,
            visible_fn=visible_fn,
            route_poses=route_poses_capped,
            shot_dur_s=float(eff.get("shot_dur_s") or 5.0),
            suppress_secondary_disclosure_pills=has_primary_id_label,
            out_object_boxes=glb_boxes,
        )
        if out_object_boxes is not None and glb_boxes:
            out_object_boxes.extend(glb_boxes)
        geo_media = [m for m in (eff.get("custom_media") or []) if isinstance(m, dict) and "lon" in m and "lat" in m]
        if geo_media:
            render_custom_media_layer(canvas, size, geo_media, project_fn, t_shot, shot_dur_s=float(eff.get("shot_dur_s") or 5.0), visible_fn=visible_fn)
        if eff.get("country_flags"):
            moving_f = [f for f in eff["country_flags"] if isinstance(f, dict) and str(f.get("mode", "")).lower() == "moving_flag"]
            if moving_f:
                render_country_flags_layer(canvas, size, moving_f, project_fn, t_shot, visible_fn=visible_fn)
        self.last_layer_trace.append("L4")

        # L5: 18 Pin & Marker presets + pin_flag badges + 100 animated stroke-draw icons + compass/scale HUD
        if eff.get("pins_v2"):
            occ_for_pins = [title_box, *([tuple(int(v) for v in occlude_box[:4])] if occlude_box is not None else []), *glb_boxes]
            render_pins_and_markers_layer(
                canvas,
                size,
                list(eff["pins_v2"]),
                project_fn,
                t_shot,
                cur_zoom=cur_zoom,
                pitch_deg=pitch_deg,
                visible_fn=visible_fn,
                pin_top_min_y=pin_top_min_y,
                occlude_box=occlude_box,
                occupied_boxes=occ_for_pins,
                suppress_duplicate_primary_labels=bool(isinstance(eff.get("callout"), dict)),
            )
        if eff.get("country_flags"):
            pin_f = [f for f in eff["country_flags"] if isinstance(f, dict) and str(f.get("mode", "pin_flag")).lower() == "pin_flag"]
            if pin_f:
                render_country_flags_layer(canvas, size, pin_f, project_fn, t_shot, visible_fn=visible_fn)
        for ic in (eff.get("stroke_icons") or []):
            render_stroke_draw_icon_100(canvas, size, ic, project_fn, t_shot, visible_fn=visible_fn)
        hud_utils = [u for u in (eff.get("utilities") or []) if isinstance(u, dict) and str(u.get("kind") or u.get("tool") or "").lower() != "distance_ruler"]
        if hud_utils:
            render_map_utilities_layer(canvas, size, hud_utils, project_fn, t_shot, cur_zoom=cur_zoom, bearing_deg=bearing_deg, visible_fn=visible_fn)
        self.last_layer_trace.append("L5")
        return route_poses

    def render_coordinated_frame(
        self,
        base_canvas: Image.Image,
        project_fn: Callable[[float, float], tuple[float, float]],
        shot_layers: dict[str, Any],
        t_shot: float,
        *,
        cur_zoom: float = 8.0,
        pitch_deg: float = 35.0,
        bearing_deg: float = 0.0,
        visible_fn: Callable[[float, float], bool] | None = None,
        photos: dict[str, Image.Image] | None = None,
        top_y: int | None = None,
    ) -> Image.Image:
        """Execute complete 7-Layer Z-Order L1 -> L2 -> L3 -> L4 -> L5 -> L6 -> L7 for a standalone frame."""
        self.begin_shot(str(shot_layers.get("shot_id") or "shot"))
        eff = self.enforce_shot_budget(shot_layers)
        out = self.apply_l1_style_and_morph(base_canvas.convert("RGBA"), eff, t_shot)
        self.render_overlays_l2_to_l5(
            out, out.size, project_fn, eff, t_shot, cur_zoom=cur_zoom, pitch_deg=pitch_deg, bearing_deg=bearing_deg, visible_fn=visible_fn
        )

        # L6: Strictly <= 1 Editorial Card / Chart / Callout / Media Card
        header_top = top_y if top_y is not None else round(out.height * 0.21)
        content_top = header_top + round(out.height * 0.08)
        shot_dur_s = float(eff.get("shot_dur_s") or 5.0)
        if isinstance(eff.get("chart"), dict):
            render_on_map_chart(out, eff["chart"], content_top=content_top, t_shot=t_shot, cur_zoom=cur_zoom)
        elif isinstance(eff.get("callout"), dict):
            render_callout_layer(out, eff["callout"], project_fn=project_fn, content_top=content_top, t_shot=t_shot, photos=photos, visible_fn=visible_fn)
        elif isinstance(eff.get("media_card"), dict):
            render_custom_media_layer(out, out.size, [eff["media_card"]], project_fn, t_shot, shot_dur_s=shot_dur_s, visible_fn=visible_fn)
        if isinstance(eff.get("historical_stamp"), dict):
            render_historical_stamp_template(out, eff["historical_stamp"], content_top=content_top, t_shot=t_shot, shot_dur_s=shot_dur_s)
        if isinstance(eff.get("template_popup"), dict):
            render_template_popup_layer(out, eff["template_popup"], content_top=content_top, t_shot=t_shot, shot_dur_s=shot_dur_s)
        self.last_layer_trace.append("L6")

        # L7: Intro accents + Active Motion FX + Styled Map Text + Kinetic Title Header (0.15s Zero Text Ghosting)
        if eff.get("intro_preset"):
            render_intro_overlay(out, out.size, eff["intro_preset"], t_shot, shot_dur_s=shot_dur_s)
        if eff.get("active_motion_fx"):
            render_active_motion_fx(out, out.size, eff["active_motion_fx"], t_shot, project_fn=project_fn)
        if eff.get("map_texts"):
            render_map_text_layer(out, list(eff["map_texts"]), t_shot, project_fn=project_fn, shot_dur_s=shot_dur_s)
        if isinstance(eff.get("header"), dict) and eff["header"]:
            render_kinetic_text_fx(
                out,
                eff["header"],
                top_y=header_top,
                t_shot=t_shot,
                preset=str(eff.get("text_fx") or "clean_fade_up"),
            )
        self.last_layer_trace.append("L7")
        return out
