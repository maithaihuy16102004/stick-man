"""Unpack real cloned JS bundles, 3D GLB models, SVGs, CSS & 18-tool catalogs from browser sandbox outputs into assets/mapeffect/."""
from __future__ import annotations

import hashlib
import html
import json
import math
import re
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SANDBOX_OUTPUTS = Path(
    r"C:\Users\Administrator\.gemini\antigravity\brain\6f3f42ef-e943-4c9e-93cd-2ae08d896e5d\browser_sandbox\outputs"
)
SANDBOX_DOWNLOADS = Path(
    r"C:\Users\Administrator\.gemini\antigravity\brain\5ae93391-076f-4b9b-9020-0eba32ef6e9b\browser_sandbox\downloads"
)
DEST_DIR = ROOT / "assets" / "mapeffect"

BLOCKED_HUMAN_RE = re.compile(
    r"(?:^|[_\-/.\s])("
    r"con[_\s-]*nguoi|nguoi|stickman|stick[_\s-]*man|human|humans|"
    r"person|persondark|people|pedestrian|character|characters|vebay[_\s-]*char|"
    r"soldier|soldiers|infantry[_\s-]*man|worker|workers|presenter|presenters|"
    r"avatar|man|woman|boy|girl|family|crowd|meeting|training|jackhammer|"
    r"magnifier|protest|astronaut|spartan|knight|knighthorse|chartman|trader|"
    r"vnguoi|bieu[_\s-]*cam[_\s-]*nguoi|handhouse"
    r")(?:$|[_\-/.\s])",
    re.IGNORECASE,
)


def is_human_blocked(label_or_id: str) -> bool:
    txt = str(label_or_id or "").strip()
    if not txt:
        return False
    low = txt.replace("\\", "/").casefold()
    if "bieu cam nguoi" in low or "biểu cảm người" in low or "con người" in low:
        return True
    if low in {
        "vui_ve", "cuoi_lon", "nhay_mat", "yeu_thich", "ngac_nhien",
        "buon_ba", "khoc", "tuc_gian", "lo_lang", "suy_nghi",
        "tu_tin", "buon_ngu", "boi_roi", "an_mung", "dong_tinh",
        "vnguoi",
    }:
        return True
    return bool(BLOCKED_HUMAN_RE.search(low))


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load_step_val(step_name: str) -> Any:
    p = SANDBOX_OUTPUTS / step_name
    if not p.is_file():
        return {}
    return json.loads(p.read_text(encoding="utf-8")).get("value") or {}


def _safe_slug(txt: str) -> str:
    rep = {
        "à": "a", "á": "a", "ả": "a", "ã": "a", "ạ": "a",
        "ă": "a", "ằ": "a", "ắ": "a", "ẳ": "a", "ẵ": "a", "ặ": "a",
        "â": "a", "ầ": "a", "ấ": "a", "ẩ": "a", "ẫ": "a", "ậ": "a",
        "đ": "d", "è": "e", "é": "e", "ẻ": "e", "ẽ": "e", "ẹ": "e",
        "ê": "e", "ề": "e", "ế": "e", "ể": "e", "ễ": "e", "ệ": "e",
        "ì": "i", "í": "i", "ỉ": "i", "ĩ": "i", "ị": "i",
        "ò": "o", "ó": "o", "ỏ": "o", "õ": "o", "ọ": "o",
        "ô": "o", "ồ": "o", "ố": "o", "ổ": "o", "ỗ": "o", "ộ": "o",
        "ơ": "o", "ờ": "o", "ớ": "o", "ở": "o", "ỡ": "o", "ợ": "o",
        "ù": "u", "ú": "u", "ủ": "u", "ũ": "u", "ụ": "u",
        "ư": "u", "ừ": "u", "ứ": "u", "ử": "u", "ữ": "u", "ự": "u",
        "ỳ": "y", "ý": "y", "ỷ": "y", "ỹ": "y", "ỵ": "y",
    }
    low = txt.lower()
    norm = "".join(rep.get(c, c) for c in low)
    return re.sub(r"[^a-z0-9_]+", "_", norm).strip("_") or "item"


