"""Reference pop-ups: data contract, validation, timing, events.

A pop-up is a reference image shown inside a shot while the
speaker names a real place/thing/object: the card zooms in, the
speaker points at it, a pop SFX marks its appearance. Decisions
come from two sources:

- Gemini (enrichment): line-keyed judgments, photo-oriented.
- The deterministic place pass (:func:`deterministic_place_decisions`):
  every LOCATION in the script registry whose name the speaker
  says gets a decision. It owns its lines: a Gemini decision on
  the same line is dropped in favour of the registry-grounded
  one, so coverage never depends on Gemini's judgment alone.

A real place gets a crawled photo through the relevance gate
(never a wrong photo). A fictional/mythological place is
crawled the SAME way -- film stills and photos found by
crawling, through the same strict gate, with film/still-
oriented query variants -- never an illustrated card and
never a substitute: when nothing passes the gate the card
drops with a recorded reason, never a pointing gesture at
an empty frame.
"""

from __future__ import annotations

import math

POPUP_TARGET_MARKER = "REFERENCE_POPUP"

# Dwell: a crawl photo card must stay on screen long enough for
# a viewer to recognize and understand the photo, synced to the
# spoken line -- never too early or too late. STANDING CRITERIA
# 2026-11-17 15:46 (Mai), SUPERSEDING the CYCLE_05 rule
# (rest-of-line, 5.0 s floor, 8.0 s cap): the dwell is
# COMPLEXITY-AWARE in [CRAWL_DWELL_MIN_S, CRAWL_DWELL_MAX_S] =
# [2.0, 4.0] s, never past the shot end. A simple image (a lone
# mountain silhouette, a flat map) needs ~2 s; a busy image (a
# crowded street, dense detail) earns up to 4 s. Complexity is
# measured from the fetched image itself
# (:func:`image_complexity`); when it cannot be measured the
# dwell defaults to the middle of the range (3.0 s).
# NAMING (resolved 2026-11-17 14:52, narrowed 15:46): this is
# the CRAWL-CARD rule ONLY. Meme reaction inserts use the
# separate 0.5-1.5s window in meme_crawl_policy
# (MEME_WINDOW_MIN_S / MEME_WINDOW_MAX_S) -- the two window
# rules must never be confused, so they carry distinct names in
# distinct modules. POPUP_MIN_S / POPUP_MAX_S below are kept as
# backward-compatible aliases for existing importers.
CRAWL_DWELL_MIN_S = 2.0
CRAWL_DWELL_MAX_S = 4.0
POPUP_MIN_S = CRAWL_DWELL_MIN_S
POPUP_MAX_S = CRAWL_DWELL_MAX_S
# Default complexity when the image cannot be measured: the
# middle of the dwell range (3.0 s).
CRAWL_DWELL_DEFAULT_COMPLEXITY = 0.5
# Gradient scale for image_complexity: the mean per-pixel
# gradient (0..1) at which complexity saturates. Calibrated
# 2026-11-17 on the live reference cache: flat colour 0.000,
# real photos 0.011-0.041, white noise 0.089 -- so 0.08 maps
# typical photos to the middle of the range and reserves the
# top of the range for genuinely busy images.
_COMPLEXITY_GRADIENT_SCALE = 0.08
POPUP_ZOOM_IN_S = 0.35
POPUP_ZOOM_OUT_S = 0.30
POPUP_MIN_SCALE = 0.6


def _normalize(text: str) -> str:
    return " ".join((text or "").split()).casefold()


