"""Design tokens, easing curves, typography, and safe-zone layout primitives."""
from __future__ import annotations

import math
import re
import threading
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
FONT_DIR = ROOT / "assets" / "fonts" / "be_vietnam_pro"

# Multi-platform 9:16 Safe-Zone (Shorts + TikTok + Reels): x in [8%..84%], y in [20%..68%]
SAFE_L_RATIO = 0.08
SAFE_R_RATIO = 0.84
SAFE_T_RATIO = 0.20
SAFE_B_RATIO = 0.68

PALETTE = {
    "navy_blueprint": (14, 27, 42),
    "navy_card": (15, 23, 38),
    "navy_tile": (30, 41, 59),
    "cream_paper": (234, 231, 225),
    "ink_dark": (17, 24, 39),
    "ink_muted": (71, 85, 105),
    "amber": (245, 158, 11),
    "gold": (251, 191, 36),
    "crimson": (220, 38, 38),
    "red_bright": (239, 68, 68),
    "green": (22, 163, 74),
    "green_bar": (34, 197, 94),
    "cyan": (56, 189, 248),
    "magenta": (236, 72, 153),
    "white": (248, 250, 252),
    "border_white": (255, 255, 255),
}

COLOR_MAP = {
    "amber": PALETTE["amber"],
    "orange": PALETTE["amber"],
    "gold": PALETTE["gold"],
    "yellow": PALETTE["gold"],
    "red": PALETTE["red_bright"],
    "crimson": PALETTE["crimson"],
    "green": PALETTE["green_bar"],
    "cyan": PALETTE["cyan"],
    "magenta": PALETTE["magenta"],
    "white": PALETTE["white"],
    "dark": PALETTE["ink_dark"],
    "navy": PALETTE["navy_card"],
}


