"""Media Tools PRO MAX: Custom Media Import, Auto/Chroma/GrabCut Background Removal, Media Polygon Zoning & Optical-Flow Object Tracking."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from ..tokens import clip_to_safe_rect, get_font, normalize_render_glyphs, resolve_color, safe_rect, smoothstep
from .moving_objects_3d import assert_non_human_asset

_VIDEO_EXTS = {".mp4", ".webm", ".mov", ".avi", ".mkv"}
_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif"}


def load_media_frame_at_time(
    media_path: str | Path,
    t_sec: float = 0.0,
    *,
    allow_human: bool = False,
) -> Image.Image | None:
    """Load an image or video frame at timestamp t_sec as RGBA, enforcing non-human guardrail by default."""
    p = Path(media_path)
    if not p.is_file():
        return None
    if not allow_human:
        assert_non_human_asset(str(p))

    ext = p.suffix.lower()
    if ext in _VIDEO_EXTS:
        cap = cv2.VideoCapture(str(p))
        if not cap.isOpened():
            cap.release()
            return None
        try:
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
            if fps <= 1.0 or not math.isfinite(fps):
                fps = 30.0
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            f_idx = max(0, round(float(t_sec) * fps))
            if total > 0:
                f_idx = min(total - 1, f_idx)
            cap.set(cv2.CAP_PROP_POS_FRAMES, f_idx)
            ok, bgr = cap.read()
            if not ok or bgr is None:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, bgr = cap.read()
            if not ok or bgr is None:
                return None
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            rgba = np.dstack([rgb, np.full(rgb.shape[:2], 255, dtype=np.uint8)])
            return Image.fromarray(rgba)
        finally:
            cap.release()

    if ext in _IMAGE_EXTS:
        with Image.open(p) as im:
            return im.convert("RGBA")
    return None


def remove_media_background(
    img: Image.Image,
    *,
    method: str = "auto",
    key_color: tuple[int, int, int] | None = None,
    tolerance: float = 38.0,
    feather_px: float = 1.5,
    fg_rect_norm: tuple[float, float, float, float] | None = None,
    preserve_thin_structures: bool = False,
) -> Image.Image:
    """PRO MAX 'Xoa nen media': remove studio/chroma/textured outdoor background cleanly with feathered alpha edges."""
    rgba = img.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.uint8)
    h, w = arr.shape[:2]
    if h < 4 or w < 4:
        return rgba

    m_kind = str(method or "auto").strip().lower()
    if m_kind == "auto" and key_color is None and int(arr[..., 3].min()) < 245:
        return rgba

    rgb = arr[..., :3].astype(np.float32)
    border_pts = np.concatenate([
        rgb[0, :], rgb[-1, :], rgb[:, 0], rgb[:, -1],
    ], axis=0)
    if m_kind == "auto" and key_color is None:
        border_std = float(np.mean(np.std(border_pts, axis=0)))
        if border_std > 20.0:
            m_kind = "grabcut"

    if m_kind == "grabcut":
        max_dim = 420.0 if preserve_thin_structures else 280.0
        scale = min(1.0, max_dim / max(w, h))
        sw, sh = max(16, round(w * scale)), max(16, round(h * scale))
        small_bgr = cv2.resize(cv2.cvtColor(arr[..., :3], cv2.COLOR_RGB2BGR), (sw, sh), interpolation=cv2.INTER_AREA)
        mask = np.zeros((sh, sw), dtype=np.uint8)
        bg_m = np.zeros((1, 65), dtype=np.float64)
        fg_m = np.zeros((1, 65), dtype=np.float64)
        use_mask_init = False
        bot_is_bg = True
        if fg_rect_norm is not None:
            rx0, ry0, rw_n, rh_n = fg_rect_norm
            rect = (
                max(1, min(sw - 6, round(rx0 * sw))),
                max(1, min(sh - 6, round(ry0 * sh))),
                max(4, min(sw - 2, round(rw_n * sw))),
                max(4, min(sh - 2, round(rh_n * sh))),
            )
        elif preserve_thin_structures:
            use_mask_init = True
            top_med = np.median(rgb[0, :], axis=0)
            bot_med = np.median(rgb[-1, :], axis=0)
            bot_is_bg = float(np.linalg.norm(top_med - bot_med)) < 38.0
            mask[:, :] = cv2.GC_PR_FGD
            top_b = max(2, round(sh * 0.035))
            side_b = max(2, round(sw * 0.03))
            side_h = round(sh * (0.96 if bot_is_bg else 0.72))
            mask[:top_b, :] = cv2.GC_BGD
            mask[:side_h, :side_b] = cv2.GC_BGD
            mask[:side_h, sw - side_b :] = cv2.GC_BGD
            bot_b = max(2, round(sh * 0.035))
            if bot_is_bg:
                mask[sh - bot_b :, :] = cv2.GC_BGD
            else:
                # Probable background along bottom edge (definite BGD at corners only) so bottom-touching vehicles aren't clipped
                mask[sh - bot_b :, :] = cv2.GC_PR_BGD
                mask[sh - bot_b :, : max(4, round(sw * 0.08))] = cv2.GC_BGD
                mask[sh - bot_b :, sw - max(4, round(sw * 0.08)) :] = cv2.GC_BGD
            # Anchor lower-center subject core inside object mass
            mask[round(sh * 0.48) : round(sh * 0.66), round(sw * 0.38) : round(sw * 0.62)] = cv2.GC_FGD
            rect = (0, 0, sw, sh)
        else:
            rect = (max(2, round(sw * 0.08)), max(2, round(sh * 0.08)), max(6, round(sw * 0.84)), max(6, round(sh * 0.84)))
        try:
            init_mode = cv2.GC_INIT_WITH_MASK if use_mask_init else cv2.GC_INIT_WITH_RECT
            cv2.grabCut(small_bgr, mask, rect, bg_m, fg_m, 5 if preserve_thin_structures else 4, init_mode)
            fg_bin = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
            if preserve_thin_structures and int(np.count_nonzero(fg_bin)) > 24:
                close_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
                fg_bin = cv2.morphologyEx(fg_bin, cv2.MORPH_CLOSE, close_k)
                num_cc, cc_map, cc_stats, _ = cv2.connectedComponentsWithStats((fg_bin > 0).astype(np.uint8), connectivity=8)
                if num_cc > 1:
                    areas = cc_stats[1:, cv2.CC_STAT_AREA]
                    main_idx = int(np.argmax(areas)) + 1
                    main_area = int(areas[main_idx - 1])
                    keep = np.zeros_like(fg_bin)
                    for cid in range(1, num_cc):
                        if cid == main_idx or int(cc_stats[cid, cv2.CC_STAT_AREA]) >= max(16, round(main_area * 0.08)):
                            keep[cc_map == cid] = 255
                    fg_bin = keep
                    # Fill small interior holes/emblems surrounded by the foreground object
                    inv_bg = (fg_bin == 0).astype(np.uint8)
                    n_h, h_map, h_stats, _ = cv2.connectedComponentsWithStats(inv_bg, connectivity=4)
                    b_edges = [h_map[0, :], h_map[:, 0], h_map[:, -1]] + ([h_map[-1, :]] if use_mask_init and bot_is_bg else [])
                    border_h = set(np.unique(np.concatenate(b_edges))) - {0}
                    for hid in range(1, n_h):
                        if hid not in border_h and int(h_stats[hid, cv2.CC_STAT_AREA]) <= max(120, round(main_area * 0.08)):
                            fg_bin[h_map == hid] = 255
            fg_small = fg_bin.astype(np.float32)
            nz = int(np.count_nonzero(fg_small))
            if 10 < nz < sw * sh - 10:
                alpha_f = cv2.resize(fg_small, (w, h), interpolation=cv2.INTER_LINEAR)
                out = arr.copy()
                if feather_px > 0.1:
                    k_s = max(3, int(round(feather_px * 2.0)) | 1)
                    alpha_f = cv2.GaussianBlur(alpha_f, (k_s, k_s), feather_px)
                out[..., 3] = np.clip(alpha_f, 0, 255).astype(np.uint8)
                return Image.fromarray(out)
        except cv2.error:
            pass
        m_kind = "chroma"

    # Border-flood / chroma-key matte (clean for green screen, white studio, dark backdrop, or auto uniform borders)
    ref_col = np.array(key_color, dtype=np.float32) if key_color is not None else np.median(border_pts, axis=0)
    dist = np.linalg.norm(rgb - ref_col[None, None, :], axis=-1)

    lo_t = max(8.0, float(tolerance) * 0.72)
    hi_t = max(lo_t + 6.0, float(tolerance) * 1.32)

    if m_kind == "auto" and key_color is None:
        # Connected border flood-fill avoids punching out similar interior highlights inside the subject
        bg_cand = (dist <= hi_t).astype(np.uint8)
        num_lbl, lbl_map = cv2.connectedComponents(bg_cand, connectivity=4)
        border_lbls = set(np.unique(np.concatenate([lbl_map[0, :], lbl_map[-1, :], lbl_map[:, 0], lbl_map[:, -1]]))) - {0}
        if border_lbls:
            is_bg = np.isin(lbl_map, list(border_lbls))
            alpha_f = np.where(is_bg, np.clip((dist - lo_t) / (hi_t - lo_t), 0.0, 1.0) * 255.0, 255.0).astype(np.float32)
        else:
            alpha_f = np.clip((dist - lo_t) / (hi_t - lo_t), 0.0, 1.0).astype(np.float32) * 255.0
    else:
        alpha_f = np.clip((dist - lo_t) / (hi_t - lo_t), 0.0, 1.0).astype(np.float32) * 255.0

    # Morphological cleanup removes edge pepper noise while keeping crisp silhouette
    alpha_u8 = np.clip(alpha_f, 0, 255).astype(np.uint8)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    alpha_u8 = cv2.morphologyEx(alpha_u8, cv2.MORPH_OPEN, kernel)
    alpha_f = alpha_u8.astype(np.float32)
    if feather_px > 0.1:
        k_s = max(3, int(round(feather_px * 2.0)) | 1)
        alpha_f = cv2.GaussianBlur(alpha_f, (k_s, k_s), feather_px)

    out = arr.copy()
    out[..., 3] = np.clip(alpha_f, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


def render_media_polygon_zone(
    media_img: Image.Image,
    zones_cfg: list[dict[str, Any]],
    t_shot: float = 1.0,
) -> Image.Image:
    """PRO MAX 'Khoanh vung tren media': draw progressive highlighted polygons directly on an image/video frame."""
    if not zones_cfg:
        return media_img
    out = media_img.convert("RGBA")
    w, h = out.size
    dim_mask = Image.new("L", (w, h), 0)
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay, "RGBA")
    max_dim = 0.0

    for zc in zones_cfg:
        if not isinstance(zc, dict):
            continue
        raw_pts = zc.get("points") or zc.get("polygon") or []
        if len(raw_pts) < 3:
            continue
        u_draw = smoothstep((t_shot - float(zc.get("delay", 0.04))) / max(0.12, float(zc.get("draw_duration", 0.40))))
        if u_draw <= 0.02:
            continue
        is_norm = all(0.0 <= float(p[0]) <= 1.2 and 0.0 <= float(p[1]) <= 1.2 for p in raw_pts)
        pts = [(float(p[0]) * w, float(p[1]) * h) if is_norm else (float(p[0]), float(p[1])) for p in raw_pts]
        closed = pts + [pts[0]]
        col = resolve_color(zc.get("color"), (250, 204, 21))
        fill_a = round(255 * float(zc.get("fill_alpha", 0.28)) * u_draw)
        od.polygon(pts, fill=(col[0], col[1], col[2], fill_a))
        ImageDraw.Draw(dim_mask).polygon(pts, fill=255)
        max_dim = max(max_dim, float(zc.get("spotlight_dim", 0.0)))

        # Progressive perimeter trace
        n_segs = len(closed) - 1
        seg_prog = u_draw * n_segs
        whole = int(seg_prog)
        trace = closed[: min(len(closed), whole + 1)]
        if whole < n_segs:
            frac = seg_prog - whole
            a_p, b_p = closed[whole], closed[whole + 1]
            trace.append((a_p[0] + (b_p[0] - a_p[0]) * frac, a_p[1] + (b_p[1] - a_p[1]) * frac))
        if len(trace) >= 2:
            od.line(trace, fill=(col[0], col[1], col[2], 120), width=max(5, round(w * 0.015)), joint="curve")
            od.line(trace, fill=(col[0], col[1], col[2], 245), width=max(2, round(w * 0.007)), joint="curve")
        for vx, vy in pts:
            vr = max(3, round(w * 0.008))
            od.ellipse((vx - vr, vy - vr, vx + vr, vy + vr), fill=(255, 255, 255, round(240 * u_draw)))

        lbl = normalize_render_glyphs(str(zc.get("label") or "").strip())
        if lbl and u_draw > 0.35:
            cx_z = sum(p[0] for p in pts) / len(pts)
            cy_z = min(p[1] for p in pts)
            fnt = get_font(max(11, round(w * 0.036)), "extrabold")
            tb = od.textbbox((0, 0), lbl, font=fnt)
            bw, bh = (tb[2] - tb[0]) + 14, (tb[3] - tb[1]) + 8
            bx = max(4, min(w - bw - 4, round(cx_z - bw * 0.5)))
            by = max(4, min(h - bh - 4, round(cy_z - bh - 6)))
            od.rounded_rectangle((bx, by, bx + bw, by + bh), radius=6, fill=(10, 18, 30, 225), outline=(col[0], col[1], col[2], 245), width=2)
            od.text((bx + 7 - tb[0], by + 4 - tb[1]), lbl, font=fnt, fill=(255, 255, 255, 250))

    if max_dim > 0.02:
        inv_mask = ImageChops.invert(dim_mask)
        dim_layer = Image.new("RGBA", (w, h), (5, 10, 18, round(255 * min(0.75, max_dim))))
        dim_layer.putalpha(ImageChops.multiply(dim_layer.getchannel("A"), inv_mask))
        out.alpha_composite(dim_layer)

    out.alpha_composite(overlay)
    return out


class MediaObjectTracker:
    """PRO MAX 'Bam Theo Vat The Media': pyramidal optical-flow + template-match tracker across frames."""

    def track_frames(
        self,
        frames: list[Image.Image],
        init_bbox_norm: tuple[float, float, float, float],
    ) -> list[tuple[float, float, float, float]]:
        """Track (cx, cy, bw, bh) normalized in [0..1] across sequential RGB/RGBA frames."""
        if not frames:
            return []
        cx_n, cy_n, bw_n, bh_n = (float(v) for v in init_bbox_norm)
        results: list[tuple[float, float, float, float]] = [(cx_n, cy_n, bw_n, bh_n)]
        prev_gray = cv2.cvtColor(np.asarray(frames[0].convert("RGB")), cv2.COLOR_RGB2GRAY)
        ih, iw = prev_gray.shape[:2]

        for nxt_im in frames[1:]:
            nxt_gray = cv2.cvtColor(np.asarray(nxt_im.convert("RGB")), cv2.COLOR_RGB2GRAY)
            pw = max(10, round(bw_n * iw))
            ph = max(10, round(bh_n * ih))
            px0 = max(0, min(iw - pw, round(cx_n * iw - pw * 0.5)))
            py0 = max(0, min(ih - ph, round(cy_n * ih - ph * 0.5)))
            px1 = min(iw, px0 + pw)
            py1 = min(ih, py0 + ph)

            dx_px = 0.0
            dy_px = 0.0
            used_tm = False

            # Primary: local template match handles smooth + fast-moving objects accurately
            tpl = prev_gray[py0:py1, px0:px1]
            if tpl.shape[0] >= 6 and tpl.shape[1] >= 6 and float(tpl.std()) > 1.5:
                pad_x = max(pw, round(iw * 0.30))
                pad_y = max(ph, round(ih * 0.30))
                sx0 = max(0, px0 - pad_x)
                sy0 = max(0, py0 - pad_y)
                sx1 = min(iw, px1 + pad_x)
                sy1 = min(ih, py1 + pad_y)
                search = nxt_gray[sy0:sy1, sx0:sx1]
                if search.shape[0] >= tpl.shape[0] and search.shape[1] >= tpl.shape[1]:
                    res = cv2.matchTemplate(search, tpl, cv2.TM_CCOEFF_NORMED)
                    _, max_v, _, max_loc = cv2.minMaxLoc(res)
                    if max_v >= 0.72:
                        dx_px = float((sx0 + max_loc[0]) - px0)
                        dy_px = float((sy0 + max_loc[1]) - py0)
                        used_tm = True

            # Secondary: Lucas-Kanade optical flow if template match confidence is low
            if not used_tm:
                roi_mask = np.zeros_like(prev_gray)
                roi_mask[py0:py1, px0:px1] = 255
                pts0 = cv2.goodFeaturesToTrack(prev_gray, maxCorners=24, qualityLevel=0.05, minDistance=4, mask=roi_mask)
                if pts0 is not None and len(pts0) >= 2:
                    pts1, st, _ = cv2.calcOpticalFlowPyrLK(prev_gray, nxt_gray, pts0, None, winSize=(15, 15), maxLevel=2)
                    if pts1 is not None and st is not None:
                        good = st.reshape(-1) == 1
                        if np.any(good):
                            deltas = (pts1[good] - pts0[good]).reshape(-1, 2)
                            dx_px = float(np.median(deltas[:, 0]))
                            dy_px = float(np.median(deltas[:, 1]))

            cx_n = max(bw_n * 0.5, min(1.0 - bw_n * 0.5, cx_n + dx_px / max(1, iw)))
            cy_n = max(bh_n * 0.5, min(1.0 - bh_n * 0.5, cy_n + dy_px / max(1, ih)))
            results.append((round(cx_n, 5), round(cy_n, 5), bw_n, bh_n))
            prev_gray = nxt_gray
        return results


def track_object_in_media_frames(
    frames: list[Image.Image],
    init_bbox_norm: tuple[float, float, float, float],
) -> list[tuple[float, float, float, float]]:
    return MediaObjectTracker().track_frames(frames, init_bbox_norm)


def _interpolate_track_bbox(track_cfg: dict[str, Any], u: float) -> tuple[float, float, float, float] | None:
    kfs = track_cfg.get("keyframes") or []
    if len(kfs) >= 2:
        pts = sorted((float(k.get("t", 0.0)), tuple(float(v) for v in k["bbox"])) for k in kfs if isinstance(k, dict) and len(k.get("bbox") or []) >= 4)
        if len(pts) >= 2:
            if u <= pts[0][0]:
                return pts[0][1]  # type: ignore[return-value]
            if u >= pts[-1][0]:
                return pts[-1][1]  # type: ignore[return-value]
            for (t0, b0), (t1, b1) in zip(pts[:-1], pts[1:]):
                if t0 <= u <= t1:
                    f = (u - t0) / max(1e-4, t1 - t0)
                    return tuple(b0[i] + (b1[i] - b0[i]) * f for i in range(4))  # type: ignore[return-value]
    bbox = track_cfg.get("bbox") or track_cfg.get("init_bbox")
    if isinstance(bbox, (list, tuple)) and len(bbox) >= 4:
        return (float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
    return None


def render_tracked_media_attachment(
    media_img: Image.Image,
    track_cfg: dict[str, Any],
    t_shot: float,
) -> Image.Image:
    """Attach locked reticle brackets + moving callout badge onto tracked object coordinates inside media."""
    bbox = _interpolate_track_bbox(track_cfg, max(0.0, min(1.0, t_shot)))
    if bbox is None:
        return media_img
    out = media_img.convert("RGBA")
    w, h = out.size
    cx_n, cy_n, bw_n, bh_n = bbox
    cx, cy = cx_n * w, cy_n * h
    hw, hh = max(12.0, bw_n * w * 0.5), max(12.0, bh_n * h * 0.5)
    x0, y0, x1, y1 = cx - hw, cy - hh, cx + hw, cy + hh
    col = resolve_color(track_cfg.get("color"), (56, 189, 248))
    drw = ImageDraw.Draw(out, "RGBA")
    bk = max(6.0, min(hw, hh) * 0.42)
    for bx, by, dx, dy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        drw.line([(bx, by + dy * bk), (bx, by), (bx + dx * bk, by)], fill=(col[0], col[1], col[2], 245), width=2)
    lbl = normalize_render_glyphs(str(track_cfg.get("label") or "").strip())
    if lbl:
        fnt = get_font(max(10, round(w * 0.032)), "extrabold")
        tb = drw.textbbox((0, 0), lbl, font=fnt)
        pw, ph = (tb[2] - tb[0]) + 12, (tb[3] - tb[1]) + 6
        px = max(4, min(w - pw - 4, round(cx - pw * 0.5)))
        py = max(4, round(y0 - ph - 6))
        drw.line([(cx, y0), (px + pw * 0.5, py + ph)], fill=(250, 204, 21, 220), width=2)
        drw.rounded_rectangle((px, py, px + pw, py + ph), radius=5, fill=(10, 18, 32, 230), outline=(250, 204, 21, 240), width=2)
        drw.text((px + 6 - tb[0], py + 3 - tb[1]), lbl, font=fnt, fill=(255, 255, 255, 250))
    return out


def render_custom_media_layer(
    canvas: Image.Image,
    size: tuple[int, int],
    media_items: list[dict[str, Any]],
    project_fn: Callable[[float, float], tuple[float, float]] | None,
    t_shot: float,
    *,
    shot_dur_s: float = 5.0,
    visible_fn: Callable[[float, float], bool] | None = None,
) -> None:
    """Compose image/video media items with optional remove_bg, media_zones, tracker & Ken Burns inside Safe-Zone."""
    if not media_items:
        return
    w, h = size
    safe_l, safe_t, safe_r, safe_b = safe_rect(size)

    for mcfg in media_items:
        if not isinstance(mcfg, dict):
            continue
        alpha_u = smoothstep((t_shot - float(mcfg.get("delay", 0.05))) / 0.18)
        if alpha_u <= 0.02:
            continue
        im_in = mcfg.get("image")
        if isinstance(im_in, Image.Image):
            im = im_in.convert("RGBA")
        elif mcfg.get("path"):
            im = load_media_frame_at_time(
                str(mcfg["path"]),
                t_sec=float(mcfg.get("t_offset_s", 0.0)) + t_shot * max(0.5, float(shot_dur_s)),
                allow_human=bool(mcfg.get("allow_human", False)),
            )
            if im is None:
                continue
        else:
            continue

        rm_cfg = mcfg.get("remove_bg")
        if "lon" in mcfg and "lat" in mcfg:
            # Preserve documentary context; no extracted photo pasted onto a site.
            rm_cfg = False
        if rm_cfg:
            if isinstance(rm_cfg, dict):
                im = remove_media_background(
                    im,
                    method=str(rm_cfg.get("method") or "auto"),
                    key_color=tuple(rm_cfg["key_color"]) if rm_cfg.get("key_color") else None,
                    tolerance=float(rm_cfg.get("tolerance", 38.0)),
                    feather_px=float(rm_cfg.get("feather_px", 1.5)),
                )
            else:
                im = remove_media_background(im, method="auto")

        if mcfg.get("media_zones"):
            im = render_media_polygon_zone(im, list(mcfg["media_zones"]), t_shot)
        if isinstance(mcfg.get("tracker"), dict):
            im = render_tracked_media_attachment(im, mcfg["tracker"], t_shot)

        target_w = max(80, min(safe_r - safe_l - 16, round(w * float(mcfg.get("width_ratio", 0.36)))))
        target_h = max(60, min(safe_b - safe_t - 16, round(target_w * im.height / max(1, im.width))))
        # Subtle Ken Burns crop
        kb = 1.0 + 0.05 * smoothstep(t_shot)
        cw = max(16, round(im.width / kb))
        ch = max(16, round(im.height / kb))
        ox = (im.width - cw) // 2
        oy = (im.height - ch) // 2
        cropped = im.crop((ox, oy, ox + cw, oy + ch)).resize((target_w, target_h), Image.Resampling.LANCZOS)

        if "lon" in mcfg and "lat" in mcfg and project_fn is not None:
            lon, lat = float(mcfg["lon"]), float(mcfg["lat"])
            if visible_fn is not None and not visible_fn(lon, lat):
                continue
            sx, sy = project_fn(lon, lat)
            px = max(safe_l + 6, min(safe_r - target_w - 6, round(sx - target_w * 0.5)))
            py = max(safe_t + 6, min(safe_b - target_h - 6, round(sy - target_h * 0.5)))
        else:
            px = max(safe_l + 6, min(safe_r - target_w - 6, round(float(mcfg.get("x", 0.10)) * w)))
            py = max(safe_t + 6, min(safe_b - target_h - 6, round(float(mcfg.get("y", 0.42)) * h)))

        if alpha_u < 0.99:
            arr = np.asarray(cropped, dtype=np.float32)
            arr[..., 3] *= alpha_u
            cropped = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

        card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        if not rm_cfg:
            ImageDraw.Draw(card, "RGBA").rounded_rectangle(
                (px - 2, py - 2, px + target_w + 2, py + target_h + 2),
                radius=12,
                outline=(248, 250, 252, round(210 * alpha_u)),
                width=2,
            )
        card.paste(cropped, (px, py), cropped)
        clip_to_safe_rect(card, safe_rect(size))
        canvas.alpha_composite(card)