def deterministic_place_decisions(locations, shots, existing=None):
    """Registry-grounded pop-up decisions for named places.

    For every LOCATION whose name appears in a spoken line's text,
    emit one decision ``{line_index, trigger, query, caption,
    source: "deterministic", location_id}``. ``shots`` are the
    planned shots (``line_index`` + ``text``); a line's text is
    the join of its shots' texts. Decisions whose (line_index,
    trigger) already exists in ``existing`` are skipped. The
    caller merges these BEFORE Gemini decisions and drops
    Gemini decisions sharing a line (the registry owns the
    line). Every decision -- fictional places included -- goes
    through the same crawl path in :func:`resolve_shot_popups`;
    no fictional marking is emitted or consulted here.
    """
    seen = set()
    for popup in existing or []:
        if isinstance(popup, dict):
            seen.add((popup.get("line_index"),
                      _normalize(str(popup.get("trigger") or ""))))
    line_text: dict[int, str] = {}
    for shot in shots or []:
        idx = (shot or {}).get("line_index")
        if not isinstance(idx, int) or isinstance(idx, bool):
            continue
        piece = _normalize(str(shot.get("text") or ""))
        line_text[idx] = (line_text.get(idx, "") + " " + piece).strip()
    decisions = []
    for loc in locations or []:
        if not isinstance(loc, dict):
            continue
        name = str(loc.get("name") or "").strip()
        if len(name) < 2:
            continue
        # Spoken forms, canonical name first: the trigger is the
        # form the speaker actually says, so the ground-truth
        # filter passes; the caption/query keep the canonical
        # name. One decision per (location, line).
        forms = [name]
        aliases = loc.get("aliases")
        if isinstance(aliases, list):
            forms.extend(str(a).strip() for a in aliases)
        elif isinstance(aliases, str):
            forms.extend(a.strip() for a in aliases.split(";"))
        norm_forms = [(_normalize(f), f) for f in forms if len(f) >= 2]
        loc_type = str(loc.get("type") or "").strip()
        query = name if not loc_type or loc_type.upper() == "NONE" \
            else f"{name} {loc_type}"
        emitted_lines = set()
        for line_idx in sorted(line_text):
            if line_idx in emitted_lines:
                continue
            matched = None
            for norm_form, form in norm_forms:
                if norm_form and norm_form in line_text[line_idx] \
                        and (line_idx, norm_form) not in seen:
                    matched = (norm_form, form)
                    break
            if matched is None:
                continue
            emitted_lines.add(line_idx)
            seen.add((line_idx, matched[0]))
            decisions.append({
                "line_index": line_idx,
                "trigger": matched[1],
                "query": query,
                "caption": name,
                "source": "deterministic",
                "location_id": loc.get("id"),
            })
    return decisions


def _match_location(popup, locations):
    """The registry location a decision names: by ``location_id``,
    else by exact name equality with the trigger. Returns None
    when nothing matches (Gemini decisions for unnamed things)."""
    if not locations:
        return None
    loc_id = popup.get("location_id")
    for loc in locations:
        if isinstance(loc, dict) and loc_id is not None \
                and loc.get("id") == loc_id:
            return loc
    trigger = _normalize(str(popup.get("trigger") or ""))
    if trigger:
        for loc in locations:
            if isinstance(loc, dict) and _normalize(
                    str(loc.get("name") or "")) == trigger:
                return loc
    return None


def popup_query_variants(decision, location=None):
    """Ordered crawl queries AFTER the primary query for one
    pop-up decision.

    ``fetch_reference`` tries the decision's primary ``query``
    first, then these variants in order, all through the same
    strict relevance gate (gated on the primary query +
    trigger, never on a variant's own text):

    1. the registry location's canonical name (bare, without
       the type suffix the primary query carries);
    2. an English name, when the decision/location data
       supplies one (``english_name``) -- never translated or
       invented here; no current producer supplies it;
    3. the location's aliases (spoken forms), in order;
    4. film/still-oriented forms: ``"{name} film still"`` and
       ``"{name} movie scene"`` -- the last resort, so a
       fictional place can still find a film still or photo.

    Duplicates (normalized) and empties are dropped; the
    primary query itself is excluded (the fetcher tries it
    first). ``location`` may be None (a Gemini decision with
    no registry match): variants then come from the decision's
    own ``caption``/``english_name`` only.
    """
    loc = location if isinstance(location, dict) else {}
    dec = decision if isinstance(decision, dict) else {}
    primary = _normalize(str(dec.get("query") or ""))
    name = str(loc.get("name") or dec.get("caption") or "").strip()
    ordered = []
    if name:
        ordered.append(name)
    english = str(loc.get("english_name")
                  or dec.get("english_name") or "").strip()
    if english:
        ordered.append(english)
    aliases = loc.get("aliases")
    if isinstance(aliases, list):
        ordered.extend(str(a).strip() for a in aliases)
    elif isinstance(aliases, str):
        ordered.extend(a.strip() for a in aliases.split(";"))
    if name:
        ordered.append(f"{name} film still")
        ordered.append(f"{name} movie scene")
    variants = []
    seen = {primary}
    for candidate in ordered:
        norm = _normalize(candidate)
        if not norm or norm in seen:
            continue
        seen.add(norm)
        variants.append(candidate)
    return variants


