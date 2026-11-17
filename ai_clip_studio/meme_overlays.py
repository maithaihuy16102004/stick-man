"""Visual meme overlays: timed image/GIF overlays on the picture.

A meme overlay is a labeled meme image (static PNG/JPG or animated
GIF) that pops in over a shot at a humor beat, zooms with the same
envelope as a reference card, and never hides a face or the
subtitles. It is the VISUAL counterpart of the audio meme system:
the same format knobs govern both -- ``MEME_POLICY`` (NONE disables
all meme insertion) and ``MEME_MAX_PER_MINUTE`` (the density cap,
Mai's "not too many, not too few" rule). Placement decisions come
from a producer (script cues, Gemini enrichment, or a deterministic
humor pass); this module owns only the record contract, the
validation guards, and the frame loading. A decision that fails
validation drops with a recorded reason -- never a substitute
image, never a failed job.

Record contract (``package["meme_overlays"]``)::

    {shot_index, image_path, window: [start, end] (shot-local
     seconds), meme_id, label, provider, license, ...}

The renderer reads ``image_path`` + ``window``; everything else is
provenance for the QA report.

Standing policy (``meme_crawl_policy``, Mai 2026-11-17): meme
inserts are CONTEXT_AWARE, LOW density, selective -- the density
cap is a MAXIMUM, never a quota target; forbidden contexts veto;
no repeated templates within a job; windows honor 0.5-1.5s.
"""

from __future__ import annotations

from pathlib import Path

from .meme_crawl_policy import (
    allowed_beat_kind,
    forbidden_contexts_for,
    meme_text_relevant,
    meme_window_in_range,
)

#: Overlay size cap: smaller than a reference card (620x380), so a
#: meme reads as a reaction sticker, not a competing picture.
OVERLAY_MAX_W = 480.0
OVERLAY_MAX_H = 300.0

#: Pixel cap for a loaded overlay frame: the memekoo catalog holds
#: a 13668x8184 template (~447MB as RGBA) that would OOM the
#: renderer. Frames above the cap downscale (aspect preserved)
#: before use -- the overlay renders at most 480x300 on screen,
#: so nothing visible is lost.
MAX_OVERLAY_PIXELS = 4_000_000


def _downscale_to_cap(image):
    """Downscale ``image`` to MAX_OVERLAY_PIXELS, aspect preserved."""
    width, height = image.size
    pixels = width * height
    if pixels <= MAX_OVERLAY_PIXELS:
        return image
    scale = (MAX_OVERLAY_PIXELS / float(pixels)) ** 0.5
    from PIL import Image

    return image.resize((max(1, int(width * scale)),
                         max(1, int(height * scale))),
                        Image.LANCZOS)


def load_overlay_frames(image_path):
    """Frames of an overlay image as ``[(RGBA Image, seconds)]``.

    Static images yield one frame with an unbounded duration;
    animated GIFs yield one entry per frame with the GIF's own
    per-frame durations. Returns ``[]`` for a missing or
    unreadable file (the validator drops the record). GIF frames
    are read as full frames; GIFs that paint partial frames over
    a canvas may ghost -- meme GIFs in the catalogs are
    full-frame, and the probe pins the common case.
    """
    try:
        from PIL import Image

        path = Path(image_path)
        if not path.is_file():
            return []
        frames = []
        with Image.open(path) as img:
            count = getattr(img, "n_frames", 1)
            for i in range(count):
                img.seek(i)
                duration = float(img.info.get("duration", 100)) / 1000.0
                frames.append((_downscale_to_cap(
                    img.convert("RGBA").copy()),
                    max(duration, 0.02)))
        if len(frames) == 1:
            return [(frames[0][0], float("inf"))]
        return frames
    except Exception:  # noqa: BLE001 - unreadable image drops, never fails
        return []


def overlay_frame_at(frames, elapsed: float):
    """The frame showing at ``elapsed`` seconds into the window.

    Single-frame overlays always show their frame; GIFs loop
    their own durations. ``frames`` must be non-empty.
    """
    if len(frames) == 1:
        return frames[0][0]
    total = sum(d for _, d in frames)
    if total <= 0:
        return frames[0][0]
    t = elapsed % total
    acc = 0.0
    for image, duration in frames:
        acc += duration
        if t < acc:
            return image
    return frames[-1][0]


def density_cap(max_per_minute, total_duration_sec: float) -> int:
    """How many overlays a job of this length may carry, AT MOST.

    The cap is a MAXIMUM, never a quota target (standing policy:
    select only when a meme improves the scene; never insert to
    meet a quota). A job that earns zero memes carries zero.
    """
    try:
        rate = float(max_per_minute)
    except (TypeError, ValueError):
        rate = 2.0
    if rate <= 0:
        return 0
    return max(0, int(rate * float(total_duration_sec) / 60.0))


def _shot_cues(shot: dict) -> list:
    cues = shot.get("scene_cues")
    if cues is None:
        cues = shot.get("cues")
    if isinstance(cues, str):
        return [cues]
    if isinstance(cues, (list, tuple)):
        return [str(c) for c in cues]
    return []


