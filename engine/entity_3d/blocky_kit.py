"""VEBAY 3D diorama kit v2 integration: script-keyword driven landmark dioramas,
civil/space/marine/nature props, military variants and FX on the Cesium
satellite globe (Satellite-First 75-85% architecture, zero human avatars).

Pure-data helpers (no Cesium / Blender imports) consumed by generalized_3d_director:
  * pick_vehicle_variant()        - fighter jet / cruise missile / aircraft carrier swaps
  * resolve_asset_alias()         - map short spec names (veh_container_ship) -> vebay_* IDs
  * ease_out_back_106()           - Rise-from-Map enter curve (max overshoot <= 1.06x)
  * ease_in_cubic()               - Pre-Rotation dissolve shrink curve
  * evaluate_blocky_transition()  - deterministic transition state from __vebayAnimT
  * is_vietnam_or_sovereignty_shot() - preserve 100% clean Vietnam / Hoang Sa - Truong Sa maps
  * plan_blocky_scene()           - per-shot <= 2 GLB budget & mandatory exclusions
  * spawn_blocky_scene_props()    - landmark/vehicle/nature + tactical FX props
  * blocky_stage_asset_ids()      - asset staging list (hero + _lod_low)
  * orient_props_to_camera()      - smooth camera-facing yaw across compiled camera beats

All 30 models (60 GLBs) are original procedural CC0 assets registered in assets/3d/registry.json.
"""
from __future__ import annotations

import math
from typing import Any, Callable, Iterable

PRIORITY_RIM_ASSETS: frozenset[str] = frozenset({
    "vebay_infra_factory",
    "vebay_infra_apartment_tower",
    "vebay_infra_hydro_dam",
})
DIORAMA_REVEAL_ASSETS: frozenset[str] = frozenset({
    "vebay_infra_apartment_tower",
    "vebay_infra_tunnel_portal",
})

ASSET_ALIASES: dict[str, str] = {
    "infra_apartment_tower": "vebay_infra_apartment_tower",
    "infra_brick_townhouses": "vebay_infra_brick_townhouses",
    "infra_tunnel_portal": "vebay_infra_tunnel_portal",
    "infra_bridge_span": "vebay_infra_bridge_span",
    "infra_port_crane": "vebay_infra_port_crane",
    "infra_airport_tower": "vebay_infra_airport_tower",
    "infra_factory": "vebay_infra_factory",
    "infra_pagoda": "vebay_infra_pagoda",
    "infra_lighthouse": "vebay_infra_lighthouse",
    "infra_hospital": "vebay_infra_hospital",
    "infra_library": "vebay_infra_library",
    "infra_military_base": "vebay_infra_military_base",
    "infra_wind_turbine": "vebay_infra_wind_turbine",
    "infra_flagpole_vn": "vebay_infra_flagpole_vn",
    "infra_hydro_dam": "vebay_infra_hydro_dam",
    "veh_container_ship": "vebay_veh_container_ship",
    "veh_car_blocky": "vebay_veh_car_blocky",
    "space_satellite": "vebay_space_satellite",
    "bio_blue_whale": "vebay_bio_blue_whale",
    "env_volcano_mountain": "vebay_env_volcano_mountain",
    "env_tree_cluster": "vebay_env_tree_cluster",
    "env_iceberg": "vebay_env_iceberg",
    "landmark_pyramid": "vebay_landmark_pyramid",
    "mil_fighter_jet": "vebay_mil_fighter_jet",
    "mil_cruise_missile": "vebay_mil_cruise_missile",
    "mil_aircraft_carrier": "vebay_mil_aircraft_carrier",
    "fx_explosion_fireball": "vebay_fx_explosion_fireball",
    "fx_map_pin_star": "vebay_fx_map_pin_star",
    "fx_hud_ring": "vebay_fx_hud_ring",
    "fx_red_cross": "vebay_fx_red_cross",
    "veh_highspeed_train": "vebay_veh_highspeed_train",
    "highspeed_train": "vebay_veh_highspeed_train",
    "veh_passenger_airliner": "vebay_veh_passenger_airliner",
    "passenger_airliner": "vebay_veh_passenger_airliner",
    "veh_oil_tanker": "vebay_veh_oil_tanker",
    "oil_tanker": "vebay_veh_oil_tanker",
    "mil_naval_destroyer": "vebay_mil_naval_destroyer",
    "naval_destroyer": "vebay_mil_naval_destroyer",
    "veh_heavy_truck": "vebay_veh_heavy_truck",
    "heavy_truck": "vebay_veh_heavy_truck",
    "veh_deepsea_sub": "vebay_veh_deepsea_sub",
    "deepsea_sub": "vebay_veh_deepsea_sub",
    "space_launch_rocket": "vebay_space_launch_rocket",
    "launch_rocket": "vebay_space_launch_rocket",
    "infra_rail_station": "vebay_infra_rail_station",
    "infra_drill_rig": "vebay_infra_drill_rig",
    "infra_nuclear_geothermal": "vebay_infra_nuclear_geothermal",
}