def validate_reference_popups(popups, shots):
    """Ground-truth filter for pop-up records.

    ``shots`` is the rendered shot list (dicts with ``text``).
    Returns ``(valid, dropped)``; each dropped entry carries its
    record plus a ``reason``. At most one pop-up per shot: the
    first valid record wins, later ones drop as duplicates.
    """
    valid = []
    dropped = []
    seen_shots = set()
    for popup in popups or []:
        if not isinstance(popup, dict):
            dropped.append({"record": popup, "reason": "not_a_record"})
            continue
        idx = popup.get("shot_index")
        query = (popup.get("query") or "").strip()
        trigger = (popup.get("trigger") or "").strip()
        if not isinstance(idx, int) or isinstance(idx, bool) \
                or idx < 0 or idx >= len(shots):
            dropped.append({"record": popup, "reason": "bad_shot_index"})
            continue
        if not query:
            dropped.append({"record": popup, "reason": "empty_query"})
            continue
        if not trigger:
            dropped.append({"record": popup, "reason": "empty_trigger"})
            continue
        shot_text = _normalize(str(shots[idx].get("text") or ""))
        line_idx = popup.get("line_index")
        if isinstance(line_idx, int) and not isinstance(line_idx, bool):
            # The trigger must be spoken in the record's LINE,
            # not necessarily in this one segment: the planner
            # splits lines mid-phrase, so a trigger can span a
            # segment boundary ("...Vịnh Hạ" / "Long...") and
            # match no single segment (job req_e8bfb7fea8e7).
            # Joining the line's segment texts in shot order
            # matches the deterministic pass's join.
            pieces = [_normalize(str(s.get("text") or ""))
                      for s in shots if s.get("line_index") == line_idx]
            if pieces:
                shot_text = " ".join(pieces)
        if _normalize(trigger) not in shot_text:
            dropped.append({"record": popup,
                            "reason": "trigger_not_in_line"})
            continue
        if idx in seen_shots:
            dropped.append({"record": popup,
                            "reason": "duplicate_shot"})
            continue
        seen_shots.add(idx)
        valid.append(popup)
    return valid, dropped