def resolve_color(val: str | Sequence[int] | None, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    if isinstance(val, str):
        key = val.strip().lower()
        if key in COLOR_MAP:
            return COLOR_MAP[key]
        if key.startswith("#") and len(key) in {7, 9}:
            return (int(key[1:3], 16), int(key[3:5], 16), int(key[5:7], 16))
    elif isinstance(val, (list, tuple)) and len(val) >= 3:
        return (int(val[0]), int(val[1]), int(val[2]))
    return fallback


def safe_rect(size: tuple[int, int]) -> tuple[int, int, int, int]:
    w, h = size
    return (
        round(w * SAFE_L_RATIO),
        round(h * SAFE_T_RATIO),
        round(w * SAFE_R_RATIO) - 1,
        round(h * SAFE_B_RATIO) - 1,
    )


def clip_to_safe_rect(layer: Image.Image, bounds: tuple[int, int, int, int]) -> Image.Image:
    mask = Image.new("L", layer.size, 0)
    ImageDraw.Draw(mask).rectangle(bounds, fill=255)
    layer.putalpha(ImageChops.darker(layer.getchannel("A"), mask))
    return layer


def clamp01(t: float) -> float:
    return max(0.0, min(1.0, float(t)))


def smoothstep(t: float) -> float:
    x = clamp01(t)
    return x * x * (3.0 - 2.0 * x)


def quintic_in_out(t: float) -> float:
    x = clamp01(t)
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def ease_out_cubic(t: float) -> float:
    x = 1.0 - clamp01(t)
    return 1.0 - x * x * x


def ease_out_expo(t: float) -> float:
    x = clamp01(t)
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    raw = 1.0 - (2.0 ** (-10.0 * x))
    return raw / (1.0 - (2.0 ** -10.0))


def ease_in_out_cubic(t: float) -> float:
    x = clamp01(t)
    if x < 0.5:
        return 4.0 * x * x * x
    return 1.0 - ((-2.0 * x + 2.0) ** 3) * 0.5


def slerp_lonlat(
    lon0: float,
    lat0: float,
    lon1: float,
    lat1: float,
    u: float,
) -> tuple[float, float, float]:
    """Interpolate (lon, lat) along the spherical Great Circle and return (lon, lat, azimuth_deg)."""
    t = clamp01(u)
    lam0, phi0 = math.radians(float(lon0)), math.radians(max(-89.5, min(89.5, float(lat0))))
    lam1, phi1 = math.radians(float(lon1)), math.radians(max(-89.5, min(89.5, float(lat1))))
    v0 = (math.cos(phi0) * math.cos(lam0), math.cos(phi0) * math.sin(lam0), math.sin(phi0))
    v1 = (math.cos(phi1) * math.cos(lam1), math.cos(phi1) * math.sin(lam1), math.sin(phi1))
    dot_v = max(-1.0, min(1.0, v0[0] * v1[0] + v0[1] * v1[1] + v0[2] * v1[2]))
    omega = math.acos(dot_v)
    if omega < 1e-6:
        return float(lon1), float(lat1), 0.0
    sin_o = math.sin(omega)
    w0 = math.sin((1.0 - t) * omega) / sin_o
    w1 = math.sin(t * omega) / sin_o
    vx = w0 * v0[0] + w1 * v1[0]
    vy = w0 * v0[1] + w1 * v1[1]
    vz = w0 * v0[2] + w1 * v1[2]
    norm = max(1e-9, math.sqrt(vx * vx + vy * vy + vz * vz))
    vx, vy, vz = vx / norm, vy / norm, vz / norm
    cur_lat = math.degrees(math.asin(max(-1.0, min(1.0, vz))))
    cur_lon = math.degrees(math.atan2(vy, vx))
    dlon = lam1 - math.radians(cur_lon)
    phi_c = math.radians(cur_lat)
    by = math.sin(dlon) * math.cos(phi1)
    bx = math.cos(phi_c) * math.sin(phi1) - math.sin(phi_c) * math.cos(phi1) * math.cos(dlon)
    az = (math.degrees(math.atan2(by, bx)) + 360.0) % 360.0
    if az > 180.0:
        az -= 360.0
    return cur_lon, cur_lat, az


def soft_pop(t: float, overshoot: float = 1.09) -> float:
    x = clamp01(t)
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    if x < 0.62:
        u = ease_out_cubic(x / 0.62)
        return 0.15 + (overshoot - 0.15) * u
    u = smoothstep((x - 0.62) / 0.38)
    return overshoot + (1.0 - overshoot) * u


_FONT_TLS = threading.local()


_STRAY_TITLE_SEP_RE = re.compile(r"(?:^[\s·•|:–—,/\\-]+|[\s·•|:–—,/\\-]+$)")
_WHITESPACE_RE = re.compile(r"\s+")
_FORBIDDEN_ATTR_TOKENS_RE = re.compile(
    r"(?:\(\s*(?:NASA|USGS|EOX|Esri|Wikimedia|Nguồn|Source)\s*:[^)]*\)|"
    r"\bTheo\s+báo\s+cáo(?:\s+[^\d,:;.!?\n]{1,40})?\s*[:,]?\s*|"
    r"(?:^|\b)(?:NASA|USGS|EOX|Esri|Wikimedia|Nguồn|Source)\s*:\s*[^|•·\n;]*)",
    re.IGNORECASE,
)


def sanitize_card_title(text: Any) -> str:
    """Strip forbidden attribution prefixes and trailing stray separators ('CẢNG SYDNEY ·' -> 'CẢNG SYDNEY')."""
    s = normalize_render_glyphs(str(text or ""))
    if not s:
        return ""
    s = _FORBIDDEN_ATTR_TOKENS_RE.sub(" ", s)
    s = _WHITESPACE_RE.sub(" ", s).strip()
    s = _STRAY_TITLE_SEP_RE.sub("", s).strip()
    return _WHITESPACE_RE.sub(" ", s).strip()


_LEXICAL_WORD_RE = re.compile(r"[\wÀ-ỹ]")
_CAPTION_DANGLING_STOPWORDS = frozenset({
    "và", "nhưng", "tại", "ở", "của", "với", "từ", "đến", "cho", "vì", "khi", "để", "nơi", "là",
})


def summarize_card_caption(
    primary_text: str = "",
    popup: str = "",
    voice: str = "",
    *,
    title: str = "",
    card_caption: str = "",
    max_words: int = 7,
) -> str:
    """Build a crisp <= 7-word inset photo card caption supporting both legacy positional & V23.5 keyword calls."""
    has_explicit = bool(sanitize_card_title(card_caption)) and not (popup or voice)
    if popup or voice:
        cap = sanitize_card_title(primary_text)
        src = cap or sanitize_card_title(popup)
        if not src:
            first_clause = re.split(r"[.!?\n;]+", str(voice or ""))[0]
            src = sanitize_card_title(first_clause)
    else:
        explicit_cap = sanitize_card_title(card_caption)
        src = explicit_cap
        if not src:
            clauses = [sanitize_card_title(c) for c in re.split(r"[.!?\n;]+", str(primary_text or "")) if sanitize_card_title(c)]
            title_norm = sanitize_card_title(title).casefold()
            distinct = [c for c in clauses if c.casefold() != title_norm]
            src = distinct[0] if distinct else (clauses[0] if clauses else sanitize_card_title(primary_text))
    if not src:
        return ""

    eff_max = max(max_words, 8) if has_explicit else max_words

    def _lex_count(s_val: str) -> int:
        return sum(1 for tok in s_val.split() if _LEXICAL_WORD_RE.search(tok))

    if _lex_count(src) <= eff_max:
        return src

    parts = [sanitize_card_title(p) for p in re.split(r"\s*(?:[·•|;–—]+|,\s+)\s*", src) if sanitize_card_title(p)]
    kept_parts: list[str] = []
    used_lex = 0
    for p in parts:
        p_lex = _lex_count(p)
        if kept_parts and used_lex + p_lex > eff_max:
            break
        if p_lex <= eff_max:
            kept_parts.append(p)
            used_lex += p_lex
            if used_lex >= eff_max:
                break
        else:
            break
    if kept_parts:
        return sanitize_card_title(" · ".join(kept_parts))

    tokens = (parts[0] if parts else src).split()
    trimmed: list[str] = []
    lex_so_far = 0
    for tok in tokens:
        is_lex = bool(_LEXICAL_WORD_RE.search(tok))
        if is_lex and lex_so_far >= eff_max:
            break
        trimmed.append(tok)
        if is_lex:
            lex_so_far += 1
    while len(trimmed) > 3 and (
        not _LEXICAL_WORD_RE.search(trimmed[-1])
        or trimmed[-1].casefold().rstrip(",.;:") in _CAPTION_DANGLING_STOPWORDS
    ):
        trimmed.pop()
    return " ".join(trimmed).rstrip(",.;:–—-|·/")


def get_font(size: int, weight: str = "bold") -> ImageFont.FreeTypeFont:
    px = max(10, int(size))
    w = str(weight or "bold").strip().lower()
    cache = getattr(_FONT_TLS, "fonts", None)
    if cache is None:
        cache = {}
        _FONT_TLS.fonts = cache
    key = (px, w)
    hit = cache.get(key)
    if hit is not None:
        return hit
    fname = {
        "extrabold": "BeVietnamPro-ExtraBold.ttf",
        "extra": "BeVietnamPro-ExtraBold.ttf",
        "black": "BeVietnamPro-ExtraBold.ttf",
        "bold": "BeVietnamPro-Bold.ttf",
        "semibold": "BeVietnamPro-Bold.ttf",
        "regular": "BeVietnamPro-Regular.ttf",
        "normal": "BeVietnamPro-Regular.ttf",
    }.get(w, "BeVietnamPro-Bold.ttf")
    cand = FONT_DIR / fname
    if cand.is_file():
        font_obj = ImageFont.truetype(str(cand), px)
    else:
        fallback = ROOT / "assets" / "fonts" / "baloo_2" / "Baloo2-Bold.ttf"
        font_obj = ImageFont.truetype(str(fallback), px) if fallback.is_file() else ImageFont.load_default()
    cache[key] = font_obj
    return font_obj


_NUM_UNIT_TOKENS = frozenset({
    "km", "m", "mét", "cm", "mm", "ngày", "tháng", "năm", "tuần", "giờ",
    "phút", "giây", "lần", "tỷ", "triệu", "nghìn", "ngàn", "hải", "lý",
    "độ", "°c", "g5", "%",
})


def _tokenize_keep_units(text: str) -> list[str]:
    """Bind numbers to short trailing unit tokens so headlines never strand an orphan 'KM'."""
    raw = text.split(" ")
    merged: list[str] = []
    i = 0
    while i < len(raw):
        tok = raw[i]
        if (
            i + 1 < len(raw)
            and tok
            and any(ch.isdigit() for ch in tok)
            and raw[i + 1].strip(".,:;!?()").lower() in _NUM_UNIT_TOKENS
        ):
            merged.append(f"{tok} {raw[i + 1]}")
            i += 2
        else:
            merged.append(tok)
            i += 1
    return merged


_GLYPH_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("→", " -> "),
    ("➔", " -> "),
    ("➜", " -> "),
    ("⟶", " -> "),
    ("⇒", " -> "),
    ("←", " <- "),
    ("⟵", " <- "),
    ("↔", " <-> "),
    ("•", " | "),
)