def resolve_asset_alias(name: str) -> str:
    s = str(name or "").strip()
    return ASSET_ALIASES.get(s, s)


def _hay(*parts: Any) -> str:
    return " ".join(str(p or "") for p in parts).casefold()


# ------------------------------------------------------------------ scheduled vehicles (3)
FIGHTER = "vebay_mil_fighter_jet"
MISSILE = "vebay_mil_cruise_missile"
CARRIER = "vebay_mil_aircraft_carrier"
CONTAINER_SHIP = "vebay_veh_container_ship"

_FIGHTER_KWS = ("máy bay chiến đấu", "chiến đấu cơ", "tiêm kích", "không kích", "phi đội", "f-35", "f-16",
                "su-30", "chiến cơ", "oanh tạc")
_MISSILE_KWS = ("tên lửa hành trình", "tên lửa đạn đạo", "phóng tên lửa", "bắn tên lửa", "tên lửa tấn công",
                "tên lửa phòng không", "drone tự sát", "đòn tập kích", "tập kích tên lửa")
_SPACE_ROCKET_KWS = ("tên lửa đẩy", "phóng vệ tinh", "vũ trụ", "quỹ đạo", "bệ phóng")
_CARRIER_KWS = ("tàu sân bay", "hàng không mẫu hạm", "nhóm tác chiến")


def pick_vehicle_variant(domain: str, text: str) -> str | None:
    t = _hay(text)
    if domain in ("aviation", "rocket"):
        if any(k in t for k in _MISSILE_KWS) and not any(k in t for k in _SPACE_ROCKET_KWS):
            return MISSILE
        if any(k in t for k in _FIGHTER_KWS):
            return FIGHTER
    if domain in ("naval_vessel", "maritime"):
        if any(k in t for k in _CARRIER_KWS):
            return CARRIER
        if "tàu container blocky" in t or "container blocky" in t:
            return CONTAINER_SHIP
    return None


def variant_domain(asset_id: str, fallback: str) -> str:
    """Motion domain a variant should fly/sail with (missiles cruise like aircraft)."""
    if asset_id in (FIGHTER, MISSILE):
        return "aviation"
    if asset_id == CARRIER:
        return "naval_vessel"
    return fallback


VARIANT_BASE_LEN = {FIGHTER: 19.0, MISSILE: 6.2, CARRIER: 330.0, CONTAINER_SHIP: 56.0}