def resolve_shot_popups(gemini_popups, shots, *, fetch_fn, cache_dir,
                         locations=None, popup_specs=None):
    """Line-keyed decisions -> shot-keyed records with images.

    ``gemini_popups`` carries 1-based ``line_index`` values (the
    enrichment ground-truth filter's contract) -- despite the
    name, the list may mix Gemini and deterministic decisions.
    Each decision maps to the FIRST planned shot carrying that
    line whose text contains the trigger (a line can span several
    segment shots; the card belongs to the segment where the
    speaker says the words). When the trigger SPANS a segment
    boundary ("...Vịnh Hạ" / "Long...") no single segment
    contains it: the fallback matches the trigger against the
    line's joined segment texts (the same join the deterministic
    pass uses) and maps to the segment where the trigger starts,
    with the pop-up window computed from the trigger prefix
    present in that segment. The candidates pass through
    :func:`validate_reference_popups` (at most one card per shot),
    then the window check, then image acquisition -- in that
    order, so a doomed decision never touches the network. After
    acquisition the window is recomputed with the fetched
    image's measured complexity (the start is unchanged; only
    the dwell moves), unless a script-explicit duration
    overrides it for that card only.
    Returns ``(records, dropped)``; each record carries
    ``shot_index``, ``image_path``/``image_file`` (same absolute
    path -- the renderer reads one, the POINT synthesis the other),
    the image provenance (license/author/page_url/provider/title/
    sha256) and the shot-local ``window`` the pop SFX reuses.

    ``fetch_fn`` contract: ``fetch_fn(query, cache_dir, trigger=,
    query_variants=, forbidden=)`` -- ``forbidden`` carries the
    matched location's raw FORBIDDEN bullets; the fetcher vetoes
    banned subjects (see :mod:`constraint_specs`).

    ``popup_specs`` maps directive shot ids to CONSTRAINT-bullet
    specs (see :func:`constraint_specs.popup_spec`). A spec
    enriches the decision mapped to its shot: an explicit
    ``query`` replaces the derived query (its ``query_zh`` joins
    the variants), an explicit ``caption`` replaces the card
    caption (flagged ``caption_explicit``), and an explicit
    ``duration_s`` overrides the dwell rule FOR THAT CARD ONLY
    (flagged ``duration_source: "script"``, still clipped to the
    shot end). A ``no_popup`` / ``reference_only`` spec drops the
    decision before any window or network work (reasons
    ``shot_no_popup`` / ``reference_only``). Specs never CREATE
    decisions: a spec for a shot no decision maps to is inert.

    Image acquisition is CRAWL-ONLY: every decision -- real and
    fictional places alike -- goes through ``fetch_fn`` with the
    primary query plus the variants from
    :func:`popup_query_variants` (name, aliases, film/still
    forms), all through the fetcher's strict relevance gate. A
    ``fictional`` flag on a decision is ignored metadata: no
    pop-up flow path may illustrate. A decision whose crawl
    finds nothing drops with ``crawl_no_image`` -- never a
    substitute image, never a failed job.
    """
    from pathlib import Path

    dropped = []
    candidates = []
    # Shot index -> trigger text the pop-up window is computed
    # from: the full trigger normally, the in-segment prefix
    # when the trigger spans a segment boundary (see below).
    window_trigger_by_shot: dict[int, str] = {}
    for popup in gemini_popups or []:
        if not isinstance(popup, dict):
            dropped.append({"record": popup, "reason": "not_a_record"})
            continue
        line_idx = popup.get("line_index")
        trigger = (popup.get("trigger") or "").strip()
        query = (popup.get("query") or "").strip()
        if not isinstance(line_idx, int) or isinstance(line_idx, bool) \
                or line_idx < 1:
            dropped.append({"record": popup,
                            "reason": "bad_line_index"})
            continue
        if not query:
            dropped.append({"record": popup, "reason": "empty_query"})
            continue
        if not trigger:
            dropped.append({"record": popup, "reason": "empty_trigger"})
            continue
        line_shots = [i for i, s in enumerate(shots)
                      if s.get("line_index") == line_idx]
        if not line_shots:
            dropped.append({"record": popup,
                            "reason": "line_has_no_shots"})
            continue
        norm_trigger = _normalize(trigger)
        shot_idx = None
        window_trigger = trigger
        for i in line_shots:
            if norm_trigger in _normalize(str(shots[i].get("text") or "")):
                shot_idx = i
                break
        if shot_idx is None:
            # Segment-boundary fallback: the planner splits a
            # line into segment shots mid-phrase, so a trigger
            # can span two segments and match neither alone
            # (job req_e8bfb7fea8e7: "Vịnh Hạ Long" split as
            # "...Vịnh Hạ" / "Long..."). Match the joined line
            # text; the card belongs to the segment where the
            # trigger STARTS, and the window uses the trigger
            # prefix present in that segment (the speaker starts
            # the name there).
            pieces = [_normalize(str(shots[i].get("text") or ""))
                      for i in line_shots]
            joined = " ".join(pieces)
            at = joined.find(norm_trigger)
            if at >= 0:
                pos = 0
                for k, piece in enumerate(pieces):
                    if pos <= at < pos + len(piece):
                        shot_idx = line_shots[k]
                        seg_end = pos + len(piece)
                        window_trigger = joined[
                            at:min(at + len(norm_trigger), seg_end)]
                        break
                    pos += len(piece) + 1
        if shot_idx is None:
            dropped.append({"record": popup,
                            "reason": "trigger_not_in_line"})
            continue
        candidates.append(dict(popup, shot_index=shot_idx))
        window_trigger_by_shot[shot_idx] = window_trigger
    valid, val_dropped = validate_reference_popups(candidates, shots)
    dropped = dropped + val_dropped
    specs = popup_specs if isinstance(popup_specs, dict) else {}
    records = []
    for popup in valid:
        shot = shots[popup["shot_index"]]
        spec = specs.get(shot.get("directive_shot_id"))
        if not isinstance(spec, dict):
            spec = None
        if spec is not None and spec.get("reference_only"):
            dropped.append({"record": popup,
                            "reason": "reference_only"})
            continue
        if spec is not None and spec.get("no_popup"):
            dropped.append({"record": popup,
                            "reason": "shot_no_popup"})
            continue
        window = popup_window(
            str(shot.get("text") or ""),
            float(shot.get("voice_duration",
                           shot.get("duration", 0.0))),
            str(window_trigger_by_shot.get(
                popup["shot_index"], popup.get("trigger") or "")),
            float(shot.get("duration", 0.0)))
        if window is None:
            dropped.append({"record": popup, "reason": "no_window"})
            continue
        location = _match_location(popup, locations)
        variants = popup_query_variants(popup, location)
        effective_query = str(popup.get("query"))
        if spec is not None and spec.get("query"):
            effective_query = str(spec["query"])
        if spec is not None and spec.get("query_zh"):
            variants = list(variants) + [str(spec["query_zh"])]
        forbidden = None
        if isinstance(location, dict):
            forbidden = location.get("forbidden")
        try:
            manifest = fetch_fn(effective_query, cache_dir,
                                trigger=str(popup.get("trigger")),
                                query_variants=variants,
                                forbidden=forbidden)
        except Exception:  # noqa: BLE001 - crawl must never fail a job
            manifest = None
        if not manifest or not manifest.get("file"):
            dropped.append({"record": popup,
                            "reason": "crawl_no_image"})
            continue
        image_path = str(Path(cache_dir) / manifest["file"])
        # Complexity-aware dwell, second pass: the provisional
        # window above (default complexity) gated the network
        # call; the fetched image now sets the real dwell. The
        # start recomputes identically (same text/trigger/voice
        # inputs) -- only the end moves. An unmeasurable image
        # keeps the provisional window.
        complexity = image_complexity(image_path)
        if complexity is not None:
            measured = popup_window(
                str(shot.get("text") or ""),
                float(shot.get("voice_duration",
                               shot.get("duration", 0.0))),
                str(window_trigger_by_shot.get(
                    popup["shot_index"], popup.get("trigger") or "")),
                float(shot.get("duration", 0.0)),
                complexity=complexity)
            if measured is not None:
                window = measured
        duration_source = None
        if spec is not None and spec.get("duration_s") is not None:
            # Script-explicit dwell for THIS card only: the start
            # still comes from the trigger offset; the end is the
            # explicit duration, clipped to the shot end like the
            # general rule (a card never spans a shot boundary).
            shot_dur = float(shot.get("duration", 0.0))
            end = min(window[0] + float(spec["duration_s"]), shot_dur)
            if end - window[0] < 0.2:
                dropped.append({"record": popup,
                                "reason": "no_window"})
                continue
            window = (window[0], end)
            duration_source = "script"
        record = dict(popup)
        record.update({
            "query": effective_query,
            "image_path": image_path,
            "image_file": image_path,
            "license": manifest.get("license"),
            "author": manifest.get("author"),
            "page_url": manifest.get("page_url"),
            "provider": manifest.get("provider"),
            "title": manifest.get("title"),
            "sha256": manifest.get("sha256"),
            "width": manifest.get("width"),
            "height": manifest.get("height"),
            "window": [round(window[0], 3), round(window[1], 3)],
        })
        if spec is not None and spec.get("caption"):
            record["caption"] = spec["caption"]
            record["caption_explicit"] = True
        if complexity is not None:
            record["complexity"] = round(complexity, 3)
        if duration_source is not None:
            record["duration_source"] = duration_source
        records.append(record)
    return records, dropped


