"""System-wide Vietnamese and multilingual editorial copy normalization and stat extraction."""
from __future__ import annotations

import math
import re
import unicodedata


VN_DANGLING_WORDS = frozenset({
    "của", "và", "là", "ở", "tại", "từ", "đến", "sang", "với", "nhưng",
    "khi", "nơi", "để", "cho", "bằng", "trong", "trên", "dưới", "giữa",
    "các", "những", "một", "hơn", "rất", "về", "vào", "ra", "mà", "thì",
    "như", "mỗi", "qua", "đi", "đang", "đã", "sẽ", "này", "đó", "cùng",
    "theo", "vì", "do", "nếu", "hay", "hoặc", "bị", "được", "có", "không",
    "chỉ", "rồi", "vẫn", "cũng", "nên", "hàng",
})

VN_WEAK_ADVERBIALS = frozenset({
    "mỗi năm", "hiện nay", "ngày nay", "không ngừng", "ngay lập tức",
    "đến cuối cảnh", "trên bản đồ", "rõ nét", "sắc nét",
    "đi qua mỗi năm", "qua mỗi năm", "đi qua hàng năm", "hàng năm",
})

_VN_DIGIT_WORDS = {
    "không": 0, "linh": 0, "lẻ": 0,
    "một": 1, "mốt": 1,
    "hai": 2,
    "ba": 3,
    "bốn": 4, "tư": 4,
    "năm": 5, "lăm": 5, "nhăm": 5,
    "sáu": 6,
    "bảy": 7, "bẩy": 7,
    "tám": 8,
    "chín": 9,
    "mười": 10,
}

_VN_UNIT_MAP = [
    (r"phần\s+trăm|%", "%"),
    (r"ki[- ]?lô[- ]?mét\s+vuông|km\s+vuông|km2|km²", "KM²"),
    (r"ki[- ]?lô[- ]?mét|cây\s+số|km", "KM"),
    (r"hải\s+lý", "HẢI LÝ"),
    (r"triệu\s+tấn", "TRIỆU TẤN"),
    (r"mét", "M"),
    (r"siêu\s+tàu|con\s+tàu|tàu\s+biển|tàu\s+container|tàu", "TÀU"),
    (r"chuyến\s+bay|máy\s+bay", "CHUYẾN"),
    (r"triệu\s+người|người|dân", "DÂN"),
    (r"tỷ\s+đô|tỷ", "TỶ"),
    (r"triệu", "TRIỆU"),
    (r"tấn", "TẤN"),
    (r"lần", "LẦN"),
    (r"giờ", "GIỜ"),
    (r"phút", "PHÚT"),
    (r"ngày", "NGÀY"),
    (r"năm", "NĂM"),
    (r"độ", "°"),
]


def _norm_token(token: str) -> str:
    cleaned = unicodedata.normalize("NFC", token).casefold()
    return re.sub(r"^[^\w]+|[^\w]+$", "", cleaned, flags=re.UNICODE)


_VN_LEADING_QUANTIFIERS = frozenset({"vạn", "nghìn", "ngàn", "triệu", "tỷ"})


def _trim_dangling_edges(words: list[str]) -> list[str]:
    trimmed = list(words)
    while len(trimmed) > 2 and (
        _norm_token(trimmed[0]) in VN_DANGLING_WORDS
        or _norm_token(trimmed[0]) in _VN_LEADING_QUANTIFIERS
        or not any(ch.isalnum() for ch in trimmed[0])
    ):
        if _norm_token(trimmed[0]) == "vì" and len(trimmed) >= 2 and _norm_token(trimmed[1]) == "sao":
            break
        if _norm_token(trimmed[0]) in {"một", "không"} and len(trimmed) >= 2 and any(ch.isdigit() for ch in trimmed[1]):
            break
        trimmed.pop(0)
    while len(trimmed) >= 3 and (not any(ch.isalnum() for ch in trimmed[-1]) or _norm_token(trimmed[-1]) in VN_DANGLING_WORDS):
        if _norm_token(trimmed[-1]) == "năm" and any(
            any(c.isdigit() for c in w) or _norm_token(w) in _VN_DIGIT_WORDS
            for w in trimmed[max(0, len(trimmed) - 3):-1]
        ):
            break
        trimmed.pop()
    return trimmed