# ------------------------------------------------------------------ landmarks / diorama / FX (23 + 4 FX)
# (asset_id, base_length_m used by the scenery scale law, keywords)
LANDMARKS: tuple[tuple[str, float, tuple[str, ...]], ...] = (
    ("vebay_infra_apartment_tower", 30.0, ("tòa nhà", "toà nhà", "chung cư", "cao tầng", "tòa tháp", "14 tầng", "nhà cao")),
    ("vebay_infra_tunnel_portal", 34.0, ("đường hầm", "hầm xuyên", "hầm đường bộ", "cửa hầm", "hầm núi")),
    ("vebay_infra_rail_station", 44.0, ("ga hành khách", "nhà ga", "ga ngọc hồi", "ga thủ thiêm", "ga đường sắt", "sân ga")),
    ("vebay_infra_drill_rig", 34.0, ("giếng khoan", "khoan sâu", "mũi khoan", "giàn khoan", "lớp vỏ trái đất", "địa chất")),
    ("vebay_infra_nuclear_geothermal", 46.0, ("điện hạt nhân", "nhà máy điện", "lò phản ứng", "địa nhiệt", "năng lượng địa nhiệt", "chernobyl")),
    ("vebay_infra_lighthouse", 18.0, ("hải đăng",)),
    ("vebay_infra_pagoda", 18.0, ("ngôi chùa", "chùa ", "đền ", "pagoda", "tháp chuông")),
    ("vebay_infra_port_crane", 40.0, ("bến cảng", "cảng biển", "cảng container", "cần cẩu", "cảng nước sâu", "quân cảng")),
    ("vebay_infra_airport_tower", 60.0, ("sân bay", "phi trường", "đường băng", "cảng hàng không")),
    ("vebay_infra_factory", 44.0, ("nhà máy", "khu công nghiệp", "xưởng sản xuất", "lò luyện")),
    ("vebay_infra_hospital", 36.0, ("bệnh viện", "phòng khám")),
    ("vebay_infra_library", 30.0, ("thư viện", "trường học", "đại học", "bảo tàng")),
    ("vebay_infra_military_base", 60.0, ("căn cứ quân sự", "căn cứ không quân", "trạm radar", "căn cứ hải quân", "doanh trại")),
    ("vebay_infra_wind_turbine", 95.0, ("điện gió", "tua-bin gió", "tuabin gió", "năng lượng gió")),
    ("vebay_infra_bridge_span", 60.0, ("cây cầu", "cầu vượt", "cầu treo", "cầu dây văng", "cầu dài", "cầu đường sắt")),
    ("vebay_infra_brick_townhouses", 26.0, ("thị trấn", "phố cổ", "dãy nhà", "ngôi làng", "khu phố", "ngôi nhà")),
    ("vebay_infra_flagpole_vn", 10.0, ("cờ đỏ sao vàng", "quốc kỳ", "lá cờ tổ quốc", "cắm cờ")),
    # v2 additions: civil transport, space, marine, nature & historical wonders, hydro dam
    ("vebay_veh_highspeed_train", 52.0, ("tàu cao tốc", "đường sắt cao tốc", "bullet train", "đoàn tàu")),
    ("vebay_veh_passenger_airliner", 35.0, ("hãng hàng không", "máy bay chở khách", "máy bay thương mại")),
    ("vebay_veh_oil_tanker", 57.0, ("tàu chở dầu", "siêu tàu dầu", "dầu mỏ", "khí hóa lỏng", "lng")),
    ("vebay_mil_naval_destroyer", 51.5, ("tàu khu trục", "tàu chiến", "khu trục hạm")),
    ("vebay_veh_heavy_truck", 16.6, ("xe tải hạng nặng", "đoàn xe tải", "container đường bộ")),
    ("vebay_veh_deepsea_sub", 10.5, ("tàu lặn", "rãnh mariana", "challenger deep", "miệng phun thủy nhiệt")),
    ("vebay_space_launch_rocket", 30.0, ("tên lửa đẩy", "phóng tàu vũ trụ", "tên lửa vũ trụ")),
    ("vebay_veh_container_ship", 56.0, ("tàu container", "tàu hàng", "tàu chở hàng", "eo biển", "luồng tàu", "cảng hàng")),
    ("vebay_veh_car_blocky", 14.0, ("ô tô", "xe hơi", "xe cứu hỏa", "cứu hỏa", "đường cao tốc", "lái xe")),
    ("vebay_space_satellite", 24.0, ("vệ tinh nhân tạo", "vệ tinh quỹ đạo", "vệ tinh liên lạc", "phóng vệ tinh", "quỹ đạo trái đất", "trạm vũ trụ", "iss")),
    ("vebay_bio_blue_whale", 28.0, ("cá voi xanh", "cá voi", "đại dương hồi sinh", "sinh vật biển")),
    ("vebay_env_volcano_mountain", 48.0, ("núi lửa", "everest", "mauna kea", "yellowstone", "andes", "dãy núi", "đỉnh núi", "ngọn núi", "vành đai lửa")),
    ("vebay_env_tree_cluster", 24.0, ("khu rừng", "rừng thông", "cây thông", "dây leo", "rừng rậm", "rừng xanh", "cánh rừng", "trồng rừng")),
    ("vebay_env_iceberg", 34.0, ("tảng băng", "băng trôi", "bắc cực", "băng tan", "đóng băng", "băng hà", "mặt trời tắt", "tuyết phủ")),
    ("vebay_landmark_pyramid", 44.0, ("kim tự tháp", "ai cập", "pharaoh", "10.000 năm")),
    ("vebay_infra_hydro_dam", 52.0, ("thủy điện", "đập thủy điện", "đê biển", "đê chắn", "đập tam hiệp", "con đập", "đập nước", "đê điều")),
)

LANDMARK_META: dict[str, dict[str, Any]] = {
    "vebay_infra_wind_turbine": {"anim_clip": "*", "alt_m": 8.2},
    "vebay_veh_container_ship": {"anim_clip": "float_bob", "alt_m": 1.2},
    "vebay_veh_car_blocky": {"anim_clip": "drive_roll", "alt_m": 8.2},
    "vebay_space_satellite": {"anim_clip": "orbit_spin", "alt_m": 36.0},
    "vebay_bio_blue_whale": {"anim_clip": "swim_glide", "alt_m": 1.6},
    "vebay_env_iceberg": {"anim_clip": None, "alt_m": 1.0},
    "vebay_infra_hydro_dam": {"anim_clip": None, "alt_m": 6.0},
}

EXPLOSION = "vebay_fx_explosion_fireball"
_EXPLOSION_KWS = ("vụ nổ", "phát nổ", "nổ tung", "không kích", "đánh bom", "trúng đích", "tấn công", "oanh tạc",
                  "tập kích", "phá hủy", "pháo kích", "bắn phá")
MAP_PIN = "vebay_fx_map_pin_star"
_PIN_KWS = ("tọa độ", "toạ độ", "đánh dấu", "điểm đến", "vị trí bí mật", "mục tiêu")
FX_HUD_RING = "vebay_fx_hud_ring"
_HUD_RING_KWS = ("chiến lược", "kiểm soát", "radar", "vòng vây", "tâm điểm", "nút thắt")
FX_RED_CROSS = "vebay_fx_red_cross"
_RED_CROSS_KWS = ("vùng cấm bay", "cấm bay", "phong tỏa", "chặn đứng", "dấu x", "cắt đứt")

ALL_BLOCKY_ASSET_IDS: tuple[str, ...] = tuple(dict.fromkeys(
    [aid for aid, _, _ in LANDMARKS]
    + [FIGHTER, MISSILE, CARRIER, EXPLOSION, MAP_PIN, FX_HUD_RING, FX_RED_CROSS]
))