def _net_js_to_svg(net_name: str, code: str) -> str | None:
    """Convert MapEffect's extracted hieu-ung-3d-net-*.js normalized path commands into a crisp SVG."""
    m_ea = re.search(r"ea\s*=\s*(\[\[[\s\S]*?\]\]\])", code)
    if not m_ea:
        return None
    raw_arr = m_ea.group(1)
    # Turn JS shorthand arrays into JSON-parseable strings
    js_norm = re.sub(r"(?<![.\d])\.(\d+)", r"0.\1", raw_arr)
    js_norm = re.sub(r"-\.(\d+)", r"-0.\1", js_norm)
    try:
        groups = json.loads(js_norm)
    except Exception:
        return None

    paths: list[str] = []
    for sub in groups:
        if not isinstance(sub, list):
            continue
        d_parts: list[str] = []
        for cmd in sub:
            if not isinstance(cmd, list) or not cmd:
                continue
            op = str(cmd[0]).upper()
            if op in {"M", "L"} and len(cmd) >= 3:
                d_parts.append(f"{op} {float(cmd[1])*100:.2f} {float(cmd[2])*100:.2f}")
            elif op == "A" and len(cmd) >= 6:
                cx, cy, r, a0, a1 = [float(x) for x in cmd[1:6]]
                cx *= 100.0; cy *= 100.0; r *= 100.0
                steps = max(12, int(abs(a1 - a0) / (math.pi / 12)) + 1)
                for k in range(steps + 1):
                    ang = a0 + (a1 - a0) * (k / steps)
                    px = cx + r * math.cos(ang)
                    py = cy + r * math.sin(ang)
                    d_parts.append(("M" if k == 0 else "L") + f" {px:.2f} {py:.2f}")
            elif op == "Z":
                d_parts.append("Z")
        if d_parts:
            paths.append(" ".join(d_parts))
    if not paths:
        return None

    body = "\n  ".join(
        f'<path d="{d}" fill="none" stroke="#e8c169" stroke-width="4.2" stroke-linecap="round" stroke-linejoin="round" />'
        for d in paths
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" data-mapeffect-net="{net_name}">\n'
        f"  {body}\n"
        f"</svg>\n"
    )