def vetoed_shot_indices(shots, shot_directives, v1_characters):
    """Planned-shot indices where meme inserts are script-vetoed.

    Two veto sources, both from CONSTRAINT bullets interpreted by
    :mod:`constraint_specs`: (1) a shot whose own directive carries
    ``meme_veto`` (e.g. "No meme."), matched by
    ``directive_shot_id``; (2) a shot featuring a vetoed character
    (``meme_veto`` on the declared character, e.g. "No meme
    distortion"), matched by the shot's ``speaker`` / ``visible``
    display names. A character veto blocks the WHOLE shot: the
    validator cannot judge whether a meme is "about" a character,
    and a respectful portrayal must not be distorted by a meme
    insert sharing its frame.
    """
    vetoed_directives = {
        d.get("shot_id") for d in (shot_directives or [])
        if isinstance(d, dict) and d.get("meme_veto") and d.get("shot_id")}
    vetoed_names = {
        c.get("name") for c in (v1_characters or [])
        if isinstance(c, dict) and c.get("meme_veto") and c.get("name")}
    vetoed = set()
    for index, shot in enumerate(shots or []):
        if not isinstance(shot, dict):
            continue
        if shot.get("directive_shot_id") in vetoed_directives:
            vetoed.add(index)
            continue
        if not vetoed_names:
            continue
        featured = set()
        speaker = shot.get("speaker")
        if isinstance(speaker, str) and speaker:
            featured.add(speaker)
        visible = shot.get("visible")
        if isinstance(visible, list):
            featured.update(str(v) for v in visible if v)
        if featured & vetoed_names:
            vetoed.add(index)
    return vetoed


def validate_meme_overlays(decisions, shots, *, meme_policy,
                           max_per_minute, total_duration_sec,
                           vetoed_shots=None):
    """Decisions -> validated overlay records + drop reasons.

    Guards, in order: MEME_POLICY NONE disables everything; the
    shot must exist; a script-vetoed shot (``vetoed_shots``: shot
    indices whose CONSTRAINT or featured characters veto memes)
    drops as ``shot_meme_veto``; the image must exist and load;
    the window must sit inside the shot; the window must honor
    the policy 0.5-1.5s duration; forbidden contexts (emotional
    climax, major plot twist, serious character development,
    important combat -- from the shot's mood/cues/text/reveal
    flag) veto the insert; a labeled decision whose label/tags
    share nothing with the shot's text drops as unrelated,
    unless the producer attested an allowed beat kind; at most
    one overlay per shot (first wins); no repeated meme template
    within the job (first wins); the density cap keeps the
    earliest decisions. Input order is the priority order.
    Records keep every decision field and gain nothing but the
    validation itself. Under the standing policy, MEME_POLICY
    ALWAYS is honored as CONTEXTUAL: every guard above still
    applies.
    """
    dropped = []
    if str(meme_policy or "").strip().upper() == "NONE":
        return [], [{"record": d, "reason": "meme_policy_none"}
                    for d in (decisions or [])]
    cap = density_cap(max_per_minute, total_duration_sec)
    vetoed = set(vetoed_shots or ())
    valid = []
    used_shots = set()
    used_meme_ids = set()
    for decision in decisions or []:
        if not isinstance(decision, dict):
            dropped.append({"record": decision, "reason": "not_a_record"})
            continue
        shot_idx = decision.get("shot_index")
        if not isinstance(shot_idx, int) or isinstance(shot_idx, bool) \
                or shot_idx < 0 or shot_idx >= len(shots or []):
            dropped.append({"record": decision, "reason": "bad_shot"})
            continue
        if shot_idx in vetoed:
            dropped.append({"record": decision,
                            "reason": "shot_meme_veto"})
            continue
        frames = load_overlay_frames(decision.get("image_path"))
        if not frames:
            dropped.append({"record": decision,
                            "reason": "image_unreadable"})
            continue
        window = decision.get("window")
        shot = shots[shot_idx] or {}
        shot_dur = float(shot.get("duration", 0.0))
        if (not isinstance(window, (list, tuple)) or len(window) != 2
                or not (0.0 <= float(window[0]) < float(window[1])
                        <= shot_dur)):
            dropped.append({"record": decision, "reason": "bad_window"})
            continue
        if not meme_window_in_range(window):
            dropped.append({"record": decision,
                            "reason": "meme_window_out_of_range"})
            continue
        contexts = forbidden_contexts_for(
            mood=shot.get("mood", ""),
            cues=_shot_cues(shot),
            text=shot.get("text", ""),
            is_reveal_shot=bool(shot.get("is_reveal_shot")))
        if contexts:
            dropped.append({"record": decision,
                            "reason": "forbidden_context",
                            "contexts": contexts})
            continue
        label = decision.get("label")
        tags = decision.get("tags")
        category = decision.get("category")
        shot_text = str(shot.get("text") or "")
        has_meme_text = bool(
            str(label or "").strip() or tags or str(category or "").strip())
        if has_meme_text and shot_text.strip() \
                and not allowed_beat_kind(decision.get("beat_kind")) \
                and not meme_text_relevant(label, tags, shot_text,
                                           category=category):
            dropped.append({"record": decision,
                            "reason": "meme_irrelevant"})
            continue
        if shot_idx in used_shots:
            dropped.append({"record": decision,
                            "reason": "shot_already_has_overlay"})
            continue
        meme_id = decision.get("meme_id")
        if isinstance(meme_id, str) and meme_id.strip():
            if meme_id in used_meme_ids:
                dropped.append({"record": decision,
                                "reason": "repeat_template"})
                continue
            used_meme_ids.add(meme_id)
        if len(valid) >= cap:
            dropped.append({"record": decision,
                            "reason": "density_cap"})
            continue
        used_shots.add(shot_idx)
        valid.append(dict(decision))
    return valid, dropped