# Mandatory Vietnam / sovereignty & globe-wide exclusions
_SENSITIVE = (
    "hoàng sa", "trường sa", "chủ quyền", "đường lưỡi bò", "biển đông", "lãnh hải", "hải phận",
    "việt nam", "vietnam", "bầu trời việt", "vùng trời việt", "cờ đỏ sao vàng",
    "hà nội", "sài gòn", "tp.hcm", "hồ chí minh", "đà nẵng", "hải phòng",
    "cam ranh", "vũng tàu", "cái mép", "phú quốc", "côn đảo", "trường sơn",
)
_WIDE_CAMERA_RULES = frozenset({"wide_establish", "pull_back_context"})

# Satellite-First scale law: 3D diorama models remain compact accents leaving 75-85% map clean.
LANDMARK_SCALE_BOOST = 1.35
KIT_MAX_VISIBLE_RANGE_M = 1_000_000.0

# Deterministic transition constants (matched 1:1 in entity3d_runtime.js)
DEFAULT_ENTER_DUR_S = 0.45
DEFAULT_EXIT_DUR_S = 0.35
BACK_S = 1.15  # peak overshoot = 1.04874 <= 1.06


# ------------------------------------------------------------------ deterministic curves
def _clamp01(v: float) -> float:
    return 0.0 if v <= 0.0 else (1.0 if v >= 1.0 else float(v))


def ease_out_back_106(u: float) -> float:
    """Rise-from-Map curve matching entity3d_runtime.easeOutBack106 (max overshoot 1.0487x <= 1.06x)."""
    t = _clamp01(u) - 1.0
    return 1.0 + (BACK_S + 1.0) * (t * t * t) + BACK_S * (t * t)


def ease_in_cubic(u: float) -> float:
    t = _clamp01(u)
    return t * t * t


def evaluate_blocky_transition(
    anim_t: float,
    active_start_s: float,
    active_end_s: float,
    *,
    enter_delay_s: float = 0.0,
    enter_dur_s: float = DEFAULT_ENTER_DUR_S,
    exit_dur_s: float = DEFAULT_EXIT_DUR_S,
    dissolve_exit: bool = True,
) -> dict[str, float]:
    """Pure stateless function of `__vebayAnimT` returning scale multiplier, opacity, rise sink, and glow."""
    t0 = float(active_start_s) + max(0.0, float(enter_delay_s))
    t1 = float(active_end_s)
    span = t1 - t0
    if span <= 1e-4 or anim_t <= t0 or anim_t >= t1:
        return {"scale_mul": 0.0, "alpha": 0.0, "sink_frac": 1.0, "reveal": 0.0}
    e_dur = min(max(0.05, float(enter_dur_s)), span * 0.55)
    x_dur = min(max(0.05, float(exit_dur_s)), span * 0.45) if dissolve_exit else 0.0
    enter_u = _clamp01((anim_t - t0) / e_dur)
    enter_scale = ease_out_back_106(enter_u)
    enter_alpha = _clamp01(enter_u / 0.38)
    if x_dur > 0.0:
        exit_u = _clamp01((anim_t - (t1 - x_dur)) / x_dur)
        exit_mul = 1.0 - ease_in_cubic(exit_u)
    else:
        exit_mul = 1.0
    scale_mul = max(0.0, enter_scale * exit_mul)
    alpha = _clamp01(enter_alpha * exit_mul)
    sink_frac = max(0.0, 1.0 - min(1.0, enter_scale))
    reveal = _clamp01((anim_t - t0) / max(0.25, span * 0.65)) * exit_mul
    return {
        "scale_mul": round(scale_mul, 6),
        "alpha": round(alpha, 6),
        "sink_frac": round(sink_frac, 6),
        "reveal": round(reveal, 6),
    }


def _offset(lon: float, lat: float, brg_deg: float, dist_m: float) -> tuple[float, float]:
    r = math.radians(brg_deg)
    dlat = dist_m * math.cos(r) / 111320.0
    dlon = dist_m * math.sin(r) / (111320.0 * max(0.2, math.cos(math.radians(lat))))
    return (((lon + dlon + 180.0) % 360.0) - 180.0, lat + dlat)


def _shot_text(sh: dict[str, Any]) -> str:
    return _hay(sh.get("voice"), sh.get("visual"), sh.get("popup"), sh.get("action"))


def _clean_landmark_text(sh: dict[str, Any]) -> str:
    t = _shot_text(sh)
    for meta_phrase in (
        "ảnh vệ tinh",
        "bản đồ vệ tinh",
        "góc quay vệ tinh",
        "quả địa cầu vệ tinh",
        "địa cầu vệ tinh",
    ):
        t = t.replace(meta_phrase, " ")
    return t


def _shot_cam_rule(sh: dict[str, Any]) -> str:
    ed = sh.get("editorial") if isinstance(sh.get("editorial"), dict) else {}
    return str(sh.get("camera_rule") or sh.get("authored_camera_rule") or ed.get("camera_rule") or "").strip().lower()


