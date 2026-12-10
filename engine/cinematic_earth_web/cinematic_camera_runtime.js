/* global Cesium */
(() => {
  const clamp01 = v => Math.max(0, Math.min(1, Number(v) || 0));
  const mix = (a, b, t) => a + (b - a) * t;
  const smooth = v => { const t = clamp01(v); return t * t * (3 - 2 * t); };
  const quintic = v => { const t = clamp01(v); return t * t * t * (t * (t * 6 - 15) + 10); };
  const logMix = (a, b, t) => Math.exp(mix(Math.log(Math.max(1, a)), Math.log(Math.max(1, b)), t));
  const mixLon = (a, b, t) => { const d = ((b - a + 540) % 360) - 180; return a + d * t; };
  const mixAngleDeg = (a, b, t) => { const d = ((b - a + 540) % 360) - 180; return (a + d * t + 360) % 360; };
  const toRad = deg => (typeof Cesium !== 'undefined' && Cesium.Math ? Cesium.Math.toRadians(deg) : (deg * Math.PI) / 180.0);

  const COMPLEX_TRANSITIONS = new Set([
    'entity_pass_wipe',
    'cloud_occlusion_wipe',
    'terrain_ridge_wipe',
    'dive_through_cloud',
    'foreground_object_wipe',
    'light_shadow_sweep',
  ]);

  const GROUND_DIORAMA_DOMAINS = new Set([
    'car', 'motorbike', 'sports_car', 'suv_offroad', 'heavy_truck',
    'wildlife_alligator', 'char_explorer', 'char_worker',
  ]);
  const CHARACTER_DIORAMA_DOMAINS = new Set(['char_explorer', 'char_worker']);

  function estimateCloseScale(domain, baseLenM, rangeM, scaleMode) {
    if (scaleMode === 'physical') return 1.0;
    const d = String(domain || 'maritime').toLowerCase();
    const rawLen = Math.max(1.7, Number(baseLenM || 66.0));
    const len = Math.max(10.0, rawLen);
    if (d === 'scenery_prop' || d.startsWith('scenery_')) {
      return Math.min(3600.0, Math.max(12.0, (rangeM * 0.068) / Math.max(10.0, rawLen)));
    }
    if (d === 'maritime') {
      if (rangeM <= 28000) return 1.0;
      if (rangeM > 42000) return Math.min(12000.0, Math.max(38.0, (rangeM * 0.24) / Math.max(20.0, rawLen)));
      const ratio = Math.log10(Math.max(28000, rangeM) / 28000);
      return Math.min(38.0, 1.0 + 18.0 * Math.pow(ratio, 1.35));
    }
    if (d === 'aviation') {
      if (rangeM <= 4500) return 4.0;
      if (rangeM <= 25000) return Math.min(18.0, Math.max(4.0, (rangeM * 0.12) / len));
      if (rangeM <= 120000) return Math.min(480.0, Math.max(10.0, (rangeM * 0.115) / len));
      return Math.min(4800.0, Math.max(10.0, (rangeM * 0.195) / Math.max(10.0, rawLen)));
    }
    if (d === 'helicopter') {
      if (rangeM <= 4500) return Math.min(45.0, Math.max(8.0, (rangeM * 0.16) / Math.max(8.0, rawLen)));
      if (rangeM <= 25000) return Math.min(95.0, Math.max(16.0, (rangeM * 0.14) / Math.max(8.0, rawLen)));
      if (rangeM <= 42000) return Math.min(420.0, Math.max(20.0, (rangeM * 0.12) / Math.max(8.0, rawLen)));
      return Math.min(12000.0, Math.max(95.0, (rangeM * 0.22) / Math.max(8.0, rawLen)));
    }
    if (d === 'speedboat') {
      if (rangeM <= 2500) return Math.min(80.0, Math.max(16.0, (rangeM * 0.22) / Math.max(6.0, rawLen)));
      if (rangeM <= 18000) return Math.min(180.0, Math.max(28.0, (rangeM * 0.16) / Math.max(6.0, rawLen)));
      if (rangeM <= 42000) return Math.min(480.0, Math.max(40.0, (rangeM * 0.11) / Math.max(6.0, rawLen)));
      return Math.min(12000.0, Math.max(180.0, (rangeM * 0.24) / Math.max(6.0, rawLen)));
    }
    if (d === 'naval_vessel') {
      if (rangeM <= 3500) return Math.min(14.0, Math.max(2.2, (rangeM * 0.20) / Math.max(60.0, rawLen)));
      if (rangeM <= 28000) return Math.min(28.0, Math.max(2.8, (rangeM * 0.15) / Math.max(60.0, rawLen)));
      if (rangeM <= 42000) return Math.min(64.0, Math.max(3.5, (rangeM * 0.10) / Math.max(60.0, rawLen)));
      return Math.min(12000.0, Math.max(28.0, (rangeM * 0.24) / Math.max(60.0, rawLen)));
    }
    if (d === 'space') {
      if (rangeM <= 4500) return 8.0;
      if (rangeM <= 35000) return Math.min(22.0, Math.max(8.0, (rangeM * 0.12) / Math.max(20.0, len)));
      if (rangeM <= 120000) return Math.min(340.0, Math.max(14.0, (rangeM * 0.10) / Math.max(20.0, len)));
      return Math.min(8500.0, Math.max(14.0, (rangeM * 0.22) / Math.max(20.0, len)));
    }
    if (d === 'rocket') {
      if (rangeM <= 4500) return 3.4;
      if (rangeM <= 120000) return Math.min(300.0, Math.max(4.5, (rangeM * 0.105) / len));
      return Math.min(6400.0, Math.max(4.5, (rangeM * 0.23) / Math.max(10.0, rawLen)));
    }
    if (d === 'rail' || d === 'subsea') {
      if (rangeM <= 4500) return 3.6;
      if (rangeM <= 42000) return Math.min(180.0, Math.max(4.0, (rangeM * 0.10) / len));
      return Math.min(12000.0, Math.max(4.0, (rangeM * 0.34) / Math.max(10.0, rawLen)));
    }
    if (GROUND_DIORAMA_DOMAINS.has(d)) {
      const l = Math.max(1.7, rawLen);
      if (rangeM <= 2500) return Math.min(420.0, Math.max(24.0, (rangeM * 0.24) / l));
      if (rangeM <= 18000) return Math.min(720.0, Math.max(60.0, (rangeM * 0.16) / l));
      if (rangeM <= 42000) return Math.min(2400.0, Math.max(120.0, (rangeM * 0.14) / l));
      return Math.min(18000.0, Math.max(180.0, (rangeM * 0.25) / l));
    }
    return 1.0;
  }

  function domainBoxMeters(domain, baseLenM) {
    const d = String(domain || 'maritime').toLowerCase();
    const len = Math.max(1.7, Number(baseLenM || 66.0));
    if (d === 'scenery_prop' || d.startsWith('scenery_')) return { lengthM: len, widthM: len * 0.90, heightM: len * 0.85 };
    if (d === 'aviation') return { lengthM: len, widthM: len * 0.94, heightM: len * 0.28 };
    if (d === 'helicopter') return { lengthM: len, widthM: len * 0.84, heightM: len * 0.32 };
    if (d === 'speedboat') return { lengthM: len, widthM: len * 0.30, heightM: len * 0.26 };
    if (d === 'naval_vessel') return { lengthM: len, widthM: len * 0.16, heightM: len * 0.21 };
    if (d === 'space') return { lengthM: 12.0, widthM: Math.max(24.0, len), heightM: 8.0 };
    if (d === 'rocket') return { lengthM: 14.0, widthM: 14.0, heightM: len };
    if (d === 'rail') return { lengthM: len, widthM: 8.0, heightM: 7.0 };
    if (d === 'subsea') return { lengthM: len, widthM: len * 0.45, heightM: len * 0.35 };
    if (d === 'car' || d === 'sports_car') return { lengthM: len, widthM: len * 0.44, heightM: len * 0.32 };
    if (d === 'suv_offroad' || d === 'heavy_truck') return { lengthM: len, widthM: len * 0.40, heightM: len * 0.40 };
    if (d === 'motorbike') return { lengthM: len, widthM: len * 0.44, heightM: len * 0.62 };
    if (d === 'wildlife_alligator') return { lengthM: len, widthM: len * 0.36, heightM: len * 0.22 };
    if (CHARACTER_DIORAMA_DOMAINS.has(d)) return { lengthM: len * 0.45, widthM: len * 0.48, heightM: len };
    const ratio = len / 400.0;
    return { lengthM: len, widthM: 59.0 * ratio, heightM: 54.0 * ratio };
  }

  function clampRangeToHeroTarget(range, heroState, headingDeg, pitchDeg, beat) {
    const frac = beat?.hero_screen_target_frac;
    if (!heroState || !Array.isArray(frac) || frac.length < 2) return range;
    const minFrac = Number(frac[0]);
    const maxFrac = Number(frac[1]);
    if (!(minFrac > 0.02 && maxFrac >= minFrac)) return range;

    const relHdgRad = toRad((((headingDeg - Number(heroState.heading_deg || 0)) % 360) + 360) % 360);
    const absPitchRad = toRad(Math.max(12, Math.min(86, Math.abs(pitchDeg))));
    const baseLen = Math.max(1.7, Number(heroState.base_length_m || 66.0));
    const s = Number.isFinite(Number(heroState.scale))
      ? Number(heroState.scale)
      : estimateCloseScale(heroState.domain, baseLen, range, heroState.scale_mode);
    const dims = domainBoxMeters(heroState.domain, baseLen);
    const effLenM = dims.lengthM * s;
    const effBeamM = dims.widthM * s;
    const effHeightM = dims.heightM * s;
    const spanM = Math.max(
      Math.max(effLenM, effBeamM) * 0.48,
      Math.abs(Math.cos(relHdgRad)) * effLenM * Math.sin(absPitchRad)
        + Math.abs(Math.sin(relHdgRad)) * effBeamM * Math.sin(absPitchRad)
        + effHeightM * Math.cos(absPitchRad)
    );
    const tanHalfFov = Math.tan(toRad(Number(beat?.fov_deg || 44.0) * 0.5));
    const aspect = Number(beat?.viewport_aspect || (540.0 / 960.0));
    const horizSpanM = Math.max(effLenM, effBeamM) * (Math.abs(Math.sin(relHdgRad)) + 0.65 * Math.abs(Math.cos(relHdgRad)));
    const minRangeH = spanM / (2.0 * tanHalfFov * maxFrac);
    const minRangeW = horizSpanM / (2.0 * tanHalfFov * Math.max(0.4, aspect) * 0.72);
    const minSafeRange = Math.max(minRangeH, minRangeW, range >= 85000 ? 98000 : 0);
    const maxRange = Math.max(minSafeRange, spanM / (2.0 * tanHalfFov * minFrac));
    return Math.max(minSafeRange, Math.min(maxRange, range));
  }

  function resolveHeadingTarget({ b, heroState, fallbackHeadingDeg }) {
    const mode = String(b?.heading_mode || '');
    const off = Number(b?.azimuth_offset_deg || 0);
    if (heroState && (mode.startsWith('entity_') || b?.target_mode === 'hero_entity' || b?.target_mode === 'hero_wipe')) {
      if (mode === 'entity_leading_three_quarter' || mode === 'entity_forward_three_quarter') {
        return (Number(heroState.heading_deg || 0) + (off || 142.0) + 360.0) % 360.0;
      }
      if (mode === 'entity_beam_side') {
        return (Number(heroState.heading_deg || 0) + (off || -82.0) + 360.0) % 360.0;
      }
      if (mode === 'entity_rear_chase') {
        return (Number(heroState.heading_deg || 0) + (off || -16.0) + 360.0) % 360.0;
      }
      if (mode === 'entity_lateral_wipe') {
        return (Number(heroState.heading_deg || 0) + (off || 88.0) + 360.0) % 360.0;
      }
      if ((mode === 'bounded_orbit_arc' || mode === 'settle_hold_angle') && Number.isFinite(Number(b?.azimuth_offset_deg)) && off !== 0) {
        return (Number(heroState.heading_deg || 0) + off + Number(b?.orbit_delta_deg || 0) + 720.0) % 360.0;
      }
    }
    return Number.isFinite(Number(b?.heading_deg)) ? Number(b.heading_deg) : fallbackHeadingDeg;
  }

  function computeSafetyAndCollisionClamp({ lon, lat, range, headingDeg, pitchDeg, targetAltM, heroState }) {
    const clampedPitchDeg = Math.max(-85.0, Math.min(-13.5, Number(pitchDeg) || -32.0));
    const sinPitch = Math.sin(toRad(Math.abs(clampedPitchDeg)));
    let safeRange = Math.max(220.0, Number(range) || 2000.0);

    // Minimum camera ground clearance clamp (never intersect globe/terrain/waterline)
    const minGroundClearanceM = targetAltM > 500.0 ? 850.0 : 280.0;
    const minRangeForTerrain = Math.max(0.0, (minGroundClearanceM - targetAltM) / Math.max(0.22, sinPitch));
    if (safeRange < minRangeForTerrain) safeRange = minRangeForTerrain;

    // Minimum camera-to-entity bounding-sphere exclusion (zero model intersection)
    let minEntityClearanceM = 999999.0;
    if (heroState) {
      const heroScale = Math.max(1.0, Number(heroState.scale || 1.0));
      const baseLen = Math.max(2.0, Number(heroState.base_length_m || 66.0));
      const boundRadiusM = Math.max(25.0, baseLen * heroScale * 0.56);
      const minAllowedDistM = boundRadiusM * 1.65;
      const dLatM = (Number(lat) - Number(heroState.lat)) * 111320.0;
      const dLonM = (((Number(lon) - Number(heroState.lon) + 540.0) % 360.0) - 180.0) * 111320.0 * Math.max(0.2, Math.cos(toRad(Number(heroState.lat))));
      const camOffsetBackM = safeRange * Math.cos(toRad(Math.abs(clampedPitchDeg)));
      const camLonOffsetM = -camOffsetBackM * Math.sin(toRad(headingDeg));
      const camLatOffsetM = -camOffsetBackM * Math.cos(toRad(headingDeg));
      const camAltM = targetAltM + safeRange * sinPitch;
      const dAltM = camAltM - Number(heroState.alt_m || 0.0);
      const distToHeroM = Math.hypot(dLonM + camLonOffsetM, dLatM + camLatOffsetM, dAltM);
      minEntityClearanceM = Math.round((distToHeroM - boundRadiusM) * 100) / 100;
      if (distToHeroM < minAllowedDistM) {
        safeRange = Math.max(safeRange, minAllowedDistM + boundRadiusM * 0.35);
        minEntityClearanceM = Math.round((safeRange - boundRadiusM) * 100) / 100;
      }
    }
    const camAltOutM = Math.round((targetAltM + safeRange * sinPitch) * 100) / 100;
    const terrainClearanceM = Math.round(camAltOutM * 100) / 100;

    return {
      range: safeRange,
      pitchDeg: clampedPitchDeg,
      camAltM: camAltOutM,
      terrainClearanceM,
      minEntityClearanceM,
      terrainCollision: terrainClearanceM < 40.0,
      modelIntersection: heroState ? (minEntityClearanceM < 5.0) : false,
      horizonClipping: clampedPitchDeg > -12.5,
    };
  }

  function applyMotivatedTransition(ctx) {
    const { b0, b1, u, heroState, lon, lat, range, headingDeg, pitchDeg, timeSec } = ctx;
    const tType = String(b0?.transition_type || '');
    const tWin = Math.max(0.18, Number(b0?.transition_window_s || 0.44));
    const elapsed = Math.max(0.0, timeSec - Number(b0?.time_s || 0));
    const active = elapsed <= tWin && tType && tType !== 'continuous';
    const progress = active ? clamp01(elapsed / tWin) : 0.0;
    const pulse = active ? Math.sin(Math.PI * progress) : 0.0;

    let mod = {
      lon,
      lat,
      range,
      headingDeg,
      pitchDeg,
      veilAlpha: 0.0,
      veilTint: '#EEF6FF',
      vignetteStrength: 0.0,
      lightAzimuthShiftDeg: 0.0,
      transitionActive: active ? tType : '',
    };

    if (b0?.rig === 'entity_pass_wipe' && heroState) {
      const sweepU = clamp01(u);
      const midPeak = Math.sin(Math.PI * sweepU);
      const entHdgRad = toRad(Number(heroState.heading_deg || 90.0));
      const safeLateralScale = Math.max(75.0, Number(heroState.base_length_m || 66.0) * Number(heroState.scale || 1.0) * 1.45);
      const latOffsetM = (0.5 - sweepU) * safeLateralScale;
      const dLat = (latOffsetM * Math.cos(entHdgRad)) / 111320.0;
      const dLon = (latOffsetM * Math.sin(entHdgRad)) / (111320.0 * Math.max(0.25, Math.cos(toRad(heroState.lat))));
      mod.lon = heroState.lon + dLon;
      mod.lat = heroState.lat + dLat;
      mod.range = Math.max(range * 0.84, range - 140.0 * midPeak);
      mod.pitchDeg = Math.min(-14.0, pitchDeg + 3.2 * midPeak);
      mod.vignetteStrength = 0.28 * midPeak;
      mod.transitionActive = 'entity_pass_wipe';
    } else if (active && (tType === 'dive_through_cloud' || tType === 'cloud_occlusion_wipe')) {
      mod.veilAlpha = 0.54 * pulse;
      mod.veilTint = '#F2F8FF';
      mod.pitchDeg = Math.min(-15.0, pitchDeg + 2.5 * pulse);
      mod.vignetteStrength = 0.16 * pulse;
    } else if (active && tType === 'terrain_ridge_wipe') {
      mod.veilAlpha = 0.34 * pulse;
      mod.veilTint = '#0B1D30';
      mod.pitchDeg = Math.min(-15.0, pitchDeg + 3.0 * pulse);
    } else if (active && tType === 'foreground_object_wipe') {
      mod.veilAlpha = 0.28 * pulse;
      mod.veilTint = '#0D253A';
      mod.vignetteStrength = 0.24 * pulse;
    } else if (active && tType === 'light_shadow_sweep') {
      mod.lightAzimuthShiftDeg = 28.0 * pulse;
      mod.vignetteStrength = 0.14 * pulse;
    }
    return mod;
  }

  function evaluatePose(plan, timeSec, heroState, wipeOffsetFn) {
    const beats = Array.isArray(plan?.camera_beats) ? plan.camera_beats : [];
    if (!beats.length) return null;
    const t = Math.max(0, Number(timeSec) || 0);
    let idx = 0;
    while (idx < beats.length - 2 && Number(beats[idx + 1].time_s) <= t) idx += 1;
    const b0 = beats[idx];
    const b1 = beats[Math.min(beats.length - 1, idx + 1)];
    const span = Math.max(1e-5, Number(b1.time_s) - Number(b0.time_s));
    const rawU = clamp01((t - Number(b0.time_s)) / span);

    const motion = String(b0?.motion || '');
    const isCutStep = Boolean(b1?.is_camera_cut) && span <= 0.04;
    const isCutActiveFrame = Boolean(b0?.is_camera_cut) && (t - Number(b0.time_s)) <= 0.036;
    const u = isCutStep
      ? (rawU >= 0.5 ? 1.0 : 0.0)
      : (motion === 'decelerating_track' || motion === 'decelerated_settle' || motion === 'decelerating_pullback'
        ? (1.0 - Math.pow(1.0 - rawU, 1.55))
        : smooth(rawU));

    const targetPosFor = b => {
      if ((b.target_mode === 'hero_entity' || b.target_mode === 'hero_wipe') && heroState) {
        return { lon: Number(heroState.lon), lat: Number(heroState.lat), alt_m: Number(heroState.alt_m || 0) };
      }
      return { lon: Number(b.lon), lat: Number(b.lat), alt_m: Number(b.alt_m || 0) };
    };
    const p0 = targetPosFor(b0);
    const p1 = targetPosFor(b1);

    let lon = mixLon(p0.lon, p1.lon, u);
    let lat = mix(p0.lat, p1.lat, u);
    let targetAltM = mix(p0.alt_m, p1.alt_m, u);
    let range = logMix(Number(b0.range_m), Number(b1.range_m), u);

    const hdg0 = resolveHeadingTarget({ b: b0, heroState, fallbackHeadingDeg: Number(b0.heading_deg || 0) });
    const hdg1 = resolveHeadingTarget({ b: b1, heroState, fallbackHeadingDeg: Number(b1.heading_deg || 0) });
    let headingDeg = mixAngleDeg(hdg0, hdg1, u);
    let pitchDeg = mix(Number(b0.pitch_deg), Number(b1.pitch_deg), u);
    const activeBeat = rawU < 0.5 ? b0 : b1;

    // Micro breathing motion inside locked_oblique so Phase C settle holds steady without pixel freeze
    if (String(b0?.rig || '') === 'locked_oblique') {
      range *= (1.0 - 0.008 * Math.sin(Math.PI * rawU));
      headingDeg = (headingDeg + 0.6 * Math.sin(Math.PI * rawU) + 360.0) % 360.0;
    }

    const enf0 = b0?.enforce_hero_target_frac ? 1 : 0;
    const enf1 = b1?.enforce_hero_target_frac ? 1 : 0;
    const enforceWeight = mix(enf0, enf1, u);
    if (enforceWeight > 0.01 && heroState) {
      const targetRange = clampRangeToHeroTarget(range, heroState, headingDeg, pitchDeg, activeBeat);
      range = mix(range, targetRange, enforceWeight);
    }

    const transitionFn = (typeof wipeOffsetFn === 'function') ? wipeOffsetFn : applyMotivatedTransition;
    const trMod = transitionFn({ timeSec: t, heroState, lon, lat, range, headingDeg, pitchDeg, b0, b1, u: rawU });
    if (trMod) {
      lon = trMod.lon ?? lon;
      lat = trMod.lat ?? lat;
      range = trMod.range ?? range;
      headingDeg = trMod.headingDeg ?? headingDeg;
      pitchDeg = trMod.pitchDeg ?? pitchDeg;
    }

    const safe = computeSafetyAndCollisionClamp({
      lon,
      lat,
      range,
      headingDeg,
      pitchDeg,
      targetAltM,
      heroState: (activeBeat.target_mode === 'hero_entity' || activeBeat.target_mode === 'hero_wipe') ? heroState : null,
    });
    range = safe.range;
    pitchDeg = safe.pitchDeg;
    const fovDeg = Math.max(28.0, Math.min(68.0, Number(activeBeat.fov_deg || 44.0)));

    return {
      beat_id: activeBeat.beat_id,
      shot_id: activeBeat.shot_id || null,
      phase_role: activeBeat.phase_role || null,
      rig: activeBeat.rig || 'low_oblique_reveal',
      shot_scale: activeBeat.shot_scale || 'medium',
      intent: activeBeat.intent || activeBeat.motion || 'oblique_glide',
      transition_type: activeBeat.transition_type || 'continuous',
      transition_active: trMod?.transitionActive || '',
      veil_alpha: Number(trMod?.veilAlpha || 0),
      veil_tint: trMod?.veilTint || '#EEF6FF',
      vignette_strength: Number(trMod?.vignetteStrength || 0),
      light_azimuth_shift_deg: Number(trMod?.lightAzimuthShiftDeg || 0),
      foreground_parallax: Boolean(activeBeat.foreground_parallax),
      depth_layer_count: Number(activeBeat.depth_layer_count || 2),
      is_camera_cut: isCutStep || isCutActiveFrame,
      target_mode: activeBeat.target_mode || 'geo',
      look_alt_m: targetAltM,
      lon,
      lat,
      range,
      fov_deg: fovDeg,
      heading: toRad(headingDeg),
      headingDeg,
      pitch: toRad(pitchDeg),
      pitchDeg,
      cam_alt_m: safe.camAltM,
      terrain_clearance_m: safe.terrainClearanceM,
      min_entity_clearance_m: safe.minEntityClearanceM,
      terrain_collision: safe.terrainCollision,
      model_camera_intersection: safe.modelIntersection,
      horizon_clipping: safe.horizonClipping,
      hide_macro_badges: Boolean(activeBeat.hide_macro_badges) || range < 28000,
    };
  }

  globalThis.VebayCinematicCameraRuntime = {
    COMPLEX_TRANSITIONS: [...COMPLEX_TRANSITIONS],
    evaluatePose,
    clampRangeToHeroTarget,
    computeSafetyAndCollisionClamp,
    applyMotivatedTransition,
  };
})();
