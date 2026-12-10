import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {chromium} from 'playwright-core';
import {buildChromeArgs, closeSession, resolveBrowserExecutable} from './render_cinematic_earth.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const cesiumRoot = path.join(root, 'node_modules', 'cesium', 'Build', 'Cesium');
const webRoot = path.join(root, 'engine', 'cinematic_earth_web');

const MIME = new Map([
  ['.html', 'text/html; charset=utf-8'],
  ['.js', 'text/javascript; charset=utf-8'],
  ['.css', 'text/css; charset=utf-8'],
  ['.json', 'application/json'],
  ['.wasm', 'application/wasm'],
  ['.glb', 'model/gltf-binary'],
  ['.png', 'image/png'],
]);

function parseArgs(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] && argv[i].startsWith('--')) out[argv[i].slice(2)] = argv[i + 1];
  }
  return out;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const glbPath = path.resolve(args.glb || path.join(root, 'assets', '3d', 'models', 'vebay_container_ship_generic_400m.glb'));
  const outJson = args.out ? path.resolve(args.out) : null;
  if (!fs.existsSync(glbPath)) throw new Error(`Missing --glb: ${glbPath}`);
  const glbBytes = fs.readFileSync(glbPath);
  const corruptBytes = Buffer.from('NOT_A_GLB_HEADER_CORRUPT_DATA', 'utf8');

  const html = `<!doctype html>
<html><head><meta charset="utf-8"/>
<link rel="icon" href="data:,"/>
<link rel="stylesheet" href="/cesium/Widgets/widgets.css"/>
<style>html,body,#c{width:540px;height:540px;margin:0;overflow:hidden;background:#0a1c2e;}</style>
<script>window.CESIUM_BASE_URL='/cesium/';</script>
<script src="/cesium/Cesium.js"></script>
<script src="/web/lighting_atmosphere.js"></script>
<script src="/web/entity3d_runtime.js"></script>
</head><body><div id="c"></div>
<script>
Cesium.Ion.defaultAccessToken = '';
window.__runChecks = async () => {
  const viewer = new Cesium.Viewer('c', {
    animation:false,
    baseLayer: new Cesium.ImageryLayer(new Cesium.GridImageryProvider()),
    baseLayerPicker:false, fullscreenButton:false,
    geocoder:false, homeButton:false, infoBox:false, navigationHelpButton:false,
    sceneModePicker:false, selectionIndicator:false, timeline:false,
    useDefaultRenderLoop:false, useBrowserRecommendedResolution:false,
    contextOptions:{webgl:{alpha:false, antialias:false, preserveDrawingBuffer:true}},
  });
  const scene = viewer.scene;
  scene.skyBox.show = false;
  scene.sun.show = false;
  scene.moon.show = false;
  scene.skyAtmosphere.show = false;
  scene.globe.enableLighting = false;

  const baseState = [{ t_norm: 0, lon: 103.75, lat: 1.14, alt_m: 0.0, heading_deg: 90.0, wake: { length_m: 0, width_m: 0, opacity: 0 } }];

  // 1. Missing GLB fail-closed
  let missingErr = '';
  try {
    await globalThis.VebayEntity3DRuntime.init(viewer, {
      enable_3d_entities: true,
      entity3d: { entities: [{ asset_id: 'missing', role: 'hero', model_url: '/missing_404.glb', key_states: baseState }], calipers: [] },
    });
  } catch (e) {
    missingErr = String(e && e.message || e);
  }

  // 2. Corrupt GLB fail-closed
  let corruptErr = '';
  try {
    await globalThis.VebayEntity3DRuntime.init(viewer, {
      enable_3d_entities: true,
      entity3d: { entities: [{ asset_id: 'corrupt', role: 'hero', model_url: '/corrupt.glb', key_states: baseState }], calipers: [] },
    });
  } catch (e) {
    corruptErr = String(e && e.message || e);
  }

  // 3. Real WebGL depth occlusion: Opaque 3D bluff occludes target behind it & Globe clips underwater mesh
  const makeRectRing = (lonC, latC, halfLonDeg, halfLatDeg) => [
    [lonC - halfLonDeg, latC - halfLatDeg],
    [lonC + halfLonDeg, latC - halfLatDeg],
    [lonC + halfLonDeg, latC + halfLatDeg],
    [lonC - halfLonDeg, latC + halfLatDeg],
    [lonC - halfLonDeg, latC - halfLatDeg],
  ];

  const lighting = globalThis.VebayLightingAtmosphere.init(viewer, {
    enable_3d_entities: true,
    entity3d: {
      calipers: [{ anchor_lon: 103.75, anchor_lat: 1.14, channel_bearing_deg: 90 }],
      coastal_geometry: {
        land_extrusions: [{
          id: 'test_bluff',
          ring: makeRectRing(103.75, 1.135, 0.014, 0.0035),
          height_m: 68.0,
          color_css: '#2F8564',
        }],
      },
    },
  });

  // Unlit bright RED target box behind the bluff at (103.75, 1.142), height 1m..42m
  const targetPos = makeRectRing(103.75, 1.142, 0.0014, 0.0014).map(([lo, la]) => Cesium.Cartesian3.fromDegrees(lo, la));
  const targetPrim = scene.primitives.add(new Cesium.Primitive({
    geometryInstances: [new Cesium.GeometryInstance({
      geometry: new Cesium.PolygonGeometry({
        polygonHierarchy: new Cesium.PolygonHierarchy(targetPos),
        height: 1.0,
        extrudedHeight: 42.0,
        vertexFormat: Cesium.PerInstanceColorAppearance.VERTEX_FORMAT,
      }),
      attributes: { color: Cesium.ColorGeometryInstanceAttribute.fromColor(Cesium.Color.RED) },
    })],
    appearance: new Cesium.PerInstanceColorAppearance({ flat: true, translucent: false, closed: true }),
    asynchronous: false,
  }));

  // Subsurface MAGENTA probe strictly below sea level (-28m .. -4m) at (103.75, 1.125)
  const subPos = makeRectRing(103.75, 1.125, 0.002, 0.002).map(([lo, la]) => Cesium.Cartesian3.fromDegrees(lo, la));
  const subPrim = scene.primitives.add(new Cesium.Primitive({
    geometryInstances: [new Cesium.GeometryInstance({
      geometry: new Cesium.PolygonGeometry({
        polygonHierarchy: new Cesium.PolygonHierarchy(subPos),
        height: -28.0,
        extrudedHeight: -4.0,
        vertexFormat: Cesium.PerInstanceColorAppearance.VERTEX_FORMAT,
      }),
      attributes: { color: Cesium.ColorGeometryInstanceAttribute.fromColor(Cesium.Color.MAGENTA) },
    })],
    appearance: new Cesium.PerInstanceColorAppearance({ flat: true, translucent: false, closed: true }),
    asynchronous: false,
  }));

  const countColors = () => {
    const w = scene.canvas.width, h = scene.canvas.height;
    const cv = document.createElement('canvas');
    cv.width = w; cv.height = h;
    const ctx = cv.getContext('2d');
    ctx.drawImage(scene.canvas, 0, 0);
    const d = ctx.getImageData(0, 0, w, h).data;
    let red = 0, green = 0, magenta = 0;
    for (let i = 0; i < d.length; i += 4) {
      const r = d[i], g = d[i + 1], b = d[i + 2];
      if (r > 180 && g < 60 && b < 60) red++;
      if (g > 110 && g > r + 20 && g >= b) green++;
      if (r > 180 && b > 180 && g < 60) magenta++;
    }
    return { red, green, magenta };
  };

  // Part B: Look from SSW behind bluff toward target box (103.75, 1.142, 22m)
  subPrim.show = false;
  scene.globe.show = false;
  const lookTarget = Cesium.Cartesian3.fromDegrees(103.75, 1.142, 22.0);
  viewer.camera.lookAt(lookTarget, new Cesium.HeadingPitchRange(0.0, Cesium.Math.toRadians(-1.5), 1600.0));

  // With bluff OFF (range=80000 hides opaque coastal bluff) -> red box must be visible
  lighting.updateFrame({ range: 80000 }, null, [], null);
  scene.render(); scene.render();
  const bluffOffCounts = countColors();

  // With bluff ON (range=1600 enables opaque bluff Primitive) -> red box must be depth-occluded
  lighting.updateFrame({ range: 1600 }, null, [], null);
  scene.render(); scene.render();
  const bluffOnCounts = countColors();

  // Part A: Subsurface probe visibility with globe OFF vs globe ON (depthTestAgainstTerrain=true)
  targetPrim.show = false;
  lighting.updateFrame({ range: 80000 }, null, [], null);
  subPrim.show = true;
  const subTarget = Cesium.Cartesian3.fromDegrees(103.75, 1.125, -12.0);
  viewer.camera.lookAt(subTarget, new Cesium.HeadingPitchRange(0.0, Cesium.Math.toRadians(-25.0), 900.0));

  scene.globe.show = false;
  scene.render(); scene.render();
  const subGlobeOff = countColors();

  scene.globe.show = true;
  scene.globe.depthTestAgainstTerrain = true;
  for (let pass = 0; pass < 40; pass += 1) {
    scene.render();
    if (scene.globe.tilesLoaded && pass >= 2) break;
    await new Promise(r => requestAnimationFrame(r));
  }
  const subGlobeOn = countColors();

  // Part C (T236): Real post-transform world-space waterline measurement (normal vs intentionally mis-pivoted)
  const normRt = await globalThis.VebayEntity3DRuntime.init(viewer, {
    enable_3d_entities: true,
    entity3d: { entities: [{ asset_id: 'wl_norm', role: 'hero', model_url: '/hero.glb', waterline_offset_m: 0.0, key_states: baseState }], calipers: [] },
  });
  const normalWaterlineErr = normRt.updateEntities(0.0, 1200, 540, 540).heroWaterlineError;

  const badRt = await globalThis.VebayEntity3DRuntime.init(viewer, {
    enable_3d_entities: true,
    entity3d: { entities: [{ asset_id: 'wl_bad', role: 'hero', model_url: '/hero.glb', waterline_offset_m: 8.5, key_states: baseState }], calipers: [] },
  });
  const misPivotedWaterlineErr = badRt.updateEntities(0.0, 1200, 540, 540).heroWaterlineError;

  // Part D (T008): Enforce has_contact_shadow flag on runtime shadowEntity
  const entStartRocket = viewer.entities.values.length;
  const rocketRt = await globalThis.VebayEntity3DRuntime.init(viewer, {
    enable_3d_entities: true,
    entity3d: { entities: [{ asset_id: 'r_no_shadow', role: 'hero', domain: 'rocket', has_contact_shadow: false, model_url: '/hero.glb', key_states: baseState }], calipers: [] },
  });
  rocketRt.updateEntities(0.0, 1500, 540, 540);
  const rocketShadowShown = viewer.entities.values.slice(entStartRocket).some(e => e.ellipse && e.show);

  const entStartShip = viewer.entities.values.length;
  const shipRt = await globalThis.VebayEntity3DRuntime.init(viewer, {
    enable_3d_entities: true,
    entity3d: { entities: [{ asset_id: 'm_shadow', role: 'hero', domain: 'maritime', has_contact_shadow: true, model_url: '/hero.glb', key_states: baseState }], calipers: [] },
  });
  shipRt.updateEntities(0.0, 1500, 540, 540);
  const maritimeShadowShown = viewer.entities.values.slice(entStartShip).some(e => e.ellipse && e.show);

  return {
    missing_glb_error: missingErr,
    corrupt_glb_error: corruptErr,
    bluff_occlusion: {
      red_pixels_bluff_off: bluffOffCounts.red,
      red_pixels_bluff_on: bluffOnCounts.red,
      bluff_green_pixels_on: bluffOnCounts.green,
    },
    subsurface_waterline_occlusion: {
      magenta_pixels_globe_off: subGlobeOff.magenta,
      magenta_pixels_globe_on: subGlobeOn.magenta,
    },
    waterline_clamp_check: {
      normal_error_m: normalWaterlineErr,
      mis_pivoted_error_m: misPivotedWaterlineErr,
    },
    shadow_policy: {
      rocket_shadow_hidden: !rocketShadowShown,
      maritime_shadow_shown: maritimeShadowShown,
    },
  };
};
</script></body></html>`;

  const server = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://127.0.0.1');
    if (u.pathname === '/') {
      const b = Buffer.from(html, 'utf8');
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Content-Length': b.length });
      res.end(b);
      return;
    }
    if (u.pathname === '/hero.glb') {
      res.writeHead(200, { 'Content-Type': 'model/gltf-binary', 'Content-Length': glbBytes.length });
      res.end(glbBytes);
      return;
    }
    if (u.pathname === '/corrupt.glb') {
      res.writeHead(200, { 'Content-Type': 'model/gltf-binary', 'Content-Length': corruptBytes.length });
      res.end(corruptBytes);
      return;
    }
    if (u.pathname.startsWith('/cesium/')) {
      const target = path.resolve(cesiumRoot, u.pathname.slice(8));
      if (!target.startsWith(path.resolve(cesiumRoot) + path.sep) || !fs.existsSync(target)) {
        res.writeHead(404); res.end('not found'); return;
      }
      const data = fs.readFileSync(target);
      res.writeHead(200, { 'Content-Type': MIME.get(path.extname(target).toLowerCase()) || 'application/octet-stream', 'Content-Length': data.length });
      res.end(data);
      return;
    }
    if (u.pathname.startsWith('/web/')) {
      const target = path.resolve(webRoot, u.pathname.slice(5));
      if (!target.startsWith(path.resolve(webRoot) + path.sep) || !fs.existsSync(target)) {
        res.writeHead(404); res.end('not found'); return;
      }
      const data = fs.readFileSync(target);
      res.writeHead(200, { 'Content-Type': MIME.get(path.extname(target).toLowerCase()) || 'application/octet-stream', 'Content-Length': data.length });
      res.end(data);
      return;
    }
    res.writeHead(404); res.end('not found');
  });

  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const port = server.address().port;
  const execPath = resolveBrowserExecutable(process.env);
  if (!execPath) throw new Error('Chrome/Edge executable not found');
  const chromeArgs = buildChromeArgs(process.platform, process.env);
  const browserServer = await chromium.launchServer({ headless: true, executablePath: execPath, args: chromeArgs });
  let browser = null;
  try {
    browser = await chromium.connect(browserServer.wsEndpoint());
    const page = await browser.newPage({ viewport: { width: 540, height: 540 }, deviceScaleFactor: 1 });
    await page.goto(`http://127.0.0.1:${port}/`, { waitUntil: 'load', timeout: 60000 });
    const report = await page.evaluate(() => window.__runChecks());
    if (outJson) {
      fs.mkdirSync(path.dirname(outJson), { recursive: true });
      fs.writeFileSync(outJson, JSON.stringify(report, null, 2));
    }
    console.log(JSON.stringify(report, null, 2));
    const ok = (
      report.missing_glb_error.includes('Missing 3D GLB asset')
      && report.corrupt_glb_error.includes('Invalid GLB header magic')
      && report.bluff_occlusion.red_pixels_bluff_off > 50
      && report.bluff_occlusion.red_pixels_bluff_on === 0
      && report.subsurface_waterline_occlusion.magenta_pixels_globe_off > 50
      && report.subsurface_waterline_occlusion.magenta_pixels_globe_on === 0
      && report.waterline_clamp_check.normal_error_m < 0.05
      && report.waterline_clamp_check.mis_pivoted_error_m >= 8.0
      && report.shadow_policy.rocket_shadow_hidden === true
      && report.shadow_policy.maritime_shadow_shown === true
    );
    if (!ok) process.exitCode = 1;
  } finally {
    await closeSession({ browserServer, browser });
    server.close();
  }
}

main().catch(err => { console.error(err); process.exitCode = 1; });