def is_wide_or_globe_rotation_shot(sh: dict[str, Any], idx: int) -> bool:
    return idx == 0 or _shot_cam_rule(sh) in _WIDE_CAMERA_RULES


def is_vietnam_or_sovereignty_shot(
    sh: dict[str, Any],
    sid: str,
    timeline: dict[str, Any],
    anchor_pos: tuple[float, float] | None = None,
) -> bool:
    t = _shot_text(sh)
    if any(k in t for k in _SENSITIVE):
        return True
    ml = (timeline.get("scene") or {}).get("map_layer") or {}
    arch = {str(x) for x in (ml.get("vnm_archipelago_shots") or [])}
    if sid in arch:
        return True
    has_vnm = False
    for c in ml.get("countries") or []:
        if not isinstance(c, dict):
            continue
        iso3 = str(c.get("iso_a3") or "").upper()
        iso2 = str(c.get("iso_a2") or "").upper()
        if iso3 != "VNM" and iso2 != "VN":
            continue
        has_vnm = True
        if str(c.get("reveal_shot") or "") == sid:
            return True
        if sid in [str(x) for x in (c.get("visible_shots") or [])]:
            return True
        for w in c.get("identity_windows") or []:
            if isinstance(w, dict) and str(w.get("shot_id") or "") == sid and str(w.get("mode") or "none") != "none":
                return True
    if has_vnm and anchor_pos is not None:
        lon, lat = anchor_pos
        if 101.8 <= lon <= 118.5 and 6.5 <= lat <= 23.6:
            return True
    return False


def shot_anchor_fn(timeline: dict[str, Any]) -> Callable[[str], tuple[float, float] | None]:
    scene = timeline.get("scene") or {}
    ml = scene.get("map_layer") or {}
    places = ml.get("resolved_shot_places") if isinstance(ml.get("resolved_shot_places"), dict) else {}
    cams = ml.get("shots") if isinstance(ml.get("shots"), dict) else {}

    def _get(sid: str) -> tuple[float, float] | None:
        pl = places.get(sid) or []
        if pl and isinstance(pl[0], dict) and "lon" in pl[0] and "lat" in pl[0]:
            return float(pl[0]["lon"]), float(pl[0]["lat"])
        cam = cams.get(sid)
        if isinstance(cam, dict) and isinstance(cam.get("center_lon"), (int, float)) and isinstance(cam.get("center_lat"), (int, float)):
            return float(cam["center_lon"]), float(cam["center_lat"])
        return None

    fallback = None
    for sh in timeline.get("shots") or []:
        fallback = fallback or _get(str(sh.get("id") or ""))

    return lambda sid: _get(sid) or fallback


def plan_blocky_scene(timeline: dict[str, Any], *, max_landmarks: int = 4, max_explosions: int = 2,
                      skip_shot_ids: Iterable[str] = ()) -> list[dict[str, Any]]:
    """Deterministic per-shot plan enforcing <= 2 GLB models/shot (zero human avatars) and Satellite-First exclusions."""
    shots = [s for s in (timeline.get("shots") or []) if isinstance(s, dict)]
    skip = {str(s) for s in skip_shot_ids}
    for sch in ((timeline.get("scene") or {}).get("entity_3d_schedule") or []):
        if isinstance(sch, dict):
            for sid in (sch.get("shot_ids") or []):
                skip.add(str(sid))
    anchor = shot_anchor_fn(timeline)
    out: list[dict[str, Any]] = []
    used_landmarks: set[str] = set()
    n_land = n_exp = 0
    for idx, sh in enumerate(shots):
        sid = str(sh.get("id") or f"SHOT_{idx + 1:02d}")
        if sid in skip or is_wide_or_globe_rotation_shot(sh, idx):
            continue
        pos = anchor(sid)
        if is_vietnam_or_sovereignty_shot(sh, sid, timeline, pos):
            continue
        t = _clean_landmark_text(sh)
        cam_rule = _shot_cam_rule(sh)
        dec: dict[str, Any] = {"shot_id": sid, "index": idx, "camera_rule": cam_rule}

        # Slot 1: at most 1 primary landmark / vehicle / nature / wonder prop
        if n_land < max_landmarks:
            best = None
            for aid, blen, kws in LANDMARKS:
                if aid in used_landmarks:
                    continue
                s = sum(max(3, len(k)) for k in kws if k in t)
                if s and (best is None or s > best[2]):
                    best = (aid, blen, s)
            if best:
                dec["landmark"] = {"asset_id": best[0], "base_length_m": best[1]}
                used_landmarks.add(best[0])
                n_land += 1

        # Slot 2: at most 1 tactical FX (explosion OR red_cross OR hud_ring OR pin when standalone)
        has_exp = n_exp < max_explosions and any(k in t for k in _EXPLOSION_KWS)
        has_rx = any(k in t for k in _RED_CROSS_KWS)
        has_hud = any(k in t for k in _HUD_RING_KWS)

        if has_exp:
            dec["explosion"] = True
            n_exp += 1
        elif has_rx:
            dec["red_cross"] = True
        elif has_hud:
            dec["hud_ring"] = True
        elif "landmark" not in dec and any(k in t for k in _PIN_KWS):
            dec["pin"] = True

        if any(k in dec for k in ("landmark", "explosion", "red_cross", "hud_ring", "pin")):
            out.append(dec)
    return out