def image_complexity(path, *, size: int = 128):
    """Visual complexity of an image file in [0.0, 1.0], or None.

    The mean per-pixel grayscale gradient on a thumbnail, scaled
    by ``_COMPLEXITY_GRADIENT_SCALE`` and clamped: flat images
    score ~0, typical photos ~0.5, dense/busy images approach 1.
    The metric is deliberately crude -- it only has to separate
    "glanceable" from "needs a longer look" for the dwell rule,
    and it is deterministic for a given file. Returns None when
    the file cannot be read or decoded (the caller falls back
    to the default dwell); never raises.
    """
    try:
        from PIL import Image
    except Exception:  # noqa: BLE001 - Pillow absent: no measurement
        return None
    try:
        im = Image.open(path)
        im = im.convert("L")
        im.thumbnail((size, size), Image.LANCZOS)
        px = list(im.getdata())
        w, h = im.size
        if w < 2 or h < 2 or not px:
            return None
        total = 0
        count = 0
        for y in range(h):
            row = y * w
            for x in range(w):
                v = px[row + x]
                if x + 1 < w:
                    total += abs(v - px[row + x + 1])
                    count += 1
                if y + 1 < h:
                    total += abs(v - px[row + w + x])
                    count += 1
        if count == 0:
            return None
        mean_gradient = total / count / 255.0
        return min(1.0, max(0.0,
                            mean_gradient / _COMPLEXITY_GRADIENT_SCALE))
    except Exception:  # noqa: BLE001 - unreadable file: no measurement
        return None