def normalize_render_glyphs(text: str) -> str:
    """Replace glyphs missing in BeVietnamPro (such as '→' and '•') with crisp ASCII equivalents."""
    s = str(text or "")
    if not s:
        return ""
    for src, dst in _GLYPH_REPLACEMENTS:
        if src in s:
            s = s.replace(src, dst)
    return " ".join(s.split())


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font_obj: ImageFont.FreeTypeFont, max_width: int, max_lines: int = 4) -> list[str]:
    text = normalize_render_glyphs(text)
    if not text:
        return []
    words = _tokenize_keep_units(text)
    lines: list[str] = []
    cur = ""
    for word in words:
        test = f"{cur} {word}".strip() if cur else word
        bbox = draw.textbbox((0, 0), test, font=font_obj)
        if bbox[2] - bbox[0] <= max_width or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = word
            if len(lines) >= max_lines - 1:
                break
    consumed_words = sum(len(l.split(" ")) for l in lines)
    raw_words = text.split(" ")
    rest = " ".join(raw_words[consumed_words:]).strip()
    if rest:
        lines.append(rest)
    if len(lines) == 2:
        all_words = " ".join(lines).split(" ")
        if len(all_words) >= 4:
            best_pair: list[str] | None = None
            best_diff = 10**9
            for split_k in range(1, len(all_words)):
                c0 = " ".join(all_words[:split_k])
                c1 = " ".join(all_words[split_k:])
                w0_px = draw.textbbox((0, 0), c0, font=font_obj)[2] - draw.textbbox((0, 0), c0, font=font_obj)[0]
                w1_px = draw.textbbox((0, 0), c1, font=font_obj)[2] - draw.textbbox((0, 0), c1, font=font_obj)[0]
                if max(w0_px, w1_px) <= max_width:
                    d_px = abs(w0_px - w1_px)
                    if len(c1.split(" ")) == 1 or len(c0.split(" ")) == 1:
                        d_px += round(max_width * 0.55)
                    if d_px < best_diff:
                        best_diff = d_px
                        best_pair = [c0, c1]
            if best_pair is not None:
                lines = best_pair
    if len(lines) >= 3 and len(_tokenize_keep_units(lines[-1])) == 1:
        prev_toks = _tokenize_keep_units(lines[-2])
        if len(prev_toks) >= 3:
            cand_prev = " ".join(prev_toks[:-1])
            cand_last = f"{prev_toks[-1]} {lines[-1]}".strip()
            bb_last = draw.textbbox((0, 0), cand_last, font=font_obj)
            if bb_last[2] - bb_last[0] <= max_width:
                lines[-2] = cand_prev
                lines[-1] = cand_last
        elif len(prev_toks) == 2 and len(lines) >= 3:
            prev2_toks = _tokenize_keep_units(lines[-3])
            if len(prev2_toks) >= 3:
                cand_p2 = " ".join(prev2_toks[:-1])
                cand_prev = f"{prev2_toks[-1]} {prev_toks[0]}".strip()
                cand_last = f"{prev_toks[1]} {lines[-1]}".strip()
                bb_prev = draw.textbbox((0, 0), cand_prev, font=font_obj)
                bb_last = draw.textbbox((0, 0), cand_last, font=font_obj)
                if (bb_prev[2] - bb_prev[0] <= max_width) and (bb_last[2] - bb_last[0] <= max_width):
                    lines[-3] = cand_p2
                    lines[-2] = cand_prev
                    lines[-1] = cand_last
    return lines[:max_lines]


