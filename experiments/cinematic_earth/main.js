/* global Cesium */
(() => {
  const clamp01 = value => Math.max(0, Math.min(1, value));
  const smoother = value => {
    const t = clamp01(value);
    return t * t * t * (t * (t * 6 - 15) + 10);
  };
  const mix = (a, b, t) => a + (b - a) * t;

  async function boot() {
    const imagery = await Cesium.SingleTileImageryProvider.fromUrl('/nasa/earth.jpg', {
      rectangle: Cesium.Rectangle.MAX_VALUE,
      tileWidth: 8192,
      tileHeight: 4096,
    });
    const viewer = new Cesium.Viewer('earth', {
      animation: false,
      baseLayer: false,
      baseLayerPicker: false,
      fullscreenButton: false,
      geocoder: false,
      homeButton: false,
      infoBox: false,
      navigationHelpButton: false,
      sceneModePicker: false,
      selectionIndicator: false,
      timeline: false,
      useDefaultRenderLoop: false,
      useBrowserRecommendedResolution: false,
      orderIndependentTranslucency: true,
      contextOptions: {
        webgl: { alpha: false, antialias: true, preserveDrawingBuffer: true },
      },
    });
    const earthLayer = viewer.imageryLayers.addImageryProvider(imagery);
    earthLayer.brightness = .94;
    earthLayer.contrast = 1.08;
    earthLayer.saturation = .93;
    earthLayer.gamma = 1.0;
    const scene = viewer.scene;
    scene.highDynamicRange = true;
    scene.fxaa = true;
    scene.msaaSamples = 4;
    scene.globe.enableLighting = true;
    scene.globe.showGroundAtmosphere = true;
    scene.globe.baseColor = Cesium.Color.fromCssColorString('#020610');
    scene.globe.maximumScreenSpaceError = 1.0;
    scene.globe.tileCacheSize = 1000;
    scene.skyAtmosphere.show = true;
    scene.skyAtmosphere.hueShift = -0.015;
    scene.skyAtmosphere.saturationShift = -0.13;
    scene.skyAtmosphere.brightnessShift = -0.16;
    scene.atmosphere.dynamicLighting = Cesium.DynamicAtmosphereLightingType.SCENE_LIGHT;
    scene.atmosphere.lightIntensity = 4.1;
    scene.atmosphere.mieAnisotropy = 0.82;
    const keyLight = new Cesium.DirectionalLight({
      direction: Cesium.Cartesian3.normalize(
        new Cesium.Cartesian3(-0.82, 0.26, 0.51), new Cesium.Cartesian3()),
      color: Cesium.Color.fromCssColorString('#fff4dc'),
      intensity: 1.46,
    });
    scene.light = keyLight;
    // Cesium's physical atmosphere already supplies the limb response.  Bloom
    // is deliberately disabled: in headless HDR it can chromatically clip
    // high-albedo polar pixels and recreate the hard synthetic halo we reject.
    scene.postProcessStages.bloom.enabled = false;
    viewer.camera.frustum.fov = Cesium.Math.toRadians(50.0);

    function setCamera(progress) {
      const t = smoother(progress);
      // Keep WGS84 geometry fixed and express the apparent Earth spin as a
      // longitude-relative camera transform.  Rotating Cesium's geocentric
      // globe object would detach later GeoJSON, borders and routes from the
      // surface.  Two independent curves make the motion readable:
      //   1) a steady 18-degree planetary turn, with soft acceleration;
      //   2) a restrained 3-degree camera orbit for parallax and composition.
      const spinT = smoother(clamp01((progress - 0.015) / 0.97));
      const earthRotation = mix(0.0, 18.0, spinT);
      const cameraOrbit = 3.0 * Math.sin(Math.PI * progress * 0.84);
      const longitude = -49.0 + earthRotation + cameraOrbit;
      const latitude = mix(17.0, 21.5, t) + 0.45 * Math.sin(Math.PI * progress);
      const altitude = mix(22_800_000, 20_800_000, t);
      const position = Cesium.Cartesian3.fromDegrees(longitude, latitude, altitude);
      const direction = Cesium.Cartesian3.normalize(
        Cesium.Cartesian3.negate(position, new Cesium.Cartesian3()), new Cesium.Cartesian3());
      const north = Cesium.Cartesian3.UNIT_Z;
      const right = Cesium.Cartesian3.normalize(
        Cesium.Cartesian3.cross(direction, north, new Cesium.Cartesian3()),
        new Cesium.Cartesian3());
      const up = Cesium.Cartesian3.normalize(
        Cesium.Cartesian3.cross(right, direction, new Cesium.Cartesian3()),
        new Cesium.Cartesian3());
      // A camera-relative grazing key creates a stable, soft terminator while
      // the planet turns.  This avoids the flat front-lit ball look without
      // allowing the night side to lose all geographic detail.
      const lightDirection = Cesium.Cartesian3.clone(direction, new Cesium.Cartesian3());
      Cesium.Cartesian3.add(
        lightDirection,
        Cesium.Cartesian3.multiplyByScalar(right, -0.58, new Cesium.Cartesian3()),
        lightDirection,
      );
      Cesium.Cartesian3.add(
        lightDirection,
        Cesium.Cartesian3.multiplyByScalar(up, 0.16, new Cesium.Cartesian3()),
        lightDirection,
      );
      keyLight.direction = Cesium.Cartesian3.normalize(lightDirection, lightDirection);
      viewer.camera.setView({ destination: position, orientation: { direction, up } });
    }

    window.renderEarthFrame = async (frame, total) => {
      const progress = total <= 1 ? 1 : frame / (total - 1);
      setCamera(progress);
      scene.render();
      await new Promise(resolve => requestAnimationFrame(resolve));
      scene.render();
      return {frame, progress};
    };

    setCamera(0);
    // `fromUrl` resolves the source image, but GPU upload and globe tile
    // refinement finish on subsequent render ticks.  Do not expose frame 0
    // until the actual globe is resident; a black first frame is a hard fail.
    for (let i = 0; i < 180; i += 1) {
      scene.render();
      await new Promise(resolve => requestAnimationFrame(resolve));
      if (i >= 20 && scene.globe.tilesLoaded) break;
    }
    window.__earthInfo = {
      renderer: scene.context.webgl2 ? 'WebGL2' : 'WebGL1',
      maximumTextureSize: scene.context.maximumTextureSize,
      source: 'NASA Blue Marble local verified raster',
      earthRotationDegrees: 18.0,
      cameraOrbitDegrees: 3.0,
    };
    window.__earthReady = true;
  }

  boot().catch(error => {
    window.__earthError = String(error && error.stack || error);
    console.error(error);
  });
})();
