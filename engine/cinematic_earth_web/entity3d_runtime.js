/* global Cesium */
(() => {
  const clamp01 = v => Math.max(0, Math.min(1, Number(v) || 0));
  const mix = (a, b, t) => a + (b - a) * t;
  const smooth = v => { const t = clamp01(v); return t * t * (3 - 2 * t); };
  const mixLon = (a, b, t) => { const d = ((b - a + 540) % 360) - 180; return a + d * t; };
  const mixAngleDeg = (a, b, t) => { const d = ((b - a + 540) % 360) - 180; return (a + d * t + 360) % 360; };
  const toRad = deg => (typeof Cesium !== 'undefined' && Cesium.Math ? Cesium.Math.toRadians(deg) : (deg * Math.PI) / 180.0);

  const BLOCKY_BACK_S = 1.15;
  function easeOutBack106(u) {
    const t = clamp01(u) - 1.0;
    return 1.0 + (BLOCKY_BACK_S + 1.0) * (t * t * t) + BLOCKY_BACK_S * (t * t);
  }
  function easeInCubic(u) {
    const t = clamp01(u);
    return t * t * t;
  }
  function evaluateBlockyTransition(animT, activeStartS, activeEndS, opts = {}) {
    const delay = Math.max(0, Number(opts?.enter_delay_s ?? 0));
    const t0 = Number(activeStartS || 0) + delay;
    const t1 = Number(activeEndS || 0);
    const span = t1 - t0;
    if (span <= 1e-4 || animT <= t0 || animT >= t1) {
      return { scale_mul: 0.0, alpha: 0.0, sink_frac: 1.0, reveal: 0.0 };
    }
    const eDur = Math.min(Math.max(0.05, Number(opts?.enter_dur_s ?? 0.45)), span * 0.55);
    const dissolve = opts?.dissolve_before_exit !== false;
    const xDur = dissolve ? Math.min(Math.max(0.05, Number(opts?.exit_dur_s ?? 0.35)), span * 0.45) : 0.0;
    const enterU = clamp01((animT - t0) / eDur);
    const enterScale = easeOutBack106(enterU);
    const enterAlpha = clamp01(enterU / 0.38);
    let exitMul = 1.0;
    if (xDur > 0.0) {
      const exitU = clamp01((animT - (t1 - xDur)) / xDur);
      exitMul = 1.0 - easeInCubic(exitU);
    }
    const scaleMul = Math.max(0.0, enterScale * exitMul);
    const alpha = clamp01(enterAlpha * exitMul);
    const sinkFrac = Math.max(0.0, 1.0 - Math.min(1.0, enterScale));
    const reveal = clamp01((animT - t0) / Math.max(0.25, span * 0.65)) * exitMul;
    return { scale_mul: scaleMul, alpha, sink_frac: sinkFrac, reveal };
  }

  function boxesOverlap(a, b, margin = 2) {
    if (!a || !b) return false;
    return !(a.maxX + margin <= b.minX || b.maxX + margin <= a.minX || a.maxY + margin <= b.minY || b.maxY + margin <= a.minY);
  }

  /**
   * Pure multi-resolution HUD/pill collision solver (usable in browser & Node tests).
   * Enforces buffered safe zone [0.135*W, 0.865*W, 0.165*H, 0.785*H] strictly inside cyan box [0.10, 0.15, 0.90, 0.80].
   */
  function solveHudLayout({ candidates = [], heroScreenBox = null, widthPx = 540, heightPx = 960 } = {}) {
    const W = Math.max(1, Number(widthPx) || 540);
    const H = Math.max(1, Number(heightPx) || 960);
    const uiScale = Math.max(0.75, W / 540.0);
    // A002: Enforce generous right & left breathing room inside cyan safe box [0.10..0.90] and bottom margin above 0.80H
    const safe = { minX: W * 0.145, maxX: W * 0.835, minY: H * 0.165, maxY: H * 0.752 };

    const topReserved = { minX: 0, maxX: W, minY: 0, maxY: H * 0.260 };
    let heroReserved = null;
    if (heroScreenBox && Number.isFinite(heroScreenBox.minX) && Number.isFinite(heroScreenBox.minY)) {
      const pad = 8 * uiScale;
      heroReserved = {
        minX: heroScreenBox.minX - pad,
        maxX: heroScreenBox.maxX + pad,
        minY: heroScreenBox.minY - pad,
        maxY: heroScreenBox.maxY + pad,
      };
    }

    const ordered = [...candidates].sort((a, b) => Number(b.priority || 0) - Number(a.priority || 0));
    const placedItems = [];
    const placements = {};
    const defaultShiftsY = [0, -42, 42, -84, 84, -126, 126];
    const defaultShiftsX = [0, -48, 48];
    const sanitizeOffsets = (arr, fallback, limitPx = 320) => {
      if (!Array.isArray(arr)) return fallback;
      const cleaned = arr
        .filter(v => v !== null && v !== '' && typeof v !== 'boolean')
        .map(Number)
        .filter(v => Number.isFinite(v) && Math.abs(v) <= limitPx);
      return cleaned.length ? cleaned : fallback;
    };

    for (const c of ordered) {
      if (!c || !c.id) continue;
      if (c.enabled === false) {
        placements[c.id] = { id: c.id, visible: false, x: 0, y: 0, box: null };
        continue;
      }
      const ignoreHero = Boolean(c.ignoreHeroExclusion);
      const rawMinXFrac = (c.minXFrac !== undefined && c.minXFrac !== null && c.minXFrac !== '') ? Number(c.minXFrac) : NaN;
      const rawMaxXFrac = (c.maxXFrac !== undefined && c.maxXFrac !== null && c.maxXFrac !== '') ? Number(c.maxXFrac) : NaN;
      const minXBound = Number.isFinite(rawMinXFrac) ? Math.max(safe.minX, W * rawMinXFrac) : safe.minX;
      const maxXBound = Number.isFinite(rawMaxXFrac) ? Math.min(safe.maxX, W * rawMaxXFrac) : safe.maxX;
      const candMinX = Math.min(safe.maxX, Math.max(safe.minX, minXBound));
      const candMaxX = Math.max(candMinX, Math.min(safe.maxX, maxXBound));
      const rawReqW = Math.max(24, Number(c.width || 120));
      const rawReqH = Math.max(18, Number(c.height || 28));
      if (rawReqW > (candMaxX - candMinX) + 0.5 || rawReqH > (safe.maxY - safe.minY) + 0.5) {
        placements[c.id] = { id: c.id, visible: false, x: 0, y: 0, box: null };
        continue;
      }
      const w = rawReqW;
      const h = rawReqH;
      const minCx = candMinX + w * 0.5;
      const maxCx = Math.max(minCx, candMaxX - w * 0.5);
      const rawMinCy = Math.max(safe.minY + h * 0.5, Number(c.minYFrac ?? 0.26) * H + h * 0.5);
      const rawMaxCy = Math.min(safe.maxY - h * 0.5, Number(c.maxYFrac ?? 0.750) * H - h * 0.5);
      if (rawMinCy > rawMaxCy) {
        placements[c.id] = { id: c.id, visible: false, x: 0, y: 0, box: null };
        continue;
      }
      const minCy = rawMinCy;
      const maxCy = rawMaxCy;

      const shiftsY = sanitizeOffsets(c.shiftOffsetsY, defaultShiftsY, Math.max(160, Math.round(H * 0.35)));
      // T234: Respect caller-provided horizontal offsets instead of discarding shiftOffsetsX
      const shiftsX = c.allowHorizontalShift === false
        ? [0]
        : sanitizeOffsets(c.shiftOffsetsX, defaultShiftsX, Math.max(140, Math.round(W * 0.35)));
      let chosen = null;

      for (const dy of shiftsY) {
        for (const dx of shiftsX) {
          const cx = Math.max(minCx, Math.min(maxCx, Number(c.x || W * 0.5) + dx * uiScale));
          const cy = Math.max(minCy, Math.min(maxCy, Number(c.y || H * 0.5) + dy * uiScale));
          const box = { minX: cx - w * 0.5, maxX: cx + w * 0.5, minY: cy - h * 0.5, maxY: cy + h * 0.5 };
          const hitsTop = boxesOverlap(box, topReserved, 2);
          const hitsHero = !ignoreHero && heroReserved ? boxesOverlap(box, heroReserved, 2) : false;
          const hitsPlaced = placedItems.some(pb => boxesOverlap(box, pb.box, 2));
          if (!hitsTop && !hitsHero && !hitsPlaced) {
            chosen = { id: c.id, visible: true, x: Math.round(cx * 100) / 100, y: Math.round(cy * 100) / 100, box };
            break;
          }
        }
        if (chosen) break;
      }
      if (chosen) {
        placedItems.push({ box: chosen.box, ignoreHero });
        placements[c.id] = chosen;
      } else {
        placements[c.id] = { id: c.id, visible: false, x: 0, y: 0, box: null };
      }
    }

    let collisions = 0;
    for (let i = 0; i < placedItems.length; i += 1) {
      const pi = placedItems[i];
      if (boxesOverlap(pi.box, topReserved, 1)) collisions += 1;
      if (!pi.ignoreHero && heroReserved && boxesOverlap(pi.box, heroReserved, 1)) collisions += 1;
      for (let j = i + 1; j < placedItems.length; j += 1) {
        if (boxesOverlap(pi.box, placedItems[j].box, 1)) collisions += 1;
      }
    }
    return { placements, collisions };
  }

  function sampleKeyStates(states, tNorm) {
    if (!Array.isArray(states) || !states.length) return null;
    const normRow = r => ({
      lon: Number(r.lon || 0),
      lat: Number(r.lat || 0),
      alt_m: Number(r.alt_m || 0),
      heading_deg: Number(r.heading_deg || 0),
      pitch_deg: Number(r.pitch_deg || 0),
      roll_deg: Number(r.roll_deg || 0),
      speed_mps: Number(r.speed_mps || 0),
      wake: {
        length_m: Number(r.wake?.length_m || 0),
        width_m: Number(r.wake?.width_m || 0),
        opacity: Number(r.wake?.opacity || 0),
      },
      radar_deg: Number(r.radar_deg || 0),
    });
    const t = clamp01(tNorm);
    const n = states.length;
    if (n === 1 || t >= Number(states[n - 1].t_norm || 0)) return normRow(states[n - 1]);
    let idx = 0;
    while (idx < n - 2 && Number(states[idx + 1].t_norm) <= t) idx += 1;
    const s0 = normRow(states[idx]);
    const s1 = normRow(states[idx + 1]);
    const span = Math.max(1e-6, Number(states[idx + 1].t_norm) - Number(states[idx].t_norm));
    const u = clamp01((t - Number(states[idx].t_norm)) / span);
    const speed = mix(s0.speed_mps, s1.speed_mps, u);
    return {
      lon: mixLon(s0.lon, s1.lon, u),
      lat: mix(s0.lat, s1.lat, u),
      alt_m: mix(s0.alt_m, s1.alt_m, u),
      heading_deg: mixAngleDeg(s0.heading_deg, s1.heading_deg, u),
      pitch_deg: mix(s0.pitch_deg, s1.pitch_deg, u),
      roll_deg: mix(s0.roll_deg, s1.roll_deg, u),
      speed_mps: speed,
      wake: {
        length_m: mix(s0.wake.length_m, s1.wake.length_m, u),
        width_m: mix(s0.wake.width_m, s1.wake.width_m, u),
        opacity: mix(s0.wake.opacity, s1.wake.opacity, u),
      },
      radar_deg: mixAngleDeg(s0.radar_deg, s1.radar_deg, u),
    };
  }

  const GROUND_DIORAMA_DOMAINS = new Set([
    'car', 'motorbike', 'sports_car', 'suv_offroad', 'heavy_truck',
    'wildlife_alligator', 'char_explorer', 'char_worker',
  ]);
  const CHARACTER_DIORAMA_DOMAINS = new Set(['char_explorer', 'char_worker']);
  const WATER_VESSEL_DOMAINS = new Set(['maritime', 'speedboat', 'naval_vessel']);

  function scaleForCameraRange(rangeM, scaleMode, spec = null, hasCameraPlan = false) {
    if (scaleMode === 'physical') return 1.0;
    const domain = String(spec?.domain || 'maritime').toLowerCase();
    const rawLenM = Math.max(1.7, Number(spec?.base_length_m || 66.0));
    const baseLenM = Math.max(10.0, rawLenM);
    if (domain === 'scenery_prop' || domain.startsWith('scenery_')) {
      const boost = Math.max(0.25, Math.min(12.0, Number(spec?.prop_scale_boost || 1.0)));
      return Math.min(3600.0 * boost, Math.max(12.0, (rangeM * 0.068 * boost) / Math.max(10.0, rawLenM)));
    }
    if (domain === 'maritime') {
      if (rangeM <= 28000) return 1.0;
      if (hasCameraPlan && rangeM > 42000) {
        return Math.min(12000.0, Math.max(38.0, (rangeM * 0.24) / Math.max(20.0, rawLenM)));
      }
      const ratio = Math.log10(Math.max(28000, rangeM) / 28000);
      return Math.min(38.0, 1.0 + 18.0 * Math.pow(ratio, 1.35));
    }
    if (hasCameraPlan) {
      // Closed-loop exact match to cinematic_camera_runtime.estimateCloseScale so 9:16 hero screen height is cleanly 16-28%
      if (domain === 'aviation') {
        if (rangeM <= 4500) return 4.0;
        if (rangeM <= 25000) return Math.min(18.0, Math.max(4.0, (rangeM * 0.12) / baseLenM));
        if (rangeM <= 120000) return Math.min(480.0, Math.max(10.0, (rangeM * 0.115) / baseLenM));
        return Math.min(4800.0, Math.max(10.0, (rangeM * 0.195) / Math.max(10.0, rawLenM)));
      }
      if (domain === 'helicopter') {
        if (rangeM <= 4500) return Math.min(45.0, Math.max(8.0, (rangeM * 0.16) / Math.max(8.0, rawLenM)));
        if (rangeM <= 25000) return Math.min(95.0, Math.max(16.0, (rangeM * 0.14) / Math.max(8.0, rawLenM)));
        if (rangeM <= 42000) return Math.min(420.0, Math.max(20.0, (rangeM * 0.12) / Math.max(8.0, rawLenM)));
        return Math.min(12000.0, Math.max(95.0, (rangeM * 0.22) / Math.max(8.0, rawLenM)));
      }
      if (domain === 'speedboat') {
        if (rangeM <= 2500) return Math.min(80.0, Math.max(16.0, (rangeM * 0.22) / Math.max(6.0, rawLenM)));
        if (rangeM <= 18000) return Math.min(180.0, Math.max(28.0, (rangeM * 0.16) / Math.max(6.0, rawLenM)));
        if (rangeM <= 42000) return Math.min(480.0, Math.max(40.0, (rangeM * 0.11) / Math.max(6.0, rawLenM)));
        return Math.min(12000.0, Math.max(180.0, (rangeM * 0.24) / Math.max(6.0, rawLenM)));
      }
      if (domain === 'naval_vessel') {
        if (rangeM <= 3500) return Math.min(14.0, Math.max(2.2, (rangeM * 0.20) / Math.max(60.0, rawLenM)));
        if (rangeM <= 28000) return Math.min(28.0, Math.max(2.8, (rangeM * 0.15) / Math.max(60.0, rawLenM)));
        if (rangeM <= 42000) return Math.min(64.0, Math.max(3.5, (rangeM * 0.10) / Math.max(60.0, rawLenM)));
        return Math.min(12000.0, Math.max(28.0, (rangeM * 0.24) / Math.max(60.0, rawLenM)));
      }
      if (domain === 'space') {
        if (rangeM <= 4500) return 8.0;
        if (rangeM <= 35000) return Math.min(22.0, Math.max(8.0, (rangeM * 0.12) / Math.max(20.0, baseLenM)));
        if (rangeM <= 120000) return Math.min(340.0, Math.max(14.0, (rangeM * 0.10) / Math.max(20.0, baseLenM)));
        return Math.min(8500.0, Math.max(14.0, (rangeM * 0.22) / Math.max(20.0, baseLenM)));
      }
      if (domain === 'rocket') {
        if (rangeM <= 4500) return 3.4;
        if (rangeM <= 120000) return Math.min(300.0, Math.max(4.5, (rangeM * 0.105) / baseLenM));
        return Math.min(6400.0, Math.max(4.5, (rangeM * 0.23) / Math.max(10.0, rawLenM)));
      }
      if (domain === 'rail' || domain === 'subsea') {
        if (rangeM <= 4500) return 3.6;
        if (rangeM <= 42000) return Math.min(180.0, Math.max(4.0, (rangeM * 0.10) / baseLenM));
        return Math.min(12000.0, Math.max(4.0, (rangeM * 0.34) / Math.max(10.0, rawLenM)));
      }
      if (GROUND_DIORAMA_DOMAINS.has(domain)) {
        const effLen = Math.max(1.7, rawLenM);
        if (rangeM <= 2500) return Math.min(420.0, Math.max(24.0, (rangeM * 0.24) / effLen));
        if (rangeM <= 18000) return Math.min(720.0, Math.max(60.0, (rangeM * 0.16) / effLen));
        if (rangeM <= 42000) return Math.min(2400.0, Math.max(120.0, (rangeM * 0.14) / effLen));
        return Math.min(18000.0, Math.max(180.0, (rangeM * 0.25) / effLen));
      }
    }
    if (domain === 'aviation' && rangeM > 25000) {
      return Math.min(580.0, Math.max(1.0, (rangeM * 0.145) / baseLenM));
    }
    const domainGain = 400.0 / baseLenM;
    const closeRef = (domain === 'rail' || domain === 'subsea') ? 2800 : 4500;
    if (rangeM <= closeRef) return Math.min(6.0, Math.max(1.0, domainGain * 0.45));
    const t = Math.log10(Math.max(closeRef, rangeM) / closeRef);
    return Math.min(180.0, Math.max(1.0, domainGain * 0.45 + domainGain * 3.8 * Math.pow(t, 1.32)));
  }

  function domainBoundingDims(domain, baseLenM) {
    const d = String(domain || 'maritime').toLowerCase();
    const len = Math.max(1.7, Number(baseLenM || 66.0));
    if (d === 'scenery_prop' || d.startsWith('scenery_')) return { lengthM: len, halfW: len * 0.45, hullH: len * 0.85 };
    if (d === 'aviation') return { lengthM: len, halfW: len * 0.47, hullH: len * 0.28 };
    if (d === 'helicopter') return { lengthM: len, halfW: len * 0.42, hullH: len * 0.32 };
    if (d === 'speedboat') return { lengthM: len, halfW: len * 0.15, hullH: len * 0.26 };
    if (d === 'naval_vessel') return { lengthM: len, halfW: len * 0.08, hullH: len * 0.21 };
    if (d === 'space') return { lengthM: 12.0, halfW: Math.max(14.0, len * 0.5), hullH: 7.0 };
    if (d === 'rocket') return { lengthM: 14.0, halfW: 7.0, hullH: len };
    if (d === 'rail') return { lengthM: len, halfW: 4.0, hullH: 7.0 };
    if (d === 'subsea') return { lengthM: len, halfW: len * 0.24, hullH: len * 0.36 };
    if (d === 'car' || d === 'sports_car') return { lengthM: len, halfW: len * 0.22, hullH: len * 0.32 };
    if (d === 'suv_offroad' || d === 'heavy_truck') return { lengthM: len, halfW: len * 0.20, hullH: len * 0.40 };
    if (d === 'motorbike') return { lengthM: len, halfW: len * 0.22, hullH: len * 0.62 };
    if (d === 'wildlife_alligator') return { lengthM: len, halfW: len * 0.18, hullH: len * 0.22 };
    if (CHARACTER_DIORAMA_DOMAINS.has(d)) return { lengthM: len * 0.45, halfW: len * 0.24, hullH: len };
    const ratio = len / 400.0;
    return { lengthM: len, halfW: 29.5 * ratio, hullH: 54.0 * ratio };
  }

  // Deterministic glTF clip playback for blocky-kit avatars / FX: local time is derived from the
  // render frame index (globalThis.__vebayAnimT, set by runtime.js) instead of wall-clock time, so
  // every Chromium worker / browser recycle reproduces identical poses for the same frame.
  function attachDeterministicAnimations(model, spec) {
    const clip = spec && spec.anim_clip ? String(spec.anim_clip) : '';
    if (!model || !clip) return;
    const activeStart = Number(spec.active_start_s || 0);
    const speed = Math.max(0.1, Number(spec.anim_speed || 1.0));
    const opts = {
      loop: Cesium.ModelAnimationLoop.REPEAT,
      animationTime: (duration) => {
        const t = Math.max(0, Number(globalThis.__vebayAnimT || 0) - activeStart) * speed;
        return t / Math.max(1e-3, Number(duration || 1));
      },
    };
    const add = () => {
      try {
        if (clip === '*') model.activeAnimations.addAll(opts);
        else model.activeAnimations.add({ ...opts, name: clip });
      } catch (_err) {
        try { model.activeAnimations.addAll(opts); } catch (_e2) { /* model without clips */ }
      }
    };
    if (model.ready) add(); else model.readyEvent.addEventListener(add);
  }

  function offsetGeo(lon, lat, brgDeg, distM) {
    const rad = toRad(brgDeg);
    const dLat = (distM * Math.cos(rad)) / 111320.0;
    const dLon = (distM * Math.sin(rad)) / (111320.0 * Math.max(0.2, Math.cos(toRad(lat))));
    return [lon + dLon, lat + dLat];
  }

  function interpolateGeoPolyline(points, revealFrac) {
    if (!Array.isArray(points) || points.length < 2) return [];
    const f = clamp01(revealFrac);
    if (f <= 0.005) return [Cesium.Cartesian3.fromDegrees(points[0][0], points[0][1], 9000), Cesium.Cartesian3.fromDegrees(points[0][0] + 0.01, points[0][1] + 0.01, 9000)];
    const segTotal = points.length - 1;
    const scaled = f * segTotal;
    const full = Math.min(segTotal - 1, Math.floor(scaled));
    const rem = scaled - full;
    const out = [];
    for (let i = 0; i <= full; i += 1) {
      out.push(Cesium.Cartesian3.fromDegrees(points[i][0], points[i][1], 9000));
    }
    const pA = points[full];
    const pB = points[Math.min(segTotal, full + 1)];
    out.push(Cesium.Cartesian3.fromDegrees(mixLon(pA[0], pB[0], rem), mix(pA[1], pB[1], rem), 9000));
    return out;
  }

  function sampleGeoPolylinePoint(points, frac) {
    if (!Array.isArray(points) || points.length < 2) return Cesium.Cartesian3.fromDegrees(103.75, 1.14, 14000);
    const segTotal = points.length - 1;
    const scaled = clamp01(frac) * segTotal;
    const idx = Math.min(segTotal - 1, Math.floor(scaled));
    const rem = scaled - idx;
    const a = points[idx];
    const b = points[Math.min(segTotal, idx + 1)];
    return Cesium.Cartesian3.fromDegrees(mixLon(a[0], b[0], rem), mix(a[1], b[1], rem), 14000);
  }

  async function init(viewer, config) {
    const plan = config?.entity3d;
    if (!config?.enable_3d_entities || !plan || !Array.isArray(plan.entities) || !plan.entities.length) {
      return null;
    }

    const scene = viewer.scene;
    const decodeStart = performance.now();
    // Empirically verified via scripts/verify_cesium_glb_roundtrip.mjs:
    // Blender +Y_forward -> Cesium +X_forward requires rotating model -90 deg around +Z_up in local ENU frame
    const localAlignRz = Cesium.Matrix3.fromRotationZ(Cesium.Math.toRadians(-90.0));
    const localAlignMat4 = Cesium.Matrix4.fromRotationTranslation(localAlignRz, Cesium.Cartesian3.ZERO);

    const uniqueUrls = [...new Set(
      plan.entities.flatMap(e => [e.model_url, e.low_lod_model_url].filter(Boolean))
    )];
    const glbStats = new Map();
    for (const u of uniqueUrls) {
      const resp = await fetch(u);
      if (!resp.ok) throw new Error(`Missing 3D GLB asset (${resp.status}): ${u}`);
      const buf = await resp.arrayBuffer();
      if (buf.byteLength < 20) throw new Error(`Corrupt/empty GLB: ${u}`);
      const dv = new DataView(buf);
      const magic = String.fromCharCode(dv.getUint8(0), dv.getUint8(1), dv.getUint8(2), dv.getUint8(3));
      if (magic !== 'glTF') throw new Error(`Invalid GLB header magic (${magic}): ${u}`);
      const jsonLen = dv.getUint32(12, true);
      const jsonText = new TextDecoder().decode(new Uint8Array(buf, 20, jsonLen));
      const gltf = JSON.parse(jsonText);
      let tris = 0;
      for (const m of gltf.meshes || []) {
        for (const p of m.primitives || []) {
          const acc = (p.indices !== undefined) ? gltf.accessors?.[p.indices] : gltf.accessors?.[p.attributes?.POSITION];
          if (acc && acc.count) tris += Math.floor(acc.count / 3);
        }
      }
      glbStats.set(u, { triangles: tris, draw_calls: (gltf.meshes || []).length || 1, bytes: buf.byteLength });
    }

    const actors = [];
    let totalLoadedModels = 0;
    for (const spec of plan.entities) {
      const isBlockyKit = Boolean(spec.blocky_kit);
      const isPriorityRim = Boolean(spec.priority_rim_boost);
      const ibl = new Cesium.ImageBasedLighting({
        imageBasedLightingFactor: isBlockyKit
          ? new Cesium.Cartesian2(isPriorityRim ? 0.68 : 0.56, isPriorityRim ? 0.58 : 0.48)
          : new Cesium.Cartesian2(0.42, 0.36),
      });
      let blockyShader = null;
      if (isBlockyKit && Cesium.CustomShader && Cesium.UniformType) {
        blockyShader = new Cesium.CustomShader({
          translucencyMode: Cesium.CustomShaderTranslucencyMode?.INHERIT,
          uniforms: {
            u_rim: { type: Cesium.UniformType.FLOAT, value: isPriorityRim ? 0.34 : 0.20 },
            u_lift: { type: Cesium.UniformType.FLOAT, value: isPriorityRim ? 1.12 : 1.08 },
            u_reveal: { type: Cesium.UniformType.FLOAT, value: 0.0 },
          },
          fragmentShaderText: `
void fragmentMain(FragmentInput fsInput, inout czm_modelMaterial material) {
  vec3 nRaw = fsInput.attributes.normalEC;
  vec3 n = length(nRaw) > 1e-4 ? normalize(nRaw) : vec3(0.0, 0.0, 1.0);
  vec3 vRaw = -fsInput.attributes.positionEC;
  vec3 v = length(vRaw) > 1e-4 ? normalize(vRaw) : vec3(0.0, 0.0, 1.0);
  float rim = pow(1.0 - clamp(abs(dot(n, v)), 0.0, 1.0), 2.4);
  material.diffuse = min(vec3(1.0), material.diffuse * u_lift);
  material.emissive += vec3(0.75, 0.92, 1.0) * (rim * u_rim);
  if (u_reveal > 0.001) {
    float w = smoothstep(0.42, 0.80, max(material.diffuse.r, material.diffuse.g))
            * (1.0 - smoothstep(0.45, 0.78, material.diffuse.b));
    material.emissive += vec3(1.0, 0.85, 0.34) * (w * u_reveal * 0.65);
  }
}`,
        });
      }
      const initialOrigin = Cesium.Cartesian3.fromDegrees(
        Number(spec.key_states?.[0]?.lon ?? 103.75),
        Number(spec.key_states?.[0]?.lat ?? 1.14),
        Number(spec.key_states?.[0]?.alt_m ?? 0.0)
      );
      const heroModel = await Cesium.Model.fromGltfAsync({
        url: spec.model_url,
        modelMatrix: Cesium.Matrix4.multiply(
          Cesium.Transforms.headingPitchRollToFixedFrame(initialOrigin, new Cesium.HeadingPitchRoll(0, 0, 0)),
          localAlignMat4,
          new Cesium.Matrix4()
        ),
        scale: 1.0,
        minimumPixelSize: 0,
        imageBasedLighting: ibl,
        ...(blockyShader ? { customShader: blockyShader } : {}),
        colorBlendMode: Cesium.ColorBlendMode.MIX,
        colorBlendAmount: 0.0,
      });
      scene.primitives.add(heroModel);
      attachDeterministicAnimations(heroModel, spec);

      let lowModel = null;
      if (spec.low_lod_model_url && spec.low_lod_model_url !== spec.model_url) {
        lowModel = await Cesium.Model.fromGltfAsync({
          url: spec.low_lod_model_url,
          modelMatrix: Cesium.Matrix4.clone(heroModel.modelMatrix),
          scale: 1.0,
          minimumPixelSize: 0,
          imageBasedLighting: ibl,
          ...(blockyShader ? { customShader: blockyShader } : {}),
          colorBlendMode: Cesium.ColorBlendMode.MIX,
          colorBlendAmount: 0.0,
        });
        lowModel.show = false;
        scene.primitives.add(lowModel);
        attachDeterministicAnimations(lowModel, spec);
      }

      const domain = String(spec.domain || 'maritime').toLowerCase();
      const shadowState = { center: initialOrigin, semiMajor: 215, semiMinor: 42, rotation: 0, alpha: 0.40 };
      const shadowEntity = viewer.entities.add({
        position: new Cesium.CallbackProperty(() => shadowState.center, false),
        ellipse: {
          semiMajorAxis: new Cesium.CallbackProperty(() => Math.max(10, shadowState.semiMajor), false),
          semiMinorAxis: new Cesium.CallbackProperty(() => Math.max(5, shadowState.semiMinor), false),
          rotation: new Cesium.CallbackProperty(() => shadowState.rotation, false),
          height: GROUND_DIORAMA_DOMAINS.has(domain) ? Math.max(0.10, Number(spec.waterline_alt_m ?? 8.2) - 0.08) : 0.06,
          material: new Cesium.ColorMaterialProperty(
            new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#030B14').withAlpha(shadowState.alpha), false)
          ),
        },
        show: false,
      });
      const wakeCss = domain === 'aviation'
        ? '#F6FBFF'
        : (domain === 'space' ? '#6EE7F5'
          : (domain === 'rocket' ? '#FF9F1C'
            : (domain === 'subsea' ? '#38F2E6'
              : (domain === 'rail' ? '#FFE066' : '#E8FAFF'))));
      const wakeCenterCss = domain === 'space'
        ? '#FFCB45'
        : (domain === 'rocket' ? '#FFF3B0'
          : (domain === 'subsea' ? '#A8FFF9'
            : (domain === 'rail' ? '#FF8F6B' : '#9EE6FA')));
      const wakeState = {
        portPts: [initialOrigin, initialOrigin],
        stbdPts: [initialOrigin, initialOrigin],
        centerPts: [initialOrigin, initialOrigin],
        alpha: 0,
        widthPx: 6,
      };
      const wakePortEnt = viewer.entities.add({
        polyline: {
          positions: new Cesium.CallbackProperty(() => wakeState.portPts, false),
          width: new Cesium.CallbackProperty(() => wakeState.widthPx, false),
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.25,
            taperPower: 0.72,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString(wakeCss).withAlpha(wakeState.alpha), false),
          }),
        },
        show: false,
      });
      const wakeStbdEnt = viewer.entities.add({
        polyline: {
          positions: new Cesium.CallbackProperty(() => wakeState.stbdPts, false),
          width: new Cesium.CallbackProperty(() => wakeState.widthPx, false),
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.25,
            taperPower: 0.72,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString(wakeCss).withAlpha(wakeState.alpha), false),
          }),
        },
        show: false,
      });
      const wakeCenterEnt = viewer.entities.add({
        polyline: {
          positions: new Cesium.CallbackProperty(() => wakeState.centerPts, false),
          width: new Cesium.CallbackProperty(() => Math.max(4, wakeState.widthPx * 1.45), false),
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.35,
            taperPower: 0.78,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString(wakeCenterCss).withAlpha(wakeState.alpha * 0.78), false),
          }),
        },
        show: false,
      });

      let groundRingEnt = null;
      let groundRingState = null;
      if (isBlockyKit && spec.ground_contact_ring) {
        groundRingState = { pts: [initialOrigin, initialOrigin], alpha: 0 };
        groundRingEnt = viewer.entities.add({
          polyline: {
            positions: new Cesium.CallbackProperty(() => groundRingState.pts, false),
            width: 3.5,
            material: new Cesium.PolylineGlowMaterialProperty({
              glowPower: 0.35,
              color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#38E8FF').withAlpha(groundRingState.alpha), false),
            }),
          },
          show: false,
        });
      }

      actors.push({
        spec,
        heroModel,
        lowModel,
        blockyShader,
        groundRingEnt,
        groundRingState,
        heroStats: glbStats.get(spec.model_url),
        lowStats: glbStats.get(spec.low_lod_model_url || spec.model_url),
        shadowEntity,
        shadowState,
        wakePortEnt,
        wakeStbdEnt,
        wakeCenterEnt,
        wakeState,
      });
      totalLoadedModels += lowModel ? 2 : 1;
    }

    await Promise.all(actors.flatMap(a => {
      const waitOne = m => new Promise((resolve, reject) => {
        if (m.ready) return resolve();
        const deadline = performance.now() + 20000;
        const off = m.readyEvent.addEventListener(() => { off(); resolve(); });
        const step = () => {
          scene.render();
          if (m.ready) return resolve();
          if (performance.now() > deadline) return reject(new Error(`GLB ready timeout: ${a.spec.asset_id}`));
          requestAnimationFrame(step);
        };
        step();
      });
      return a.lowModel ? [waitOne(a.heroModel), waitOne(a.lowModel)] : [waitOne(a.heroModel)];
    }));
    scene.render();
    scene.render();
    const preloadDecodeMs = Math.round((performance.now() - decodeStart) * 100) / 100;

    // Safe-zone DOM HUD layer (used when running inside document)
    let caliperHudRoot = null;
    if (typeof document !== 'undefined') {
      caliperHudRoot = document.getElementById('caliper-hud-layer');
      if (!caliperHudRoot) {
        caliperHudRoot = document.createElement('div');
        caliperHudRoot.id = 'caliper-hud-layer';
        caliperHudRoot.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:4;';
        document.body.appendChild(caliperHudRoot);
      }
    }

    const makePill = (id, text, bg, border, fg) => {
      if (!caliperHudRoot) return null;
      const el = document.createElement('div');
      el.dataset.hudId = id;
      el.textContent = text;
      el.style.cssText = `position:fixed;display:none;transform:translate(-50%,-50%);box-sizing:border-box;width:max-content;padding:6px 12px;border-radius:16px;font:800 14px Baloo2, BeVietnamPro, sans-serif;background:${bg};color:${fg};border:3px solid ${border};box-shadow:0 4px 12px rgba(17,41,65,0.34);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;`;
      caliperHudRoot.appendChild(el);
      return el;
    };

    const measureHudPill = (el, uiScale, minW, minH, maxWidthPx, baseFontPx = 13.5) => {
      let fontPx = baseFontPx * uiScale;
      el.style.left = '0px';
      el.style.top = '0px';
      el.style.width = 'max-content';
      el.style.maxWidth = `${Math.round(maxWidthPx)}px`;
      el.style.whiteSpace = 'nowrap';
      el.style.fontSize = `${Math.round(fontPx * 10) / 10}px`;
      el.style.display = 'block';
      const getW = () => {
        const rectW = (typeof el.getBoundingClientRect === 'function') ? el.getBoundingClientRect().width : 0;
        return Math.max(el.offsetWidth || 0, el.scrollWidth || 0, Math.ceil(rectW));
      };
      let rawW = getW();
      if (rawW + 14 * uiScale > maxWidthPx && rawW > 0) {
        const shrink = Math.max(0.75, (maxWidthPx - 14 * uiScale) / rawW);
        fontPx = Math.max(8.5 * uiScale, fontPx * shrink);
        el.style.fontSize = `${Math.round(fontPx * 10) / 10}px`;
        rawW = getW();
      }
      const rawH = Math.max(el.offsetHeight || 0, el.scrollHeight || 0);
      return {
        w: Math.min(maxWidthPx, Math.max(minW * uiScale, rawW + 16 * uiScale)),
        h: Math.max(minH * uiScale, rawH + 6 * uiScale),
      };
    };

    // Build 3D Calipers
    const calipers = [];
    const cg = plan.coastal_geometry || {};
    const northPt = Array.isArray(cg.north_shore_point) ? cg.north_shore_point : [103.753, 1.152];
    const southPt = Array.isArray(cg.south_shore_point) ? cg.south_shore_point : [103.747, 1.128];

    for (const cSpec of plan.calipers || []) {
      const calState = { alpha: 0, reveal: 0, shipPts: [] };
      const ptA = Array.isArray(cSpec.point_a) ? cSpec.point_a : southPt;
      const ptB = Array.isArray(cSpec.point_b) ? cSpec.point_b : northPt;
      const calAlt = Number(cSpec.alt_m ?? 18.0);
      const pN = Cesium.Cartesian3.fromDegrees(ptB[0], ptB[1], calAlt);
      const pS = Cesium.Cartesian3.fromDegrees(ptA[0], ptA[1], calAlt);
      const midPos = Cesium.Cartesian3.fromDegrees((ptA[0] + ptB[0]) * 0.5, (ptA[1] + ptB[1]) * 0.5, calAlt + 4.0);
      const beamLine = viewer.entities.add({
        polyline: {
          positions: new Cesium.CallbackProperty(() => [pS, Cesium.Cartesian3.lerp(pS, pN, Math.max(0.02, calState.reveal), new Cesium.Cartesian3())], false),
          width: 6,
          material: new Cesium.ColorMaterialProperty(new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FFCB45').withAlpha(calState.alpha), false)),
        },
        show: false,
      });
      const tickHalf = Math.max(180.0, Math.min(36000.0, Number(cSpec.channel_width_m || 2800.0) * 0.064));
      const tickOffsetsN = offsetGeo(ptB[0], ptB[1], cSpec.channel_bearing_deg, tickHalf);
      const tickOffsetsN2 = offsetGeo(ptB[0], ptB[1], (cSpec.channel_bearing_deg + 180) % 360, tickHalf);
      const tickOffsetsS = offsetGeo(ptA[0], ptA[1], cSpec.channel_bearing_deg, tickHalf);
      const tickOffsetsS2 = offsetGeo(ptA[0], ptA[1], (cSpec.channel_bearing_deg + 180) % 360, tickHalf);
      const northTick = viewer.entities.add({
        polyline: {
          positions: [Cesium.Cartesian3.fromDegrees(tickOffsetsN[0], tickOffsetsN[1], calAlt), Cesium.Cartesian3.fromDegrees(tickOffsetsN2[0], tickOffsetsN2[1], calAlt)],
          width: 4,
          material: new Cesium.ColorMaterialProperty(new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FFFDF5').withAlpha(calState.alpha), false)),
        },
        show: false,
      });
      const southTick = viewer.entities.add({
        polyline: {
          positions: [Cesium.Cartesian3.fromDegrees(tickOffsetsS[0], tickOffsetsS[1], calAlt), Cesium.Cartesian3.fromDegrees(tickOffsetsS2[0], tickOffsetsS2[1], calAlt)],
          width: 4,
          material: new Cesium.ColorMaterialProperty(new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FFFDF5').withAlpha(calState.alpha), false)),
        },
        show: false,
      });
      const shipBracket = viewer.entities.add({
        polyline: {
          positions: new Cesium.CallbackProperty(() => calState.shipPts, false),
          width: 5,
          material: new Cesium.ColorMaterialProperty(new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#35C9A5').withAlpha(calState.alpha), false)),
        },
        show: false,
      });
      const northPin = viewer.entities.add({
        position: pN,
        point: {
          pixelSize: 10,
          color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FFCB45').withAlpha(calState.alpha), false),
          outlineColor: new Cesium.CallbackProperty(() => Cesium.Color.WHITE.withAlpha(calState.alpha), false),
          outlineWidth: 2,
          disableDepthTestDistance: Number.POSITIVE_INFINITY,
        },
        show: false,
      });
      const southPin = viewer.entities.add({
        position: pS,
        point: {
          pixelSize: 10,
          color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FFCB45').withAlpha(calState.alpha), false),
          outlineColor: new Cesium.CallbackProperty(() => Cesium.Color.WHITE.withAlpha(calState.alpha), false),
          outlineWidth: 2,
          disableDepthTestDistance: Number.POSITIVE_INFINITY,
        },
        show: false,
      });
      calipers.push({
        spec: cSpec,
        calState,
        midPos,
        beamLine,
        northTick,
        southTick,
        northPin,
        southPin,
        shipBracket,
        chanPill: makePill(`chan_${cSpec.caliper_id}`, cSpec.width_label, '#FFFDF5', '#FFCB45', '#203B53'),
        shipPill: makePill(`ship_${cSpec.caliper_id}`, cSpec.ship_label, '#203B53', '#35C9A5', '#FFFDF5'),
      });
    }

    const buildRingPts = (lon, lat, altM, radiusM) => {
      const pts = [];
      const steps = 36;
      for (let i = 0; i <= steps; i += 1) {
        const brg = (i / steps) * 360.0;
        const p = offsetGeo(lon, lat, brg, radiusM);
        pts.push(Cesium.Cartesian3.fromDegrees(p[0], p[1], altM));
      }
      return pts;
    };

    // Stage Effects (Hook Gate, Pinch Beacon, Approach Pill, Hero Cutaway SVG Card, Incident Barricade & Beacons, Blockade Lock, Causal Cyan->Red Arteries & Conclusion Banner)
    const fx = plan.stage_effects || {};

    let hookGateCtrl = null;
    if (fx.hook_gate) {
      const hg = fx.hook_gate;
      const hState = { alpha: 0 };
      const gLon = Number(hg.lon ?? 103.7185);
      const gLat = Number(hg.lat ?? 1.1386);
      const brg = Number(hg.bearing_deg ?? 83.0);
      const perpN = (brg - 90 + 360) % 360;
      const perpS = (brg + 90) % 360;
      const gateNorth = offsetGeo(gLon, gLat, perpN, 360.0);
      const gateSouth = offsetGeo(gLon, gLat, perpS, 360.0);
      const northGateA = offsetGeo(gateNorth[0], gateNorth[1], (brg + 180) % 360, 650);
      const northGateB = offsetGeo(gateNorth[0], gateNorth[1], brg, 750);
      const southGateA = offsetGeo(gateSouth[0], gateSouth[1], (brg + 180) % 360, 650);
      const southGateB = offsetGeo(gateSouth[0], gateSouth[1], brg, 750);
      const funnelN = viewer.entities.add({
        polyline: {
          positions: [Cesium.Cartesian3.fromDegrees(northGateA[0], northGateA[1], 14), Cesium.Cartesian3.fromDegrees(northGateB[0], northGateB[1], 14)],
          width: 7,
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.35,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FF7A59').withAlpha(hState.alpha), false),
          }),
        },
        show: false,
      });
      const funnelS = viewer.entities.add({
        polyline: {
          positions: [Cesium.Cartesian3.fromDegrees(southGateA[0], southGateA[1], 14), Cesium.Cartesian3.fromDegrees(southGateB[0], southGateB[1], 14)],
          width: 7,
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.35,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FF7A59').withAlpha(hState.alpha), false),
          }),
        },
        show: false,
      });
      const gateBar = viewer.entities.add({
        polyline: {
          positions: [Cesium.Cartesian3.fromDegrees(gateSouth[0], gateSouth[1], 20), Cesium.Cartesian3.fromDegrees(gateNorth[0], gateNorth[1], 20)],
          width: 6,
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.4,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FFCB45').withAlpha(hState.alpha), false),
          }),
        },
        show: false,
      });
      hookGateCtrl = {
        spec: hg,
        state: hState,
        pos: Cesium.Cartesian3.fromDegrees(gLon, gLat, 32.0),
        funnelN,
        funnelS,
        gateBar,
        pill: makePill('hook_gate_pill', hg.label || 'SIÊU TÀU CHUI KHE BIỂN HẸP?', '#D93829', '#FFCB45', '#FFFDF5'),
      };
    }

    let pinchCtrl = null;
    if (fx.pinch_target) {
      const ptSpec = fx.pinch_target;
      const pLon = Number(ptSpec.lon);
      const pLat = Number(ptSpec.lat);
      const pState = {
        alpha: 0,
        innerPts: buildRingPts(pLon, pLat, 140.0, 82000),
      };
      const pos = Cesium.Cartesian3.fromDegrees(pLon, pLat, 120.0);
      const outer = viewer.entities.add({ position: pos, show: false });
      const inner = viewer.entities.add({
        polyline: {
          positions: new Cesium.CallbackProperty(() => pState.innerPts, false),
          width: 4,
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.32,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FFCB45').withAlpha(pState.alpha), false),
          }),
        },
        show: false,
      });
      pinchCtrl = {
        spec: ptSpec,
        state: pState,
        pos,
        outer,
        inner,
        pill: makePill('pinch_target_pill', ptSpec.label || 'EO BIỂN MALACCA', '#203B53', '#FFCB45', '#FFFDF5'),
      };
    }

    let approachCtrl = null;
    if (fx.approach_tag) {
      const apSpec = fx.approach_tag;
      approachCtrl = {
        spec: apSpec,
        pill: makePill('approach_tag_pill', apSpec.label || 'TIẾN SÁT CỔ CHAI SINGAPORE', '#203B53', '#35C9A5', '#FFFDF5'),
      };
    }

    let turnTagCtrl = null;
    if (fx.turn_squeeze_tag) {
      const tsSpec = fx.turn_squeeze_tag;
      turnTagCtrl = {
        spec: tsSpec,
        pos: Cesium.Cartesian3.fromDegrees(Number(tsSpec.lon ?? 103.75), Number(tsSpec.lat ?? 1.14), 30.0),
        pill: makePill('turn_squeeze_pill', tsSpec.label || 'KHÚC CUA GẮT · DỄ MẮC CẠN', '#162D42', '#FFCB45', '#FFFDF5'),
      };
    }

    let schematicDisclosureEl = null;
    if (cg.schematic_disclosure_required && caliperHudRoot) {
      const el = document.createElement('div');
      el.dataset.hudId = 'schematic_disclosure_tag';
      el.textContent = String(cg.schematic_disclosure_text || 'ĐỊA HÌNH 3D MINH HỌA TỈ LỆ · WGS84');
      el.style.cssText = 'position:fixed;display:none;transform:translate(-50%,-50%);box-sizing:border-box;width:max-content;padding:2px 8px;border-radius:10px;font:700 8.8px BeVietnamPro,sans-serif;background:rgba(13,34,54,0.72);color:rgba(255,253,245,0.88);border:1px solid rgba(255,253,245,0.28);white-space:nowrap;letter-spacing:0.02em;z-index:8;';
      caliperHudRoot.appendChild(el);
      schematicDisclosureEl = el;
    }

    let cutawayEl = null;
    if (fx.cutaway_card && caliperHudRoot) {
      const cw = fx.cutaway_card;
      const escHtml = (val) => String(val ?? '').replace(/[&<>"']/g, (ch) => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
      }[ch]));
      cutawayEl = document.createElement('div');
      cutawayEl.dataset.hudId = 'cutaway_profile_card';
      cutawayEl.style.cssText = 'position:fixed;display:none;transform:translate(-50%,-50%);background:#0D2236;border:3px solid #FFCB45;border-radius:16px;box-shadow:0 12px 28px rgba(4,12,24,0.68);padding:7px 10px;box-sizing:border-box;z-index:10;';
      cutawayEl.innerHTML = `
        <div class="cutaway-title" style="display:flex;align-items:center;justify-content:space-between;gap:6px;font:800 13.5px Baloo2,BeVietnamPro,sans-serif;color:#FFFDF5;letter-spacing:0.02em;margin-bottom:4px;">
          <span>${escHtml(cw.title || 'MẶT CẮT ĐÁY BIỂN PHILLIP')}</span>
          <span style="font:700 9.5px BeVietnamPro,sans-serif;color:#FFE066;background:rgba(255,203,69,0.16);border:1px solid rgba(255,203,69,0.5);border-radius:8px;padding:1px 6px;white-space:nowrap;">MINH HỌA TỈ LỆ</span>
        </div>
        <svg viewBox="0 0 420 200" preserveAspectRatio="none" style="width:100%;height:83%;display:block;border-radius:10px;">
          <rect x="0" y="0" width="420" height="200" rx="10" fill="#072848"/>
          <rect x="0" y="0" width="420" height="44" rx="10" fill="#135286"/>
          <polygon points="0,62 116,62 138,200 0,200" fill="#C79846"/>
          <polygon points="420,58 304,58 282,200 420,200" fill="#1F8A7D"/>
          <polygon points="304,58 318,46 338,60 364,43 388,62 420,58 420,74 304,74" fill="#166A60"/>
          <rect class="cw-danger-zone" x="140" y="54" width="140" height="104" rx="8" fill="#FF3B30" opacity="0.18"/>
          <g class="cw-ship-grp" transform="translate(0, -10)">
            <rect x="166" y="32" width="88" height="36" rx="4" fill="#1D334A" stroke="#FFFDF5" stroke-width="2.2"/>
            <rect x="174" y="16" width="21" height="16" rx="2" fill="#E0483E"/>
            <rect x="198" y="16" width="21" height="16" rx="2" fill="#35C9A5"/>
            <rect x="222" y="16" width="21" height="16" rx="2" fill="#FFCB45"/>
            <rect x="239" y="7" width="12" height="9" fill="#FFFDF5"/>
          </g>
          <line class="cw-draft-line" x1="210" y1="66" x2="210" y2="86" stroke="#FF594D" stroke-width="4" stroke-dasharray="4 3"/>
          <polygon class="cw-draft-tip" points="210,94 204,84 216,84" fill="#FF594D"/>
          <text x="210" y="112" text-anchor="middle" fill="#FFE066" font-size="17" font-weight="800" font-family="Baloo2,BeVietnamPro,sans-serif">${escHtml(cw.ship_note || 'MỚN NƯỚC SÂU 16 M')}</text>
          <line class="cw-width-line" x1="128" y1="133" x2="292" y2="133" stroke="#FFCB45" stroke-width="5"/>
          <polygon class="cw-arrow-l" points="122,133 136,125 136,141" fill="#FFCB45"/>
          <polygon class="cw-arrow-r" points="298,133 284,125 284,141" fill="#FFCB45"/>
          <rect x="10" y="106" width="110" height="28" rx="6" fill="rgba(13,34,54,0.88)"/>
          <text x="65" y="125" text-anchor="middle" fill="#FFFDF5" font-size="16" font-weight="800" font-family="Baloo2,BeVietnamPro,sans-serif">${escHtml(cw.left_label || 'BÃI CẠN BẮC')}</text>
          <rect x="300" y="106" width="112" height="28" rx="6" fill="rgba(13,34,54,0.88)"/>
          <text x="356" y="125" text-anchor="middle" fill="#FFFDF5" font-size="16" font-weight="800" font-family="Baloo2,BeVietnamPro,sans-serif">${escHtml(cw.right_label || 'ĐÁ NGẦM NAM')}</text>
          <g class="cw-warn-grp" opacity="0">
            <rect x="114" y="148" width="192" height="23" rx="6" fill="#C6281E"/>
            <text x="210" y="164" text-anchor="middle" fill="#FFFDF5" font-size="13.5" font-weight="800" font-family="Baloo2,BeVietnamPro,sans-serif">DƯ ĐÁY &lt; 3 M · DỄ MẮC CẠN!</text>
          </g>
          <text x="210" y="187" text-anchor="middle" fill="#FFCB45" font-size="16.5" font-weight="800" font-family="Baloo2,BeVietnamPro,sans-serif">${escHtml(cw.mid_label || 'RÃNH TÀU CHẠY HẸP')}</text>
        </svg>`;
      caliperHudRoot.appendChild(cutawayEl);
    }

    let incidentCtrl = null;
    if (fx.incident_alert) {
      const ia = fx.incident_alert;
      const iaLon = Number(ia.lon);
      const iaLat = Number(ia.lat);
      const iState = {
        r1: 165,
        r2: 0,
        ring1Pts: buildRingPts(iaLon, iaLat, 16.0, 165),
        alpha: 0,
        bowPos: Cesium.Cartesian3.fromDegrees(iaLon, iaLat, 56.0),
        sternPos: Cesium.Cartesian3.fromDegrees(iaLon, iaLat, 56.0),
        beaconAlpha: 0,
      };
      const iPos = Cesium.Cartesian3.fromDegrees(iaLon, iaLat, 16.0);
      const ring1 = viewer.entities.add({
        polyline: {
          positions: new Cesium.CallbackProperty(() => iState.ring1Pts, false),
          width: 6,
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.44,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FF453A').withAlpha(iState.alpha), false),
          }),
        },
        show: false,
      });
      const ring2 = viewer.entities.add({ position: iPos, show: false });
      const barricadeEnt = viewer.entities.add({
        polyline: {
          positions: [Cesium.Cartesian3.fromDegrees(southPt[0], southPt[1], 14.0), Cesium.Cartesian3.fromDegrees(northPt[0], northPt[1], 14.0)],
          width: 9,
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.42,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FF3B30').withAlpha(iState.alpha * 0.96), false),
          }),
        },
        show: false,
      });
      const bowBeaconEnt = viewer.entities.add({
        position: new Cesium.CallbackProperty(() => iState.bowPos, false),
        point: {
          pixelSize: 13,
          color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FF3B30').withAlpha(iState.beaconAlpha), false),
          outlineColor: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FFE066').withAlpha(iState.beaconAlpha), false),
          outlineWidth: 3,
          disableDepthTestDistance: Number.POSITIVE_INFINITY,
        },
        show: false,
      });
      const sternBeaconEnt = viewer.entities.add({
        position: new Cesium.CallbackProperty(() => iState.sternPos, false),
        point: {
          pixelSize: 12,
          color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FF3B30').withAlpha(iState.beaconAlpha), false),
          outlineColor: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FFE066').withAlpha(iState.beaconAlpha), false),
          outlineWidth: 3,
          disableDepthTestDistance: Number.POSITIVE_INFINITY,
        },
        show: false,
      });
      incidentCtrl = {
        spec: ia,
        state: iState,
        pos: iPos,
        ring1,
        ring2,
        barricadeEnt,
        bowBeaconEnt,
        sternBeaconEnt,
        pill: makePill('incident_alert_pill', ia.label || 'TÀU LỆCH MŨI · DỒN Ứ HÀNG TÀU!', '#D93829', '#FFE066', '#FFFDF5'),
      };
    }

    let blockadeCtrl = null;
    if (fx.blockade_cross) {
      const bc = fx.blockade_cross;
      const bState = { alpha: 0 };
      const bLon = Number(bc.lon ?? 103.75);
      const bLat = Number(bc.lat ?? 1.14);
      const bPos = Cesium.Cartesian3.fromDegrees(bLon, bLat, 16000);
      const arm1 = viewer.entities.add({
        polyline: {
          positions: [Cesium.Cartesian3.fromDegrees(bLon - 2.3, bLat - 2.1, 15000), Cesium.Cartesian3.fromDegrees(bLon + 2.3, bLat + 2.1, 15000)],
          width: 10,
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.48,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FF3B30').withAlpha(bState.alpha), false),
          }),
        },
        show: false,
      });
      const arm2 = viewer.entities.add({
        polyline: {
          positions: [Cesium.Cartesian3.fromDegrees(bLon - 2.3, bLat + 2.1, 15000), Cesium.Cartesian3.fromDegrees(bLon + 2.3, bLat - 2.1, 15000)],
          width: 10,
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.48,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FF3B30').withAlpha(bState.alpha), false),
          }),
        },
        show: false,
      });
      const chokeRing = viewer.entities.add({
        polyline: {
          positions: buildRingPts(bLon, bLat, 15000, 380000),
          width: 7,
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.42,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FFE066').withAlpha(bState.alpha), false),
          }),
        },
        show: false,
      });
      blockadeCtrl = {
        spec: bc,
        state: bState,
        pos: bPos,
        arm1,
        arm2,
        chokeRing,
        pill: makePill('blockade_cross_pill', bc.label || 'ĐÓNG NÚT THẮT MALACCA', '#D93829', '#FFE066', '#FFFDF5'),
      };
    }

    const shockwaves = [];
    for (const art of fx.shockwave_arteries || []) {
      const originPos = Cesium.Cartesian3.fromDegrees(art.points[0][0], art.points[0][1], 14000);
      const endCoord = art.points[art.points.length - 1];
      const initPortR = plan.camera_plan ? 42000 : 330000;
      const aState = {
        pts: interpolateGeoPolyline(art.points, 0),
        redPts: interpolateGeoPolyline(art.points, 0),
        portRingPts: buildRingPts(endCoord[0], endCoord[1], 14000, initPortR),
        alpha: 0,
        redAlpha: 0,
        ptAlpha: 0,
        ringAlpha: 0,
        discAlpha: 0,
        qAlpha: [0, 0, 0, 0],
        portRadiusM: initPortR,
        triggered: false,
        widthPx: 7,
      };
      const lineEnt = viewer.entities.add({
        polyline: {
          positions: new Cesium.CallbackProperty(() => aState.pts, false),
          width: new Cesium.CallbackProperty(() => aState.widthPx, false),
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.35,
            taperPower: 0.72,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#35C9A5').withAlpha(aState.alpha), false),
          }),
        },
        show: false,
      });
      const redWaveEnt = viewer.entities.add({
        polyline: {
          positions: new Cesium.CallbackProperty(() => aState.redPts, false),
          width: new Cesium.CallbackProperty(() => aState.widthPx + 2.5, false),
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.48,
            taperPower: 0.80,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FF3B30').withAlpha(aState.redAlpha), false),
          }),
        },
        show: false,
      });
      const endWorld = Cesium.Cartesian3.fromDegrees(endCoord[0], endCoord[1], 14000);
      const portDiscEnt = !plan.camera_plan
        ? viewer.entities.add({
            position: Cesium.Cartesian3.fromDegrees(endCoord[0], endCoord[1], 12000),
            ellipse: {
              semiMajorAxis: 330000.0,
              semiMinorAxis: 330000.0,
              height: 12000.0,
              fill: true,
              material: new Cesium.ColorMaterialProperty(
                new Cesium.CallbackProperty(() => {
                  const css = aState.triggered ? '#9E1111' : '#2AD8A7';
                  return Cesium.Color.fromCssColorString(css).withAlpha(aState.discAlpha);
                }, false)
              ),
            },
            show: false,
          })
        : null;
      const portRingEnt = viewer.entities.add({
        polyline: {
          positions: new Cesium.CallbackProperty(() => aState.portRingPts, false),
          width: 7,
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.42,
            color: new Cesium.CallbackProperty(() => {
              const css = (plan.camera_plan || aState.triggered) ? '#FF3B30' : '#FFFDF5';
              const aVal = !plan.camera_plan ? aState.ringAlpha : (aState.ptAlpha * 0.94);
              return Cesium.Color.fromCssColorString(css).withAlpha(aVal);
            }, false),
          }),
        },
        show: false,
      });
      const pSpanLon = 3.8;
      const pSpanLat = 3.6;
      const portCrossA = viewer.entities.add({
        polyline: {
          positions: [
            Cesium.Cartesian3.fromDegrees(endCoord[0] - pSpanLon, endCoord[1] - pSpanLat, 16000),
            Cesium.Cartesian3.fromDegrees(endCoord[0] + pSpanLon, endCoord[1] + pSpanLat, 16000),
          ],
          width: 8.0,
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.48,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FFFDF5').withAlpha(aState.ptAlpha), false),
          }),
        },
        show: false,
      });
      const portCrossB = viewer.entities.add({
        polyline: {
          positions: [
            Cesium.Cartesian3.fromDegrees(endCoord[0] - pSpanLon, endCoord[1] + pSpanLat, 16000),
            Cesium.Cartesian3.fromDegrees(endCoord[0] + pSpanLon, endCoord[1] - pSpanLat, 16000),
          ],
          width: 8.0,
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.48,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FFFDF5').withAlpha(aState.ptAlpha), false),
          }),
        },
        show: false,
      });
      const beaconEnt = viewer.entities.add({
        position: endWorld,
        point: {
          pixelSize: 16,
          color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FF3B30').withAlpha(aState.ptAlpha), false),
          outlineColor: new Cesium.CallbackProperty(() => Cesium.Color.WHITE.withAlpha(aState.ptAlpha), false),
          outlineWidth: 3.5,
          disableDepthTestDistance: Number.POSITIVE_INFINITY,
        },
        show: false,
      });
      const queueDots = [0.24, 0.44, 0.64, 0.82].map((frac, qi) => {
        const qPts = interpolateGeoPolyline(art.points, frac);
        const qPos = qPts[qPts.length - 1] || endWorld;
        return viewer.entities.add({
          position: qPos,
          point: {
            pixelSize: 15.0,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#FFE066').withAlpha(aState.qAlpha[qi]), false),
            outlineColor: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#0D2236').withAlpha(aState.qAlpha[qi]), false),
            outlineWidth: 3.5,
            disableDepthTestDistance: Number.POSITIVE_INFINITY,
          },
          show: false,
        });
      });
      shockwaves.push({
        spec: art,
        state: aState,
        lineEnt,
        redWaveEnt,
        portDiscEnt,
        portRingEnt,
        portCrossA,
        portCrossB,
        beaconEnt,
        queueDots,
        originPos,
        endCoord,
        endWorld,
        pill: art.pill_text ? makePill(`shock_${art.id}`, art.pill_text, '#203B53', '#FF594D', '#FFFDF5') : null,
      });
    }

    let conclusionCtrl = null;
    if (fx.conclusion_banner) {
      const cb = fx.conclusion_banner;
      conclusionCtrl = {
        spec: cb,
        pill: makePill('conclusion_banner_pill', cb.text || 'MALACCA TẮC NGHẼN → TÊ LIỆT CẢNG Á - ÂU', '#0D2236', '#FFCB45', '#FFFDF5'),
      };
    }

    const focalAccents = [];
    for (const fa of fx.focal_accents || []) {
      const rInit = Math.max(180, Number(fa.ring_min_m || 450));
      const aState = {
        pos: Cesium.Cartesian3.fromDegrees(Number(fa.lon || 0), Number(fa.lat || 0), Number(fa.alt_m || 25.0)),
        ringPts: buildRingPts(Number(fa.lon || 0), Number(fa.lat || 0), Number(fa.alt_m || 25.0), rInit),
        radius: rInit,
        alpha: 0,
      };
      const ringCol = fa.accent_kind === 'route' ? '#35C9A5' : '#FFCB45';
      const ringEnt = viewer.entities.add({
        polyline: {
          positions: new Cesium.CallbackProperty(() => aState.ringPts, false),
          width: 7,
          material: new Cesium.PolylineGlowMaterialProperty({
            glowPower: 0.42,
            color: new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString(ringCol).withAlpha(aState.alpha), false),
          }),
        },
        show: false,
      });
      focalAccents.push({
        spec: fa,
        state: aState,
        ringEnt,
        pill: fa.label ? makePill(`focal_accent_${fa.id}`, fa.label, '#13293E', ringCol, '#FFFDF5') : null,
      });
    }

    const hasCameraPlan = Boolean(plan.camera_plan);
    const planDomain = String(plan.domain || 'maritime').toLowerCase();
    const cloudLayers = [];
    if (hasCameraPlan && ['aviation', 'rocket'].includes(planDomain)) {
      const heroSpec0 = plan.entities.find(e => e.role === 'hero') || plan.entities[0];
      const ks0 = Array.isArray(heroSpec0?.key_states) ? heroSpec0.key_states : [];
      const cloudCount = 3;
      const cloudBaseAlt = planDomain === 'aviation' ? 6800.0 : 14000.0;
      for (let ci = 0; ci < cloudCount; ci += 1) {
        const refIdx = Math.min(ks0.length - 1, Math.floor((ci / Math.max(1, cloudCount)) * (ks0.length - 1)));
        const refSt = ks0[refIdx] || { lon: Number(plan.anchor_lon || 0), lat: Number(plan.anchor_lat || 0), heading_deg: 90 };
        const sideSign = (ci % 2 === 0) ? 1 : -1;
        const offDistM = 18000.0 + ci * 9500.0;
        const offBrg = (Number(refSt.heading_deg || 90) + sideSign * 78.0) % 360;
        const cPos = offsetGeo(Number(refSt.lon), Number(refSt.lat), offBrg, offDistM);
        const altLayer = cloudBaseAlt + (ci % 2) * 2600.0;
        const semiMaj = 9200.0 + ci * 2800.0;
        const semiMin = semiMaj * 0.34;
        const cloudEnt = viewer.entities.add({
          position: Cesium.Cartesian3.fromDegrees(cPos[0], cPos[1], altLayer),
          ellipse: {
            semiMajorAxis: semiMaj,
            semiMinorAxis: semiMin,
            rotation: Cesium.Math.toRadians((Number(refSt.heading_deg || 0) + ci * 24) % 180),
            height: altLayer,
            fill: true,
            material: Cesium.Color.fromCssColorString('#F2F8FF').withAlpha(0.11),
          },
          show: false,
        });
        cloudLayers.push({ ent: cloudEnt });
      }
    }

    let transitionVeilEl = null;
    if (hasCameraPlan && typeof document !== 'undefined') {
      transitionVeilEl = document.createElement('div');
      transitionVeilEl.id = 'vebay-transition-veil';
      transitionVeilEl.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:3;opacity:0;background:radial-gradient(ellipse at 50% 45%, rgba(242,248,255,0.88) 12%, rgba(226,240,255,0.68) 65%, rgba(255,255,255,0.92) 100%);';
      document.body.appendChild(transitionVeilEl);
    }

    let lastRangeM = 4000;
    let lastActiveStates = [];

    function updateEntities(tNorm, rangeM, widthPx, heightPx) {
      lastRangeM = Math.max(200, Number(rangeM || 4000));
      lastActiveStates = [];
      let heroStateOut = null;
      let activeTriangles = 0;
      let activeDrawCalls = 0;
      let activeCount = 0;
      let heroWaterlineError = 0;
      let heroLodUsed = 'lod_hero';

      const totalApproxS = Number(plan?.camera_beats?.[plan.camera_beats.length - 1]?.time_s || 17.333);
      const approxTime = tNorm * totalApproxS;
      const inCutawayWin = Boolean(fx.cutaway_card && approxTime >= Number(fx.cutaway_card.start_s) - 0.12 && approxTime <= Number(fx.cutaway_card.end_s) + 0.12);
      const inCaliperCloseWin = rangeM < 6000 && calipers.some(c => approxTime >= Number(c.spec.start_s) - 0.04 && approxTime <= Number(c.spec.end_s) + 0.04);

      for (const cl of cloudLayers) {
        cl.ent.show = lastRangeM < 28000.0;
      }

      const animT = Number.isFinite(Number(globalThis.__vebayAnimT)) ? Number(globalThis.__vebayAnimT) : approxTime;

      for (const a of actors) {
        const isBlockyKit = Boolean(a.spec.blocky_kit);
        const hasWin = Number.isFinite(Number(a.spec.active_start_s)) || Number.isFinite(Number(a.spec.active_end_s));
        const winStart = Number(a.spec.active_start_s ?? -1);
        const winEnd = Number(a.spec.active_end_s ?? 1e9);
        const inActiveWin = !hasWin || (approxTime >= winStart - 1e-4 && (winEnd >= totalApproxS - 1e-3 ? approxTime <= winEnd + 1e-4 : approxTime < winEnd - 1e-4));
        const tr = isBlockyKit
          ? evaluateBlockyTransition(animT, winStart, winEnd, a.spec)
          : { scale_mul: 1.0, alpha: 1.0, sink_frac: 0.0, reveal: 0.0 };
        const hideActor = () => {
          a.heroModel.show = false;
          if (a.lowModel) a.lowModel.show = false;
          if (a.shadowEntity) a.shadowEntity.show = false;
          if (a.groundRingEnt) a.groundRingEnt.show = false;
          if (a.wakePortEnt) a.wakePortEnt.show = false;
          if (a.wakeStbdEnt) a.wakeStbdEnt.show = false;
          if (a.wakeCenterEnt) a.wakeCenterEnt.show = false;
        };
        if (((inCutawayWin || inCaliperCloseWin) && a.spec.role !== 'hero') || !inActiveWin || (isBlockyKit && (tr.scale_mul <= 0.004 || tr.alpha <= 0.01))) {
          hideActor();
          continue;
        }
        const st0 = sampleKeyStates(a.spec.key_states, tNorm);
        if (!st0) continue;
        const domain = String(a.spec.domain || 'maritime').toLowerCase();
        const scale = scaleForCameraRange(rangeM, a.spec.scale_mode, a.spec, hasCameraPlan);
        const effScale = scale * tr.scale_mul;
        let st = st0;
        const scaledOff = Number(a.spec.scaled_offset_m || 0);
        if (scaledOff > 0) {
          // blocky-kit avatar: stand beside its landmark at a distance that tracks the shared scale law
          const off = offsetGeo(st0.lon, st0.lat, Number(a.spec.offset_bearing_deg ?? st0.heading_deg), scaledOff * scale);
          st = { ...st0, lon: off[0], lat: off[1] };
        }
        const rawLenM = Math.max(1.7, Number(a.spec.base_length_m || 20.0));
        const sinkDropM = isBlockyKit ? Math.min(rawLenM * 0.35 * scale, rangeM * 0.022) * tr.sink_frac : 0.0;
        const entAlt = Number(st.alt_m || 0.0) - sinkDropM;
        const hdg = Cesium.Math.toRadians(st.heading_deg);
        const pit = Cesium.Math.toRadians(st.pitch_deg);
        const rol = Cesium.Math.toRadians(st.roll_deg);
        const origin = Cesium.Cartesian3.fromDegrees(st.lon, st.lat, entAlt);
        const frameMat = Cesium.Transforms.headingPitchRollToFixedFrame(origin, new Cesium.HeadingPitchRoll(hdg, pit, rol));
        const mat = Cesium.Matrix4.multiply(frameMat, localAlignMat4, new Cesium.Matrix4());

        const useLow = Boolean(a.lowModel) && (
          isBlockyKit
            ? (rangeM > 420000)
            : ((a.spec.role !== 'hero') || (domain !== 'aviation' && rangeM > 4500) || (rangeM > 480000))
        );
        const isSceneryProp = (domain === 'scenery_prop' || domain.startsWith('scenery_'));
        const propMaxRange = Number(a.spec.max_visible_range_m || 420000);
        if (hasCameraPlan && a.spec.role === 'background' && (domain === 'space' || (!isSceneryProp && rangeM > 95000) || (isSceneryProp && rangeM > propMaxRange))) {
          hideActor();
          continue;
        }
        a.heroModel.modelMatrix = mat;
        a.heroModel.scale = effScale;
        a.heroModel.show = !useLow;
        if (a.lowModel) {
          a.lowModel.modelMatrix = mat;
          a.lowModel.scale = effScale;
          a.lowModel.show = useLow;
        }
        if (isBlockyKit) {
          if (a.blockyShader) {
            a.blockyShader.setUniform('u_reveal', a.spec.diorama_reveal ? tr.reveal : 0.0);
          }
          let effAlpha = tr.alpha;
          if (a.spec.diorama_cutaway && tr.reveal > 0.72) {
            effAlpha = Math.min(effAlpha, mix(1.0, 0.88, clamp01((tr.reveal - 0.72) / 0.28)));
          }
          const col = effAlpha < 0.999 ? Cesium.Color.WHITE.withAlpha(effAlpha) : Cesium.Color.WHITE;
          a.heroModel.color = col;
          if (a.lowModel) a.lowModel.color = col;
          if (a.groundRingEnt && a.groundRingState) {
            const ringR = Math.max(120.0, rawLenM * 0.85 * Math.max(0.25, effScale));
            a.groundRingState.pts = buildRingPts(st.lon, st.lat, 1.5, ringR);
            a.groundRingState.alpha = 0.72 * tr.alpha * (1.0 - 0.35 * smooth(clamp01((animT - (winStart + 0.5)) / 1.0)));
            a.groundRingEnt.show = a.groundRingState.alpha > 0.02 && rangeM <= propMaxRange;
          }
        }
        const activeStats = useLow ? (a.lowStats || a.heroStats) : a.heroStats;
        activeTriangles += Number(activeStats?.triangles || 0);
        activeDrawCalls += Number(activeStats?.draw_calls || 1);
        activeCount += 1;

        const shadowVis = (a.spec.has_contact_shadow !== false)
          && domain !== 'space'
          && domain !== 'rocket'
          && (isBlockyKit
            ? (rangeM < 420000 && tr.alpha > 0.1)
            : ((domain === 'aviation' || domain === 'helicopter') ? rangeM < 450000 : rangeM < (hasCameraPlan ? 260000 : 45000)));
        const effBaseLen = Math.max(1.7, Number(a.spec.base_length_m || 66.0));
        a.shadowState.center = Cesium.Cartesian3.fromDegrees(st.lon, st.lat, domain === 'rail' ? 0.15 : ((GROUND_DIORAMA_DOMAINS.has(domain) || isBlockyKit) ? Math.max(0.06, entAlt - 0.08) : 0.06));
        a.shadowState.semiMajor = (isBlockyKit ? Math.max(1.5, effBaseLen * 0.42) : (domain === 'rail' ? 54 : (domain === 'aviation' ? 38 : (domain === 'helicopter' ? 8.5 : (GROUND_DIORAMA_DOMAINS.has(domain) ? Math.max(1.0, effBaseLen * 0.56) : (WATER_VESSEL_DOMAINS.has(domain) ? Math.max(6.0, effBaseLen * 0.53) : 212)))))) * effScale;
        a.shadowState.semiMinor = (isBlockyKit ? Math.max(1.5, effBaseLen * 0.36) : (domain === 'rail' ? 5 : (domain === 'aviation' ? 30 : (domain === 'helicopter' ? 6.5 : (GROUND_DIORAMA_DOMAINS.has(domain) ? Math.max(0.55, effBaseLen * 0.28) : (WATER_VESSEL_DOMAINS.has(domain) ? Math.max(1.8, effBaseLen * 0.11) : 42)))))) * effScale;
        a.shadowState.rotation = Cesium.Math.toRadians(90 - st.heading_deg);
        a.shadowState.alpha = isBlockyKit ? (0.28 * tr.alpha) : ((domain === 'aviation' || domain === 'helicopter') ? 0.22 : (rangeM < 12000 ? 0.36 : 0.24));
        a.shadowEntity.show = shadowVis;

        const wakeLen = Number(st.wake?.length_m || 0) * scale;
        const wakeSpreadW = Number(st.wake?.width_m || 0) * scale;
        const maxWakeRange = WATER_VESSEL_DOMAINS.has(domain) ? 180000 : 12000000;
        const specHasWake = (a.spec.has_wake !== false) && (domain !== 'space' && !GROUND_DIORAMA_DOMAINS.has(domain)) && (a.spec.role === 'hero' || domain !== 'rocket');
        const isBackgroundActor = a.spec.role === 'background';
        const showBgPair = !hasCameraPlan && actors.length <= 4 && rangeM < 3500;
        const wakeAlpha = Number(st.wake?.opacity || 0) * (rangeM < 45000 ? 0.88 : (WATER_VESSEL_DOMAINS.has(domain) ? 0.45 : 0.72)) * (inCutawayWin ? 0.12 : 1.0) * (isBackgroundActor ? (showBgPair ? 0.78 : 0.42) : 1.0);
        const showWake = specHasWake && wakeLen > 5 && wakeAlpha > 0.02 && rangeM < maxWakeRange;
        if (showWake) {
          const halfTailM = Number(a.spec.base_length_m || 400) * 0.48;
          const sternDist = halfTailM * scale;
          const tailDist = sternDist + wakeLen;
          const wakeZ = WATER_VESSEL_DOMAINS.has(domain) ? 0.14 : Math.max(0.25, entAlt);
          const sternCenter = offsetGeo(st.lon, st.lat, (st.heading_deg + 180) % 360, sternDist);
          const midTail = offsetGeo(st.lon, st.lat, (st.heading_deg + 180) % 360, sternDist + wakeLen * 0.72);
          const sideOffM = (domain === 'aviation' ? 11 : (domain === 'rail' ? 1.8 : 22)) * scale;
          const sternPort = offsetGeo(sternCenter[0], sternCenter[1], (st.heading_deg - 90 + 360) % 360, sideOffM);
          const sternStbd = offsetGeo(sternCenter[0], sternCenter[1], (st.heading_deg + 90) % 360, sideOffM);
          const farTailCenter = offsetGeo(st.lon, st.lat, (st.heading_deg + 180) % 360, tailDist);
          const farPort = offsetGeo(farTailCenter[0], farTailCenter[1], (st.heading_deg - 90 + 360) % 360, wakeSpreadW * 0.52);
          const farStbd = offsetGeo(farTailCenter[0], farTailCenter[1], (st.heading_deg + 90) % 360, wakeSpreadW * 0.52);

          a.wakeState.portPts = [Cesium.Cartesian3.fromDegrees(sternPort[0], sternPort[1], wakeZ), Cesium.Cartesian3.fromDegrees(farPort[0], farPort[1], wakeZ)];
          a.wakeState.stbdPts = [Cesium.Cartesian3.fromDegrees(sternStbd[0], sternStbd[1], wakeZ), Cesium.Cartesian3.fromDegrees(farStbd[0], farStbd[1], wakeZ)];
          a.wakeState.centerPts = [Cesium.Cartesian3.fromDegrees(sternCenter[0], sternCenter[1], Math.max(0.12, wakeZ - 0.02)), Cesium.Cartesian3.fromDegrees(midTail[0], midTail[1], Math.max(0.12, wakeZ - 0.02))];
          a.wakeState.alpha = wakeAlpha;
          a.wakeState.widthPx = rangeM < 3000 ? 6.5 : (rangeM < 45000 ? 4.8 : 3.6);
        }
        a.wakePortEnt.show = domain !== 'rail' && domain !== 'aviation' && (!isBackgroundActor || showBgPair) && showWake;
        a.wakeStbdEnt.show = domain !== 'rail' && domain !== 'aviation' && (!isBackgroundActor || showBgPair) && showWake;
        a.wakeCenterEnt.show = showWake;

        const stOut = { ...st, scale, origin, domain, base_length_m: Number(a.spec.base_length_m || 400.0) };
        lastActiveStates.push(stOut);
        if (a.spec.role === 'hero' && inActiveWin) {
          heroLodUsed = useLow ? 'lod_low' : 'lod_hero';
          // T236: Real post-transform world altitude/waterline anchor deviation from expected frame altitude
          const localAnchor = new Cesium.Cartesian3(0.0, 0.0, Number(a.spec.waterline_offset_m || 0.0));
          const worldAnchor = Cesium.Matrix4.multiplyByPoint(mat, localAnchor, new Cesium.Cartesian3());
          const carto = Cesium.Cartographic.fromCartesian(worldAnchor, scene.globe.ellipsoid);
          heroWaterlineError = carto ? Math.round(Math.abs(carto.height - entAlt) * 10000) / 10000 : 999.0;
          heroStateOut = stOut;
        }
      }

      return {
        heroState: heroStateOut,
        activeCount,
        activeTriangles,
        activeDrawCalls,
        heroWaterlineError,
        heroLodUsed,
      };
    }

    function updatePostCamera(heroState, timeSec, widthPx, heightPx, activePose = null) {
      let heroScreenHeightFrac = 0.0;
      let heroScreenBox = null;
      const uiScale = Math.max(0.75, Number(widthPx || 540) / 540.0);
      if (transitionVeilEl) {
        const va = Math.max(0, Math.min(0.65, Number(activePose?.veil_alpha || 0)));
        transitionVeilEl.style.opacity = String(va);
        if (activePose?.veil_tint && va > 0.01) {
          transitionVeilEl.style.background = `radial-gradient(ellipse at 50% 45%, ${activePose.veil_tint}CC 8%, ${activePose.veil_tint}88 68%, ${activePose.veil_tint}EB 100%)`;
        }
      }
      const projectStateBox = (actSt) => {
        if (!actSt) return null;
        const s = Number(actSt.scale || 1.0);
        const hdg = Number(actSt.heading_deg || 0.0);
        const baseLen = Math.max(2.0, Number(actSt.base_length_m || 400.0));
        const dims = hasCameraPlan
          ? domainBoundingDims(actSt.domain, baseLen)
          : { lengthM: baseLen, halfW: 29.5 * (baseLen / 400.0), hullH: 54.0 * (baseLen / 400.0) };
        const baseAlt = Number(actSt.alt_m || 0.0);
        const halfL = (dims.lengthM * 0.5) * s;
        const halfW = dims.halfW * s;
        const hullH = dims.hullH * s;
        const fwdPt = offsetGeo(actSt.lon, actSt.lat, hdg, halfL);
        const aftPt = offsetGeo(actSt.lon, actSt.lat, (hdg + 180) % 360, halfL);
        const cornerPts = [
          offsetGeo(fwdPt[0], fwdPt[1], (hdg - 90 + 360) % 360, halfW),
          offsetGeo(fwdPt[0], fwdPt[1], (hdg + 90) % 360, halfW),
          offsetGeo(aftPt[0], aftPt[1], (hdg - 90 + 360) % 360, halfW),
          offsetGeo(aftPt[0], aftPt[1], (hdg + 90) % 360, halfW),
        ];
        const pts = [];
        for (const [cLon, cLat] of cornerPts) {
          for (const zAlt of [baseAlt, baseAlt + hullH]) {
            const c2 = scene.cartesianToCanvasCoordinates(Cesium.Cartesian3.fromDegrees(cLon, cLat, zAlt));
            if (c2) pts.push(c2);
          }
        }
        if (pts.length < 2) return null;
        const clampedYs = pts.map(p => Math.max(0, Math.min(heightPx, p.y)));
        const minY = Math.min(...clampedYs);
        const maxY = Math.max(...clampedYs);
        return {
          heightFrac: Math.max(0, Math.min(1, (maxY - minY) / Math.max(1, heightPx))),
          box: {
            minX: Math.min(...pts.map(p => p.x)),
            maxX: Math.max(...pts.map(p => p.x)),
            minY,
            maxY,
          },
        };
      };
      if (heroState) {
        const heroProj = projectStateBox(heroState);
        if (heroProj) {
          heroScreenHeightFrac = heroProj.heightFrac;
          heroScreenBox = heroProj.box;
        }
      }

      // Collect all dynamic DOM HUD candidates for unified collision-free solveHudLayout
      const hudCandidates = [];
      const domRefs = {};
      const maxPillW = Math.floor(widthPx * 0.66);

      // Stage 1 Hook Gate (0.0..1.48s) — larger high-contrast mobile badge
      if (hookGateCtrl) {
        const s0 = Number(hookGateCtrl.spec.start_s);
        const s1 = Number(hookGateCtrl.spec.end_s);
        const active = timeSec >= s0 && timeSec <= s1;
        const fade = active ? Math.min(s0 <= 0.05 ? 1.0 : smooth((timeSec - s0) / 0.16), smooth((s1 - timeSec) / 0.22)) : 0;
        hookGateCtrl.state.alpha = fade * 0.96;
        hookGateCtrl.funnelN.show = active && fade > 0.02;
        hookGateCtrl.funnelS.show = active && fade > 0.02;
        hookGateCtrl.gateBar.show = active && fade > 0.02;
        if (hookGateCtrl.pill) {
          if (active && fade > 0.06) {
            const el = hookGateCtrl.pill;
            el.style.padding = `${Math.round(6 * uiScale)}px ${Math.round(14 * uiScale)}px`;
            el.style.borderWidth = `${Math.max(2, Math.round(3 * uiScale))}px`;
            el.style.borderRadius = `${Math.round(16 * uiScale)}px`;
            const { w, h } = measureHudPill(el, uiScale, 160, 32, maxPillW, 16.5);
            domRefs.hook_gate_pill = { el, alpha: fade };
            hudCandidates.push({
              id: 'hook_gate_pill',
              x: widthPx * 0.5,
              y: heightPx * 0.285,
              width: w,
              height: h,
              priority: 94,
              minYFrac: 0.26,
              maxYFrac: 0.44,
              ignoreHeroExclusion: false,
              shiftOffsetsY: [0, 14, 28, -10, 56, 84],
              shiftOffsetsX: [0, -105, 105, -135, 135],
            });
          } else {
            hookGateCtrl.pill.style.display = 'none';
          }
        }
      }

      // Stage 1 Pinch Beacon & Pill — clean single locator ring (staggered before flags & hero stat)
      if (pinchCtrl) {
        const s0 = Number(pinchCtrl.spec.start_s);
        const s1 = Math.min(Number(pinchCtrl.spec.end_s), s0 + 0.78);
        const active = timeSec >= s0 && timeSec <= s1;
        const fadeIn = s0 <= 0.05 ? 1.0 : smooth((timeSec - s0) / 0.14);
        const fade = active ? Math.min(fadeIn, smooth((s1 - timeSec) / 0.14)) : 0;
        pinchCtrl.state.alpha = fade * 0.90;
        if (pinchCtrl.outer) pinchCtrl.outer.show = false;
        pinchCtrl.inner.show = active && fade > 0.02;
        if (pinchCtrl.pill) {
          const pt = active && fade > 0.08 ? scene.cartesianToCanvasCoordinates(pinchCtrl.pos) : null;
          if (pt) {
            const el = pinchCtrl.pill;
            el.style.padding = `${Math.round(5 * uiScale)}px ${Math.round(11 * uiScale)}px`;
            el.style.borderWidth = `${Math.max(2, Math.round(2.5 * uiScale))}px`;
            el.style.borderRadius = `${Math.round(16 * uiScale)}px`;
            const { w, h } = measureHudPill(el, uiScale, 116, 28, maxPillW, 13.5);
            domRefs.pinch_target_pill = { el, alpha: fade };
            hudCandidates.push({ id: 'pinch_target_pill', x: widthPx * 0.54, y: heightPx * 0.635, width: w, height: h, priority: 88, minYFrac: 0.55, maxYFrac: 0.682 });
          } else {
            pinchCtrl.pill.style.display = 'none';
          }
        }
      }

      // Stage 1 Approach Action Pill — fast entrance before Stage 2 calipers enter
      if (approachCtrl && approachCtrl.pill) {
        const s0 = Number(approachCtrl.spec.start_s);
        const s1Raw = Number(approachCtrl.spec.end_s);
        const s1 = calipers.length ? Math.min(s1Raw, Number(calipers[0].spec.start_s) - 0.08) : s1Raw;
        const active = timeSec >= s0 && timeSec <= s1;
        const fade = active ? Math.min(smooth((timeSec - s0) / 0.12), smooth((s1 - timeSec) / 0.16)) : 0;
        if (active && fade > 0.05) {
          const el = approachCtrl.pill;
          el.style.padding = `${Math.round(5 * uiScale)}px ${Math.round(11 * uiScale)}px`;
          el.style.borderWidth = `${Math.max(2, Math.round(2.5 * uiScale))}px`;
          el.style.borderRadius = `${Math.round(16 * uiScale)}px`;
          const { w, h } = measureHudPill(el, uiScale, 116, 28, maxPillW, 13.5);
          domRefs.approach_tag_pill = { el, alpha: fade };
          hudCandidates.push({ id: 'approach_tag_pill', x: widthPx * 0.5, y: heightPx * 0.635, width: w, height: h, priority: 82, minYFrac: 0.55, maxYFrac: 0.682 });
        } else {
          approachCtrl.pill.style.display = 'none';
        }
      }

      if (turnTagCtrl && turnTagCtrl.pill) {
        const s0 = Number(turnTagCtrl.spec.start_s);
        const s1 = Number(turnTagCtrl.spec.end_s);
        const active = timeSec >= s0 && timeSec <= s1;
        const fade = active ? Math.min(smooth((timeSec - s0) / 0.14), smooth((s1 - timeSec) / 0.14)) : 0;
        if (active && fade > 0.05) {
          const el = turnTagCtrl.pill;
          el.style.padding = `${Math.round(5 * uiScale)}px ${Math.round(12 * uiScale)}px`;
          el.style.borderWidth = `${Math.max(2, Math.round(2.5 * uiScale))}px`;
          el.style.borderRadius = `${Math.round(16 * uiScale)}px`;
          const { w, h } = measureHudPill(el, uiScale, 120, 28, maxPillW, 13.5);
          domRefs.turn_squeeze_pill = { el, alpha: fade };
          hudCandidates.push({ id: 'turn_squeeze_pill', x: widthPx * 0.5, y: heightPx * 0.635, width: w, height: h, priority: 86, minYFrac: 0.55, maxYFrac: 0.682 });
        } else {
          turnTagCtrl.pill.style.display = 'none';
        }
      }

      // Stage 2 Calipers
      for (const cal of calipers) {
        const s0 = Number(cal.spec.start_s);
        const s1 = Number(cal.spec.end_s);
        const inWin = timeSec >= s0 && timeSec <= s1;
        const fadeIn = clamp01((timeSec - s0) / 0.14);
        const fadeOut = clamp01((s1 - timeSec) / 0.18);
        const alpha = inWin ? Math.min(fadeIn, fadeOut) : 0;
        const reveal = inWin ? Math.min(1, clamp01((timeSec - s0) / 0.24)) : 0;
        cal.calState.alpha = alpha;
        cal.calState.reveal = reveal;

        let shipMidWorld = null;
        if (heroState && inWin) {
          const halfLen = Math.max(40.0, Number(cal.spec.ship_length_m || 400) * 0.5) * heroState.scale;
          const sideGap = Math.max(80.0, Math.min(60000.0, halfLen * 0.55));
          const brkAlt = Math.max(12.0, Number(heroState.alt_m || 0.0) + 56.0);
          const sideBrg = (heroState.heading_deg - 90 + 360) % 360;
          const offsetCenter = offsetGeo(heroState.lon, heroState.lat, sideBrg, sideGap);
          const bow = offsetGeo(offsetCenter[0], offsetCenter[1], heroState.heading_deg, halfLen);
          const stern = offsetGeo(offsetCenter[0], offsetCenter[1], (heroState.heading_deg + 180) % 360, halfLen);
          cal.calState.shipPts = [
            Cesium.Cartesian3.fromDegrees(stern[0], stern[1], brkAlt),
            Cesium.Cartesian3.fromDegrees(bow[0], bow[1], brkAlt),
          ];
          shipMidWorld = Cesium.Cartesian3.fromDegrees(offsetCenter[0], offsetCenter[1], brkAlt + 6.0);
        }

        const calSpan = Math.max(0.5, s1 - s0);
        const shipDelay = Math.min(2.45, Math.max(1.02, calSpan * 0.60));
        const shipStageActive = inWin && timeSec >= (s0 + shipDelay);
        const shipAlphaScale = shipStageActive ? smooth((timeSec - (s0 + shipDelay)) / 0.16) : 0;
        const showLines = inWin && alpha > 0.02;
        cal.beamLine.show = showLines;
        cal.northTick.show = showLines;
        cal.southTick.show = showLines;
        if (cal.northPin) cal.northPin.show = showLines;
        if (cal.southPin) cal.southPin.show = showLines;
        cal.shipBracket.show = showLines && shipStageActive && cal.calState.shipPts.length === 2;

        const queuePill = (id, el, worldPt, priority, minYFrac, maxYFrac, xFrac, yFrac, pillShow = true, alphaScale = 1.0) => {
          if (!el || !showLines || !pillShow || reveal < 0.20 || !worldPt) {
            if (el) el.style.display = 'none';
            return;
          }
          const pt = scene.cartesianToCanvasCoordinates(worldPt);
          if (!pt) { el.style.display = 'none'; return; }
          el.style.padding = `${Math.round(5 * uiScale)}px ${Math.round(12 * uiScale)}px`;
          el.style.borderWidth = `${Math.max(2, Math.round(2.5 * uiScale))}px`;
          el.style.borderRadius = `${Math.round(16 * uiScale)}px`;
          const { w, h } = measureHudPill(el, uiScale, 106, 28, maxPillW, 14.5);
          domRefs[id] = { el, alpha: alpha * alphaScale };
          hudCandidates.push({ id, x: widthPx * xFrac, y: heightPx * yFrac, width: w, height: h, priority, minYFrac, maxYFrac });
        };
        queuePill(`chan_${cal.spec.caliper_id}`, cal.chanPill, cal.midPos, 85, 0.28, 0.45, 0.64, 0.355, !shipStageActive, 1.0);
        queuePill(`ship_${cal.spec.caliper_id}`, cal.shipPill, shipMidWorld, 80, 0.54, 0.682, 0.42, 0.625, shipStageActive, shipAlphaScale);
      }

      // Stage 2 Hero Bathymetric Cutaway SVG Card — centered inside safe-zone with bold 2-beat sink
      if (cutawayEl && fx.cutaway_card) {
        const cw = fx.cutaway_card;
        const s0 = Number(cw.start_s);
        const s1 = Number(cw.end_s);
        const active = timeSec >= s0 && timeSec <= s1;
        const alpha = active ? Math.min(smooth((timeSec - s0) / 0.10), smooth((s1 - timeSec) / 0.12)) : 0;
        if (active && alpha > 0.02) {
          const cwSpan = Math.max(0.4, s1 - s0);
          const cwProg = smooth(clamp01((timeSec - s0 - 0.22) / Math.max(0.42, cwSpan * 0.52)));
          const shipGrp = cutawayEl.querySelector('.cw-ship-grp');
          if (shipGrp) {
            const dy = (-22 + 34 * cwProg).toFixed(1);
            const tilt = (1.8 * Math.sin(cwProg * Math.PI)).toFixed(2);
            shipGrp.setAttribute('transform', `translate(0, ${dy}) rotate(${tilt} 210 44)`);
          }
          const draftLine = cutawayEl.querySelector('.cw-draft-line');
          const draftTip = cutawayEl.querySelector('.cw-draft-tip');
          const draftBottomY = 66 + 24 * cwProg;
          if (draftLine) draftLine.setAttribute('y2', (draftBottomY - 6).toFixed(1));
          if (draftTip) {
            const ty = draftBottomY.toFixed(1);
            const by = (draftBottomY - 8).toFixed(1);
            draftTip.setAttribute('points', `210,${ty} 204,${by} 216,${by}`);
          }
          const dangerZone = cutawayEl.querySelector('.cw-danger-zone');
          if (dangerZone) dangerZone.setAttribute('opacity', (0.04 + 0.42 * Math.max(0, (cwProg - 0.30) / 0.70)).toFixed(2));
          const warnGrp = cutawayEl.querySelector('.cw-warn-grp');
          if (warnGrp) warnGrp.setAttribute('opacity', smooth(clamp01((cwProg - 0.55) / 0.25)).toFixed(2));
          const leftArrowX = Math.round(122 + 34 * cwProg);
          const rightArrowX = Math.round(298 - 34 * cwProg);
          const pinchCol = cwProg > 0.52 ? '#FF594D' : '#FFCB45';
          const wLine = cutawayEl.querySelector('.cw-width-line');
          const aLeft = cutawayEl.querySelector('.cw-arrow-l');
          const aRight = cutawayEl.querySelector('.cw-arrow-r');
          if (wLine) {
            wLine.setAttribute('x1', String(leftArrowX + 6));
            wLine.setAttribute('x2', String(rightArrowX - 6));
            wLine.setAttribute('stroke', pinchCol);
          }
          if (aLeft) {
            aLeft.setAttribute('points', `${leftArrowX},133 ${leftArrowX + 14},125 ${leftArrowX + 14},141`);
            aLeft.setAttribute('fill', pinchCol);
          }
          if (aRight) {
            aRight.setAttribute('points', `${rightArrowX},133 ${rightArrowX - 14},125 ${rightArrowX - 14},141`);
            aRight.setAttribute('fill', pinchCol);
          }
          const w = Math.round(widthPx * 0.64);
          const h = Math.round(heightPx * 0.205);
          const titleEl = cutawayEl.querySelector('.cutaway-title');
          if (titleEl) titleEl.style.fontSize = `${Math.round(13.0 * uiScale)}px`;
          cutawayEl.style.padding = `${Math.round(6 * uiScale)}px ${Math.round(10 * uiScale)}px`;
          cutawayEl.style.borderWidth = `${Math.max(2, Math.round(3 * uiScale))}px`;
          cutawayEl.style.borderRadius = `${Math.round(16 * uiScale)}px`;
          cutawayEl.style.width = `${w}px`;
          cutawayEl.style.height = `${h}px`;
          cutawayEl.style.display = 'block';
          domRefs.cutaway_profile_card = { el: cutawayEl, alpha, fixedWidth: true };
          hudCandidates.push({
            id: 'cutaway_profile_card',
            x: widthPx * 0.5,
            y: heightPx * 0.560,
            width: w,
            height: h,
            priority: 100,
            minYFrac: 0.43,
            maxYFrac: 0.680,
            ignoreHeroExclusion: true,
            allowHorizontalShift: false,
            shiftOffsetsY: [0, -10, 10],
          });
        } else {
          cutawayEl.style.display = 'none';
        }
      }

      // Stage 3 Incident Choke Hazard + Barricade + Sync Ring (settles smoothly at 0.55s) + Bow/Stern Beacons
      if (incidentCtrl) {
        const s0 = Number(incidentCtrl.spec.start_s);
        const s1 = Number(incidentCtrl.spec.end_s);
        const active = timeSec >= s0 && timeSec <= s1;
        const fade = active ? Math.min(smooth((timeSec - s0) / 0.16), smooth((s1 - timeSec) / 0.18)) : 0;
        const incProg = active ? smooth(clamp01((timeSec - s0) / 0.55)) : 0;
        incidentCtrl.state.r1 = Math.round(145 + 145 * incProg);
        incidentCtrl.state.r2 = 0;
        incidentCtrl.state.alpha = fade * 0.92;
        if (active && fade > 0.02) {
          incidentCtrl.state.ring1Pts = buildRingPts(Number(incidentCtrl.spec.lon), Number(incidentCtrl.spec.lat), 16.0, incidentCtrl.state.r1);
        }
        incidentCtrl.ring1.show = active && fade > 0.02;
        incidentCtrl.ring2.show = false;
        if (incidentCtrl.barricadeEnt) {
          incidentCtrl.barricadeEnt.show = active && fade > 0.04;
        }
        const showBeacons = active && fade > 0.04 && Boolean(heroState);
        if (showBeacons) {
          const bowPos = offsetGeo(heroState.lon, heroState.lat, heroState.heading_deg, 175 * heroState.scale);
          const sternPos = offsetGeo(heroState.lon, heroState.lat, (heroState.heading_deg + 180) % 360, 170 * heroState.scale);
          incidentCtrl.state.bowPos = Cesium.Cartesian3.fromDegrees(bowPos[0], bowPos[1], 56.0);
          incidentCtrl.state.sternPos = Cesium.Cartesian3.fromDegrees(sternPos[0], sternPos[1], 56.0);
          incidentCtrl.state.beaconAlpha = fade * 0.95;
        }
        if (incidentCtrl.bowBeaconEnt) incidentCtrl.bowBeaconEnt.show = showBeacons;
        if (incidentCtrl.sternBeaconEnt) incidentCtrl.sternBeaconEnt.show = showBeacons;
        if (incidentCtrl.pill) {
          const pt = active && fade > 0.08 ? scene.cartesianToCanvasCoordinates(incidentCtrl.pos) : null;
          if (pt) {
            const el = incidentCtrl.pill;
            el.style.padding = `${Math.round(5 * uiScale)}px ${Math.round(12 * uiScale)}px`;
            el.style.borderWidth = `${Math.max(2, Math.round(2.5 * uiScale))}px`;
            el.style.borderRadius = `${Math.round(16 * uiScale)}px`;
            const { w, h } = measureHudPill(el, uiScale, 126, 28, maxPillW, 13.5);
            domRefs.incident_alert_pill = { el, alpha: fade };
            hudCandidates.push({ id: 'incident_alert_pill', x: widthPx * 0.5, y: heightPx * 0.635, width: w, height: h, priority: 95, minYFrac: 0.55, maxYFrac: 0.682 });
          } else {
            incidentCtrl.pill.style.display = 'none';
          }
        }
      }

      // Stage 3 Malacca Blockade Cross (13.88..17.33s)
      if (blockadeCtrl) {
        const s0 = Number(blockadeCtrl.spec.start_s);
        const s1 = Number(blockadeCtrl.spec.end_s);
        const pillEnd = Number(blockadeCtrl.spec.pill_end_s ?? (s0 + 0.85));
        const active = timeSec >= s0 && timeSec <= s1;
        const fade = active ? Math.min(smooth((timeSec - s0) / 0.16), smooth((s1 - timeSec) / 0.15)) : 0;
        blockadeCtrl.state.alpha = fade * 0.96;
        blockadeCtrl.arm1.show = active && fade > 0.02;
        blockadeCtrl.arm2.show = active && fade > 0.02;
        blockadeCtrl.chokeRing.show = active && fade > 0.02;
        if (blockadeCtrl.pill) {
          const pillActive = active && timeSec <= pillEnd;
          const pt = pillActive && fade > 0.08 ? scene.cartesianToCanvasCoordinates(blockadeCtrl.pos) : null;
          if (pt) {
            const el = blockadeCtrl.pill;
            el.style.padding = `${Math.round(5 * uiScale)}px ${Math.round(11 * uiScale)}px`;
            el.style.borderWidth = `${Math.max(2, Math.round(2.5 * uiScale))}px`;
            el.style.borderRadius = `${Math.round(16 * uiScale)}px`;
            const { w, h } = measureHudPill(el, uiScale, 120, 28, maxPillW, 13.0);
            domRefs.blockade_cross_pill = { el, alpha: fade };
            hudCandidates.push({ id: 'blockade_cross_pill', x: widthPx * 0.5, y: heightPx * 0.635, width: w, height: h, priority: 92, minYFrac: 0.55, maxYFrac: 0.682 });
          } else {
            blockadeCtrl.pill.style.display = 'none';
          }
        }
      }

      // Stage 3 Causal Global Arteries (calm mint corridor -> triggered severed alert red + congestion port ring + safe pill)
      const payoffStart = conclusionCtrl ? Number(conclusionCtrl.spec.start_s) - 0.08 : Infinity;
      const inFinalPayoff = timeSec >= payoffStart;
      let activeSpotlightIdx = -1;
      if (!inFinalPayoff) {
        shockwaves.forEach((otherSw, oIdx) => {
          const oTrig = Number(otherSw.spec.trigger_s);
          const oEnd = Number(otherSw.spec.end_s);
          const oPillEnd = Math.min(
            oEnd,
            payoffStart,
            Number.isFinite(Number(otherSw.spec.pill_end_s)) ? Number(otherSw.spec.pill_end_s) : (oTrig + 0.78),
          );
          if (timeSec >= Number(otherSw.spec.start_s) && timeSec <= oEnd && timeSec >= oTrig && timeSec <= oPillEnd) {
            activeSpotlightIdx = oIdx;
          }
        });
      }
      shockwaves.forEach((sw, swIdx) => {
        const s0 = Number(sw.spec.start_s);
        const s1 = Number(sw.spec.end_s);
        const trig = Number(sw.spec.trigger_s);
        const active = timeSec >= s0 && timeSec <= s1;
        const fade = active ? Math.min(smooth((timeSec - s0) / 0.18), smooth((s1 - timeSec) / 0.18)) : 0;
        const drawProgress = clamp01((timeSec - s0) / 0.50);
        const triggered = active && timeSec >= trig;
        const redProg = triggered ? smooth(clamp01((timeSec - trig) / 0.55)) : 0;
        const isSpotlight = activeSpotlightIdx === swIdx;
        const isDimmedByLaterSpotlight = !inFinalPayoff && activeSpotlightIdx > swIdx && triggered;
        sw.state.pts = interpolateGeoPolyline(sw.spec.points, drawProgress);
        sw.state.redPts = triggered ? interpolateGeoPolyline(sw.spec.points, redProg) : interpolateGeoPolyline(sw.spec.points, 0);
        sw.state.triggered = triggered;
        sw.state.widthPx = inFinalPayoff ? 10.0 : (isSpotlight ? 10.5 : (isDimmedByLaterSpotlight ? 6.5 : 8.0));
        sw.state.alpha = fade * (triggered ? 0.10 : 0.88);
        sw.state.redAlpha = triggered ? fade * (inFinalPayoff ? 0.98 : (isDimmedByLaterSpotlight ? 0.65 : 0.98)) : 0;
        const portExpand = triggered ? smooth(clamp01((timeSec - (trig + 0.22)) / 0.40)) : 0;
        sw.state.ptAlpha = triggered ? fade * smooth((timeSec - (trig + 0.16)) / 0.16) * (isDimmedByLaterSpotlight ? 0.72 : 1.0) : 0;
        sw.state.ringAlpha = triggered ? sw.state.ptAlpha * 0.96 : fade * 0.78;
        sw.state.discAlpha = active && fade > 0.04 ? fade * (triggered ? 0.68 : 0.38) : 0;
        sw.state.portRadiusM = plan.camera_plan
          ? 42000
          : (triggered ? Math.round(330000 + 190000 * (inFinalPayoff ? 1.0 : portExpand)) : 330000);
        const showRing = !plan.camera_plan ? (active && fade > 0.04) : (triggered && sw.state.ptAlpha > 0.04);
        if (showRing && sw.endCoord) {
          sw.state.portRingPts = buildRingPts(sw.endCoord[0], sw.endCoord[1], 14000, sw.state.portRadiusM);
        }
        sw.state.qAlpha[0] = triggered && redProg >= 0.22 ? fade * smooth((redProg - 0.22) / 0.16) : 0;
        sw.state.qAlpha[1] = triggered && redProg >= 0.42 ? fade * smooth((redProg - 0.42) / 0.16) : 0;
        sw.state.qAlpha[2] = triggered && redProg >= 0.62 ? fade * smooth((redProg - 0.62) / 0.16) : 0;
        sw.state.qAlpha[3] = triggered && redProg >= 0.80 ? fade * smooth((redProg - 0.80) / 0.16) : 0;
        sw.lineEnt.show = active && fade > 0.02 && drawProgress > 0.02;
        if (sw.redWaveEnt) sw.redWaveEnt.show = triggered && fade > 0.02 && redProg > 0.03;
        if (sw.portDiscEnt) sw.portDiscEnt.show = !plan.camera_plan && active && fade > 0.04;
        if (sw.portRingEnt) sw.portRingEnt.show = showRing;
        if (sw.portCrossA) sw.portCrossA.show = !plan.camera_plan && triggered && sw.state.ptAlpha > 0.10;
        if (sw.portCrossB) sw.portCrossB.show = !plan.camera_plan && triggered && sw.state.ptAlpha > 0.10;
        sw.beaconEnt.show = triggered && sw.state.ptAlpha > 0.04;
        if (sw.queueDots) {
          sw.queueDots.forEach((qd, qi) => {
            qd.show = !plan.camera_plan && triggered && sw.state.qAlpha[qi] > 0.04;
          });
        }
        if (sw.pill) {
          const pillText = String(sw.spec.pill_text || '').trim();
          const slotStart = trig;
          const slotEnd = Math.min(
            s1,
            payoffStart,
            Number.isFinite(Number(sw.spec.pill_end_s)) ? Number(sw.spec.pill_end_s) : (trig + 0.78),
          );
          const pillActive = triggered && !inFinalPayoff && (activeSpotlightIdx < 0 || isSpotlight) && pillText.length > 0 && timeSec >= slotStart && timeSec <= slotEnd;
          const pt = pillActive && fade > 0.10 ? scene.cartesianToCanvasCoordinates(sw.endWorld) : null;
          if (pt && Number.isFinite(pt.x) && Number.isFinite(pt.y)) {
            const el = sw.pill;
            el.style.padding = `${Math.round(4 * uiScale)}px ${Math.round(9 * uiScale)}px`;
            el.style.borderWidth = `${Math.max(2, Math.round(2.5 * uiScale))}px`;
            el.style.borderRadius = `${Math.round(14 * uiScale)}px`;
            const { w, h } = measureHudPill(el, uiScale, 110, 26, Math.floor(widthPx * 0.58), 11.2);
            const pid = `shock_${sw.spec.id}`;
            domRefs[pid] = { el, alpha: fade };
            hudCandidates.push({
              id: pid,
              x: widthPx * 0.5,
              y: heightPx * 0.555,
              width: w,
              height: h,
              priority: 74 - swIdx * 2,
              minXFrac: 0.10,
              maxXFrac: 0.78,
              minYFrac: 0.27,
              maxYFrac: 0.67,
              shiftOffsetsY: [0, -38, 38, -76, 76],
              shiftOffsetsX: [0, -32, 32, -64, 64],
            });
          } else {
            sw.pill.style.display = 'none';
          }
        }
      });

      // Stage 3 Final Payoff Conclusion Banner (16.35..17.33s)
      if (conclusionCtrl && conclusionCtrl.pill) {
        const s0 = Number(conclusionCtrl.spec.start_s);
        const s1 = Number(conclusionCtrl.spec.end_s);
        const active = timeSec >= s0 && timeSec <= s1;
        const fade = active ? Math.min(smooth((timeSec - s0) / 0.16), smooth((s1 - timeSec) / 0.15)) : 0;
        if (active && fade > 0.05) {
          const el = conclusionCtrl.pill;
          el.style.padding = `${Math.round(8 * uiScale)}px ${Math.round(16 * uiScale)}px`;
          el.style.borderWidth = `${Math.max(2, Math.round(3.5 * uiScale))}px`;
          el.style.borderRadius = `${Math.round(18 * uiScale)}px`;
          const { w, h } = measureHudPill(el, uiScale, 190, 38, maxPillW, 15.5);
          domRefs.conclusion_banner_pill = { el, alpha: fade };
          hudCandidates.push({
            id: 'conclusion_banner_pill',
            x: widthPx * 0.5,
            y: heightPx * 0.642,
            width: w,
            height: h,
            priority: 98,
            minYFrac: 0.56,
            maxYFrac: 0.685,
            ignoreHeroExclusion: true,
            allowHorizontalShift: false,
          });
        } else {
          conclusionCtrl.pill.style.display = 'none';
        }
      }

      // V23.1 Body-Shot Phase B Fact Accents (setup -> accent -> steady settle/read)
      for (const fa of focalAccents) {
        const s0 = Number(fa.spec.start_s);
        const settleS = Number(fa.spec.settle_s ?? (s0 + 0.72));
        const s1 = Number(fa.spec.end_s);
        const active = timeSec >= s0 && timeSec <= s1;
        const fade = active ? Math.min(smooth((timeSec - s0) / 0.22), smooth((s1 - timeSec) / 0.18)) : 0;
        const inSettle = active && timeSec >= settleS;
        const expandT = active ? smooth(clamp01((timeSec - s0) / 0.42)) : 0;
        const faLon = (fa.spec.follow_hero && heroState) ? Number(heroState.lon) : Number(fa.spec.lon || 0);
        const faLat = (fa.spec.follow_hero && heroState) ? Number(heroState.lat) : Number(fa.spec.lat || 0);
        const faAlt = (fa.spec.follow_hero && heroState) ? Number(heroState.alt_m || fa.spec.alt_m || 25.0) : Number(fa.spec.alt_m || 25.0);
        const faPos = Cesium.Cartesian3.fromDegrees(faLon, faLat, faAlt);
        let camDistM = lastRangeM;
        try {
          const camWorld = viewer.camera.positionWC || viewer.camera.position;
          const rawDist = Cesium.Cartesian3.distance(camWorld, faPos);
          if (Number.isFinite(rawDist) && rawDist > 100) {
            camDistM = Math.min(lastRangeM * 1.45, Math.max(250, rawDist));
          }
        } catch (_err) {
          camDistM = lastRangeM;
        }
        const baseRingR = Math.max(120, Math.min(850000, camDistM * 0.13));
        const showRing = active && fade > 0.02 && (fa.spec.ring_enabled !== false) && !(hasCameraPlan && fa.spec.follow_hero);
        fa.state.pos = faPos;
        fa.state.radius = baseRingR;
        fa.state.alpha = fade * (inSettle ? 0.56 : 0.92);
        fa.ringEnt.show = showRing;
        if (showRing) {
          fa.state.ringPts = buildRingPts(faLon, faLat, faAlt, baseRingR);
        }
        if (fa.pill) {
          if (active && fade > 0.05) {
            const pt = scene.cartesianToCanvasCoordinates(faPos);
            const targetX = (pt && Number.isFinite(pt.x)) ? Math.max(widthPx * 0.25, Math.min(widthPx * 0.75, pt.x)) : widthPx * 0.5;
            const el = fa.pill;
            el.style.padding = `${Math.round(7 * uiScale)}px ${Math.round(16 * uiScale)}px`;
            el.style.borderWidth = `${Math.max(2, Math.round(3 * uiScale))}px`;
            el.style.borderRadius = `${Math.round(18 * uiScale)}px`;
            const { w, h } = measureHudPill(el, uiScale, 192, 36, maxPillW, 15.5);
            const pid = `focal_accent_${fa.spec.id}`;
            domRefs[pid] = { el, alpha: fade };
            hudCandidates.push({
              id: pid,
              x: targetX,
              y: heightPx * 0.635,
              width: w,
              height: h,
              priority: 91,
              minYFrac: 0.55,
              maxYFrac: 0.682,
              ignoreHeroExclusion: true,
              shiftOffsetsY: [0, 20, -32],
            });
          } else {
            fa.pill.style.display = 'none';
          }
        }
      }

      if (schematicDisclosureEl) {
        const showDisc = timeSec >= 5.05 && timeSec <= 5.75 && lastRangeM < 72000 && hudCandidates.length === 0;
        if (showDisc) {
          const el = schematicDisclosureEl;
          el.style.padding = `${Math.max(2, Math.round(2 * uiScale))}px ${Math.round(8 * uiScale)}px`;
          const { w: dw, h: dh } = measureHudPill(el, uiScale, 138, 16, maxPillW, 8.8);
          domRefs.schematic_disclosure_tag = { el, alpha: 0.72 };
          hudCandidates.push({
            id: 'schematic_disclosure_tag',
            x: widthPx * 0.5,
            y: heightPx * 0.640,
            width: dw,
            height: dh,
            priority: 40,
            minYFrac: 0.58,
            maxYFrac: 0.675,
            ignoreHeroExclusion: false,
            shiftOffsetsY: [0, -340],
            shiftOffsetsX: [0],
          });
        } else {
          schematicDisclosureEl.style.display = 'none';
        }
      }

      // Enforce Phase B focal budget: when a Body-Shot focal_accent is active, cap at most 2 story HUD items (preserving subtle disclosure tag)
      const anyAccentActive = focalAccents.some((fa) => {
        const s0 = Number(fa.spec.start_s);
        const s1 = Number(fa.spec.end_s);
        return timeSec >= s0 && timeSec <= s1;
      });
      const storyCandidates = hudCandidates.filter(c => c.id !== 'schematic_disclosure_tag');
      if (anyAccentActive && storyCandidates.length > 2) {
        const miscCandidates = hudCandidates.filter(c => c.id === 'schematic_disclosure_tag');
        storyCandidates.sort((a, b) => Number(b.priority || 0) - Number(a.priority || 0));
        const dropped = storyCandidates.splice(2);
        for (const d of dropped) {
          if (domRefs[d.id]?.el) domRefs[d.id].el.style.display = 'none';
          delete domRefs[d.id];
        }
        hudCandidates.length = 0;
        hudCandidates.push(...storyCandidates, ...miscCandidates);
      }

      const layout = solveHudLayout({ candidates: hudCandidates, heroScreenBox, widthPx, heightPx });
      for (const [id, ref] of Object.entries(domRefs)) {
        const pl = layout.placements[id];
        if (!pl || !pl.visible) {
          ref.el.style.display = 'none';
        } else {
          if (!ref.fixedWidth) ref.el.style.width = 'max-content';
          ref.el.style.display = 'block';
          ref.el.style.left = `${pl.x}px`;
          ref.el.style.top = `${pl.y}px`;
          ref.el.style.opacity = String(ref.alpha);
        }
      }

      return {
        heroScreenHeightFrac: Math.round(heroScreenHeightFrac * 10000) / 10000,
        heroScreenBox,
        hudCollisions: layout.collisions,
      };
    }

    const totalModelTris = [...glbStats.values()].reduce((s, v) => s + v.triangles, 0);
    const texBytesEst = 512 * 512 * 4 * uniqueUrls.length;

    return {
      info: {
        entities_3d: actors.length,
        loaded_models: totalLoadedModels,
        model_preload_decode_ms: preloadDecodeMs,
        total_model_triangles: totalModelTris,
        total_model_draw_calls: actors.length,
        texture_memory_bytes_estimate: texBytesEst,
      },
      updateEntities,
      updatePostCamera,
    };
  }

  globalThis.VebayEntity3DRuntime = {
    init,
    sampleKeyStates,
    solveHudLayout,
    boxesOverlap,
    easeOutBack106,
    easeInCubic,
    evaluateBlockyTransition,
  };
})();