def popup_window(shot_text: str, voice_duration: float,
                 trigger: str, shot_duration: float,
                 complexity=None):
    """Shot-local [start, end] for a pop-up, or ``None``.

    The card appears when the speaker reaches the trigger words:
    the trigger's character offset in the line, scaled by the
    measured voice duration. The dwell is complexity-aware in
    ``[CRAWL_DWELL_MIN_S, CRAWL_DWELL_MAX_S]`` (2-4 s):
    ``complexity`` 0.0 earns the floor, 1.0 the cap, and None
    (unmeasured image) the middle of the range. The window is
    clipped to the shot end: a card never spans a shot
    boundary, and one card per shot (see
    :func:`validate_reference_popups`) means windows can never
    overlap -- the next card's start is always in a later shot.
    This is the CRAWL-CARD rule; meme overlays use the separate
    0.5-1.5s window in ``meme_crawl_policy``.
    """
    text = " ".join((shot_text or "").split())
    trig = " ".join((trigger or "").split())
    if not text or not trig:
        return None
    at = text.casefold().find(trig.casefold())
    if at < 0:
        return None
    voice = max(float(voice_duration), 0.0)
    shot_dur = float(shot_duration)
    start = voice * at / len(text)
    start = max(0.0, min(start, max(shot_dur - 0.1, 0.0)))
    if complexity is None:
        complexity = CRAWL_DWELL_DEFAULT_COMPLEXITY
    complexity = min(1.0, max(0.0, float(complexity)))
    dwell = (CRAWL_DWELL_MIN_S
             + complexity * (CRAWL_DWELL_MAX_S - CRAWL_DWELL_MIN_S))
    end = min(start + dwell, shot_dur)
    if end - start < 0.2:
        return None
    return (start, end)


def record_window(popup: dict, shot: dict):
    """Shot-local [start, end] for a pop-up record, or ``None``.

    The record's stored ``window`` wins: it was computed by
    :func:`resolve_shot_popups` with full line context,
    including the segment-boundary fallback (a trigger spanning
    two segments has no offset inside either segment's text
    alone). Recomputing from the shot text + trigger here
    dropped exactly those cards (job req_8841ed3637fd: the
    Vịnh Hạ Long card never rendered). When the record carries
    no usable window (hand-built records, older jobs), fall
    back to :func:`popup_window`.
    """
    win = popup.get("window")
    if isinstance(win, (list, tuple)) and len(win) == 2:
        try:
            start, end = float(win[0]), float(win[1])
        except (TypeError, ValueError):
            start = end = None
        if (start is not None and end is not None
                and 0.0 <= start < end):
            return (start, end)
    return popup_window(
        str(shot.get("text") or ""),
        float(shot.get("voice_duration", shot.get("duration", 0.0))),
        str(popup.get("trigger") or ""),
        float(shot.get("duration", 0.0)))