def fit_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    max_width: int,
    *,
    start_size: int,
    min_size: int = 16,
    max_lines: int = 2,
    weight: str = "extrabold",
) -> tuple[ImageFont.FreeTypeFont, list[str]]:
    text = normalize_render_glyphs(text)
    if not text:
        return get_font(start_size, weight), []
    for sz in range(start_size, min_size - 1, -2):
        fnt = get_font(sz, weight)
        lines = wrap_text(draw, text, fnt, max_width, max_lines=max_lines)
        if not lines:
            continue
        widths = [draw.textbbox((0, 0), ln, font=fnt)[2] - draw.textbbox((0, 0), ln, font=fnt)[0] for ln in lines]
        if max(widths) <= max_width and len(lines) <= max_lines:
            return fnt, lines
    fnt = get_font(min_size, weight)
    return fnt, wrap_text(draw, text, fnt, max_width, max_lines=max_lines)


_ACCENT_GOLD = (250, 204, 21)     # #FACC15
_ACCENT_CORAL = (239, 68, 68)    # #EF4444
_ALERT_HIGHLIGHT_RE = re.compile(
    r"\b(?:giảm\s*\d+(?:[.,]\d+)?\s*%?|kẹt(?:\s*cứng)?|chặn|phong\s*tỏa|cấm|tắt|thủng|đóng\s*băng|nguy|sập|sụp\s*đổ|báo\s*động)\b",
    re.I,
)
_NUM_UNIT_HIGHLIGHT_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:%|km/h|km|tỷ\s*usd|tỷ\s*đô|tỷ|triệu|nghìn|ngàn|ga|tỉnh|mm|m|năm|giờ|tháng|lần)\b",
    re.I,
)