def blocky_stage_asset_ids(timeline: dict[str, Any], schedule_items: Iterable[dict[str, Any]] = ()) -> list[str]:
    ids: list[str] = []

    def add(aid: str) -> None:
        aid = resolve_asset_alias(aid)
        for a in (aid, f"{aid}_lod_low"):
            if a not in ids:
                ids.append(a)

    for dec in plan_blocky_scene(timeline):
        if dec.get("landmark"):
            add(dec["landmark"]["asset_id"])
        if dec.get("explosion"):
            add(EXPLOSION)
        if dec.get("red_cross"):
            add(FX_RED_CROSS)
        if dec.get("hud_ring"):
            add(FX_HUD_RING)
        if dec.get("pin"):
            add(MAP_PIN)
    for item in schedule_items or []:
        aid = str(item.get("hero_asset_id") or "")
        if aid:
            add(aid)
    return ids


def _static_entity(eid: str, asset_id: str, base_len: float, lon: float, lat: float, heading: float,
                   shot_id: str, win: tuple[float, float], total_s: float, *, alt_m: float = 8.2,
                   anim_clip: str | None = None, scale_boost: float = 1.0, face_camera: bool = False,
                   scaled_offset_m: float = 0.0, offset_bearing_deg: float | None = None,
                   max_visible_range_m: float = KIT_MAX_VISIBLE_RANGE_M,
                   enter_delay_s: float = 0.0, enter_dur_s: float = DEFAULT_ENTER_DUR_S,
                   exit_dur_s: float = DEFAULT_EXIT_DUR_S, dissolve_before_exit: bool = True,
                   ground_contact_ring: bool = False, diorama_reveal: bool = False,
                   diorama_cutaway: bool = False) -> dict[str, Any]:
    states = [{
        "t_norm": tn, "time_s": round(tn * total_s, 4), "lon": round(lon, 6), "lat": round(lat, 6),
        "alt_m": alt_m, "heading_deg": round(heading % 360.0, 3), "pitch_deg": 0.0, "roll_deg": 0.0,
        "speed_mps": 0.0, "wake": {"length_m": 0.0, "width_m": 0.0, "opacity": 0.0}, "radar_deg": 0.0,
    } for tn in (0.0, 1.0)]
    ent: dict[str, Any] = {
        "entity_id": eid,
        "asset_id": asset_id,
        "role": "background",
        "domain": "scenery_prop",
        "base_length_m": base_len,
        "lod_tier": "lod_hero",
        "model_url": f"/episode/assets/3d/{asset_id}.glb",
        "low_lod_model_url": f"/episode/assets/3d/{asset_id}_lod_low.glb",
        "scale_mode": "editorial_exaggerated",
        "motion_profile": "stationary_scenery_prop",
        "route_id": f"BLOCKY_{shot_id}",
        "shot_ids": [shot_id],
        "active_start_s": round(win[0], 4),
        "active_end_s": round(win[1], 4),
        "start_s": 0.0,
        "end_s": round(total_s, 4),
        "waterline_alt_m": alt_m,
        "waterline_offset_m": 0.0,
        "max_roll_deg": 0.0,
        "has_wake": False,
        "has_contact_shadow": True,
        "key_states": states,
        "effects": {},
        "blocky_kit": True,
        "max_visible_range_m": max_visible_range_m,
        "enter_delay_s": round(enter_delay_s, 3),
        "enter_dur_s": round(enter_dur_s, 3),
        "exit_dur_s": round(exit_dur_s, 3),
        "dissolve_before_exit": bool(dissolve_before_exit),
        "priority_rim_boost": asset_id in PRIORITY_RIM_ASSETS,
        "ground_contact_ring": bool(ground_contact_ring),
        "diorama_reveal": bool(diorama_reveal),
        "diorama_cutaway": bool(diorama_cutaway),
    }
    if scaled_offset_m > 0:
        ent["scaled_offset_m"] = scaled_offset_m
        ent["offset_bearing_deg"] = round((heading if offset_bearing_deg is None else offset_bearing_deg) % 360.0, 3)
    if anim_clip:
        ent["anim_clip"] = anim_clip
    if scale_boost != 1.0:
        ent["prop_scale_boost"] = scale_boost
    if face_camera:
        ent["face_camera"] = True
    return ent