def _smoothstep(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def popup_scale_alpha(t: float, start: float, end: float):
    """(scale, alpha) of the pop-up card at shot-local time ``t``.

    Zoom-in over POPUP_ZOOM_IN_S (0.6 -> 1.0), hold, zoom-out
    over the last POPUP_ZOOM_OUT_S (1.0 -> 0.85) with a fade.
    Outside the window the card is invisible (alpha 0). Short
    windows shrink the phases proportionally.
    """
    if t < start or t >= end:
        return (POPUP_MIN_SCALE, 0.0)
    total = max(end - start, 0.01)
    zoom_in = min(POPUP_ZOOM_IN_S, total * 0.4)
    zoom_out = min(POPUP_ZOOM_OUT_S, total * 0.4)
    if t < start + zoom_in:
        u = _smoothstep((t - start) / zoom_in)
        return (POPUP_MIN_SCALE + (1.0 - POPUP_MIN_SCALE) * u,
                _smoothstep((t - start) / max(zoom_in * 0.6, 0.01)))
    if t >= end - zoom_out:
        u = _smoothstep((t - (end - zoom_out)) / zoom_out)
        return (1.0 - 0.15 * u, 1.0 - u)
    return (1.0, 1.0)


def resolve_speaker_ids(shots, characters):
    """Shot index -> speaker CHARACTER ID for POINT synthesis.

    Planned shots carry the speaker NAME; compiled events and the
    renderer group by character ID, so a name passed as actor_id
    resolves to nothing and the POINT event is silently skipped
    (pop-up defect 1: the character never pointed at the card).
    Map each shot's speaker through the package cast: a value
    that already is an identity_id (or id) is kept; a matching
    NAME maps to its id; a speaker with no cast entry is
    skipped, never invented.
    """
    by_name = {}
    by_id = set()
    for char in characters or []:
        if not isinstance(char, dict):
            continue
        cid = char.get("identity_id") or char.get("id")
        if cid:
            by_id.add(str(cid))
        name = char.get("name")
        if name and cid:
            by_name[str(name)] = str(cid)
    out = {}
    for i, shot in enumerate(shots or []):
        speaker = (shot or {}).get("speaker")
        if not speaker:
            continue
        speaker = str(speaker)
        if speaker in by_id:
            out[i] = speaker
        elif speaker in by_name:
            out[i] = by_name[speaker]
    return out


def popup_point_events(popups, shots, speaker_ids, shot_starts):
    """POINT events aiming the speaker at each pop-up card.

    ``speaker_ids`` maps shot index -> speaker character id;
    ``shot_starts`` maps shot index -> global start seconds.
    Only pop-ups with a crawled image (``image_file`` or
    ``image_path`` set -- the renderer reads ``image_path``) get
    an event. The event shape matches compile_actions' output
    contract; the renderer resolves POPUP_TARGET_MARKER.
    """
    events = []
    for popup in popups or []:
        _image = popup.get("image_file") or popup.get("image_path")
        if not _image:
            continue
        idx = popup.get("shot_index")
        if idx not in speaker_ids or idx not in shot_starts:
            continue
        shot = shots[idx]
        window = record_window(popup, shot)
        if window is None:
            continue
        start, end = window
        global_start = float(shot_starts[idx]) + start
        global_end = float(shot_starts[idx]) + end
        shot_id = shot.get("directive_shot_id") or "SH{:03d}".format(idx)
        scene_id = shot.get("scene_id") or ""
        # The action id MUST include the render shot index: one
        # directive shot can split into several segment shots
        # (e.g. SC08_SH03 segments 49/50, one card each), and two
        # POINT events sharing an id collide in the scheduler
        # ("duplicate interval id"). One record per render shot
        # is guaranteed by validation, so the index disambiguates.
        events.append({
            "action_id": "{}_S{:03d}_POPUP_POINT".format(shot_id, idx),
            "actor_id": speaker_ids[idx],
            "action_type": "POINT",
            "target_id": POPUP_TARGET_MARKER,
            "prop_id": None,
            "start_time": round(global_start, 3),
            "end_time": round(global_end, 3),
            "required_pose": {
                "primitive": "point_at",
                "params": {"hand": "r"},
                "completion": "point_at completion pose; POSE_HELD",
            },
            "contact_points": [{
                "joint": "hand_r",
                "target_kind": "reference_popup",
                "target_id": POPUP_TARGET_MARKER,
                "tolerance_px": 10.0,
            }],
            "animation_dependencies": [],
            "completion_state": {"state": "POSE_HELD", "details": {}},
            "shot_id": shot_id,
            "scene_number": shot.get("scene_number"),
            "directive_text": str(popup.get("trigger") or ""),
            "expression": shot.get("expression"),
            "time_source": "timeline",
            "source_script_hash": shot.get("source_script_hash"),
            "source_scene_id": scene_id,
            "source_shot_id": shot_id,
            "source_directive_id": "{}_POPUP_POINT".format(shot_id),
            "action_origin": "REFERENCE_POPUP",
            "inference_reason": (
                "reference pop-up for query {!r} (source: {})".format(
                    popup.get("query"), popup.get("source"))),
            "authorization_status": "AUTHORIZED",
            "semantic_action_type": "POINT",
            "destination_support": None,
            "source_support": None,
            "span_source": "popup_window",
            "notes": ["pop-up card aim: {}".format(_image)],
            "overflow": False,
            "source_line": shot.get("source_line"),
        })
    return events


def card_rect(frame_w: int, frame_h: int, speaker_cx: float,
              aspect: float, head_points=None, max_w: float = 620.0,
              max_h: float = 380.0):
    """Screen rect for the pop-up card.

    The card sits in the half of the frame opposite the speaker
    by default, vertically centered in the upper 62% (clear of
    the subtitle band), at most ``max_w`` by ``max_h`` pixels
    (620x380 by default), preserving the image aspect. When
    ``head_points`` (staged head centers, ``(x, y, radius)``) is
    given, the rect covering the FEWEST heads wins, chosen
    among four candidates: upper/lower anchor x left/right
    side. The lower anchor sits just above the subtitle band,
    so a card can dodge a row of heads even when both upper
    sides are blocked. Ties resolve in preference order: upper
    opposite-speaker side, upper same side, lower opposite
    side, lower same side -- so a clear upper opposite-speaker
    placement is exactly what the old two-candidate rule
    returned. A card must never hide a character's face; when
    every candidate covers a head the fewest-hits rect still
    wins (residual limit, documented in MEME_AND_CRAWL_POLICY).
    Returns ``(x0, y0, x1, y1)`` in frame pixels. Meme overlays
    reuse this with a smaller cap.
    """
    max_w, max_h = float(max_w), float(max_h)
    w = min(max_w, max_h * aspect)
    h = w / max(aspect, 0.01)
    if h > max_h:
        h = max_h
        w = h * aspect
    margin = 48.0
    upper_y0 = max(margin, 0.31 * frame_h - h / 2.0)
    upper_y0 = min(upper_y0, frame_h * 0.62 - h)
    lower_y0 = frame_h * 0.62 - h - 24.0
    anchors = [upper_y0]
    if lower_y0 > upper_y0 + 1.0 and lower_y0 + h <= frame_h * 0.62 + 1.0:
        anchors.append(lower_y0)

    def _rect(left_side, y0):
        x0 = margin if left_side else frame_w - margin - w
        return (round(x0), round(y0), round(x0 + w), round(y0 + h))

    def _head_hits(rect):
        if not head_points:
            return 0
        hits = 0
        for hx, hy, hr in head_points:
            if (rect[0] - hr <= hx <= rect[2] + hr
                    and rect[1] - hr <= hy <= rect[3] + hr):
                hits += 1
        return hits

    opposite_left = speaker_cx >= frame_w / 2.0
    sides = (opposite_left, not opposite_left)
    best = None
    best_hits = None
    for y0 in anchors:
        for left_side in sides:
            rect = _rect(left_side, y0)
            hits = _head_hits(rect)
            if best_hits is None or hits < best_hits:
                best, best_hits = rect, hits
    return best


def aim_point(rect, speaker_cx: float):
    """The point the speaker's hand aims at: the card edge
    nearest the speaker, at the card's vertical center."""
    x0, y0, x1, y1 = rect
    x = x0 if speaker_cx < (x0 + x1) / 2.0 else x1
    return (float(x), (y0 + y1) / 2.0)