def _pick_editorial_highlight_span(
    text: str,
    explicit_kw: str | bool,
    accent_color: tuple[int, int, int] | None,
) -> tuple[str, tuple[int, int, int]] | None:
    """Select ONE high-impact keyword/number span to emphasize in #FFD400 or #FF4D4F."""
    if not explicit_kw:
        return None
    if isinstance(explicit_kw, str):
        kw = " ".join(explicit_kw.split()).strip()
        if kw:
            col = accent_color or (_ACCENT_CORAL if _ALERT_HIGHLIGHT_RE.search(kw) else _ACCENT_GOLD)
            return kw, col
    m_alert = _ALERT_HIGHLIGHT_RE.search(text)
    m_num = _NUM_UNIT_HIGHLIGHT_RE.search(text)
    if m_alert and (not m_num or len(m_alert.group(0)) >= 3):
        span_txt = m_num.group(0) if (m_num and m_num.group(0) in m_alert.group(0)) else m_alert.group(0)
        return span_txt.strip(), (accent_color or _ACCENT_CORAL)
    if m_num:
        return m_num.group(0).strip(), (accent_color or _ACCENT_GOLD)
    tokens = [t.strip(".,:;!?()\"'") for t in text.split() if len(t.strip(".,:;!?()\"'")) >= 3]
    if not tokens:
        return None
    longest = max(tokens, key=lambda s: (sum(c.isdigit() for c in s) * 4 + len(s)))
    return longest, (accent_color or _ACCENT_GOLD)