_VN_NUM_CHAIN = frozenset(_VN_DIGIT_WORDS) | {
    "mươi", "chục", "trăm", "nghìn", "ngàn", "triệu", "tỷ", "vạn",
    "phần", "phẩy", "rưỡi", "mốt", "tư", "lăm",
}
_VN_UNIT_WORDS = frozenset({
    "kilômét", "ki-lô-mét", "km", "mét", "m", "hải", "lý", "năm", "giờ", "ngày", "tháng", "tấn",
})
_VN_MEASURE_ADJS = frozenset({"dài", "rộng", "cao", "sâu", "nặng", "cách"})


def _compact_words_clean(words: list[str], max_words: int, max_chars: int) -> list[str]:
    out: list[str] = []
    word_count = 0
    cut_idx = len(words)
    for idx_w, word in enumerate(words):
        is_word = any(ch.isalnum() for ch in word)
        if is_word and word_count >= max_words:
            cut_idx = idx_w
            break
        joined = " ".join(out + [word])
        if out and len(joined) > max_chars:
            cut_idx = idx_w
            break
        out.append(word)
        if is_word:
            word_count += 1
    if cut_idx < len(words) and out:
        next_tok = _norm_token(words[cut_idx])
        num_next = next_tok in (_VN_NUM_CHAIN | _VN_COMPOUND_CONT | _VN_UNIT_WORDS)
        popped_num = False
        while out and _norm_token(out[-1]) in _VN_NUM_CHAIN:
            last_tok = _norm_token(out[-1])
            if last_tok == "trăm" and len(out) >= 2 and _norm_token(out[-2]) == "phần":
                break
            if not num_next and not (len(out) >= 2 and _norm_token(out[-2]) in _VN_NUM_CHAIN):
                break
            out.pop()
            popped_num = True
        if popped_num and not out:
            tail_idx = cut_idx
            while tail_idx < len(words) and _norm_token(words[tail_idx]) in (_VN_NUM_CHAIN | _VN_UNIT_WORDS):
                tail_idx += 1
            tail = _trim_dangling_edges(words[tail_idx:])
            return _compact_words_clean(tail, max_words, max_chars) if tail else []
        if popped_num and len(out) >= 3 and _norm_token(out[-1]) in _VN_MEASURE_ADJS:
            out.pop()
        while len(out) >= 3 and _norm_token(out[-1]) in _VN_COMPOUND_OPENERS:
            if _norm_token(out[-1]) == "trăm" and _norm_token(out[-2]) == "phần":
                break
            out.pop()
    return _trim_dangling_edges(out)


def compact_phrase(text: str, max_words: int = 5, max_chars: int = 30) -> str:
    """Condense narration or visual copy cleanly along natural syntactic boundaries."""
    cleaned = re.sub(r"[\[\]\(\)→]+", " ", str(text or "")).replace("–", " – ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .,:;!?-–—")
    if not cleaned:
        return ""
    first_clause = re.split(r"[:;!?]|(?<!\d)\.(?!\d)|,\s+", cleaned, maxsplit=1)[0].strip(" ,-–—")
    candidate = first_clause if len(first_clause.split()) >= 2 else cleaned
    words = _trim_dangling_edges(candidate.split())
    if not words:
        return ""
    out = _compact_words_clean(words, max_words, max_chars)
    result = " ".join(out) if out else (candidate[:max_chars].strip() if len(words) == 1 else "")
    return result.strip(" .,:;-–—")


