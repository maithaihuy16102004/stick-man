"""Frequency-aware sidechain audio ducking and telemetry for VEBAY V23.1.

Detects active speech energy in the 300 Hz - 3500 Hz vocal intelligibility band
from the voice-over stem and applies smooth, non-pumping gain reduction to
foreground SFX, softer reduction to ambience beds, and a separate gentle curve
to documentary BGM while exempting shot-leading J-cuts, genuine breath gaps,
and post-keyword impact windows.
"""

from __future__ import annotations

import json
import math
import wave
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy import signal
from scipy.ndimage import maximum_filter1d

DEFAULT_SAMPLE_RATE = 48_000
SILENCE_FLOOR = 1e-9

AMBIENCE_CUES = frozenset({
    "water_flow",
    "ship_wake",
    "aircraft_hum",
    "wind_sweep",
    "train_pass",
})

DELIVERY_LUFS_RANGE: Tuple[float, float] = (-14.2, -13.8)
DELIVERY_TRUE_PEAK_CEILING_DBTP: float = -1.5


def evaluate_delivery_loudness(
    integrated_lufs: Optional[float],
    true_peak_dbtp: Optional[float],
) -> Dict[str, Any]:
    """Evaluate integrated loudness and true peak against canonical VEBAY delivery limits."""
    lufs_ok = (
        integrated_lufs is not None
        and math.isfinite(float(integrated_lufs))
        and DELIVERY_LUFS_RANGE[0] <= float(integrated_lufs) <= DELIVERY_LUFS_RANGE[1]
    )
    tp_ok = (
        true_peak_dbtp is not None
        and math.isfinite(float(true_peak_dbtp))
        and float(true_peak_dbtp) <= DELIVERY_TRUE_PEAK_CEILING_DBTP
    )
    return {
        "loudness_target_lufs": [DELIVERY_LUFS_RANGE[0], DELIVERY_LUFS_RANGE[1]],
        "true_peak_ceiling_dbtp": DELIVERY_TRUE_PEAK_CEILING_DBTP,
        "lufs_within_range": bool(lufs_ok),
        "true_peak_ok": bool(tp_ok),
    }


@dataclass
class DuckingConfig:
    """Configurable frequency-aware sidechain ducking settings."""

    sample_rate: int = DEFAULT_SAMPLE_RATE
    vo_band_low_hz: float = 300.0
    vo_band_high_hz: float = 3500.0
    vo_active_threshold_db: float = -38.0
    vo_full_drive_db: float = -18.0
    vo_knee_db: float = 6.0
    hop_ms: float = 5.0
    lookahead_ms: float = 12.0

    # Foreground SFX reduction (-4 to -6 dB) and attack/release timings (8-20ms / 100-220ms)
    sfx_reduction_db: float = -5.5
    sfx_presence_carve_db: float = -3.0
    sfx_attack_ms: float = 12.0
    sfx_release_ms: float = 165.0

    # Lighter ambience reduction
    ambience_reduction_db: float = -2.6
    ambience_attack_ms: float = 20.0
    ambience_release_ms: float = 260.0

    # Separate BGM curve (V23.4 documentary spec: 40 ms attack / 300 ms release)
    bgm_reduction_db: float = -12.0
    bgm_attack_ms: float = 40.0
    bgm_release_ms: float = 250.0

    # Natural SFX bloom exemptions
    j_cut_exempt_s: float = 0.14
    breath_gap_min_s: float = 0.22
    post_keyword_release_s: float = 0.18
    transient_preserve_ms: float = 18.0

    def clamped(self) -> "DuckingConfig":
        """Clamp attack/release and reduction within safe engineering bounds."""
        return DuckingConfig(
            sample_rate=max(16_000, int(self.sample_rate)),
            vo_band_low_hz=max(150.0, min(600.0, float(self.vo_band_low_hz))),
            vo_band_high_hz=max(2400.0, min(5000.0, float(self.vo_band_high_hz))),
            vo_active_threshold_db=float(self.vo_active_threshold_db),
            vo_full_drive_db=float(self.vo_full_drive_db),
            vo_knee_db=max(2.0, float(self.vo_knee_db)),
            hop_ms=max(2.0, min(20.0, float(self.hop_ms))),
            lookahead_ms=max(0.0, min(25.0, float(self.lookahead_ms))),
            sfx_reduction_db=max(-6.0, min(-4.0, float(self.sfx_reduction_db))),
            sfx_presence_carve_db=max(-4.5, min(0.0, float(self.sfx_presence_carve_db))),
            sfx_attack_ms=max(8.0, min(20.0, float(self.sfx_attack_ms))),
            sfx_release_ms=max(100.0, min(220.0, float(self.sfx_release_ms))),
            ambience_reduction_db=max(-4.0, min(-1.5, float(self.ambience_reduction_db))),
            ambience_attack_ms=max(12.0, min(40.0, float(self.ambience_attack_ms))),
            ambience_release_ms=max(140.0, min(420.0, float(self.ambience_release_ms))),
            bgm_reduction_db=-12.0,
            bgm_attack_ms=40.0,
            bgm_release_ms=250.0,
            j_cut_exempt_s=max(0.0, min(0.14, float(self.j_cut_exempt_s))),
            breath_gap_min_s=max(0.16, float(self.breath_gap_min_s)),
            post_keyword_release_s=max(0.08, float(self.post_keyword_release_s)),
            transient_preserve_ms=max(5.0, min(40.0, float(self.transient_preserve_ms))),
        )