def spawn_blocky_scene_props(timeline: dict[str, Any], shot_win_map: dict[str, tuple[float, float]],
                             total_s: float, *, occupied_shots: Iterable[str] = ()) -> tuple[list[dict[str, Any]], list[str]]:
    anchor = shot_anchor_fn(timeline)
    ents: list[dict[str, Any]] = []
    used: list[str] = []

    def use(aid: str) -> None:
        for a in (aid, f"{aid}_lod_low"):
            if a not in used:
                used.append(a)

    for dec in plan_blocky_scene(timeline, skip_shot_ids=occupied_shots):
        sid = dec["shot_id"]
        win = shot_win_map.get(sid)
        pos = anchor(sid)
        if not win or not pos:
            continue
        lon, lat = pos
        brg = (37.0 + dec["index"] * 61.0) % 360.0
        cam_rule = dec.get("camera_rule") or ""
        settle_delay = 0.24 if cam_rule == "smooth_fly_to" else 0.06

        if dec.get("landmark"):
            lm = dec["landmark"]
            aid = lm["asset_id"]
            meta = LANDMARK_META.get(aid, {})
            diorama_rev = aid in DIORAMA_REVEAL_ASSETS
            ents.append(_static_entity(
                f"LANDMARK_{sid}", aid, lm["base_length_m"], lon, lat, brg, sid, win, total_s,
                alt_m=float(meta.get("alt_m", 8.2)),
                anim_clip=meta.get("anim_clip"),
                scale_boost=LANDMARK_SCALE_BOOST,
                face_camera=True,
                enter_delay_s=settle_delay,
                ground_contact_ring=True,
                diorama_reveal=diorama_rev,
                diorama_cutaway=diorama_rev and cam_rule == "slow_push_in",
            ))
            use(aid)

        if dec.get("explosion"):
            ents.append(_static_entity(
                f"EXPLOSION_{sid}", EXPLOSION, 34.0, lon, lat, brg, sid, win, total_s,
                alt_m=12.0, anim_clip="*", scale_boost=1.55,
                max_visible_range_m=1_400_000.0, enter_delay_s=settle_delay,
            ))
            use(EXPLOSION)
        elif dec.get("red_cross"):
            rx_lon, rx_lat = (_offset(lon, lat, (brg + 45.0) % 360.0, 9500.0) if dec.get("landmark") else (lon, lat))
            ents.append(_static_entity(
                f"RED_CROSS_{sid}", FX_RED_CROSS, 16.0, rx_lon, rx_lat, brg, sid, win, total_s,
                alt_m=18.0, anim_clip="pulse_pop", scale_boost=1.45,
                max_visible_range_m=1_200_000.0, enter_delay_s=settle_delay + 0.12,
            ))
            use(FX_RED_CROSS)
        elif dec.get("hud_ring"):
            ents.append(_static_entity(
                f"HUD_RING_{sid}", FX_HUD_RING, 28.0, lon, lat, brg, sid, win, total_s,
                alt_m=2.0, anim_clip="hud_rotate", scale_boost=1.5,
                max_visible_range_m=1_200_000.0, enter_delay_s=settle_delay,
            ))
            use(FX_HUD_RING)
        elif dec.get("pin"):
            ents.append(_static_entity(
                f"PIN_{sid}", MAP_PIN, 10.0, lon, lat, brg, sid, win, total_s,
                alt_m=40.0, anim_clip="*", scale_boost=1.5, enter_delay_s=settle_delay,
            ))
            use(MAP_PIN)
    return ents, used


def apply_schedule_variants(schedule_items: list[dict[str, Any]], timeline: dict[str, Any]) -> None:
    """Annotate synthesized schedule items with tactical military asset overrides."""
    shots = {str(s.get("id") or ""): s for s in (timeline.get("shots") or []) if isinstance(s, dict)}
    for item in schedule_items:
        dom = str(item.get("domain") or "").lower()
        text = " ".join(_shot_text(shots.get(str(sid)) or {}) for sid in (item.get("shot_ids") or []))
        v = pick_vehicle_variant(dom, text)
        if v:
            item.setdefault("hero_asset_id", v)
            item["domain"] = variant_domain(v, dom)
            item.setdefault("base_length_m", VARIANT_BASE_LEN[v])


def _interp_angle_deg(a: float, b: float, u: float) -> float:
    d = ((b - a + 540.0) % 360.0) - 180.0
    return (a + d * u) % 360.0