_VN_COMPOUND_CONT = frozenset({
    "mươi", "chục", "trăm", "nghìn", "ngàn", "triệu", "tỷ", "vạn",
    "phần", "ki-lô-mét", "kilômét", "km", "hải", "lý", "mét", "rưỡi", "mốt", "tư", "lăm",
})
_VN_COMPOUND_OPENERS = frozenset({
    "vũ", "quỹ", "cô", "thương", "đường", "hành", "châu", "đại",
    "bình", "thái", "nam", "bắc", "đông", "tây", "mươi", "chục", "phần", "trăm", "nghìn", "ngàn", "triệu", "tỷ",
})


def _rebalance_chunks(segments: list[str], max_words: int, max_chars: int) -> list[str]:
    """Rebalance adjacent chunks so numbers/units stay intact and none end on dangling words."""
    out = list(segments)
    idx = 0
    steps = 0
    max_steps = len(out) * 8 + 16
    while idx < len(out) - 1 and steps < max_steps:
        steps += 1
        cur_words = out[idx].split()
        nxt_words = out[idx + 1].split()
        if len(cur_words) >= 5 and cur_words and nxt_words:
            last_tok = _norm_token(cur_words[-1])
            first_nxt = _norm_token(nxt_words[0])
            cur_last_punct = cur_words[-1][-1] if cur_words[-1] and not cur_words[-1][-1].isalnum() else ""
            is_proper_pair = (
                (last_tok == "châu" and nxt_words[0][:1].isupper())
                or (cur_words[-1][:1].isupper() and nxt_words[0][:1].isupper())
            )
            is_compound_break = is_proper_pair or (
                (last_tok in _VN_DIGIT_WORDS or last_tok in _VN_COMPOUND_CONT or any(c.isdigit() for c in last_tok))
                and (first_nxt in _VN_COMPOUND_CONT or first_nxt in _VN_DIGIT_WORDS)
            )
            if not cur_last_punct and (last_tok in VN_DANGLING_WORDS or is_compound_break):
                moved = [cur_words[-1]] + nxt_words
                if len(moved) <= max_words + 2 and len(" ".join(moved)) <= max_chars + 12:
                    out[idx] = " ".join(cur_words[:-1])
                    out[idx + 1] = " ".join(moved)
                    idx = max(0, idx - 1)
                    continue
        if (len(nxt_words) <= 3 or len(cur_words) <= 3) and (
            len(cur_words) + len(nxt_words) <= max_words + 2
            and len(out[idx]) + 1 + len(out[idx + 1]) <= max_chars + 12
        ):
            out[idx] = f"{out[idx]} {out[idx + 1]}"
            out.pop(idx + 1)
            continue
        if len(nxt_words) <= 3 and len(cur_words) >= 6:
            need = min(2, 4 - len(nxt_words))
            candidate_nxt = cur_words[-need:] + nxt_words
            if len(cur_words) - need >= 4 and len(candidate_nxt) <= max_words + 2 and len(" ".join(candidate_nxt)) <= max_chars + 12:
                out[idx] = " ".join(cur_words[:-need])
                out[idx + 1] = " ".join(candidate_nxt)
                idx = max(0, idx - 1)
                continue
        idx += 1
    return [seg.strip() for seg in out if seg.strip()]


def split_caption_clauses(text: str, max_words: int = 11, max_chars: int = 50) -> list[str]:
    """Break long narration into balanced, syntactically intact Vietnamese caption beats."""
    cleaned = re.sub(r"\s+", " ", str(text or "")).strip()
    if not cleaned:
        return []
    raw_clauses = [
        part.strip()
        for part in re.split(r"(?<=[.!?;:])\s+|,\s+", cleaned)
        if part.strip()
    ]
    segments: list[str] = []
    for clause in raw_clauses or [cleaned]:
        words = clause.split()
        if len(words) <= max_words and len(clause) <= max_chars:
            segments.append(clause)
            continue
        est_chunks = max(
            2,
            math.ceil(len(words) / max_words),
            math.ceil(len(clause) / max_chars),
        )
        per_chunk = max(4, math.ceil(len(words) / est_chunks))
        buf: list[str] = []
        for word in words:
            candidate = " ".join(buf + [word])
            if buf and (len(buf) + 1 > per_chunk or len(candidate) > max_chars):
                segments.append(" ".join(buf))
                buf = [word]
            else:
                buf.append(word)
        if buf:
            segments.append(" ".join(buf))
    rebalanced = _rebalance_chunks(segments, max_words=max_words, max_chars=max_chars)
    return rebalanced or [cleaned]