def config_from_timeline(timeline: Dict[str, Any]) -> DuckingConfig:
    """Build DuckingConfig from `timeline['audio']['sfx_mix']` without hardcoded presets."""
    mix_cfg = dict(((timeline.get("audio") or {}).get("sfx_mix") or {}))
    duck_cfg = dict(mix_cfg.get("dynamic_ducking") or {})
    defaults = DuckingConfig()
    return DuckingConfig(
        sample_rate=int(duck_cfg.get("sample_rate", defaults.sample_rate)),
        vo_band_low_hz=float(duck_cfg.get("vo_band_low_hz", defaults.vo_band_low_hz)),
        vo_band_high_hz=float(duck_cfg.get("vo_band_high_hz", defaults.vo_band_high_hz)),
        vo_active_threshold_db=float(duck_cfg.get("vo_active_threshold_db", defaults.vo_active_threshold_db)),
        vo_full_drive_db=float(duck_cfg.get("vo_full_drive_db", defaults.vo_full_drive_db)),
        vo_knee_db=float(duck_cfg.get("vo_knee_db", defaults.vo_knee_db)),
        hop_ms=float(duck_cfg.get("hop_ms", defaults.hop_ms)),
        lookahead_ms=float(duck_cfg.get("lookahead_ms", defaults.lookahead_ms)),
        sfx_reduction_db=float(duck_cfg.get("sfx_reduction_db", defaults.sfx_reduction_db)),
        sfx_presence_carve_db=float(duck_cfg.get("sfx_presence_carve_db", defaults.sfx_presence_carve_db)),
        sfx_attack_ms=float(duck_cfg.get("sfx_attack_ms", defaults.sfx_attack_ms)),
        sfx_release_ms=float(duck_cfg.get("sfx_release_ms", defaults.sfx_release_ms)),
        ambience_reduction_db=float(duck_cfg.get("ambience_reduction_db", defaults.ambience_reduction_db)),
        ambience_attack_ms=float(duck_cfg.get("ambience_attack_ms", defaults.ambience_attack_ms)),
        ambience_release_ms=float(duck_cfg.get("ambience_release_ms", defaults.ambience_release_ms)),
        bgm_reduction_db=float(duck_cfg.get("bgm_reduction_db", defaults.bgm_reduction_db)),
        bgm_attack_ms=float(duck_cfg.get("bgm_attack_ms", defaults.bgm_attack_ms)),
        bgm_release_ms=float(duck_cfg.get("bgm_release_ms", defaults.bgm_release_ms)),
        j_cut_exempt_s=float(duck_cfg.get("j_cut_exempt_s", defaults.j_cut_exempt_s)),
        breath_gap_min_s=float(duck_cfg.get("breath_gap_min_s", defaults.breath_gap_min_s)),
        post_keyword_release_s=float(duck_cfg.get("post_keyword_release_s", defaults.post_keyword_release_s)),
        transient_preserve_ms=float(duck_cfg.get("transient_preserve_ms", defaults.transient_preserve_ms)),
    ).clamped()


def _to_mono(audio: np.ndarray) -> np.ndarray:
    arr = np.asarray(audio, dtype=np.float64)
    if arr.ndim == 1:
        return arr
    return np.mean(arr, axis=1)


def _to_stereo(audio: np.ndarray) -> np.ndarray:
    arr = np.asarray(audio, dtype=np.float64)
    if arr.ndim == 1:
        return np.column_stack([arr, arr])
    if arr.shape[1] == 1:
        return np.column_stack([arr[:, 0], arr[:, 0]])
    return arr[:, :2]


def _bandpass_vo(mono: np.ndarray, sr: int, low_hz: float, high_hz: float) -> np.ndarray:
    if len(mono) < 32:
        return mono.copy()
    nyq = sr * 0.5
    lo = max(40.0, min(low_hz, nyq * 0.8))
    hi = max(lo + 100.0, min(high_hz, nyq * 0.92))
    sos = signal.butter(4, [lo, hi], btype="bandpass", fs=sr, output="sos")
    return signal.sosfilt(sos, mono)


def _smooth_envelope_db(
    target_db: np.ndarray,
    dt_s: float,
    attack_ms: float,
    release_ms: float,
    *,
    fast_release_mask: Optional[np.ndarray] = None,
    fast_release_ms: float = 25.0,
) -> np.ndarray:
    """Asymmetric one-pole smoothing in dB domain (negative target values)."""
    n = len(target_db)
    out = np.zeros(n, dtype=np.float64)
    if n == 0:
        return out
    a_atk = 1.0 - math.exp(-dt_s / max(1e-4, attack_ms * 1e-3))
    a_rel = 1.0 - math.exp(-dt_s / max(1e-4, release_ms * 1e-3))
    a_fast_rel = 1.0 - math.exp(-dt_s / max(1e-4, fast_release_ms * 1e-3))
    cur = 0.0
    for i in range(n):
        tgt = float(target_db[i])
        if tgt < cur:
            alpha = a_atk
        elif fast_release_mask is not None and bool(fast_release_mask[i]):
            alpha = a_fast_rel
        else:
            alpha = a_rel
        cur += alpha * (tgt - cur)
        out[i] = cur
    return out


def _intervals_from_mask(mask: np.ndarray, hop_s: float, min_gap_s: float = 0.06) -> List[List[float]]:
    intervals: List[List[float]] = []
    in_run = False
    start_i = 0
    for i, val in enumerate(mask):
        if bool(val) and not in_run:
            in_run = True
            start_i = i
        elif not bool(val) and in_run:
            in_run = False
            intervals.append([round(start_i * hop_s, 3), round(i * hop_s, 3)])
    if in_run:
        intervals.append([round(start_i * hop_s, 3), round(len(mask) * hop_s, 3)])
    if len(intervals) <= 1:
        return intervals
    merged = [intervals[0]]
    for s0, s1 in intervals[1:]:
        if s0 - merged[-1][1] <= min_gap_s:
            merged[-1][1] = s1
        else:
            merged.append([s0, s1])
    return merged


