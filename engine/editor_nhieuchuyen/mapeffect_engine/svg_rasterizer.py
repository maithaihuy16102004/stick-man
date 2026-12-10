"""Gradient-aware 2x-SSAA SVG rasterizer for cloned MapEffect SVGs (Python + PyMuPDF + NumPy)."""
from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pymupdf
from PIL import Image, ImageFilter

_RGBA_RE = re.compile(r"rgba\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*([0-9.]+)\s*\)", re.I)
_RGB_RE = re.compile(r"rgb\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*\)", re.I)
_MATRIX_RE = re.compile(r"matrix\(\s*([^)]+)\)", re.I)
_TRANSLATE_RE = re.compile(r"translate\(\s*([^)]+)\)", re.I)
_SCALE_RE = re.compile(r"scale\(\s*([^)]+)\)", re.I)
_ROTATE_RE = re.compile(r"rotate\(\s*([^)]+)\)", re.I)

_DRAWABLE_TAGS = frozenset({"path", "rect", "circle", "ellipse", "polygon", "polyline", "line", "text"})


def _parse_color_token(token: str | None, default_opacity: float = 1.0) -> tuple[tuple[int, int, int], float]:
    s = str(token or "#ffffff").strip()
    m_rgba = _RGBA_RE.fullmatch(s)
    if m_rgba:
        return (
            (int(round(float(m_rgba.group(1)))), int(round(float(m_rgba.group(2)))), int(round(float(m_rgba.group(3))))),
            max(0.0, min(1.0, float(m_rgba.group(4)) * default_opacity)),
        )
    m_rgb = _RGB_RE.fullmatch(s)
    if m_rgb:
        return (
            (int(round(float(m_rgb.group(1)))), int(round(float(m_rgb.group(2)))), int(round(float(m_rgb.group(3))))),
            default_opacity,
        )
    if s.startswith("#"):
        hx = s[1:]
        if len(hx) == 3:
            hx = "".join(c * 2 for c in hx)
        elif len(hx) == 4:
            hx = "".join(c * 2 for c in hx)
        if len(hx) == 6:
            try:
                return (int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)), default_opacity
            except ValueError:
                pass
        elif len(hx) == 8:
            try:
                aa = int(hx[6:8], 16) / 255.0
                return (int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)), max(0.0, min(1.0, default_opacity * aa))
            except ValueError:
                pass
    named = {"white": (255, 255, 255), "black": (0, 0, 0), "gold": (255, 215, 0), "red": (239, 68, 68), "cyan": (6, 182, 212)}
    return named.get(s.lower(), (255, 255, 255)), default_opacity


def _normalize_svg_text(svg_text: str) -> str:
    s = svg_text.strip()
    s = re.sub(r"<\s*lineargradient\b", "<linearGradient", s, flags=re.I)
    s = re.sub(r"</\s*lineargradient\s*>", "</linearGradient>", s, flags=re.I)
    s = re.sub(r"<\s*radialgradient\b", "<radialGradient", s, flags=re.I)
    s = re.sub(r"</\s*radialgradient\s*>", "</radialGradient>", s, flags=re.I)
    s = re.sub(r"<\s*clippath\b", "<clipPath", s, flags=re.I)
    s = re.sub(r"</\s*clippath\s*>", "</clipPath>", s, flags=re.I)
    s = re.sub(r"<filter\b[^>]*>[\s\S]*?</filter>", "", s, flags=re.I)
    s = re.sub(r'\sfilter="url\([^)]*\)"', "", s, flags=re.I)
    s = re.sub(r'\sstyle="[^"]*filter:[^"]*"', "", s, flags=re.I)
    # Normalize attribute namespaces cleanly for ElementTree
    s = re.sub(r'\s+xmlns="[^"]+"', "", s, count=1)
    return s


