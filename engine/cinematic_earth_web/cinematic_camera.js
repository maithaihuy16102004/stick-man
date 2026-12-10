/* global Cesium */
(() => {
  const clamp01 = v => Math.max(0, Math.min(1, Number(v) || 0));
  const mix = (a, b, t) => a + (b - a) * t;
  const smooth = v => { const t = clamp01(v); return t * t * (3 - 2 * t); };
  const logMix = (a, b, t) => Math.exp(mix(Math.log(Math.max(1, a)), Math.log(Math.max(1, b)), t));
  const mixLon = (a, b, t) => { const d = ((b - a + 540) % 360) - 180; return a + d * t; };
  const mixAngleDeg = (a, b, t) => { const d = ((b - a + 540) % 360) - 180; return (a + d * t + 360) % 360; };
  const toRad = deg => (typeof Cesium !== 'undefined' && Cesium.Math ? Cesium.Math.toRadians(deg) : (deg * Math.PI) / 180.0);

  function applySpatialTransition(ctx) {
    if (!ctx || !ctx.heroState) return null;
    const { b0, b1, u, heroState, range, headingDeg, pitchDeg } = ctx;
    const tType = String(b0?.transition_type || b1?.transition_type || '');
    if (tType !== 'entity_pass_wipe') return null;

    if (b0?.beat_id === 'B3_WIPE_IN') {
      const midPeak = Math.sin(Math.PI * clamp01(u));
      const shipHdgRad = toRad(Number(heroState.heading_deg || 120));
      const lateralOffsetM = (0.5 - clamp01(u)) * 85.0;
      const dLat = (lateralOffsetM * Math.cos(shipHdgRad)) / 111320.0;
      const dLon = (lateralOffsetM * Math.sin(shipHdgRad)) / (111320.0 * Math.max(0.2, Math.cos(toRad(heroState.lat))));
      return {
        lon: heroState.lon + dLon,
        lat: heroState.lat + dLat,
        range: Math.max(1180, range - 180 * midPeak),
        headingDeg,
        pitchDeg: Math.min(-12, pitchDeg + 3.0 * midPeak),
      };
    }
    return null;
  }

  function clampRangeToHeroTarget(range, heroState, headingDeg, pitchDeg, beat) {
    const frac = beat?.hero_screen_target_frac;
    if (!heroState || !Array.isArray(frac) || frac.length < 2) return range;
    const minFrac = Number(frac[0]);
    const maxFrac = Number(frac[1]);
    if (!(minFrac > 0.02 && maxFrac >= minFrac)) return range;

    const relHdgRad = toRad((((headingDeg - Number(heroState.heading_deg || 0)) % 360) + 360) % 360);
    const absPitchRad = toRad(Math.max(10, Math.min(89, Math.abs(pitchDeg))));
    const s = Number(heroState.scale || 1.0);
    const baseLen = Math.max(10.0, Number(heroState.base_length_m || 400.0));
    const ratio = baseLen / 400.0;
    const effLenM = baseLen * s;
    const effBeamM = 59.0 * ratio * s;
    const effHeightM = 54.0 * ratio * s;
    const spanM = Math.max(
      85.0 * ratio * s,
      Math.abs(Math.cos(relHdgRad)) * effLenM * Math.sin(absPitchRad)
        + Math.abs(Math.sin(relHdgRad)) * effBeamM * Math.sin(absPitchRad)
        + effHeightM * Math.cos(absPitchRad)
    );
    const tanHalfFov = Math.tan(toRad(Number(beat.fov_deg || 44.0) * 0.5));
    const minRange = spanM / (2.0 * tanHalfFov * maxFrac);
    const maxRange = spanM / (2.0 * tanHalfFov * minFrac);
    return Math.max(minRange, Math.min(maxRange, range));
  }

  function evaluatePose(plan, timeSec, heroState, wipeOffsetFn) {
    const beats = Array.isArray(plan?.camera_beats) ? plan.camera_beats : [];
    if (!beats.length) return null;
    if (plan?.camera_plan && globalThis.VebayCinematicCameraRuntime?.evaluatePose) {
      return globalThis.VebayCinematicCameraRuntime.evaluatePose(plan, timeSec, heroState, wipeOffsetFn);
    }
    const t = Math.max(0, Number(timeSec) || 0);
    let idx = 0;
    while (idx < beats.length - 2 && Number(beats[idx + 1].time_s) <= t) idx += 1;
    const b0 = beats[idx];
    const b1 = beats[Math.min(beats.length - 1, idx + 1)];
    const span = Math.max(1e-5, Number(b1.time_s) - Number(b0.time_s));
    const rawU = clamp01((t - Number(b0.time_s)) / span);
    const u = smooth(rawU);

    const targetPosFor = b => {
      if ((b.target_mode === 'hero_entity' || b.target_mode === 'hero_wipe') && heroState) {
        return { lon: Number(heroState.lon), lat: Number(heroState.lat) };
      }
      return { lon: Number(b.lon), lat: Number(b.lat) };
    };
    const p0 = targetPosFor(b0);
    const p1 = targetPosFor(b1);

    let lon = mixLon(p0.lon, p1.lon, u);
    let lat = mix(p0.lat, p1.lat, u);
    let range = logMix(Number(b0.range_m), Number(b1.range_m), u);
    let headingDeg = mixAngleDeg(Number(b0.heading_deg), Number(b1.heading_deg), u);
    let pitchDeg = mix(Number(b0.pitch_deg), Number(b1.pitch_deg), u);
    const activeBeat = rawU < 0.5 ? b0 : b1;

    const enf0 = b0?.enforce_hero_target_frac ? 1 : 0;
    const enf1 = b1?.enforce_hero_target_frac ? 1 : 0;
    const enforceWeight = mix(enf0, enf1, u);
    if (enforceWeight > 0.01 && heroState) {
      const targetRange = clampRangeToHeroTarget(range, heroState, headingDeg, pitchDeg, activeBeat);
      range = mix(range, targetRange, enforceWeight);
    }

    const transitionFn = (typeof wipeOffsetFn === 'function') ? wipeOffsetFn : applySpatialTransition;
    const spatialMod = transitionFn({ timeSec: t, heroState, lon, lat, range, headingDeg, pitchDeg, b0, b1, u: rawU });
    if (spatialMod) {
      lon = spatialMod.lon ?? lon;
      lat = spatialMod.lat ?? lat;
      range = spatialMod.range ?? range;
      headingDeg = spatialMod.headingDeg ?? headingDeg;
      pitchDeg = spatialMod.pitchDeg ?? pitchDeg;
    }

    return {
      beat_id: activeBeat.beat_id,
      intent: activeBeat.intent,
      transition_type: activeBeat.transition_type,
      target_mode: activeBeat.target_mode || 'geo',
      lon,
      lat,
      range,
      heading: toRad(headingDeg),
      headingDeg,
      pitch: toRad(Math.max(-89.0, Math.min(-10.0, pitchDeg))),
      pitchDeg,
      hide_macro_badges: Boolean(activeBeat.hide_macro_badges) || range < 28000,
    };
  }

  globalThis.VebaySpatialTransitions = { applySpatialTransition };
  globalThis.VebayCinematicCamera = { evaluatePose, clampRangeToHeroTarget };
})();