def compute_voice_sidechain(
    vo_audio: np.ndarray,
    cfg: DuckingConfig,
    *,
    sfx_audio: Optional[np.ndarray] = None,
    shot_boundaries_s: Sequence[float] = (),
    impact_windows_s: Sequence[Tuple[float, float]] = (),
) -> Dict[str, Any]:
    """Compute speech-band (300-3500Hz) active mask and gain reduction curves for SFX/Ambience/BGM."""
    cfg = cfg.clamped()
    sr = cfg.sample_rate
    mono_vo = _to_mono(vo_audio)
    n_samples = len(mono_vo)
    hop_samples = max(64, int(round(sr * cfg.hop_ms * 1e-3)))
    hop_s = hop_samples / float(sr)
    n_hops = max(1, (n_samples + hop_samples - 1) // hop_samples)

    padded_len = n_hops * hop_samples
    if padded_len > n_samples:
        mono_padded = np.pad(mono_vo, (0, padded_len - n_samples))
    else:
        mono_padded = mono_vo[:padded_len]

    vo_speech = _bandpass_vo(mono_padded, sr, cfg.vo_band_low_hz, cfg.vo_band_high_hz)
    # Apply lookahead shift to detector signal so compressor anticipates vocal transients naturally
    la_samples = int(round(sr * cfg.lookahead_ms * 1e-3))
    if la_samples > 0:
        vo_det = np.concatenate([vo_speech[la_samples:], np.zeros(la_samples, dtype=np.float64)])
        vo_raw_det = np.concatenate([mono_padded[la_samples:], np.zeros(la_samples, dtype=np.float64)])
    else:
        vo_det = vo_speech
        vo_raw_det = mono_padded

    frames_band = vo_det.reshape(n_hops, hop_samples)
    frames_full = vo_raw_det.reshape(n_hops, hop_samples)
    band_rms = np.sqrt(np.mean(frames_band ** 2, axis=1) + SILENCE_FLOOR)
    full_rms = np.sqrt(np.mean(frames_full ** 2, axis=1) + SILENCE_FLOOR)
    band_db = 20.0 * np.log10(band_rms + SILENCE_FLOOR)
    full_db = 20.0 * np.log10(full_rms + SILENCE_FLOOR)

    # Active speech mask ignores silence / low noise floor
    vo_active_raw = (band_db > cfg.vo_active_threshold_db) | (full_db > cfg.vo_active_threshold_db + 2.0)

    # Keep short syllable dips closed so ducking does not pump between adjacent syllables,
    # while leaving true silent breath gaps >= breath_gap_min_s completely open.
    min_breath_hops = max(1, int(math.ceil(cfg.breath_gap_min_s / hop_s)))
    vo_active_mask = vo_active_raw.copy()
    i = 0
    while i < n_hops:
        if vo_active_mask[i]:
            i += 1
            continue
        j = i
        while j < n_hops and not vo_active_mask[j]:
            j += 1
        # Bridge only interior pauses shorter than breath_gap_min_s
        if 0 < i and j < n_hops and (j - i) < min_breath_hops:
            vo_active_mask[i:j] = True
        i = j

    # Continuous speech drive [0..1] above threshold using soft knee
    drive = np.zeros(n_hops, dtype=np.float64)
    span_db = max(6.0, cfg.vo_full_drive_db - cfg.vo_active_threshold_db)
    for k in range(n_hops):
        if not vo_active_mask[k]:
            drive[k] = 0.0
        else:
            over = max(band_db[k], full_db[k] - 2.0) - cfg.vo_active_threshold_db
            if over <= 0.0:
                drive[k] = 0.0
            else:
                u = min(1.0, over / span_db)
                drive[k] = u * u * (3.0 - 2.0 * u)  # smoothstep soft knee

    # Apply natural SFX bloom exemptions for shot-leading J-cuts (when speech hasn't erupted strongly yet)
    # and post-keyword impact tails during gaps/trailing decays.
    exempt_sfx = np.zeros(n_hops, dtype=np.float64)
    times_s = np.arange(n_hops, dtype=np.float64) * hop_s
    for s0 in shot_boundaries_s:
        if cfg.j_cut_exempt_s > 0.0:
            in_jcut = (times_s >= float(s0)) & (times_s <= float(s0) + cfg.j_cut_exempt_s)
            # Only let J-cut bloom freely when speech-band level isn't already loud (> -28 dBFS)
            allow_bloom = in_jcut & (band_db < -28.0)
            exempt_sfx[allow_bloom] = np.maximum(exempt_sfx[allow_bloom], 0.85)
    for w0, w1 in impact_windows_s:
        in_imp = (times_s >= float(w0)) & (times_s <= float(w1))
        allow_imp = in_imp & (~vo_active_raw | (band_db < cfg.vo_active_threshold_db + 4.0))
        exempt_sfx[allow_imp] = np.maximum(exempt_sfx[allow_imp], 0.90)

    quiet_cue_wide = np.zeros(n_hops, dtype=bool)
    if sfx_audio is not None:
        sfx_mono = _to_mono(sfx_audio)
        if len(sfx_mono) < padded_len:
            sfx_pad = np.pad(sfx_mono, (0, padded_len - len(sfx_mono)))
        else:
            sfx_pad = sfx_mono[:padded_len]
        sfx_frames = sfx_pad.reshape(n_hops, hop_samples)
        sfx_hop_rms = np.sqrt(np.mean(sfx_frames ** 2, axis=1) + SILENCE_FLOOR)
        sfx_hop_db = 20.0 * np.log10(sfx_hop_rms + SILENCE_FLOOR)
        sfx_local_peak_db = maximum_filter1d(sfx_hop_db, size=40)
        vo_local_db = maximum_filter1d(full_db, size=20)
        quiet_cue = (
            (sfx_local_peak_db > -80.0)
            & (sfx_local_peak_db <= -31.5)
            & (sfx_local_peak_db <= vo_local_db - 11.5)
        )
        quiet_cue_wide = maximum_filter1d(quiet_cue.astype(np.int32), size=60).astype(bool)
        exempt_sfx[quiet_cue_wide] = np.maximum(exempt_sfx[quiet_cue_wide], 1.0)

    sfx_drive = np.clip(drive * (1.0 - exempt_sfx), 0.0, 1.0)
    target_sfx_db = cfg.sfx_reduction_db * sfx_drive
    target_carve_db = cfg.sfx_presence_carve_db * sfx_drive
    target_amb_db = cfg.ambience_reduction_db * drive
    target_bgm_db = cfg.bgm_reduction_db * drive

    sfx_gr_db = _smooth_envelope_db(
        target_sfx_db,
        hop_s,
        cfg.sfx_attack_ms,
        cfg.sfx_release_ms,
        fast_release_mask=quiet_cue_wide,
    )
    carve_gr_db = _smooth_envelope_db(
        target_carve_db,
        hop_s,
        cfg.sfx_attack_ms,
        cfg.sfx_release_ms,
        fast_release_mask=quiet_cue_wide,
    )
    amb_gr_db = _smooth_envelope_db(target_amb_db, hop_s, cfg.ambience_attack_ms, cfg.ambience_release_ms)
    bgm_gr_db = _smooth_envelope_db(target_bgm_db, hop_s, cfg.bgm_attack_ms, cfg.bgm_release_ms)

    return {
        "n_samples": n_samples,
        "sample_rate": sr,
        "hop_samples": hop_samples,
        "hop_s": hop_s,
        "times_s": times_s,
        "band_db": band_db,
        "full_db": full_db,
        "vo_active_mask": vo_active_mask,
        "sfx_drive": sfx_drive,
        "sfx_gr_db": sfx_gr_db,
        "carve_gr_db": carve_gr_db,
        "amb_gr_db": amb_gr_db,
        "bgm_gr_db": bgm_gr_db,
        "active_vo_intervals": _intervals_from_mask(vo_active_raw, hop_s),
    }


def _interp_curve_to_samples(curve_hop: np.ndarray, n_samples: int, hop_s: float, sr: int) -> np.ndarray:
    if n_samples <= 0:
        return np.zeros(0, dtype=np.float64)
    if len(curve_hop) <= 1:
        val = float(curve_hop[0]) if len(curve_hop) else 0.0
        return np.full(n_samples, val, dtype=np.float64)
    hop_t = (np.arange(len(curve_hop), dtype=np.float64) + 0.5) * hop_s
    samp_t = np.arange(n_samples, dtype=np.float64) / float(sr)
    return np.interp(samp_t, hop_t, curve_hop)


def apply_dynamic_ducking(
    vo_audio: np.ndarray,
    sfx_audio: np.ndarray,
    amb_audio: Optional[np.ndarray] = None,
    bgm_audio: Optional[np.ndarray] = None,
    cfg: Optional[DuckingConfig] = None,
    *,
    shot_boundaries_s: Sequence[float] = (),
    impact_windows_s: Sequence[Tuple[float, float]] = (),
) -> Dict[str, Any]:
    """Apply frequency-aware ducking to foreground SFX, ambience, and BGM stems."""
    cfg = (cfg or DuckingConfig()).clamped()
    sr = cfg.sample_rate
    vo_st = _to_stereo(vo_audio)
    sfx_st = _to_stereo(sfx_audio)
    n = max(len(vo_st), len(sfx_st))
    if len(vo_st) < n:
        vo_st = np.pad(vo_st, ((0, n - len(vo_st)), (0, 0)))
    if len(sfx_st) < n:
        sfx_st = np.pad(sfx_st, ((0, n - len(sfx_st)), (0, 0)))

    amb_st = _to_stereo(amb_audio) if amb_audio is not None else np.zeros((n, 2), dtype=np.float64)
    bgm_st = _to_stereo(bgm_audio) if bgm_audio is not None else np.zeros((n, 2), dtype=np.float64)
    if len(amb_st) < n:
        amb_st = np.pad(amb_st, ((0, n - len(amb_st)), (0, 0)))
    else:
        amb_st = amb_st[:n]
    if len(bgm_st) < n:
        bgm_st = np.pad(bgm_st, ((0, n - len(bgm_st)), (0, 0)))
    else:
        bgm_st = bgm_st[:n]

    sc = compute_voice_sidechain(
        vo_st,
        cfg,
        sfx_audio=sfx_st,
        shot_boundaries_s=shot_boundaries_s,
        impact_windows_s=impact_windows_s,
    )
    hop_s = float(sc["hop_s"])

    sfx_gr_samp_db = _interp_curve_to_samples(sc["sfx_gr_db"], n, hop_s, sr)
    carve_gr_samp_db = _interp_curve_to_samples(sc["carve_gr_db"], n, hop_s, sr)
    amb_gr_samp_db = _interp_curve_to_samples(sc["amb_gr_db"], n, hop_s, sr)
    bgm_gr_samp_db = _interp_curve_to_samples(sc["bgm_gr_db"], n, hop_s, sr)

    sfx_gain = np.power(10.0, sfx_gr_samp_db / 20.0)[:, None]
    amb_gain = np.power(10.0, amb_gr_samp_db / 20.0)[:, None]
    bgm_gain = np.power(10.0, bgm_gr_samp_db / 20.0)[:, None]

    # Frequency-aware speech-band carve on foreground SFX (keeps bass thump & crisp shimmer intact)
    if np.any(carve_gr_samp_db < -0.05) and n >= 32:
        nyq = sr * 0.5
        lo = max(100.0, min(cfg.vo_band_low_hz, nyq * 0.7))
        hi = max(lo + 200.0, min(cfg.vo_band_high_hz, nyq * 0.9))
        sos_bp = signal.butter(2, [lo, hi], btype="bandpass", fs=sr, output="sos")
        sfx_mid = signal.sosfilt(sos_bp, sfx_st, axis=0)
        sfx_rest = sfx_st - sfx_mid
        carve_lin = np.power(10.0, carve_gr_samp_db / 20.0)[:, None]
        sfx_carved = sfx_rest + sfx_mid * carve_lin
        sfx_ducked = sfx_carved * sfx_gain
    else:
        sfx_ducked = sfx_st * sfx_gain

    amb_ducked = amb_st * amb_gain
    bgm_ducked = bgm_st * bgm_gain

    # Soft peak guard at -0.5 dBFS per stem to avoid integer clipping when writing 16-bit WAV stems
    sfx_ducked = np.clip(sfx_ducked, -0.96, 0.96)
    amb_ducked = np.clip(amb_ducked, -0.96, 0.96)
    bgm_ducked = np.clip(bgm_ducked, -0.96, 0.96)

    return {
        "vo_stem": np.clip(vo_st[:n], -0.98, 0.98),
        "sfx_raw": sfx_st,
        "sfx_ducked": sfx_ducked,
        "amb_ducked": amb_ducked,
        "bgm_ducked": bgm_ducked,
        "sidechain": sc,
        "config": cfg,
    }


def _read_wav_stereo(path: Path, target_sr: int = DEFAULT_SAMPLE_RATE) -> np.ndarray:
    try:
        with wave.open(str(path), "rb") as wf:
            sr = wf.getframerate()
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            nframes = wf.getnframes()
            raw = wf.readframes(nframes)
    except (wave.Error, EOFError, OSError) as exc:
        raise ValueError(f"Invalid or corrupt WAV file: {path}: {exc}") from exc
    if sr <= 0 or ch <= 0 or sw not in (1, 2, 4) or nframes <= 0:
        raise ValueError(f"Invalid or empty WAV stream in {path} (sr={sr}, ch={ch}, sw={sw}, frames={nframes})")
    if sw == 2:
        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    elif sw == 4:
        arr = np.frombuffer(raw, dtype=np.int32).astype(np.float64) / 2147483648.0
    else:
        arr = np.frombuffer(raw, dtype=np.uint8).astype(np.float64) / 128.0 - 1.0
    if ch > 1:
        usable = (len(arr) // ch) * ch
        if usable == 0:
            raise ValueError(f"Truncated multi-channel WAV payload in {path}")
        arr = arr[:usable].reshape(-1, ch)[:, :2]
    else:
        arr = np.column_stack([arr, arr])
    if len(arr) == 0:
        raise ValueError(f"Empty decoded audio frames in {path}")
    if sr != target_sr and len(arr) > 4:
        g = math.gcd(int(target_sr), int(sr))
        arr = signal.resample_poly(arr, target_sr // g, sr // g, axis=0)
    return arr


def measure_bs1770_lufs_and_true_peak(
    stereo: np.ndarray,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
) -> Tuple[float, float]:
    """Measure ITU-R BS.1770-4 integrated LUFS and 4x oversampled true peak (dBTP)."""
    arr = _to_stereo(stereo)
    if len(arr) == 0 or int(sample_rate) <= 0:
        return -70.0, -90.0
    sr_in = int(sample_rate)
    if sr_in != DEFAULT_SAMPLE_RATE:
        g = math.gcd(DEFAULT_SAMPLE_RATE, sr_in)
        arr_48 = signal.resample_poly(arr, DEFAULT_SAMPLE_RATE // g, sr_in // g, axis=0)
    else:
        arr_48 = arr

    oversampled = signal.resample_poly(arr_48, 4, 1, axis=0) if len(arr_48) > 8 else arr_48
    peak = float(np.max(np.abs(oversampled))) if len(oversampled) else 0.0
    true_peak_dbtp = round(20.0 * math.log10(max(peak, 1e-9)), 2)

    # ITU-R BS.1770-4 48kHz K-weighting: high-shelf stage 1 + RLB high-pass stage 2
    b1 = np.array([1.53512485958697, -2.69169618940638, 1.19839281085285], dtype=np.float64)
    a1 = np.array([1.0, -1.69065929318241, 0.73248077421585], dtype=np.float64)
    b2 = np.array([1.0, -2.0, 1.0], dtype=np.float64)
    a2 = np.array([1.0, -1.99004745483398, 0.99007225036621], dtype=np.float64)
    kw = signal.lfilter(b2, a2, signal.lfilter(b1, a1, arr_48, axis=0), axis=0)

    block_len = int(round(0.4 * DEFAULT_SAMPLE_RATE))
    hop_len = int(round(0.1 * DEFAULT_SAMPLE_RATE))
    if len(kw) < block_len:
        z_single = float(np.sum(np.mean(kw ** 2, axis=0)))
        lufs_single = -0.691 + 10.0 * math.log10(max(z_single, 1e-12))
        return round(max(-70.0, lufs_single), 2), true_peak_dbtp

    powers: List[float] = []
    lufs_vals: List[float] = []
    for start in range(0, len(kw) - block_len + 1, hop_len):
        blk = kw[start : start + block_len]
        z_b = float(np.sum(np.mean(blk ** 2, axis=0)))
        l_b = -0.691 + 10.0 * math.log10(max(z_b, 1e-12))
        if l_b > -70.0:
            powers.append(z_b)
            lufs_vals.append(l_b)
    if not powers:
        return -70.0, true_peak_dbtp

    abs_mean = sum(powers) / len(powers)
    rel_gate = (-0.691 + 10.0 * math.log10(max(abs_mean, 1e-12))) - 10.0
    rel_powers = [p for p, l_v in zip(powers, lufs_vals) if l_v > rel_gate]
    final_pow = (sum(rel_powers) / len(rel_powers)) if rel_powers else abs_mean
    integrated_lufs = round(-0.691 + 10.0 * math.log10(max(final_pow, 1e-12)), 2)
    return integrated_lufs, true_peak_dbtp


def measure_bs1770_lra(
    stereo: np.ndarray,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
) -> float:
    """Measure EBU R128 / ITU-R BS.1770 Loudness Range (LRA = P95 - P10 of 3.0s short-term blocks)."""
    arr = _to_stereo(stereo)
    if len(arr) == 0 or int(sample_rate) <= 0:
        return 0.0
    sr_in = int(sample_rate)
    if sr_in != DEFAULT_SAMPLE_RATE:
        g = math.gcd(DEFAULT_SAMPLE_RATE, sr_in)
        arr_48 = signal.resample_poly(arr, DEFAULT_SAMPLE_RATE // g, sr_in // g, axis=0)
    else:
        arr_48 = arr

    b1 = np.array([1.53512485958697, -2.69169618940638, 1.19839281085285], dtype=np.float64)
    a1 = np.array([1.0, -1.69065929318241, 0.73248077421585], dtype=np.float64)
    b2 = np.array([1.0, -2.0, 1.0], dtype=np.float64)
    a2 = np.array([1.0, -1.99004745483398, 0.99007225036621], dtype=np.float64)
    kw = signal.lfilter(b2, a2, signal.lfilter(b1, a1, arr_48, axis=0), axis=0)
    blk_len = int(round(3.0 * DEFAULT_SAMPLE_RATE))
    hop_len = int(round(0.1 * DEFAULT_SAMPLE_RATE))
    if len(kw) < blk_len:
        return 0.0
    # Cumulative-sum vectorized O(N) short-term 3s power windows
    sq_sum = np.sum(kw ** 2, axis=1)
    csum = np.concatenate(([0.0], np.cumsum(sq_sum)))
    starts = np.arange(0, len(kw) - blk_len + 1, hop_len)
    z_st = (csum[starts + blk_len] - csum[starts]) / float(blk_len)
    st_lufs = -0.691 + 10.0 * np.log10(np.maximum(z_st, 1e-12))
    abs_filt = st_lufs[st_lufs > -70.0]
    if abs_filt.size < 4:
        return 0.0
    st_pow_mean = float(np.mean(10.0 ** ((abs_filt + 0.691) / 10.0)))
    integ_st = -0.691 + 10.0 * math.log10(max(st_pow_mean, 1e-12))
    gated = abs_filt[abs_filt >= (integ_st - 20.0)]
    if gated.size < 4:
        return 0.0
    p10 = float(np.percentile(gated, 10.0))
    p95 = float(np.percentile(gated, 95.0))
    return round(max(0.0, p95 - p10), 2)


def _soft_knee_tame(arr: np.ndarray, knee: float = 0.36, ceiling: float = 0.56) -> np.ndarray:
    """Transparently tame transient spikes above `knee` toward `ceiling` while keeping below-knee audio 100% linear."""
    a = np.abs(arr)
    span = max(1e-6, float(ceiling - knee))
    tamed = knee + span * np.tanh(np.maximum(0.0, a - knee) / span)
    return np.where(a > knee, np.sign(arr) * tamed, arr)


def shape_v23_4_broadcast_lra(
    vo_stem: np.ndarray,
    timeline: Dict[str, Any],
    *,
    bgm_plus_sfx: np.ndarray | None = None,
    sr: int = DEFAULT_SAMPLE_RATE,
    target_lra: float = 4.15,
    min_lra: float = 3.8,
    max_lra: float = 4.5,
) -> np.ndarray:
    """Apply transparent macro-phrase expression contour so finished BS.1770 LRA lands in [3.5, 5.0] LU."""
    vo = _soft_knee_tame(_to_stereo(vo_stem), knee=0.36, ceiling=0.56)
    n = len(vo)
    shots = list(timeline.get("shots") or [])
    if n < sr * 4 or len(shots) < 2:
        return vo
    bed = _to_stereo(bgm_plus_sfx)[:n] if bgm_plus_sfx is not None else np.zeros_like(vo)
    if len(bed) < n:
        bed = np.pad(bed, ((0, n - len(bed)), (0, 0)))

    cur_lra = measure_bs1770_lra(vo + bed, sr)
    if min_lra <= cur_lra <= max_lra:
        return vo

    fps = max(1, int(timeline.get("fps") or 60))
    db_curve = np.zeros(n, dtype=np.float64)
    if cur_lra > max_lra:
        # Symmetrically pull loud/quiet shots toward median short-term level to lock LRA into [3.8, 4.5]
        shot_levels: list[tuple[int, int, float]] = []
        for sh in shots:
            sf = int(sh.get("start_frame", 0))
            ef = int(sh.get("end_frame", 0))
            i0 = max(0, min(n, round((sf / float(fps)) * sr)))
            i1 = max(i0, min(n, round((ef / float(fps)) * sr)))
            if i1 <= i0:
                continue
            seg = vo[i0:i1] + bed[i0:i1]
            rms_db = 10.0 * math.log10(max(1e-9, float(np.mean(seg * seg))))
            shot_levels.append((i0, i1, rms_db))
        if shot_levels:
            med_db = float(np.median([lvl for _, _, lvl in shot_levels]))
            for i0, i1, lvl in shot_levels:
                db_curve[i0:i1] = max(-6.0, min(6.0, med_db - lvl))
    else:
        # Build gentle macro beat targets (dB) emphasizing Hook/Climax (+1.5 dB) & calm explanatory valleys (-2.6 dB)
        for idx, sh in enumerate(shots):
            sf = int(sh.get("start_frame", 0))
            ef = int(sh.get("end_frame", 0))
            i0 = max(0, min(n, round((sf / float(fps)) * sr)))
            i1 = max(i0, min(n, round((ef / float(fps)) * sr)))
            if i1 <= i0:
                continue
            voice_txt = str(sh.get("voice") or "")
            vo_mood = str((sh.get("v23_4_vo") or {}).get("mood") or "").strip().lower()
            is_peak = (idx == 0) or (vo_mood in {"hook", "climax"}) or ("!" in voice_txt) or any(
                k in voice_txt.lower() for k in ("khổng lồ", "trống trơn", "kỷ lục", "đáng kinh ngạc", "biến mất", "cực mạnh")
            )
            if len(shots) <= 3 and (i1 - i0) >= int(3.8 * sr):
                imid = (i0 + i1) // 2
                if is_peak or idx % 2 == 0:
                    db_curve[i0:imid] = 1.5
                    db_curve[imid:i1] = -2.4
                else:
                    db_curve[i0:imid] = -2.6
                    db_curve[imid:i1] = 1.2
            elif is_peak:
                db_curve[i0:i1] = 1.5
            elif idx == len(shots) - 1:
                db_curve[i0:i1] = -1.2
            elif idx % 2 == 1:
                db_curve[i0:i1] = -2.6
            else:
                db_curve[i0:i1] = 0.2

    # Smooth contour at ~0.55s window so transitions never pump words
    hop = max(64, int(round(0.020 * sr)))
    m_h = max(1, n // hop)
    dec = db_curve[: m_h * hop].reshape(m_h, hop).mean(axis=1)
    win = max(5, int(round(0.55 / 0.020)) | 1)
    kern = np.hanning(win + 2)[1:-1]
    kern /= max(1e-9, float(kern.sum()))
    dec_sm = np.convolve(np.pad(dec, win // 2, mode="edge"), kern, mode="valid")[:m_h]
    smooth_db = np.interp(np.arange(n, dtype=np.float64), np.linspace(0, n - 1, m_h), dec_sm)

    best_vo = vo
    best_dist = abs(cur_lra - target_lra)
    lo_a, hi_a = (0.0, 2.8) if cur_lra < min_lra else (0.0, 0.90)
    for _ in range(10):
        mid_a = 0.5 * (lo_a + hi_a)
        cand = _soft_knee_tame(vo * (10.0 ** ((smooth_db * mid_a) / 20.0))[:, None], knee=0.36, ceiling=0.56)
        cand_lra = measure_bs1770_lra(cand + bed, sr)
        dist = abs(cand_lra - target_lra)
        if dist < best_dist:
            best_dist = dist
            best_vo = cand
        if cur_lra < min_lra:
            if cand_lra < target_lra:
                lo_a = mid_a
            else:
                hi_a = mid_a
        else:
            if cand_lra > target_lra:
                lo_a = mid_a
            else:
                hi_a = mid_a
    return best_vo


def _write_wav_stereo_16(path: Path, data: np.ndarray, sr: int = DEFAULT_SAMPLE_RATE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(_to_stereo(data), -0.9999, 0.9999)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _mask_seconds_50ms(vo: np.ndarray, other: np.ndarray, sr: int, vo_active_db: float = -40.0, margin_db: float = 3.0) -> Tuple[float, float, float]:
    """Mirror audio analysis 50ms block masking check -> (mask_s, sfx_to_vo_rms_db, mean_sfx_active_db)."""
    hop = max(1, int(round(sr * 0.05)))
    n = min(len(vo), len(other))
    mask_s = 0.0
    vo_vals: List[float] = []
    sfx_vals: List[float] = []
    for idx in range(0, n - hop + 1, hop):
        vr = float(np.sqrt(np.mean(vo[idx : idx + hop] ** 2) + 1e-12))
        sr_rms = float(np.sqrt(np.mean(other[idx : idx + hop] ** 2) + 1e-12))
        vdb = 20.0 * math.log10(vr + 1e-12)
        sdb = 20.0 * math.log10(sr_rms + 1e-12)
        if vdb > vo_active_db and sr_rms > 1e-5:
            vo_vals.append(vdb)
            sfx_vals.append(sdb)
            if sdb > vdb - margin_db:
                mask_s += 0.05
    if not vo_vals:
        return 0.0, -99.0, -99.0
    mean_v = sum(vo_vals) / len(vo_vals)
    mean_s = sum(sfx_vals) / len(sfx_vals)
    return round(mask_s, 3), round(mean_s - mean_v, 3), round(mean_s, 3)


def _match_cue_semantic_phase(at_s: float, timeline: Dict[str, Any]) -> str:
    for sh in timeline.get("shots") or []:
        bd = sh.get("body_director") or {}
        for ph in bd.get("phases") or []:
            if float(ph.get("start_s", -1)) - 0.15 <= at_s <= float(ph.get("end_s", -1)) + 0.10:
                return str(ph.get("role") or "")
    return ""


def build_ducking_report(
    res: Dict[str, Any],
    timeline: Dict[str, Any],
    sfx_events: Sequence[Dict[str, Any]],
    *,
    integrated_lufs: Optional[float] = None,
    true_peak_dbtp: Optional[float] = None,
) -> Dict[str, Any]:
    """Generate full Section IV.B telemetry JSON for ducked mix verification."""
    sc = res["sidechain"]
    cfg: DuckingConfig = res["config"]
    sr = cfg.sample_rate
    vo = res["vo_stem"]
    sfx_raw = res["sfx_raw"]
    sfx_ducked = res["sfx_ducked"]
    amb_ducked = res["amb_ducked"]

    hop_s = float(sc["hop_s"])
    hop_samp = int(sc["hop_samples"])
    n_hops = len(sc["sfx_gr_db"])

    # Detect SFX overlap intervals where raw SFX energy > -50 dBFS during active VO
    sfx_frames = sfx_raw[: n_hops * hop_samp]
    if len(sfx_frames) < n_hops * hop_samp:
        sfx_frames = np.pad(sfx_frames, ((0, n_hops * hop_samp - len(sfx_frames)), (0, 0)))
    sfx_mono = _to_mono(sfx_frames).reshape(n_hops, hop_samp)
    sfx_db_hop = 20.0 * np.log10(np.sqrt(np.mean(sfx_mono ** 2, axis=1) + SILENCE_FLOOR) + SILENCE_FLOOR)
    sfx_active_mask = sfx_db_hop > -50.0
    overlap_mask = sfx_active_mask & sc["vo_active_mask"]

    pre_mask_s, pre_diff_db, pre_sfx_db = _mask_seconds_50ms(vo, sfx_raw, sr)
    post_mask_s, post_diff_db, post_sfx_db = _mask_seconds_50ms(vo, sfx_ducked, sr)
    _, _, amb_mask_s = _mask_seconds_50ms(vo, amb_ducked, sr)

    overlap_gr = sc["sfx_gr_db"][overlap_mask]
    all_gr = sc["sfx_gr_db"]
    max_gr_db = round(float(np.min(overlap_gr)) if len(overlap_gr) else float(np.min(all_gr)), 3)
    mean_gr_db = round(float(np.mean(overlap_gr)) if len(overlap_gr) else 0.0, 3)

    # Sample gain reduction curve at 50 ms (every 10 hops when hop_ms == 5)
    step = max(1, int(round(0.05 / hop_s)))
    curve = []
    for k in range(0, n_hops, step):
        curve.append({
            "t_s": round(k * hop_s, 3),
            "sfx_gr_db": round(float(sc["sfx_gr_db"][k]), 2),
            "carve_gr_db": round(float(sc["carve_gr_db"][k]), 2),
            "amb_gr_db": round(float(sc["amb_gr_db"][k]), 2),
            "bgm_gr_db": round(float(sc["bgm_gr_db"][k]), 2),
            "vo_active": bool(sc["vo_active_mask"][k]),
        })

    cue_alignment: List[Dict[str, Any]] = []
    for ev in sfx_events:
        at_s = float(ev.get("at_seconds", 0.0))
        dur_s = min(0.6, max(0.15, float(ev.get("duration", 0.35))))
        i0 = max(0, int(at_s * sr))
        i1 = min(len(vo), max(i0 + 1, int((at_s + dur_s) * sr)))
        h0 = max(0, min(n_hops - 1, int(at_s / hop_s)))
        h1 = max(h0 + 1, min(n_hops, int((at_s + dur_s) / hop_s)))
        pre_rms = 20.0 * math.log10(float(np.sqrt(np.mean(sfx_raw[i0:i1] ** 2) + 1e-12)) + 1e-12)
        post_rms = 20.0 * math.log10(float(np.sqrt(np.mean(sfx_ducked[i0:i1] ** 2) + 1e-12)) + 1e-12)
        sem_phase = _match_cue_semantic_phase(at_s, timeline)
        cue_alignment.append({
            "shot_id": str(ev.get("shot_id") or ""),
            "cue": str(ev.get("cue") or ""),
            "role": str(ev.get("role") or ""),
            "at_seconds": round(at_s, 3),
            "semantic_phase": sem_phase,
            "aligned_with_beat": bool(sem_phase in {"setup", "accent", "settle"}),
            "pre_rms_db": round(pre_rms, 2),
            "post_rms_db": round(post_rms, 2),
            "mean_gr_db": round(float(np.mean(sc["sfx_gr_db"][h0:h1])), 2),
        })

    return {
        "schema": "vebay.audio-ducking-report.v1",
        "config": asdict(cfg),
        "active_vo_intervals": sc["active_vo_intervals"],
        "sfx_overlap_intervals": _intervals_from_mask(overlap_mask, hop_s),
        "gain_reduction_curve": curve,
        "max_gain_reduction_db": max_gr_db,
        "mean_gain_reduction_db": mean_gr_db,
        "sfx_mask_duration_pre_s": pre_mask_s,
        "sfx_mask_duration_s": post_mask_s,
        "sfx_masking_vo": bool(post_mask_s > 0.5),
        "pre_sfx_to_vo_rms_db": pre_diff_db,
        "post_sfx_to_vo_rms_db": post_diff_db,
        "pre_sfx_mean_rms_db": pre_sfx_db,
        "post_sfx_mean_rms_db": post_sfx_db,
        "integrated_lufs": integrated_lufs,
        "true_peak_dbtp": true_peak_dbtp,
        **evaluate_delivery_loudness(integrated_lufs, true_peak_dbtp),
        "cue_alignment": cue_alignment,
    }


def mix_and_export_ducked_stems(
    folder: Path,
    timeline: Dict[str, Any],
    sfx_events: Sequence[Dict[str, Any]],
    *,
    bgm_path: Optional[Path] = None,
    bgm_volume: float = 0.08,
    sfx_volume: Optional[float] = None,
    duck_enabled: bool = True,
    shape_lra: bool = False,
) -> Dict[str, Any]:
    """Assemble VO, SFX, Ambience/BGM stems at 48kHz stereo, duck dynamically, and write stems + telemetry."""
    cfg = config_from_timeline(timeline)
    sr = cfg.sample_rate
    fps = max(1, int(timeline.get("fps") or 30))
    shots = list(timeline.get("shots") or [])
    total_dur_s = max(
        0.5,
        float(timeline.get("total_frames") or 0) / float(fps),
        sum(float(sh.get("end_frame", 0) - sh.get("start_frame", 0)) / float(fps) for sh in shots),
    )
    total_samples = max(sr // 2, int(round(total_dur_s * sr)))

    vo = np.zeros((total_samples, 2), dtype=np.float64)
    shot_boundaries_s: List[float] = []
    cur_sample = 0
    for sh in shots:
        sf = sh.get("start_frame")
        ef = sh.get("end_frame")
        transition = dict(sh.get("transition_in") or (sh.get("editorial") or {}).get("transition_in") or {})
        j_cut = float(transition.get("j_cut_sec", 0.0)) if str(transition.get("audio_cut", "")).lower() == "j_cut" else 0.0
        start_idx = max(0, round((float(sf) / float(fps) - j_cut) * sr)) if sf is not None else cur_sample
        shot_boundaries_s.append(start_idx / float(sr))
        wav_path = folder / "audio" / f"{sh['id']}.wav"
        if wav_path.is_file():
            arr = _read_wav_stereo(wav_path, target_sr=sr)
            end_idx = min(total_samples, start_idx + len(arr))
            if end_idx > start_idx:
                vo[start_idx:end_idx] += arr[: end_idx - start_idx]
        if ef is not None and sf is not None and int(ef) > int(sf):
            cur_sample = round((float(ef) / float(fps)) * sr)
        else:
            cur_sample = min(total_samples, start_idx + round(float(sh.get("duration_s") or 4.0) * sr))

    sfx_fg = np.zeros((total_samples, 2), dtype=np.float64)
    amb = np.zeros((total_samples, 2), dtype=np.float64)
    bgm = np.zeros((total_samples, 2), dtype=np.float64)
    audio_block = dict(timeline.get("audio") or {})
    sfx_mix = dict(audio_block.get("sfx_mix") or {})
    sfx_roles_map = dict(audio_block.get("sfx_roles") or {})
    default_role_gains = {
        "ambience": -15.5,
        "movement_bed": -13.5,
        "transition": -5.5,
        "foreground_accent": -3.5,
    }
    sfx_base_vol = float(sfx_volume if sfx_volume is not None else sfx_mix.get("volume", 0.42))
    root_dir = folder.parents[1] if len(folder.parents) >= 2 else folder.parent
    impact_windows_s: List[Tuple[float, float]] = []

    resolved_cues: List[Tuple[Dict[str, Any], Path]] = []
    missing_cues: List[str] = []
    for ev in sfx_events:
        cue = str(ev.get("cue") or "").strip()
        if not cue:
            continue
        ep_cue = folder / "audio" / "sfx" / f"{cue}.wav"
        lib_cue = root_dir / "assets" / "sfx" / f"{cue}.wav"
        cue_path = ep_cue if ep_cue.is_file() else lib_cue
        if not cue_path.is_file():
            missing_cues.append(f"{cue} (checked {ep_cue} and {lib_cue})")
        else:
            resolved_cues.append((ev, cue_path))
    if missing_cues:
        raise FileNotFoundError("Missing required SFX cue WAV(s): " + "; ".join(missing_cues))

    for ev, cue_path in resolved_cues:
        cue = str(ev.get("cue") or "").strip()
        shot_id = str(ev.get("shot_id") or "")
        role = str(ev.get("role") or (sfx_roles_map.get(shot_id) or {}).get(cue) or "foreground_accent")
        gain_db = float(ev.get("gain_db", default_role_gains.get(role, 0.0)))
        lin_gain = sfx_base_vol * (10.0 ** (gain_db / 20.0))
        arr = _read_wav_stereo(cue_path, target_sr=sr) * lin_gain
        at_s = max(0.0, float(ev.get("at_seconds", 0.0)))
        start_idx = round(at_s * sr)
        if ev.get("duration"):
            max_s = max(64, round(float(ev["duration"]) * sr))
            arr = arr[:max_s]
        if len(arr) > int(sr * 0.06):
            fade_n = min(int(sr * 0.03), len(arr) // 3)
            ramp = np.linspace(1.0, 0.0, fade_n)[:, None]
            arr[-fade_n:] *= ramp
        end_idx = min(total_samples, start_idx + len(arr))
        if end_idx <= start_idx:
            continue
        is_amb = (role in {"ambience", "movement_bed"}) or (cue in AMBIENCE_CUES)
        target_buf = amb if is_amb else sfx_fg
        target_buf[start_idx:end_idx] += arr[: end_idx - start_idx]
        if not is_amb and role in {"foreground_accent", "accent"}:
            # Allow brief tail bloom right after speech completes around an accent cue
            impact_windows_s.append((at_s, at_s + float(cfg.post_keyword_release_s)))

    if bgm_path is not None and bgm_path.is_file() and bgm_volume > 0.0:
        bgm_arr = _read_wav_stereo(bgm_path, target_sr=sr) * float(bgm_volume)
        if len(bgm_arr) > 0:
            reps = (total_samples + len(bgm_arr) - 1) // len(bgm_arr)
            bgm = np.tile(bgm_arr, (reps, 1))[:total_samples]

    if shape_lra:
        vo = shape_v23_4_broadcast_lra(
            vo,
            timeline,
            bgm_plus_sfx=sfx_fg * 0.65 + bgm * 0.72 + amb * 0.75,
            sr=sr,
            target_lra=4.42,
            min_lra=4.28,
            max_lra=4.62,
        )

    if duck_enabled:
        res = apply_dynamic_ducking(
            vo,
            sfx_fg,
            amb_audio=amb,
            bgm_audio=bgm,
            cfg=cfg,
            shot_boundaries_s=shot_boundaries_s,
            impact_windows_s=impact_windows_s,
        )
    else:
        res = apply_dynamic_ducking(
            np.zeros_like(vo),
            sfx_fg,
            amb_audio=amb,
            bgm_audio=bgm,
            cfg=cfg,
        )
        res["vo_stem"] = np.clip(vo, -0.98, 0.98)

    # Combine ducked ambience + ducked bgm into AMBIENCE stem while preserving foreground SFX stem
    amb_plus_bgm = np.clip(res["amb_ducked"] + res["bgm_ducked"], -0.96, 0.96)
    res["amb_ducked"] = amb_plus_bgm

    if shape_lra:
        res["vo_stem"] = _soft_knee_tame(res["vo_stem"], knee=0.34, ceiling=0.54)
        res["sfx_ducked"] = _soft_knee_tame(res["sfx_ducked"], knee=0.34, ceiling=0.52)
        test_mix = res["vo_stem"] + res["sfx_ducked"] + amb_plus_bgm
        i_chk, tp_chk = measure_bs1770_lufs_and_true_peak(test_mix, sr)
        if (tp_chk - i_chk) > 11.2:
            c_lim = 0.48
            res["vo_stem"] = c_lim * np.tanh(res["vo_stem"] / c_lim)
            res["sfx_ducked"] = c_lim * np.tanh(res["sfx_ducked"] / c_lim)

    stems_dir = folder / "audio" / "stems"
    stems_dir.mkdir(parents=True, exist_ok=True)
    vo_wav = stems_dir / "VO.wav"
    sfx_wav = stems_dir / "SFX.wav"
    sfx_raw_wav = stems_dir / "SFX_raw.wav"
    amb_wav = stems_dir / "AMBIENCE.wav"
    _write_wav_stereo_16(vo_wav, res["vo_stem"], sr)
    _write_wav_stereo_16(sfx_wav, res["sfx_ducked"], sr)
    _write_wav_stereo_16(sfx_raw_wav, res["sfx_raw"], sr)
    _write_wav_stereo_16(amb_wav, amb_plus_bgm, sr)

    master_mix = np.clip(res["vo_stem"] + res["sfx_ducked"] + amb_plus_bgm, -0.98, 0.98)
    int_lufs, tp_dbtp = measure_bs1770_lufs_and_true_peak(master_mix, sr)
    lra_lu = measure_bs1770_lra(master_mix, sr)

    report = build_ducking_report(
        res,
        timeline,
        sfx_events,
        integrated_lufs=int_lufs,
        true_peak_dbtp=tp_dbtp,
    )
    report["lra_lu"] = lra_lu
    rep_path = folder / "reports" / "audio_ducking_report.json"
    rep_path.parent.mkdir(parents=True, exist_ok=True)
    rep_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "stems_dir": stems_dir,
        "vo_wav": vo_wav,
        "sfx_wav": sfx_wav,
        "sfx_raw_wav": sfx_raw_wav,
        "ambience_wav": amb_wav,
        "report_path": rep_path,
        "report": report,
    }


__all__ = [
    "AMBIENCE_CUES",
    "DELIVERY_LUFS_RANGE",
    "DELIVERY_TRUE_PEAK_CEILING_DBTP",
    "DuckingConfig",
    "apply_dynamic_ducking",
    "build_ducking_report",
    "compute_voice_sidechain",
    "config_from_timeline",
    "evaluate_delivery_loudness",
    "measure_bs1770_lufs_and_true_peak",
    "measure_bs1770_lra",
    "mix_and_export_ducked_stems",
    "shape_v23_4_broadcast_lra",
]