def unpack_all() -> dict[str, Any]:
    js_dir = DEST_DIR / "js_source"
    fx3d_js_dir = js_dir / "hieu-ung-3d"
    icons_dir = DEST_DIR / "icons"
    pins_svg_dir = icons_dir / "pins_svg"
    net_svg_dir = icons_dir / "net_fx3d"
    toolbar_svg_dir = icons_dir / "toolbar"
    obj_svg_dir = DEST_DIR / "objects"
    models_dir = DEST_DIR / "models"
    presets_dir = DEST_DIR / "presets"
    css_dir = DEST_DIR / "css"

    for d in (js_dir, fx3d_js_dir, icons_dir, pins_svg_dir, net_svg_dir, toolbar_svg_dir, obj_svg_dir, models_dir, presets_dir, css_dir):
        d.mkdir(parents=True, exist_ok=True)

    # 1. Reassemble & save all cloned JS bundles
    js_files: dict[str, str] = {}
    s123 = _load_step_val("step_123.json")
    s125 = _load_step_val("step_125.json")
    s129 = _load_step_val("step_129.json")
    s133 = _load_step_val("step_133.json")
    s137 = _load_step_val("step_137.json")
    s139 = _load_step_val("step_139.json")
    s141 = _load_step_val("step_141.json")
    s148 = _load_step_val("step_148.json")
    s150 = _load_step_val("step_150.json")
    s152 = _load_step_val("step_152.json")
    s161 = _load_step_val("step_161.json")
    s165 = _load_step_val("step_165.json")
    s167 = _load_step_val("step_167.json")
    s175 = _load_step_val("step_175.json")
    s179 = _load_step_val("step_179.json")
    s181 = _load_step_val("step_181.json")
    s193 = _load_step_val("step_193.json")
    s195 = _load_step_val("step_195.json")

    for src_map in (s123.get("files"), s125.get("smallFiles"), s129.get("smallFiles"), s133.get("files"), s165.get("smallChunks")):
        if isinstance(src_map, dict):
            for k, v in src_map.items():
                if not isinstance(v, str):
                    continue
                fname = k.split("/")[-1].split("#")[0]
                if fname not in js_files and "#" not in k:
                    js_files[fname] = v

    if isinstance(s123.get("files"), dict):
        p1 = s123["files"].get("https://mapeffect.app/js/c-ARGU2GHS.js#part1", "")
        p2 = s125.get("arguPart2", "")
        if p1:
            js_files["c-ARGU2GHS.js"] = p1 + p2

    if isinstance(s133.get("files"), dict):
        nhh1 = s133["files"].get("https://mapeffect.app/js/c-NHHSBDYU.js#part1", "")
        nhh2 = s137.get("nhhPart2", "")
        nhh3 = s139.get("nhhPart3", "")
        nhh4 = s141.get("nhhPart4", "")
        if nhh1:
            js_files["c-NHHSBDYU.js"] = nhh1 + nhh2 + nhh3 + nhh4

    ubg_parts = [s141.get("ubgPart1", ""), s148.get("ubgPart2", ""), s150.get("ubgPart3", ""), s152.get("ubgPart4", ""), s161.get("ubgPart5", ""), s165.get("ubgPart6", "")]
    if ubg_parts[0]:
        js_files["c-UBGDQNZM.js"] = "".join(ubg_parts)

    ba_parts = [s181.get("baChieu", ""), s193.get("baChieu2", ""), s195.get("baChieu3", "")]
    if ba_parts[0]:
        js_files["ba-chieu-R4RTDSMW.js"] = "".join(ba_parts)

    written_js: list[dict[str, Any]] = []
    for fname, content in sorted(js_files.items()):
        out_p = js_dir / fname
        raw_b = content.encode("utf-8")
        out_p.write_bytes(raw_b)
        written_js.append({"file": f"js_source/{fname}", "bytes": len(raw_b), "sha256": _sha256_bytes(raw_b)})

    for mname, mobj in sorted((s179.get("markerScripts") or {}).items()):
        code = mobj.get("code", "") if isinstance(mobj, dict) else str(mobj)
        if code:
            out_p = fx3d_js_dir / f"{mname}.js"
            out_p.write_text(code, encoding="utf-8")
            written_js.append({"file": f"js_source/hieu-ung-3d/{mname}.js", "bytes": out_p.stat().st_size, "sha256": _sha256_bytes(out_p.read_bytes())})

    generated_net_svgs: list[dict[str, Any]] = []
    for nname, nobj in sorted((s181.get("netScripts") or {}).items()):
        code = nobj.get("code", "") if isinstance(nobj, dict) else str(nobj)
        if code:
            out_p = fx3d_js_dir / f"{nname}.js"
            out_p.write_text(code, encoding="utf-8")
            written_js.append({"file": f"js_source/hieu-ung-3d/{nname}.js", "bytes": out_p.stat().st_size, "sha256": _sha256_bytes(out_p.read_bytes())})
            svg_txt = _net_js_to_svg(nname, code)
            if svg_txt:
                svg_p = net_svg_dir / f"{nname}.svg"
                svg_p.write_text(svg_txt, encoding="utf-8")
                generated_net_svgs.append({"id": nname, "dest_rel": f"icons/net_fx3d/{nname}.svg", "bytes": svg_p.stat().st_size, "sha256": _sha256_bytes(svg_p.read_bytes())})

    # 2. CSS & flags index
    text_files = s167.get("textFiles") or {}
    if isinstance(s175.get("styleCss"), str) and s175["styleCss"]:
        (css_dir / "style-ZID7Z25Z.css").write_text(s175["styleCss"], encoding="utf-8")
    for k, v in text_files.items():
        txt = v.get("text", "") if isinstance(v, dict) else (v if isinstance(v, str) else "")
        if not txt:
            continue
        if k.endswith(".css"):
            (css_dir / Path(k).name).write_text(txt, encoding="utf-8")
        elif k.endswith("index.json"):
            (presets_dir / "flags_index_live.json").write_text(txt, encoding="utf-8")

    # 3. Copy non-human GLB 3D models
    imported_models: list[dict[str, Any]] = []
    skipped_blocked_human: list[str] = []
    if SANDBOX_DOWNLOADS.is_dir():
        for glb_p in sorted(SANDBOX_DOWNLOADS.glob("*.glb")):
            if is_human_blocked(glb_p.stem):
                skipped_blocked_human.append(f"models/{glb_p.name}")
                continue
            dst_glb = models_dir / glb_p.name
            shutil.copy2(glb_p, dst_glb)
            data = dst_glb.read_bytes()
            imported_models.append({
                "id": glb_p.stem,
                "dest_rel": f"models/{glb_p.name}",
                "ext": ".glb",
                "bytes": len(data),
                "sha256": _sha256_bytes(data),
            })

    # 4. Extract SVGs (40 inline pin SVGs, 27 toolbar SVGs, 3 object SVGs)
    imported_icons: list[dict[str, Any]] = list(generated_net_svgs)
    pin_prefix_map = ["callout_vang", "ghim_giot_nuoc", "nen_den_vien_vang", "huy_hieu_luc_giac"]
    s47 = _load_step_val("step_47.json")
    for cidx, cat in enumerate(s47.get("tailItems") or []):
        if cidx >= len(pin_prefix_map):
            break
        pref = pin_prefix_map[cidx]
        for sub in cat.get("subItems") or []:
            lbl = html.unescape(str(sub.get("text") or "").strip())
            if is_human_blocked(lbl):
                skipped_blocked_human.append(f"pin/{pref}/{lbl}")
                continue
            svgs = sub.get("svgs") or []
            if svgs:
                slug = _safe_slug(lbl)
                svg_code = svgs[0]
                if "xmlns=" not in svg_code:
                    svg_code = svg_code.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
                fn = f"{pref}_{slug}.svg"
                out_svg = pins_svg_dir / fn
                out_svg.write_text(svg_code + "\n", encoding="utf-8")
                imported_icons.append({"id": f"{pref}_{slug}", "label": lbl, "dest_rel": f"icons/pins_svg/{fn}", "bytes": out_svg.stat().st_size, "sha256": _sha256_bytes(out_svg.read_bytes())})

    s65 = _load_step_val("step_65.json")
    for t_item in s65.get("toolbarTools") or []:
        data_tags = t_item.get("data") or []
        t_id = _safe_slug(data_tags[0].replace("tool=", "") if data_tags else t_item.get("text") or "tool")
        svg_code = str(t_item.get("svg") or "").strip()
        if svg_code:
            if "xmlns=" not in svg_code:
                svg_code = svg_code.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
            fn = f"toolbar_{t_id}.svg"
            out_svg = toolbar_svg_dir / fn
            out_svg.write_text(svg_code + "\n", encoding="utf-8")
            imported_icons.append({"id": f"toolbar_{t_id}", "dest_rel": f"icons/toolbar/{fn}", "bytes": out_svg.stat().st_size, "sha256": _sha256_bytes(out_svg.read_bytes())})

    for fn, svg_code in sorted((s141.get("objectSvgs") or {}).items()):
        out_svg = obj_svg_dir / fn
        out_svg.write_text(str(svg_code).strip() + "\n", encoding="utf-8")
        imported_icons.append({"id": Path(fn).stem, "dest_rel": f"objects/{fn}", "bytes": out_svg.stat().st_size, "sha256": _sha256_bytes(out_svg.read_bytes())})

    # Include SVGs exported directly from cloned c-ARGU2GHS.js (icon_dong & tien_ich)
    seen_icon_rels = {it["dest_rel"] for it in imported_icons}
    for sub_folder in ("icon_dong", "tien_ich"):
        sub_p = icons_dir / sub_folder
        if not sub_p.is_dir():
            continue
        for svg_p in sorted(sub_p.glob("*.svg")):
            if is_human_blocked(svg_p.stem):
                skipped_blocked_human.append(f"{sub_folder}/{svg_p.stem}")
                svg_p.unlink(missing_ok=True)
                continue
            rel = f"icons/{sub_folder}/{svg_p.name}"
            if rel not in seen_icon_rels:
                seen_icon_rels.add(rel)
                imported_icons.append({"id": svg_p.stem, "group": sub_folder, "dest_rel": rel, "bytes": svg_p.stat().st_size, "sha256": _sha256_bytes(svg_p.read_bytes())})

    # Collect rendered 3D Blender sprites in assets/mapeffect/sprites/
    sprites_dir = DEST_DIR / "sprites"
    imported_sprites: list[dict[str, Any]] = []
    if sprites_dir.is_dir():
        for spr_p in sorted(sprites_dir.glob("*.png")):
            if is_human_blocked(spr_p.stem):
                continue
            imported_sprites.append({"id": spr_p.stem, "dest_rel": f"sprites/{spr_p.name}", "bytes": spr_p.stat().st_size, "sha256": _sha256_bytes(spr_p.read_bytes())})

    # 5. Save complete 18-tool JSON presets into presets/
    s22 = _load_step_val("step_22.json")
    icon_dong_clean = []
    for item in s22.get("items") or []:
        iid = str(item.get("id") or "")
        cat = html.unescape(str(item.get("category") or ""))
        if is_human_blocked(iid) or is_human_blocked(cat):
            skipped_blocked_human.append(f"icon_dong/{iid}")
            continue
        icon_dong_clean.append({"id": iid, "label": item.get("label"), "category": cat})

    s55 = _load_step_val("step_55.json")
    doi_tuong_clean = []
    for item in s55.get("items") or []:
        k = str(item.get("kind") or "")
        cat = html.unescape(str(item.get("category") or ""))
        if is_human_blocked(k) or is_human_blocked(cat):
            skipped_blocked_human.append(f"doi_tuong/{k or item.get('label')}")
            continue
        doi_tuong_clean.append({"kind": k, "label": item.get("label"), "category": cat, "thumb": item.get("thumb")})

    s24 = _load_step_val("step_24.json")
    models_meta = []
    for item in (s24.get("items") or []) + (s24.get("itemsRest") or []):
        ma = (item.get("dataAttrs") or {}).get("ma")
        if not ma:
            continue
        if is_human_blocked(ma) or is_human_blocked(item.get("category", "")):
            skipped_blocked_human.append(f"3d/{ma}")
            continue
        if not any(m["id"] == ma for m in models_meta):
            models_meta.append({
                "id": ma,
                "category": html.unescape(str(item.get("category") or "")),
                "text": item.get("text"),
                "img": item.get("img"),
                "glb": f"/assets/3d/{ma}.glb",
                "downloaded_local": (models_dir / f"{ma}.glb").is_file(),
            })

    s75 = _load_step_val("step_75.json")
    charts_clean = []
    for ch in s75.get("charts") or []:
        kieu = ch.get("kieu")
        if not kieu:
            continue
        if is_human_blocked(kieu) or is_human_blocked(ch.get("label", "")):
            skipped_blocked_human.append(f"bieu_do/{kieu}")
            continue
        charts_clean.append(ch)

    s77 = _load_step_val("step_77.json")
    s79 = _load_step_val("step_79.json")
    tpl_subvars = {**(s77.get("subVariants") or {}), **(s79.get("subVariants") or {})}
    s57 = _load_step_val("step_57.json")
    s59 = _load_step_val("step_59.json")
    s63 = _load_step_val("step_63.json")
    s89 = _load_step_val("step_89.json")
    s43 = _load_step_val("step_43.json")
    s45 = _load_step_val("step_45.json")
    s53 = _load_step_val("step_53.json")

    preset_files: dict[str, Any] = {
        "bieu_do.json": {"tool": "Biểu đồ", "source": "mapeffect.app/edit", "items": charts_clean},
        "doc_chu.json": {"tool": "Đọc chữ", "gated_on_live_site": "LOGIN_REQUIRED", "vebay_owner_voice_override": "Giọng chính chủ (Phất Bậy) locked locally"},
        "templates.json": {"tool": "Templates", "groups": s77.get("groups") or [], "sub_variants": tpl_subvars},
        "icon_dong_100.json": {"tool": "Icon Động", "total_live": 100, "allowed_non_human_count": len(icon_dong_clean), "items": icon_dong_clean},
        "them_file_3d.json": {"tool": "Thêm file 3D", "models": models_meta},
        "khoanh_vung_media.json": {"tool": "Khoanh vùng trên media", "source_modules": ["js_source/c-UBGDQNZM.js", "js_source/c-LA4DSTGO.js"]},
        "bam_theo_vat_the_media.json": {"tool": "Bám Theo Vật Thể Media", "source_modules": ["js_source/c-HFYGFYBB.js"]},
        "them_file_media.json": {"tool": "Thêm file media", "supported_modes": ["image", "video", "editorial_glass_card"]},
        "xoa_nen_media.json": {"tool": "Xoá nền media", "policy": "Disabled for editorial press photos; preserved for explicit silhouette cutouts"},
        "hieu_ung_dong.json": {"tool": "Hiệu ứng động", "keys": s175.get("hdongKeys") or [], "all_ids": s195.get("hdongList") or [], "tabs": {k: len(v) for k, v in (s139.get("hdongTabs") or {}).items()}},
        "thoi_tiet.json": {"tool": "Thời tiết", **(s75.get("weather") or {})},
        "mui_ten.json": {"tool": "Mũi tên", "hint": s89.get("muiTenProps", "")},
        "chu.json": {"tool": "Chữ", "inspector_text": s89.get("chuProps", "")},
        "hieu_ung_chu.json": {"tool": "Hiệu ứng chữ", "items": s63.get("items") or []},
        "call_out.json": {"tool": "Call out", "items": s59.get("callOuts") or []},
        "tien_ich.json": {"tool": "Tiện ích", "top_categories": s43.get("topCategories") or [], "groups_1_6": s43.get("results") or {}, "groups_7_13": s45},
        "am_thanh.json": {"tool": "Âm thanh", "items": s57.get("items") or []},
        "doi_tuong.json": {"tool": "Đối tượng", "items": doi_tuong_clean, "flag_modes": s53.get("modes") or [], "flag_count": len(s53.get("flags") or [])},
        "single_canonical_map_policy.json": {"policy": "SINGLE_CANONICAL_MAP_LOCK", "note": "User explicitly mandated ONLY 1 satellite map style; all LUT styles/morphs bypassed in episode renders.", "live_reference_buttons": s59.get("mapButtons") or []},
    }

    imported_presets: list[dict[str, Any]] = []
    for fn, payload in sorted(preset_files.items()):
        out_p = presets_dir / fn
        raw_txt = json.dumps(payload, ensure_ascii=False, indent=2)
        out_p.write_text(raw_txt, encoding="utf-8")
        imported_presets.append({"id": Path(fn).stem, "dest_rel": f"presets/{fn}", "bytes": out_p.stat().st_size, "sha256": _sha256_bytes(out_p.read_bytes())})

    manifest = {
        "schema": "vebay.mapeffect_import.v1",
        "source_dir": "https://mapeffect.app/edit (cloned via browser subagent 6f3f42ef-e943-4c9e-93cd-2ae08d896e5d)",
        "dest_dir": "assets/mapeffect",
        "dry_run": False,
        "counts": {
            "models": len(imported_models),
            "sprites": len(imported_sprites),
            "icons": len(imported_icons),
            "presets": len(imported_presets),
            "js_source_files": len(written_js),
            "skipped_blocked_human": len(skipped_blocked_human),
            "skipped_invalid_json": 0,
        },
        "imported_models": imported_models,
        "imported_sprites": imported_sprites,
        "imported_icons": imported_icons,
        "imported_presets": imported_presets,
        "js_source_files": written_js,
        "skipped_blocked_human": sorted(set(skipped_blocked_human)),
        "skipped_invalid_json": [],
    }
    (DEST_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    res = unpack_all()
    print(json.dumps(res["counts"], indent=2))