def _parse_vn_number_tokens(tokens: list[str]) -> tuple[int, bool] | None:
    """Parse spoken Vietnamese integer phrases like 'ba nghìn hai trăm' or 'hàng vạn'."""
    if not tokens:
        return None
    if tokens == ["hàng", "vạn"] or tokens == ["vạn"]:
        return 10000, True
    if tokens == ["hàng", "nghìn"] or tokens == ["hàng", "ngàn"]:
        return 1000, True
    if tokens == ["hàng", "trăm"]:
        return 100, True
    if tokens == ["hàng", "triệu"]:
        return 1_000_000, True

    total = 0
    group = 0
    current = 0
    matched = 0
    idx = 0
    is_approx = False
    while idx < len(tokens):
        tok = tokens[idx]
        if tok == "hàng" and idx + 1 < len(tokens):
            nxt = tokens[idx + 1]
            if nxt in {"vạn", "nghìn", "ngàn", "trăm", "triệu"}:
                is_approx = True
                idx += 1
                continue
        if tok in _VN_DIGIT_WORDS:
            val = _VN_DIGIT_WORDS[tok]
            if tok == "mười":
                current = (current if current else 0) + 10
            elif current >= 10 and current % 10 == 0:
                current += val
            else:
                current = val
            matched += 1
        elif tok == "mươi":
            current = (current if current else 1) * 10
            matched += 1
        elif tok == "chục":
            current = (current if current else 1) * 10
            matched += 1
        elif tok == "trăm":
            group += (current if current else 1) * 100
            current = 0
            matched += 1
        elif tok in {"nghìn", "ngàn"}:
            group += current
            total += (group if group else 1) * 1000
            group = 0
            current = 0
            matched += 1
        elif tok == "vạn":
            group += current
            total += (group if group else 1) * 10000
            group = 0
            current = 0
            matched += 1
        elif tok == "triệu":
            group += current
            total += (group if group else 1) * 1_000_000
            group = 0
            current = 0
            matched += 1
        elif tok == "tỷ":
            group += current
            total += (group if group else 1) * 1_000_000_000
            group = 0
            current = 0
            matched += 1
        else:
            break
        idx += 1
    if not matched:
        return None
    value = total + group + current
    return (value, is_approx) if value > 0 else None