def _normalize_rgba_on_element(el: ET.Element) -> None:
    """Convert any CSS rgba(r,g,b,a) or 8-digit hex (#RRGGBBAA) attribute into standard SVG 1.1 color + opacity."""
    for child in el.iter():
        for base_attr, op_attr in (("stop-color", "stop-opacity"), ("fill", "fill-opacity"), ("stroke", "stroke-opacity")):
            val = child.attrib.get(base_attr)
            if not val:
                continue
            vs = val.strip()
            m = _RGBA_RE.fullmatch(vs)
            if m:
                r, g, b = round(float(m.group(1))), round(float(m.group(2))), round(float(m.group(3)))
                a = max(0.0, min(1.0, float(m.group(4))))
                existing_op = float(child.attrib.get(op_attr, 1.0))
                child.attrib[base_attr] = f"rgb({r},{g},{b})"
                child.attrib[op_attr] = f"{max(0.0, min(1.0, existing_op * a)):.4f}"
                continue
            if vs.startswith("#") and len(vs) in (5, 9):
                hx = "".join(c * 2 for c in vs[1:]) if len(vs) == 5 else vs[1:]
                try:
                    aa = int(hx[6:8], 16) / 255.0
                    existing_op = float(child.attrib.get(op_attr, 1.0))
                    child.attrib[base_attr] = f"#{hx[:6]}"
                    child.attrib[op_attr] = f"{max(0.0, min(1.0, existing_op * aa)):.4f}"
                except ValueError:
                    pass


def _parse_transform_matrix(t_str: str | None) -> tuple[float, float, float, float, float, float]:
    m = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    if not t_str:
        return m

    def _mul(m1: tuple[float, ...], m2: tuple[float, ...]) -> tuple[float, float, float, float, float, float]:
        a1, b1, c1, d1, e1, f1 = m1
        a2, b2, c2, d2, e2, f2 = m2
        return (
            a1 * a2 + c1 * b2,
            b1 * a2 + d1 * b2,
            a1 * c2 + c1 * d2,
            b1 * c2 + d1 * d2,
            a1 * e2 + c1 * f2 + e1,
            b1 * e2 + d1 * f2 + f1,
        )

    for tok in re.finditer(r"(matrix|translate|scale|rotate)\([^)]*\)", t_str, re.I):
        kind = tok.group(1).lower()
        inner = tok.group(0)
        nums = [float(x) for x in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", inner)]
        if kind == "matrix" and len(nums) >= 6:
            m = _mul(m, tuple(nums[:6]))
        elif kind == "translate" and nums:
            tx = nums[0]
            ty = nums[1] if len(nums) > 1 else 0.0
            m = _mul(m, (1.0, 0.0, 0.0, 1.0, tx, ty))
        elif kind == "scale" and nums:
            sx = nums[0]
            sy = nums[1] if len(nums) > 1 else sx
            m = _mul(m, (sx, 0.0, 0.0, sy, 0.0, 0.0))
        elif kind == "rotate" and nums:
            rad = math.radians(nums[0])
            co, si = math.cos(rad), math.sin(rad)
            if len(nums) >= 3:
                cx, cy = nums[1], nums[2]
                m = _mul(m, (1.0, 0.0, 0.0, 1.0, cx, cy))
                m = _mul(m, (co, si, -si, co, 0.0, 0.0))
                m = _mul(m, (1.0, 0.0, 0.0, 1.0, -cx, -cy))
            else:
                m = _mul(m, (co, si, -si, co, 0.0, 0.0))
    return m


def _apply_matrix(pt: tuple[float, float], mat: tuple[float, float, float, float, float, float]) -> tuple[float, float]:
    a, b, c, d, e, f = mat
    return (a * pt[0] + c * pt[1] + e, b * pt[0] + d * pt[1] + f)


def _mul_m(m1: tuple[float, float, float, float, float, float], m2: tuple[float, float, float, float, float, float]) -> tuple[float, float, float, float, float, float]:
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * e2 + c1 * f2 + e1,
        b1 * e2 + d1 * f2 + f1,
    )


def _parse_gradients(root_el: ET.Element) -> dict[str, dict[str, Any]]:
    grads: dict[str, dict[str, Any]] = {}
    for el in root_el.iter():
        tag = el.tag.split("}")[-1]
        if tag not in {"linearGradient", "radialGradient"}:
            continue
        gid = el.attrib.get("id")
        if not gid:
            continue
        stops: list[tuple[float, tuple[int, int, int], float]] = []
        for st in el:
            if st.tag.split("}")[-1] != "stop":
                continue
            off_raw = str(st.attrib.get("offset", "0")).strip()
            if off_raw.endswith("%"):
                off = float(off_raw[:-1]) / 100.0
            else:
                off = float(off_raw)
                if off > 1.0:
                    off /= 100.0
            so = float(st.attrib.get("stop-opacity", 1.0))
            rgb, c_alpha = _parse_color_token(st.attrib.get("stop-color", "#ffffff"), so)
            stops.append((max(0.0, min(1.0, off)), rgb, c_alpha))
        stops.sort(key=lambda x: x[0])
        if not stops:
            stops = [(0.0, (255, 255, 255), 1.0), (1.0, (200, 200, 200), 1.0)]
        grads[gid] = {
            "kind": tag,
            "units": el.attrib.get("gradientUnits", "objectBoundingBox"),
            "attrib": dict(el.attrib),
            "stops": stops,
        }
    return grads