def orient_props_to_camera(plan: dict[str, Any]) -> int:
    """Turn `face_camera` props smoothly toward compiled camera beats across each shot window."""
    beats = list(plan.get("camera_beats") or [])
    if not beats:
        cam_plan = plan.get("camera_plan")
        shots = cam_plan.get("shots") if isinstance(cam_plan, dict) else cam_plan
        for sp in shots or []:
            if isinstance(sp, dict):
                beats.extend(sp.get("camera_beats") or [])
    by_shot: dict[str, list[dict[str, Any]]] = {}
    for b in beats:
        if isinstance(b, dict) and b.get("shot_id") is not None and isinstance(b.get("heading_deg"), (int, float)):
            by_shot.setdefault(str(b["shot_id"]), []).append(b)

    def cam_hdg_at(shot_beats: list[dict[str, Any]], t_s: float) -> float:
        for b in shot_beats:
            if isinstance(b.get("start_s"), (int, float)) and isinstance(b.get("end_s"), (int, float)):
                s0, s1 = float(b["start_s"]), float(b["end_s"])
                if s0 - 1e-4 <= t_s <= s1 + 1e-4:
                    u = _clamp01((t_s - s0) / max(1e-4, s1 - s0))
                    # Smoothstep aligns closely with camera beat ease
                    us = u * u * (3.0 - 2.0 * u)
                    h0 = float(b["heading_deg"])
                    h1 = float(b.get("end_heading_deg", h0))
                    return _interp_angle_deg(h0, h1, us)
        sx = sum(math.sin(math.radians(float(b["heading_deg"]))) for b in shot_beats)
        cx = sum(math.cos(math.radians(float(b["heading_deg"]))) for b in shot_beats)
        return math.degrees(math.atan2(sx, cx))

    n = 0
    for ent in plan.get("entities") or []:
        if not ent.get("face_camera"):
            continue
        s_beats = by_shot.get(str((ent.get("shot_ids") or [""])[0]))
        if not s_beats:
            continue
        yaw_offset = 198.0

        a0 = ent.get("active_start_s")
        a1 = ent.get("active_end_s")
        total_s = ent.get("end_s")
        has_timed_beats = any(isinstance(b.get("start_s"), (int, float)) and isinstance(b.get("end_s"), (int, float)) for b in s_beats)
        if (
            isinstance(a0, (int, float))
            and isinstance(a1, (int, float))
            and isinstance(total_s, (int, float))
            and float(total_s) > 0.0
            and float(a1) > float(a0)
            and has_timed_beats
            and ent.get("key_states")
        ):
            base = dict(ent["key_states"][0])
            t_start, t_end, tot = float(a0), float(a1), float(total_s)
            samples = []
            for k in range(9):
                t_s = t_start + (t_end - t_start) * (k / 8.0)
                st = dict(base)
                st["t_norm"] = round(_clamp01(t_s / tot), 5)
                st["time_s"] = round(t_s, 4)
                st["heading_deg"] = round((cam_hdg_at(s_beats, t_s) + yaw_offset) % 360.0, 3)
                samples.append(st)
            if samples[0]["t_norm"] > 0.0:
                pre = dict(samples[0], t_norm=0.0, time_s=0.0)
                samples.insert(0, pre)
            if samples[-1]["t_norm"] < 1.0:
                post = dict(samples[-1], t_norm=1.0, time_s=round(tot, 4))
                samples.append(post)
            ent["key_states"] = samples
            cam_mid = cam_hdg_at(s_beats, 0.5 * (t_start + t_end))
        else:
            cam_mid = cam_hdg_at(s_beats, 0.0)
            face_h = round((cam_mid + yaw_offset) % 360.0, 3)
            for st in ent.get("key_states") or []:
                st["heading_deg"] = face_h

        if ent.get("scaled_offset_m"):
            # park the avatar between the landmark facade and the camera, slightly to the side
            ent["offset_bearing_deg"] = round((cam_mid + 180.0 + 32.0) % 360.0, 3)
        n += 1
    return n


def landmark_shot_ids(timeline: dict[str, Any]) -> set[str]:
    return {d["shot_id"] for d in plan_blocky_scene(timeline) if d.get("landmark")}


def inject_diorama_camera_focus(timeline: dict[str, Any], *, skip_shot_ids: Iterable[str] = ()) -> list[str]:
    """Bring the camera into diorama range (~210-320 km) on landmark / explosion / strategic FX shots."""
    anchor = shot_anchor_fn(timeline)
    shots = {str(s.get("id") or ""): s for s in (timeline.get("shots") or []) if isinstance(s, dict)}
    skip = set(skip_shot_ids)
    touched: list[str] = []
    for dec in plan_blocky_scene(timeline, skip_shot_ids=skip):
        sid = dec["shot_id"]
        if not any(dec.get(k) for k in ("landmark", "explosion", "red_cross", "hud_ring")):
            continue
        sh = shots.get(sid)
        pos = anchor(sid)
        if sh is None or pos is None:
            continue
        ed = sh.setdefault("editorial", {})
        if not isinstance(ed, dict):
            continue
        cf = ed.get("camera_focus") if isinstance(ed.get("camera_focus"), dict) else None
        if cf is not None and not cf.get("synthesized_from_script") and not cf.get("blocky_diorama"):
            continue  # respect hand-authored camera
        k = int(dec["index"])
        hdg0 = ((k * 137.5) % 360.0) - 180.0
        push = (k % 2 == 0)
        r0, r1 = (320_000.0, 215_000.0) if push else (230_000.0, 300_000.0)
        p0, p1 = (-30.0, -38.0) if push else (-42.0, -34.0)
        lon, lat = pos
        elon, elat = _offset(lon, lat, (hdg0 + 90.0) % 360.0, 12_000.0)
        ed["camera_focus"] = {
            "lon": round(lon, 5), "lat": round(lat, 5), "end_lon": round(elon, 5), "end_lat": round(elat, 5),
            "range_m": r0, "end_range_m": r1, "heading_deg": round(hdg0, 2), "end_heading_deg": round(hdg0 + (14.0 if push else -14.0), 2),
            "pitch_deg": p0, "end_pitch_deg": p1, "style": "orbit_reveal" if push else "terrain_skimming",
            "allow_nadir": False, "blocky_diorama": True,
        }
        touched.append(sid)
    return touched
