/* global Cesium */
(() => {
  const clamp01 = v => Math.max(0, Math.min(1, Number(v) || 0));
  const smooth = v => { const t = clamp01(v); return t * t * (3 - 2 * t); };

  function evaluateRasterOverzoom({
    rangeM = 500000,
    latDeg = 0.0,
    fovDeg = 44.0,
    viewportHeightPx = 960,
    maxNativeZoom = 8,
    activeRasterAlpha = 1.0,
    hasCoastalStage = false,
    showCoast = false,
  } = {}) {
    const rng = Math.max(100.0, Number(rangeM) || 500000);
    const latRad = Math.max(-85.0, Math.min(85.0, Number(latDeg) || 0.0)) * Math.PI / 180.0;
    const fovRad = Math.max(10.0, Math.min(110.0, Number(fovDeg) || 44.0)) * Math.PI / 180.0;
    const hPx = Math.max(1.0, Number(viewportHeightPx) || 960);
    const screenMetersPerPx = (2.0 * rng * Math.tan(fovRad * 0.5)) / hPx;
    const nativeMetersPerPx = (Math.max(0.2, Math.cos(latRad)) * 40075016.686) / (256.0 * Math.pow(2, Math.max(0, Number(maxNativeZoom) || 5)));
    const texelMagnification = nativeMetersPerPx / Math.max(0.01, screenMetersPerPx);
    const maskedBy3DStage = Boolean(hasCoastalStage && showCoast && Number(activeRasterAlpha) <= 0.35);
    return {
      screen_meters_per_px: Math.round(screenMetersPerPx * 100) / 100,
      native_meters_per_px: Math.round(nativeMetersPerPx * 100) / 100,
      texel_magnification: Math.round(texelMagnification * 100) / 100,
      effective_raster_overzoom: Boolean(!maskedBy3DStage && texelMagnification > 4.0 && Number(activeRasterAlpha) > 0.35),
    };
  }

  function init(viewer, config) {
    if (!config || (!config.enable_3d_entities && !config.enable_cinematic_map)) return null;
    const scene = viewer.scene;
    if (viewer.clock) {
      viewer.clock.shouldAnimate = false;
    }
    scene.globe.depthTestAgainstTerrain = true;
    scene.logarithmicDepthBuffer = true;
    scene.highDynamicRange = true;
    scene.globe.showGroundAtmosphere = true;
    scene.globe.tileCacheSize = 1024;
    if (scene.skyAtmosphere && Array.isArray(config.shots)) {
      scene.skyAtmosphere.show = true;
    }

    // Directional golden-hour sun key relative to episode anchor or active camera hemisphere
    const hasGenCameraPlan = Boolean(config.entity3d?.camera_plan);
    const centerLon = Number(config.entity3d?.anchor_lon ?? config.entity3d?.calipers?.[0]?.anchor_lon ?? 103.75);
    const centerLat = Number(config.entity3d?.anchor_lat ?? config.entity3d?.calipers?.[0]?.anchor_lat ?? 1.14);
    const domainName = String(config.entity3d?.domain || 'maritime').toLowerCase();
    const updateSunForCoord = (sLon, sLat, azShiftDeg = 0) => {
      const sunOrigin = Cesium.Cartesian3.fromDegrees(sLon, sLat, 0.0);
      const sunEnu = Cesium.Transforms.eastNorthUpToFixedFrame(sunOrigin);
      const azRad = (azShiftDeg * Math.PI) / 180.0;
      const sx = -0.48 * Math.cos(azRad) - (-0.34) * Math.sin(azRad);
      const sy = -0.48 * Math.sin(azRad) + (-0.34) * Math.cos(azRad);
      const localVec = Cesium.Cartesian3.normalize(new Cesium.Cartesian3(sx, sy, -0.81), new Cesium.Cartesian3());
      const worldVec = Cesium.Matrix4.multiplyByPointAsVector(sunEnu, localVec, new Cesium.Cartesian3());
      return Cesium.Cartesian3.normalize(worldVec, worldVec);
    };
    scene.light = new Cesium.DirectionalLight({
      direction: updateSunForCoord(centerLon, centerLat, 0),
      color: Cesium.Color.fromCssColorString(hasGenCameraPlan && domainName === 'subsea' ? '#BCEEFF' : '#FFF5DF'),
      intensity: hasGenCameraPlan ? (domainName === 'subsea' ? 2.15 : 2.55) : 2.45,
    });

    if (scene.skyAtmosphere) {
      scene.skyAtmosphere.brightnessShift = hasGenCameraPlan ? 0.08 : 0.0;
      scene.skyAtmosphere.saturationShift = hasGenCameraPlan ? 0.14 : 0.0;
    }

    if (scene.fog) {
      scene.fog.enabled = true;
      scene.fog.density = 0.000032;
      scene.fog.minimumBrightness = 0.55;
      scene.fog.screenSpaceErrorFactor = 4.0;
    }

    // Build close-range bathymetry/reef primitives separately from sleek corridor ribbons
    const stage = config.entity3d?.coastal_geometry || {};
    const extrusions = Array.isArray(stage.land_extrusions) ? stage.land_extrusions : [];
    const shoalRings = Array.isArray(stage.shoal_rings) ? stage.shoal_rings : [];
    const coastalPrimitives = [];
    const ribbonPrimitives = [];

    const addPolyPrimitive = (ring, { targetList = coastalPrimitives, height = 0.1, extrudedHeight = null, colorCss = '#2F8564', alpha = 1.0, translucent = false, flat = false, closed = false }) => {
      if (!Array.isArray(ring) || ring.length < 3) return;
      const positions = ring.map(([lo, la]) => Cesium.Cartesian3.fromDegrees(lo, la));
      const polyOpts = {
        polygonHierarchy: new Cesium.PolygonHierarchy(positions),
        height,
        vertexFormat: Cesium.PerInstanceColorAppearance.VERTEX_FORMAT,
      };
      if (extrudedHeight !== null && extrudedHeight !== undefined) {
        polyOpts.extrudedHeight = extrudedHeight;
      }
      const prim = scene.primitives.add(new Cesium.Primitive({
        geometryInstances: [new Cesium.GeometryInstance({
          geometry: new Cesium.PolygonGeometry(polyOpts),
          attributes: {
            color: Cesium.ColorGeometryInstanceAttribute.fromColor(
              Cesium.Color.fromCssColorString(colorCss).withAlpha(alpha)
            ),
          },
        })],
        appearance: new Cesium.PerInstanceColorAppearance({
          translucent,
          closed,
          flat,
        }),
        asynchronous: false,
      }));
      prim.show = false;
      targetList.push(prim);
    };

    if (Array.isArray(stage.trench_ring)) {
      addPolyPrimitive(stage.trench_ring, {
        height: 0.04,
        colorCss: stage.trench_css || '#082E4F',
        alpha: Number(stage.trench_alpha ?? 0.38),
        translucent: true,
        flat: true,
        closed: false,
      });
    }
    const trenchRings = Array.isArray(stage.trench_rings) ? stage.trench_rings : [];
    for (const tr of trenchRings) {
      addPolyPrimitive(tr?.ring, {
        height: 0.04,
        colorCss: tr?.color_css || '#082E4F',
        alpha: Number(tr?.alpha ?? 0.72),
        translucent: true,
        flat: true,
        closed: false,
      });
    }
    for (const sRing of shoalRings) {
      addPolyPrimitive(sRing?.ring, {
        height: 0.09,
        extrudedHeight: 0.35,
        colorCss: sRing?.color_css || '#24A89B',
        alpha: 0.36,
        translucent: true,
        flat: true,
        closed: false,
      });
    }
    for (const item of extrusions) {
      if (Array.isArray(item.sand_ring)) {
        addPolyPrimitive(item.sand_ring, {
          height: 0.12,
          extrudedHeight: Number(item.sand_height_m || 1.05),
          colorCss: item.sand_css || '#E2D29B',
          alpha: 1.0,
          translucent: false,
          flat: false,
          closed: true,
        });
      }
      if (Array.isArray(item.ring)) {
        addPolyPrimitive(item.ring, {
          height: 1.0,
          extrudedHeight: Number(item.height_m || 32.0),
          colorCss: item.color_css || '#2F8564',
          alpha: 1.0,
          translucent: false,
          flat: false,
          closed: true,
        });
      }
    }
    const corridorRibbons = Array.isArray(stage.corridor_ribbons) ? stage.corridor_ribbons : [];
    for (const rib of corridorRibbons) {
      if (Array.isArray(rib?.shoulder_ring)) {
        addPolyPrimitive(rib.shoulder_ring, {
          targetList: ribbonPrimitives,
          height: 0.4,
          extrudedHeight: Number(rib.shoulder_height_m || 2.4),
          colorCss: rib.shoulder_css || '#D8C593',
          alpha: 1.0,
          translucent: false,
          flat: false,
          closed: true,
        });
      }
      if (Array.isArray(rib?.deck_ring)) {
        const deckBase = Number(rib.deck_base_m ?? 2.4);
        const deckTop = Number(rib.deck_top_m ?? 5.6);
        addPolyPrimitive(rib.deck_ring, {
          targetList: ribbonPrimitives,
          height: deckBase,
          extrudedHeight: deckTop,
          colorCss: rib.deck_css || '#223042',
          alpha: 1.0,
          translucent: false,
          flat: false,
          closed: true,
        });
      }
      for (const dashRing of Array.isArray(rib?.lane_dashes) ? rib.lane_dashes : []) {
        const deckTop = Number(rib?.deck_top_m ?? 5.6);
        addPolyPrimitive(dashRing, {
          targetList: ribbonPrimitives,
          height: deckTop + 0.05,
          extrudedHeight: deckTop + 0.22,
          colorCss: rib?.lane_css || '#FFFDF5',
          alpha: 1.0,
          translucent: false,
          flat: true,
          closed: true,
        });
      }
    }

    // Smooth ocean bathy pool & high-altitude aviation veil mask close-range native raster stretching
    const waterAlphaState = { value: 0 };
    const waterPool = viewer.entities.add({
      position: Cesium.Cartesian3.fromDegrees(centerLon, centerLat, 0.02),
      ellipse: {
        semiMajorAxis: 26000,
        semiMinorAxis: 26000,
        height: 0.02,
        material: new Cesium.ColorMaterialProperty(
          new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#0B3D66').withAlpha(waterAlphaState.value * 0.90), false)
        ),
      },
      show: false,
    });
    const innerChannelSheen = viewer.entities.add({
      position: Cesium.Cartesian3.fromDegrees(centerLon, centerLat, 0.03),
      ellipse: {
        semiMajorAxis: 4200,
        semiMinorAxis: 1320,
        rotation: Cesium.Math.toRadians(-(Number(config.entity3d?.calipers?.[0]?.channel_bearing_deg || 105) - 90)),
        height: 0.03,
        material: new Cesium.ColorMaterialProperty(
          new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#1C88BD').withAlpha(waterAlphaState.value * 0.58), false)
        ),
      },
      show: false,
    });
    const aeroAlphaState = { value: 0, pos: Cesium.Cartesian3.fromDegrees(centerLon, centerLat, 4200.0) };
    const aeroPool = viewer.entities.add({
      position: new Cesium.CallbackProperty(() => aeroAlphaState.pos, false),
      ellipse: {
        semiMajorAxis: 95000,
        semiMinorAxis: 95000,
        height: 4200.0,
        material: new Cesium.ColorMaterialProperty(
          new Cesium.CallbackProperty(() => Cesium.Color.fromCssColorString('#1B4978').withAlpha(aeroAlphaState.value * 0.88), false)
        ),
      },
      show: false,
    });

    function updateFrame(camState, globalTileLayer, regionalLayers, baseLayer) {
      const range = Number(camState?.range ?? 500000);
      const sLon = Number.isFinite(Number(camState?.lon)) ? Number(camState.lon) : centerLon;
      const sLat = Number.isFinite(Number(camState?.lat)) ? Number(camState.lat) : centerLat;
      if (hasGenCameraPlan && scene.light) {
        const azShift = Number(camState?.light_azimuth_shift_deg || 0);
        scene.light.direction = updateSunForCoord(sLon, sLat, azShift);
      }
      const closeFactor = smooth((115000 - range) / 55000);
      const closeStageFade = (!hasGenCameraPlan && coastalPrimitives.length > 0 && range < 72000) ? smooth((72000 - range) / 44000) : 0.0;
      const aeroFade = 0.0;
      const stageMask = hasGenCameraPlan ? 0.0 : closeStageFade;
      scene.globe.maximumScreenSpaceError = 0.55;
      const rasterAlpha = hasGenCameraPlan ? 1.0 : Math.max(0.18, 1.0 - 0.82 * stageMask);
      const regAlpha = hasGenCameraPlan ? 1.0 : Math.max(0.18, 1.0 - 0.82 * stageMask);
      if (baseLayer) baseLayer.alpha = hasGenCameraPlan ? 1.0 : Math.max(0.18, 1.0 - 0.82 * stageMask);
      if (globalTileLayer) {
        globalTileLayer.alpha = rasterAlpha;
        globalTileLayer.show = true;
      }
      if (Array.isArray(regionalLayers)) {
        for (const rl of regionalLayers) {
          rl.alpha = regAlpha;
          rl.show = true;
        }
      }
      scene.globe.baseColor = Cesium.Color.fromCssColorString('#031226');
      const allowWaterOverlay = !hasGenCameraPlan && (domainName === 'maritime' || domainName === 'subsea');
      waterAlphaState.value = allowWaterOverlay ? closeFactor : 0;
      waterPool.show = allowWaterOverlay && closeFactor > 0.01;
      innerChannelSheen.show = allowWaterOverlay && closeFactor > 0.01;
      aeroAlphaState.value = 0;
      aeroPool.show = false;

      const showCoast = !hasGenCameraPlan && range < 72000;
      for (const p of coastalPrimitives) {
        p.show = showCoast;
      }
      const showRibbons = hasGenCameraPlan ? (range < 420000) : showCoast;
      for (const p of ribbonPrimitives) {
        p.show = showRibbons;
      }

      if (scene.fog) {
        if (hasGenCameraPlan) {
          scene.fog.density = domainName === 'subsea' ? 0.000065 : 0.0000018;
          scene.fog.minimumBrightness = domainName === 'subsea' ? 0.35 : 0.18;
          scene.fog.screenSpaceErrorFactor = range < 45000 ? 4.2 : 2.0;
        } else {
          scene.fog.density = range < 25000 ? 0.00016 : 0.000018;
          scene.fog.screenSpaceErrorFactor = range < 25000 ? 6.0 : 2.0;
        }
      }

      const camCarto = viewer.camera?.positionCartographic;
      const targetLon = Number(camState?.lon);
      const targetLat = Number(camState?.lat);
      const targetCarto = (Number.isFinite(targetLon) && Number.isFinite(targetLat))
        ? Cesium.Cartographic.fromDegrees(targetLon, targetLat, 0.0)
        : camCarto;
      const activeRegional = Array.isArray(regionalLayers)
        ? regionalLayers.filter(rl => {
            if (!rl || !rl.show || Number(rl.alpha ?? 1) <= 0.05) return false;
            const rect = rl.imageryProvider?.rectangle;
            return !rect || (targetCarto && Cesium.Rectangle.contains(rect, targetCarto)) || (camCarto && Cesium.Rectangle.contains(rect, camCarto));
          })
        : [];
      const hasRegional = activeRegional.length > 0;
      const detectedZoom = hasRegional
        ? Math.max(...activeRegional.map(rl => Number(rl?.imageryProvider?.maximumLevel ?? 8)))
        : Number(globalTileLayer?.imageryProvider?.maximumLevel ?? 5);
      const activeRasterAlpha = hasRegional ? regAlpha : rasterAlpha;
      const camAltM = Number.isFinite(camCarto?.height) ? Math.max(0, camCarto.height) : 0;
      const pitchRad = Math.abs(Number(viewer.camera?.pitch ?? -0.6));
      const groundSlantRangeM = Math.max(range, camAltM / Math.max(0.25, Math.sin(pitchRad)));
      const oz = evaluateRasterOverzoom({
        rangeM: groundSlantRangeM,
        latDeg: Number(camState?.lat ?? centerLat),
        fovDeg: Number(camState?.fov_deg ?? 44.0),
        viewportHeightPx: Number(config.height || scene.canvas?.clientHeight || 960),
        maxNativeZoom: detectedZoom,
        activeRasterAlpha,
        hasCoastalStage: !hasGenCameraPlan && coastalPrimitives.length > 0,
        showCoast: showCoast,
      });

      return {
        close_stage_blend: Math.round(closeFactor * 1000) / 1000,
        effective_raster_overzoom: oz.effective_raster_overzoom,
        texel_magnification: oz.texel_magnification,
      };
    }

    return { updateFrame };
  }

  globalThis.VebayLightingAtmosphere = { init, evaluateRasterOverzoom };
})();