def _eval_gradient_rgba(
    grad: dict[str, Any],
    mask: np.ndarray,
    viewbox: tuple[float, float, float, float],
    node_mat: tuple[float, float, float, float, float, float],
) -> np.ndarray:
    h, w = mask.shape
    vx, vy, vw, vh = viewbox
    attr = grad["attrib"]
    stops = grad["stops"]
    kind = grad["kind"]
    units = grad["units"]

    def _coord(val: str | None, span: float, base: float, default_ratio: float) -> float:
        if val is None:
            return base + span * default_ratio
        s = str(val).strip()
        if s.endswith("%"):
            return base + span * (float(s[:-1]) / 100.0)
        return float(s)

    if units != "userSpaceOnUse":
        ys, xs = np.nonzero(mask > 0.01)
        if len(xs) == 0:
            return np.zeros((h, w, 4), dtype=np.float32)
        bx0, bx1 = float(xs.min()), float(xs.max() + 1.0)
        by0, by1 = float(ys.min()), float(ys.max() + 1.0)
        bw, bh = max(1.0, bx1 - bx0), max(1.0, by1 - by0)

        def _pcoord(val: str | None, default_r: float) -> float:
            if val is None:
                return default_r
            s = str(val).strip()
            return float(s[:-1]) / 100.0 if s.endswith("%") else float(s)

        if kind == "linearGradient":
            x1 = bx0 + bw * _pcoord(attr.get("x1"), 0.0)
            y1 = by0 + bh * _pcoord(attr.get("y1"), 0.0)
            x2 = bx0 + bw * _pcoord(attr.get("x2"), 1.0)
            y2 = by0 + bh * _pcoord(attr.get("y2"), 0.0)
        else:
            cx = bx0 + bw * _pcoord(attr.get("cx"), 0.5)
            cy = by0 + bh * _pcoord(attr.get("cy"), 0.5)
            r = max(bw, bh) * _pcoord(attr.get("r"), 0.5)
    else:
        sx = w / max(1e-6, vw)
        sy = h / max(1e-6, vh)
        if kind == "linearGradient":
            ux1 = _coord(attr.get("x1"), vw, vx, 0.0)
            uy1 = _coord(attr.get("y1"), vh, vy, 0.0)
            ux2 = _coord(attr.get("x2"), vw, vx, 1.0)
            uy2 = _coord(attr.get("y2"), vh, vy, 0.0)
            wx1, wy1 = _apply_matrix((ux1, uy1), node_mat)
            wx2, wy2 = _apply_matrix((ux2, uy2), node_mat)
            x1, y1 = (wx1 - vx) * sx, (wy1 - vy) * sy
            x2, y2 = (wx2 - vx) * sx, (wy2 - vy) * sy
        else:
            ucx = _coord(attr.get("cx"), vw, vx, 0.5)
            ucy = _coord(attr.get("cy"), vh, vy, 0.5)
            ur = _coord(attr.get("r"), max(vw, vh), 0.0, 0.5)
            wcx, wcy = _apply_matrix((ucx, ucy), node_mat)
            scale_m = math.hypot(node_mat[0], node_mat[1])
            cx, cy = (wcx - vx) * sx, (wcy - vy) * sy
            r = max(0.5, ur * max(scale_m, 1e-3) * sx)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    if kind == "linearGradient":
        dx, dy = float(x2 - x1), float(y2 - y1)
        denom = max(1e-6, dx * dx + dy * dy)
        t = np.clip(((xx - float(x1)) * dx + (yy - float(y1)) * dy) / denom, 0.0, 1.0)
    else:
        t = np.clip(np.hypot(xx - float(cx), yy - float(cy)) / max(0.5, float(r)), 0.0, 1.0)

    offs = np.asarray([s[0] for s in stops], dtype=np.float32)
    r_arr = np.asarray([s[1][0] for s in stops], dtype=np.float32)
    g_arr = np.asarray([s[1][1] for s in stops], dtype=np.float32)
    b_arr = np.asarray([s[1][2] for s in stops], dtype=np.float32)
    a_arr = np.asarray([s[2] for s in stops], dtype=np.float32)

    out = np.empty((h, w, 4), dtype=np.float32)
    out[..., 0] = np.interp(t, offs, r_arr) / 255.0
    out[..., 1] = np.interp(t, offs, g_arr) / 255.0
    out[..., 2] = np.interp(t, offs, b_arr) / 255.0
    out[..., 3] = np.interp(t, offs, a_arr) * mask
    return out