def render_text_sprite(
    text: str,
    max_width: int,
    *,
    start_size: int,
    min_size: int = 16,
    max_lines: int = 2,
    weight: str = "extrabold",
    color: tuple[int, int, int] = (248, 250, 252),
    alpha: float = 1.0,
    italic: bool = False,
    align: str = "center",
    shadow: bool = True,
    line_spacing: float = 1.18,
    accent_color: tuple[int, int, int] | None = None,
    highlight_keyword: str | bool = False,
) -> Image.Image:
    """Render anti-aliased multi-line text with optional 1-keyword accent tint (#FFD400/#FF4D4F) and luxury shadow."""
    text = normalize_render_glyphs(text)
    if not text or alpha <= 0.01:
        return Image.new("RGBA", (2, 2), (0, 0, 0, 0))
    scale = 2
    probe = Image.new("RGBA", (max(4, max_width * scale), 420), (0, 0, 0, 0))
    p_draw = ImageDraw.Draw(probe, "RGBA")
    fnt, lines = fit_text(
        p_draw, text, max_width * scale - 24,
        start_size=start_size * scale, min_size=min_size * scale,
        max_lines=max_lines, weight=weight,
    )
    if not lines:
        return Image.new("RGBA", (2, 2), (0, 0, 0, 0))
    metrics = [p_draw.textbbox((0, 0), ln, font=fnt) for ln in lines]
    line_h = max(round(fnt.size * line_spacing), max((m[3] - m[1]) for m in metrics) + 6)
    pad = 16 * scale
    skew_extra = round(line_h * len(lines) * 0.20) if italic else 0
    w_hi = max(m[2] - m[0] for m in metrics) + pad * 2 + skew_extra
    h_hi = line_h * len(lines) + pad * 2

    txt_hi = Image.new("RGBA", (w_hi, h_hi), (0, 0, 0, 0))
    t_draw = ImageDraw.Draw(txt_hi, "RGBA")
    a_byte = max(0, min(255, round(255 * clamp01(alpha))))
    fill = (color[0], color[1], color[2], a_byte)
    hl_info = _pick_editorial_highlight_span(text, highlight_keyword, accent_color)
    hl_used = False

    for idx, (ln, bb) in enumerate(zip(lines, metrics)):
        lw = bb[2] - bb[0]
        if align == "center":
            lx = (w_hi - lw) * 0.5 - bb[0]
        elif align == "right":
            lx = w_hi - pad - lw - bb[0]
        else:
            lx = pad + (skew_extra * 0.5 if italic else 0) - bb[0]
        ly = pad + idx * line_h - bb[1]
        if hl_info and not hl_used:
            kw_s, acc_rgb = hl_info
            m_pos = re.search(re.escape(kw_s), ln, re.I)
            if m_pos:
                hl_used = True
                pre_s = ln[:m_pos.start()]
                mid_s = ln[m_pos.start():m_pos.end()]
                post_s = ln[m_pos.end():]
                cur_x = float(lx)
                if pre_s:
                    t_draw.text((cur_x, ly), pre_s, font=fnt, fill=fill)
                    cur_x += float(t_draw.textlength(pre_s, font=fnt))
                t_draw.text((cur_x, ly), mid_s, font=fnt, fill=(acc_rgb[0], acc_rgb[1], acc_rgb[2], a_byte))
                cur_x += float(t_draw.textlength(mid_s, font=fnt))
                if post_s:
                    t_draw.text((cur_x, ly), post_s, font=fnt, fill=fill)
                continue
        t_draw.text((lx, ly), ln, font=fnt, fill=fill)

    if italic:
        shear = 0.175
        txt_hi = txt_hi.transform(
            txt_hi.size,
            Image.Transform.AFFINE,
            (1.0, shear, -shear * h_hi * 0.48, 0.0, 1.0, 0.0),
            resample=Image.Resampling.BICUBIC,
        )

    out_w = max(2, round(w_hi / scale))
    out_h = max(2, round(h_hi / scale))
    fg = txt_hi.resize((out_w, out_h), Image.Resampling.LANCZOS)
    if shadow:
        sh = Image.new("RGBA", (out_w + 16, out_h + 16), (0, 0, 0, 0))
        amb_alpha = fg.getchannel("A").point(lambda p: round(p * 0.46))
        amb_blk = Image.new("RGBA", fg.size, (2, 6, 14, 255))
        amb_blk.putalpha(amb_alpha)
        sh.paste(amb_blk, (0, 5))
        sh = sh.filter(ImageFilter.GaussianBlur(3.4))
        key_alpha = fg.getchannel("A").point(lambda p: round(p * 0.56))
        key_blk = Image.new("RGBA", fg.size, (3, 7, 15, 255))
        key_blk.putalpha(key_alpha)
        key_layer = Image.new("RGBA", sh.size, (0, 0, 0, 0))
        key_layer.paste(key_blk, (2, 3))
        sh.alpha_composite(key_layer.filter(ImageFilter.GaussianBlur(1.4)), (0, 0))
        sh.alpha_composite(fg, (0, 0))
        fg = sh
    bbox = fg.getbbox()
    return fg.crop(bbox) if bbox else fg