def _format_vi_int(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def extract_vietnamese_stat(text: str) -> str:
    """Extract an explicit Arabic or spoken Vietnamese quantitative stat, or return empty string."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    unit_pat = r"(?:%|°[CF]?|km2|km²|km/h|km|m|triệu km2|triệu|tỷ|nghìn|ngàn|vạn|lần|giờ|phút|ngày|năm|tấn|tàu)"
    for arabic in re.finditer(
        rf"[−-]?\d+(?:[.,]\d+)?\s*{unit_pat}?",
        raw,
        re.I,
    ):
        tok = arabic.group(0)
        if not any(ch.isdigit() for ch in tok):
            continue
        norm_tok = re.sub(r"\s+", " ", tok).strip()
        has_unit = bool(re.search(rf"{unit_pat}\s*$", norm_tok, re.I))
        num_only_m = re.fullmatch(r"[−-]?\d+", norm_tok)
        if not has_unit and num_only_m:
            val_int = int(norm_tok.replace("−", "-"))
            prefix = raw[:arabic.start()]
            if 1800 <= val_int <= 2099 and (
                re.search(r"(?:\bnăm|\btháng|\bvào|\btừ|\bđến|\byear|\bin|PNAS|ABS)\s+$", prefix, re.I)
                or val_int >= 1900
            ):
                continue
        return norm_tok.upper()

    norm_text = unicodedata.normalize("NFC", raw).casefold()
    num_word_alt = (
        r"(?:hàng|không|linh|lẻ|một|mốt|hai|ba|bốn|tư|năm|lăm|nhăm|sáu|bảy|bẩy|tám|chín|"
        r"mười|mươi|chục|trăm|nghìn|ngàn|vạn|triệu|tỷ)"
    )
    unit_alt = "|".join(pat for pat, _ in _VN_UNIT_MAP)
    pattern = re.compile(
        rf"\b((?:{num_word_alt}(?:\s+{num_word_alt}){{0,7}}))\s+({unit_alt})\b",
        re.I,
    )
    best = ""
    for match in pattern.finditer(norm_text):
        num_tokens = [tok for tok in match.group(1).split() if tok]
        parsed = _parse_vn_number_tokens(num_tokens)
        if not parsed:
            continue
        val, is_approx = parsed
        unit_raw = match.group(2).strip()
        unit_label = ""
        for pat, label in _VN_UNIT_MAP:
            if re.fullmatch(pat, unit_raw, re.I):
                unit_label = label
                break
        # Filter vague single-unit articles ("một lần", "một ngày") while preserving genuine quantities ("3 giờ", "2 ngày").
        if not is_approx and val == 1 and unit_label not in {"%", "KM²", "KM", "HẢI LÝ", "M", "TRIỆU", "TỶ", "TRIỆU TẤN", "°"}:
            continue
        formatted = f"{_format_vi_int(val)}{'+' if is_approx else ''}"
        best = f"{formatted}{unit_label}" if unit_label == "%" else f"{formatted} {unit_label}".strip()
        if unit_label == "%":
            return best
    return best


def extract_key_phrases(text: str, *, max_phrases: int = 4, max_words: int = 4, max_chars: int = 24) -> list[str]:
    """Extract clean, standalone 2-4 word editorial key phrases across narration clauses."""
    raw = re.sub(r"\s+", " ", str(text or "")).strip()
    if not raw:
        return []
    clauses = [part.strip(" .,:;!?-–—") for part in re.split(r"[!?;:]+|(?<!\d)\.+(?!\d)|,\s+", raw) if part.strip()]
    results: list[str] = []
    seen: set[str] = set()
    for clause in clauses:
        words = [w for w in clause.split() if any(ch.isalnum() for ch in w)]
        cleaned_words = _trim_dangling_edges(words)
        if len(cleaned_words) < 2:
            continue
        # Sample clean front anchor and intact prepositional sub-clauses without pre-slicing so cut_idx guards can inspect the next word.
        windows = [cleaned_words]
        _clause_starts = {"tại", "ở", "trên", "dưới", "giữa", "nhưng", "về", "là", "với", "quanh", "qua", "của", "từ"}
        for b_idx in range(len(cleaned_words) - 2, 0, -1):
            if _norm_token(cleaned_words[b_idx]) in _clause_starts:
                sub = _trim_dangling_edges(cleaned_words[b_idx + 1:])
                if 2 <= len(sub) <= max_words + 4:
                    windows.append(sub)
                    break
        for win in windows:
            if len(win) < 2:
                continue
            phrase = compact_phrase(" ".join(win), max_words=max_words, max_chars=max_chars)
            phrase = re.sub(
                r"\s+(?:đi\s+qua\s+)?(?:mỗi|hàng)\s+(?:năm|ngày|tháng)$",
                "",
                phrase,
                flags=re.I,
            ).strip(" .,:;!?-–—")
            phrase = compact_phrase(phrase, max_words=max_words, max_chars=max_chars)
            low = phrase.casefold()
            if not phrase or len(phrase.split()) < 2 or low in VN_WEAK_ADVERBIALS:
                continue
            last_norm = _norm_token(phrase.split()[-1])
            if last_norm in VN_DANGLING_WORDS:
                continue
            if low not in seen:
                seen.add(low)
                results.append(phrase)
                if len(results) >= max_phrases:
                    return results
    return results