def _render_svg_snippet(svg_body: str, defs_xml: str, viewbox: tuple[float, float, float, float], rw: int, rh: int) -> np.ndarray:
    vx, vy, vw, vh = viewbox
    doc_xml = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vx} {vy} {vw} {vh}" width="{rw}" height="{rh}">'
        f"{defs_xml}{svg_body}</svg>"
    )
    doc = pymupdf.open(stream=doc_xml.encode("utf-8"), filetype="svg")
    mat = pymupdf.Matrix(rw / max(1e-4, vw), rh / max(1e-4, vh))
    pix = doc[0].get_pixmap(matrix=mat, alpha=True)
    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 4).astype(np.float32) / 255.0
    if pix.width != rw or pix.height != rh:
        im = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8)).resize((rw, rh), Image.Resampling.LANCZOS)
        arr = np.asarray(im, dtype=np.float32) / 255.0
    return arr


def _alpha_over(dst: np.ndarray, src: np.ndarray) -> None:
    sa = src[..., 3:4]
    da = dst[..., 3:4]
    inv = 1.0 - sa
    dst[..., :3] = src[..., :3] * sa + dst[..., :3] * da * inv
    new_a = sa + da * inv
    nonzero = new_a[..., 0] > 1e-6
    dst[..., 3:4] = new_a
    if np.any(nonzero):
        dst[nonzero, :3] /= new_a[nonzero]


def _flatten_draw_ops(
    el: ET.Element,
    *,
    mat: tuple[float, float, float, float, float, float],
    clips: list[str],
    opacity: float,
    out: list[dict[str, Any]],
    inherited_fill: str | None = None,
    inherited_stroke: str | None = None,
    inherited_sw: str | None = None,
) -> None:
    tag = el.tag.split("}")[-1]
    if tag in {"defs", "filter", "title", "desc", "metadata"}:
        return
    cur_mat = _mul_m(mat, _parse_transform_matrix(el.attrib.get("transform")))
    cur_clips = list(clips)
    if el.attrib.get("clip-path"):
        cur_clips.append(el.attrib["clip-path"])
    cur_op = opacity * float(el.attrib.get("opacity", 1.0))
    fill = el.attrib.get("fill", inherited_fill)
    stroke = el.attrib.get("stroke", inherited_stroke)
    sw = el.attrib.get("stroke-width", inherited_sw)

    if tag in _DRAWABLE_TAGS:
        out.append({
            "el": el,
            "mat": cur_mat,
            "clips": cur_clips,
            "opacity": cur_op,
            "fill": fill or "#000000",
            "stroke": stroke or "none",
            "sw": sw or "1",
        })
        return
    for ch in el:
        _flatten_draw_ops(
            ch,
            mat=cur_mat,
            clips=cur_clips,
            opacity=cur_op,
            out=out,
            inherited_fill=fill,
            inherited_stroke=stroke,
            inherited_sw=sw,
        )


def _wrap_node(xml_str: str, mat: tuple[float, float, float, float, float, float], clips: list[str], opacity: float) -> str:
    head = ""
    tail = ""
    for cp in clips:
        head += f'<g clip-path="{cp}">'
        tail = "</g>" + tail
    if abs(opacity - 1.0) > 1e-4:
        head += f'<g opacity="{opacity:.4f}">'
        tail = "</g>" + tail
    a, b, c, d, e, f = mat
    if any(abs(v - dflt) > 1e-5 for v, dflt in zip((a, b, c, d, e, f), (1.0, 0.0, 0.0, 1.0, 0.0, 0.0))):
        head += f'<g transform="matrix({a:.5f} {b:.5f} {c:.5f} {d:.5f} {e:.5f} {f:.5f})">'
        tail = "</g>" + tail
    return f"{head}{xml_str}{tail}"