def draw_frosted_glass_panel(
    backdrop_canvas: Image.Image,
    target_layer: Image.Image,
    box: tuple[int, int, int, int],
    *,
    radius: int = 12,
    blur_px: float = 13.0,
    tint_rgba: tuple[int, int, int, int] = (11, 18, 32, 186),
    border_rgba: tuple[int, int, int, int] = (245, 158, 11, 220),
    border_w: int = 2,
    alpha_mul: float = 1.0,
) -> None:
    """Draw a real backdrop-blurred frosted glass panel sampling pixels underneath."""
    a_m = clamp01(alpha_mul)
    if a_m <= 0.01:
        return
    w, h = target_layer.size
    x0 = max(0, min(w - 1, round(box[0])))
    y0 = max(0, min(h - 1, round(box[1])))
    x1 = max(0, min(w, round(box[2])))
    y1 = max(0, min(h, round(box[3])))
    pw, ph = x1 - x0, y1 - y0
    if pw < 8 or ph < 8:
        return

    eff_blur = max(2.5, float(blur_px) * (w / 1080.0))
    pad = max(8, round(eff_blur * 1.4))
    bx0, by0 = max(0, x0 - pad), max(0, y0 - pad)
    bx1, by1 = min(w, x1 + pad), min(h, y1 + pad)
    crop_src = backdrop_canvas.crop((bx0, by0, bx1, by1)).convert("RGB")
    blurred = crop_src.filter(ImageFilter.GaussianBlur(radius=eff_blur))
    inner = blurred.crop((x0 - bx0, y0 - by0, x0 - bx0 + pw, y0 - by0 + ph))

    # Tint blurred terrain + add subtle specular sheen across the top 26% glass bevel
    bg_arr = np.asarray(inner, dtype=np.float32)
    tint_a = clamp01(float(tint_rgba[3]) / 255.0)
    tint_rgb = np.array(tint_rgba[:3], dtype=np.float32)[None, None, :]
    glass_rgb = bg_arr * (1.0 - tint_a) + tint_rgb * tint_a

    sheen_h = max(4, round(ph * 0.26))
    sheen_grad = np.linspace(24.0, 0.0, sheen_h, dtype=np.float32)[:, None, None]
    glass_rgb[:sheen_h] = np.clip(glass_rgb[:sheen_h] + sheen_grad, 0.0, 255.0)

    # 2x SSAA rounded-rectangle corner alpha mask
    mask_hi = Image.new("L", (pw * 2, ph * 2), 0)
    ImageDraw.Draw(mask_hi).rounded_rectangle(
        (0, 0, pw * 2 - 1, ph * 2 - 1),
        radius=max(2, round(radius) * 2),
        fill=round(255 * a_m),
    )
    mask_lo = mask_hi.resize((pw, ph), Image.Resampling.LANCZOS)

    glass_rgba = np.empty((ph, pw, 4), dtype=np.uint8)
    glass_rgba[..., :3] = np.clip(np.round(glass_rgb), 0, 255).astype(np.uint8)
    glass_rgba[..., 3] = np.asarray(mask_lo, dtype=np.uint8)
    target_layer.alpha_composite(Image.fromarray(glass_rgba), (x0, y0))

    if border_w > 0 and border_rgba[3] > 0:
        drw = ImageDraw.Draw(target_layer, "RGBA")
        drw.rounded_rectangle(
            (x0, y0, x1, y1),
            radius=max(1, round(radius)),
            outline=(border_rgba[0], border_rgba[1], border_rgba[2], round(border_rgba[3] * a_m)),
            width=max(1, int(border_w)),
        )