@lru_cache(maxsize=512)
def _rasterize_cached(
    svg_key: str,
    svg_raw: str,
    width: int,
    height: int,
    tint_rgb: tuple[int, int, int] | None,
    progress_q: int,
) -> bytes:
    had_shadow = ("drop-shadow" in svg_raw.lower()) or ("fedropshadow" in svg_raw.lower())
    svg_norm = _normalize_svg_text(svg_raw)
    root_el = ET.fromstring(svg_norm)
    _normalize_rgba_on_element(root_el)

    vb_str = root_el.attrib.get("viewBox") or root_el.attrib.get("viewbox") or f"0 0 {width} {height}"
    vb_nums = [float(x) for x in re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", vb_str)]
    viewbox = tuple(vb_nums[:4]) if len(vb_nums) >= 4 else (0.0, 0.0, float(width), float(height))

    rw = max(16, int(width) * 2)
    rh = max(16, int(height) * 2)

    if tint_rgb is not None:
        tr, tg, tb = tint_rgb
        for el in root_el.iter():
            if el.attrib.get("stroke") and el.attrib["stroke"] not in {"none", "transparent"} and not el.attrib["stroke"].startswith("url("):
                if el.attrib["stroke"].lower() not in {"#161616", "#000000", "#111827"}:
                    el.attrib["stroke"] = f"rgb({tr},{tg},{tb})"

    grads = _parse_gradients(root_el)
    defs_parts: list[str] = []
    clip_masks_xml: dict[str, str] = {}
    for d in root_el.findall("defs"):
        for ch in d:
            if ch.tag.split("}")[-1] == "clipPath":
                defs_parts.append(ET.tostring(ch, encoding="unicode"))
                cp_id = ch.attrib.get("id")
                if cp_id:
                    cp_children = []
                    for c_el in ch:
                        cc = ET.fromstring(ET.tostring(c_el, encoding="unicode"))
                        cc.attrib["fill"] = "#ffffff"
                        cc.attrib["stroke"] = "none"
                        cp_children.append(ET.tostring(cc, encoding="unicode"))
                    clip_masks_xml[cp_id] = "".join(cp_children)
    defs_xml = f"<defs>{''.join(defs_parts)}</defs>" if defs_parts else ""
    clip_mask_cache: dict[str, np.ndarray] = {}

    def _apply_clip_masks(arr: np.ndarray, clips: list[str]) -> np.ndarray:
        for cp_raw in clips:
            m_cp = re.match(r"url\(#([^)]+)\)", str(cp_raw).strip())
            if not m_cp:
                continue
            cid = m_cp.group(1)
            if cid not in clip_mask_cache and cid in clip_masks_xml:
                cm = _render_svg_snippet(clip_masks_xml[cid], "", viewbox, rw, rh)
                clip_mask_cache[cid] = cm[..., 3:4]
            if cid in clip_mask_cache:
                arr = arr.copy()
                arr[..., 3:4] *= clip_mask_cache[cid]
        return arr

    ops: list[dict[str, Any]] = []
    _flatten_draw_ops(root_el, mat=(1.0, 0.0, 0.0, 1.0, 0.0, 0.0), clips=[], opacity=1.0, out=ops)
    if progress_q < 100 and ops:
        keep_n = max(1, math.ceil(len(ops) * (progress_q / 100.0)))
        ops = ops[:keep_n]

    acc = np.zeros((rh, rw, 4), dtype=np.float32)
    solid_batch: list[str] = []

    def _flush_solid() -> None:
        if not solid_batch:
            return
        layer_arr = _render_svg_snippet("".join(solid_batch), defs_xml, viewbox, rw, rh)
        _alpha_over(acc, layer_arr)
        solid_batch.clear()

    def _strip_local_transform(el: ET.Element) -> ET.Element:
        clone = ET.fromstring(ET.tostring(el, encoding="unicode"))
        clone.attrib.pop("transform", None)
        clone.attrib.pop("clip-path", None)
        clone.attrib.pop("opacity", None)
        return clone

    for op in ops:
        f_val = str(op["fill"] or "#000000").strip()
        s_val = str(op["stroke"] or "none").strip()
        m_fg = re.match(r"url\(#([^)]+)\)", f_val)
        m_sg = re.match(r"url\(#([^)]+)\)", s_val)

        if m_fg is None and m_sg is None and not op["clips"]:
            clone = _strip_local_transform(op["el"])
            clone.attrib["fill"] = f_val
            clone.attrib["stroke"] = s_val
            if op["sw"] and "stroke-width" not in clone.attrib and s_val != "none":
                clone.attrib["stroke-width"] = op["sw"]
            solid_batch.append(_wrap_node(ET.tostring(clone, encoding="unicode"), op["mat"], op["clips"], op["opacity"]))
            continue

        _flush_solid()

        if f_val.lower() != "none":
            clone_f = _strip_local_transform(op["el"])
            clone_f.attrib["stroke"] = "none"
            if m_fg and m_fg.group(1) in grads:
                clone_f.attrib["fill"] = "#ffffff"
                snip = _wrap_node(ET.tostring(clone_f, encoding="unicode"), op["mat"], op["clips"], op["opacity"])
                mask_arr = _apply_clip_masks(_render_svg_snippet(snip, defs_xml, viewbox, rw, rh), op["clips"])
                g_arr = _eval_gradient_rgba(grads[m_fg.group(1)], mask_arr[..., 3], viewbox, op["mat"])
                _alpha_over(acc, g_arr)
            else:
                clone_f.attrib["fill"] = f_val
                snip = _wrap_node(ET.tostring(clone_f, encoding="unicode"), op["mat"], op["clips"], op["opacity"])
                _alpha_over(acc, _apply_clip_masks(_render_svg_snippet(snip, defs_xml, viewbox, rw, rh), op["clips"]))

        if s_val.lower() != "none":
            clone_s = _strip_local_transform(op["el"])
            clone_s.attrib["fill"] = "none"
            if op["sw"] and "stroke-width" not in clone_s.attrib:
                clone_s.attrib["stroke-width"] = op["sw"]
            if m_sg and m_sg.group(1) in grads:
                clone_s.attrib["stroke"] = "#ffffff"
                snip = _wrap_node(ET.tostring(clone_s, encoding="unicode"), op["mat"], op["clips"], op["opacity"])
                mask_arr = _apply_clip_masks(_render_svg_snippet(snip, defs_xml, viewbox, rw, rh), op["clips"])
                g_arr = _eval_gradient_rgba(grads[m_sg.group(1)], mask_arr[..., 3], viewbox, op["mat"])
                _alpha_over(acc, g_arr)
            else:
                clone_s.attrib["stroke"] = s_val
                snip = _wrap_node(ET.tostring(clone_s, encoding="unicode"), op["mat"], op["clips"], op["opacity"])
                _alpha_over(acc, _apply_clip_masks(_render_svg_snippet(snip, defs_xml, viewbox, rw, rh), op["clips"]))

    _flush_solid()
    rgba_u8 = np.clip(np.round(acc * 255.0), 0, 255).astype(np.uint8)
    out_im = Image.fromarray(rgba_u8, "RGBA").resize((max(8, int(width)), max(8, int(height))), Image.Resampling.LANCZOS)
    if had_shadow:
        sh = Image.new("RGBA", out_im.size, (0, 0, 0, 0))
        sh_a = out_im.split()[3].point(lambda v: round(v * 0.42))
        sh_rgb = Image.merge("RGBA", (Image.new("L", out_im.size, 2), Image.new("L", out_im.size, 6), Image.new("L", out_im.size, 14), sh_a))
        sh_rgb = sh_rgb.filter(ImageFilter.GaussianBlur(radius=max(1.2, width * 0.03)))
        sh.alpha_composite(sh_rgb, (0, max(2, round(height * 0.03))))
        sh.alpha_composite(out_im)
        out_im = sh
    return out_im.tobytes()


def rasterize_mapeffect_svg(
    svg_path_or_text: str | Path,
    width: int,
    height: int | None = None,
    *,
    tint_rgb: tuple[int, int, int] | None = None,
    draw_progress: float = 1.0,
) -> Image.Image:
    """Rasterize a cloned MapEffect SVG (with multi-stop linear/radial gradients & 2x SSAA) to RGBA Image."""
    target_w = max(8, int(width))
    if isinstance(svg_path_or_text, Path) or (
        isinstance(svg_path_or_text, str) and "<svg" not in svg_path_or_text
    ):
        p = Path(svg_path_or_text)
        svg_raw = p.read_text(encoding="utf-8")
        key = str(p.resolve())
    else:
        svg_raw = str(svg_path_or_text)
        key = f"inline:{hash(svg_raw)}"

    if height is None:
        m_vb = re.search(r'viewBox="([^"]+)"', svg_raw, re.I)
        if m_vb:
            nums = [float(x) for x in re.findall(r"[-+]?\d*\.?\d+", m_vb.group(1))]
            if len(nums) >= 4 and nums[2] > 0:
                height = max(8, round(target_w * (nums[3] / nums[2])))
    target_h = max(8, int(height or target_w))
    prog_q = max(1, min(100, int(round(max(0.0, min(1.0, float(draw_progress))) * 100))))
    raw_bytes = _rasterize_cached(key, svg_raw, target_w, target_h, tint_rgb, prog_q)
    return Image.frombytes("RGBA", (target_w, target_h), raw_bytes)
