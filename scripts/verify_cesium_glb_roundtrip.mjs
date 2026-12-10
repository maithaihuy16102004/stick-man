import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {chromium} from 'playwright-core';
import {buildChromeArgs, closeSession, resolveBrowserExecutable} from './render_cinematic_earth.mjs';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const cesiumRoot=path.join(root,'node_modules','cesium','Build','Cesium');

function parseArgs(argv){
  const out={};
  for(let i=0;i<argv.length;i+=1){
    if(argv[i]&&argv[i].startsWith('--'))out[argv[i].slice(2)]=argv[i+1];
  }
  return out;
}

const MIME=new Map([
  ['.html','text/html; charset=utf-8'],
  ['.js','text/javascript; charset=utf-8'],
  ['.css','text/css; charset=utf-8'],
  ['.json','application/json'],
  ['.wasm','application/wasm'],
  ['.glb','model/gltf-binary'],
  ['.png','image/png'],
]);

async function main(){
  const args=parseArgs(process.argv.slice(2));
  const glbPath=path.resolve(args.glb||'');
  const outJson=args.out?path.resolve(args.out):null;
  const screenshotPath=args.screenshot?path.resolve(args.screenshot):null;
  if(!glbPath||!fs.existsSync(glbPath))throw new Error(`missing --glb: ${glbPath}`);

  const glbBytes=fs.readFileSync(glbPath);
  const html=`<!doctype html>
<html><head><meta charset="utf-8"/>
<link rel="icon" href="data:,"/>
<link rel="stylesheet" href="/cesium/Widgets/widgets.css"/>
<style>html,body,#c{width:100%;height:100%;margin:0;overflow:hidden;background:#0a1c2e;}</style>
<script>window.CESIUM_BASE_URL='/cesium/';</script>
<script src="/cesium/Cesium.js"></script>
</head><body><div id="c"></div>
<script>
Cesium.Ion.defaultAccessToken = '';
window.__runProbe = async (headingOffsetDeg) => {
  const errs = [];
  const t0 = performance.now();
  const viewer = new Cesium.Viewer('c', {
    animation:false, baseLayer:false, baseLayerPicker:false, fullscreenButton:false,
    geocoder:false, homeButton:false, infoBox:false, navigationHelpButton:false,
    sceneModePicker:false, selectionIndicator:false, timeline:false,
    useDefaultRenderLoop:false, useBrowserRecommendedResolution:false,
    contextOptions:{webgl:{alpha:false, antialias:true, preserveDrawingBuffer:true}},
  });
  const scene = viewer.scene;
  scene.skyBox.show = false;
  scene.sun.show = false;
  scene.moon.show = false;
  scene.fog.enabled = false;
  scene.highDynamicRange = false;
  scene.skyAtmosphere.show = false;
  scene.globe.show = true;
  scene.globe.enableLighting = false;
  scene.globe.showGroundAtmosphere = false;
  scene.globe.baseColor = Cesium.Color.fromCssColorString('#143554');
  scene.globe.depthTestAgainstTerrain = false;
  scene.logarithmicDepthBuffer = true;

  const lon = 103.75, lat = 1.14;
  const origin = Cesium.Cartesian3.fromDegrees(lon, lat, 0.0);
  const enuTransform = Cesium.Transforms.eastNorthUpToFixedFrame(origin);
  const localSunRay = Cesium.Matrix4.multiplyByPointAsVector(
    enuTransform,
    Cesium.Cartesian3.normalize(new Cesium.Cartesian3(-0.2, -0.1, -0.97), new Cesium.Cartesian3()),
    new Cesium.Cartesian3(),
  );
  scene.light = new Cesium.DirectionalLight({
    direction: Cesium.Cartesian3.normalize(localSunRay, localSunRay),
    color: Cesium.Color.WHITE,
    intensity: 2.8,
  });

  const loadStart = performance.now();
  const model = await Cesium.Model.fromGltfAsync({
    url: '/probe.glb',
    modelMatrix: Cesium.Transforms.headingPitchRollToFixedFrame(
      origin,
      new Cesium.HeadingPitchRoll(Cesium.Math.toRadians(headingOffsetDeg), 0, 0),
    ),
    scale: 1.0,
    minimumPixelSize: 0,
    imageBasedLighting: new Cesium.ImageBasedLighting({
      imageBasedLightingFactor: new Cesium.Cartesian2(0.15, 0.15),
    }),
  });
  scene.primitives.add(model);
  let readyEventFired = false;
  model.readyEvent.addEventListener(() => { readyEventFired = true; });
  await new Promise((resolve, reject) => {
    const deadline = performance.now() + 15000;
    const step = () => {
      scene.render();
      if (model.ready && readyEventFired) return resolve();
      if (performance.now() > deadline) return reject(new Error('model ready timeout'));
      requestAnimationFrame(step);
    };
    step();
  });
  // Flush microtasks/worker image decoding for embedded glTF PNG textures
  for (let tick = 0; tick < 8; tick++) {
    await new Promise(r => setTimeout(r, 25));
    viewer.camera.lookAt(origin, new Cesium.HeadingPitchRange(0.0, Cesium.Math.toRadians(-89.0), 22.0));
    scene.render();
  }
  const decodeMs = Math.round((performance.now() - loadStart) * 100) / 100;

  // Render top-down North-up view above model (heading 0, pitch -89 deg, range 22m)
  viewer.camera.lookAt(origin, new Cesium.HeadingPitchRange(0.0, Cesium.Math.toRadians(-89.0), 22.0));
  scene.render();
  scene.render();

  const w = scene.canvas.width, h = scene.canvas.height;
  const snapCv = document.createElement('canvas');
  snapCv.width = w; snapCv.height = h;
  const sCtx = snapCv.getContext('2d');
  sCtx.drawImage(scene.canvas, 0, 0);
  const imgData = sCtx.getImageData(0, 0, w, h).data;

  const stats = {red:{n:0,sx:0,sy:0}, blue:{n:0,sx:0,sy:0}, green:{n:0,sx:0,sy:0}, renderedNonBg:0};
  const bgPx = [imgData[0], imgData[1], imgData[2]];
  for (let sy = 0; sy < h; sy++) {
    for (let sx = 0; sx < w; sx++) {
      const idx = (sy * w + sx) * 4;
      const r = imgData[idx], g = imgData[idx+1], b = imgData[idx+2];
      if (Math.abs(r - bgPx[0]) + Math.abs(g - bgPx[1]) + Math.abs(b - bgPx[2]) > 18) stats.renderedNonBg++;
      if (r > g + 45 && r > b + 45 && r > 90) { stats.red.n++; stats.red.sx += sx; stats.red.sy += sy; }
      if (b > r + 40 && b > g + 15 && b > 100 && Math.abs(sx - w/2) + Math.abs(sy - h/2) < 220) { stats.blue.n++; stats.blue.sx += sx; stats.blue.sy += sy; }
      if (g > r + 35 && g > b + 35 && g > 85) { stats.green.n++; stats.green.sx += sx; stats.green.sy += sy; }
    }
  }
  const centerPt = scene.cartesianToCanvasCoordinates(origin);
  const northWorld = Cesium.Matrix4.multiplyByPoint(enuTransform, new Cesium.Cartesian3(0, 4.4, 0), new Cesium.Cartesian3());
  const eastWorld = Cesium.Matrix4.multiplyByPoint(enuTransform, new Cesium.Cartesian3(1.75, 0, 0), new Cesium.Cartesian3());
  const upWorld = Cesium.Matrix4.multiplyByPoint(enuTransform, new Cesium.Cartesian3(0, 0, 2.5), new Cesium.Cartesian3());
  const northPt = scene.cartesianToCanvasCoordinates(northWorld);
  const eastPt = scene.cartesianToCanvasCoordinates(eastWorld);

  const sampleAt = (pt) => {
    if (!pt) return null;
    const ix = Math.max(0, Math.min(w-1, Math.round(pt.x)));
    const iy = Math.max(0, Math.min(h-1, Math.round(pt.y)));
    const i = (iy * w + ix) * 4;
    return [imgData[i], imgData[i+1], imgData[i+2]];
  };

  const redC = stats.red.n ? {x: stats.red.sx / stats.red.n, y: stats.red.sy / stats.red.n} : null;
  const blueC = stats.blue.n ? {x: stats.blue.sx / stats.blue.n, y: stats.blue.sy / stats.blue.n} : null;
  const greenC = stats.green.n ? {x: stats.green.sx / stats.green.n, y: stats.green.sy / stats.green.n} : null;
  const topdownPngUrl = snapCv.toDataURL('image/png');

  // Test oblique angle (pitch -25 deg from South-East) for +Up verification + screenshot
  viewer.camera.lookAt(origin, new Cesium.HeadingPitchRange(Cesium.Math.toRadians(35), Cesium.Math.toRadians(-25), 18.0));
  scene.render();
  const centerObl = scene.cartesianToCanvasCoordinates(origin);
  const upObl = scene.cartesianToCanvasCoordinates(upWorld);
  const bsRadius = model.boundingSphere ? model.boundingSphere.radius : 0;

  return {
    decode_ms: decodeMs,
    webgl2: Boolean(scene.context.webgl2),
    bg_sample_rgb: bgPx,
    probe_rgb_north: sampleAt(northPt),
    probe_rgb_east: sampleAt(eastPt),
    probe_rgb_center: sampleAt(centerPt),
    topdown_png_b64: topdownPngUrl,
    bounding_sphere_radius_m: Math.round(bsRadius * 1000) / 1000,
    rendered_non_bg_pixels: stats.renderedNonBg,
    color_counts: {red: stats.red.n, green: stats.green.n, blue: stats.blue.n},
    topdown_north_up: {
      center: centerPt ? {x: Math.round(centerPt.x*10)/10, y: Math.round(centerPt.y*10)/10} : null,
      expected_north: northPt ? {x: Math.round(northPt.x*10)/10, y: Math.round(northPt.y*10)/10} : null,
      expected_east: eastPt ? {x: Math.round(eastPt.x*10)/10, y: Math.round(eastPt.y*10)/10} : null,
      red_bow_centroid: redC,
      blue_starboard_centroid: blueC,
      green_mast_centroid: greenC,
    },
    oblique_up_check: {
      origin_screen_y: centerObl ? centerObl.y : null,
      mast_top_screen_y: upObl ? upObl.y : null,
      up_points_upward_on_screen: Boolean(centerObl && upObl && upObl.y < centerObl.y),
    },
    total_ms: Math.round((performance.now() - t0) * 100) / 100,
  };
};
</script></body></html>`;

  const notFoundUrls=[];
  const server=http.createServer((req,res)=>{
    const u=new URL(req.url,'http://127.0.0.1');
    if(u.pathname==='/'){
      const b=Buffer.from(html,'utf8');
      res.writeHead(200,{'Content-Type':'text/html; charset=utf-8','Content-Length':b.length});
      res.end(b);
      return;
    }
    if(u.pathname==='/probe.glb'){
      res.writeHead(200,{'Content-Type':'model/gltf-binary','Content-Length':glbBytes.length});
      res.end(glbBytes);
      return;
    }
    if(u.pathname.startsWith('/cesium/')){
      const rel=u.pathname.slice(8);
      const target=path.resolve(cesiumRoot,rel);
      if(!target.startsWith(path.resolve(cesiumRoot)+path.sep)||!fs.existsSync(target)){
        notFoundUrls.push(u.pathname);
        res.writeHead(404);res.end('not found');return;
      }
      const data=fs.readFileSync(target);
      res.writeHead(200,{'Content-Type':MIME.get(path.extname(target).toLowerCase())||'application/octet-stream','Content-Length':data.length});
      res.end(data);
      return;
    }
    notFoundUrls.push(u.pathname);
    res.writeHead(404);res.end('not found');
  });
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const port=server.address().port;
  const execPath=resolveBrowserExecutable(process.env);
  if(!execPath)throw new Error('Chrome/Edge executable not found');
  const chromeArgs=buildChromeArgs(process.platform,process.env);
  const errors=[];
  const browserServer=await chromium.launchServer({headless:true,executablePath:execPath,args:chromeArgs});
  let browser=null;
  try{
    browser=await chromium.connect(browserServer.wsEndpoint());
    const page=await browser.newPage({viewport:{width:540,height:540},deviceScaleFactor:1});
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
    page.on('pageerror',e=>errors.push(String(e)));

    const candidates=[0,-90,90,180];
    const results={};
    let chosenOffsetDeg=null;
    for(const deg of candidates){
      await page.goto(`http://127.0.0.1:${port}/`,{waitUntil:'load',timeout:60000});
      const r=await page.evaluate(d=>window.__runProbe(d),deg);
      const pngB64=r.topdown_png_b64;
      delete r.topdown_png_b64;
      results[String(deg)]=r;
      const td=r.topdown_north_up;
      const bowIsNorth=Boolean(td.red_bow_centroid&&td.center&&td.red_bow_centroid.y<td.center.y-25);
      const stbdIsEast=Boolean(td.blue_starboard_centroid&&td.center&&td.blue_starboard_centroid.x>td.center.x+10);
      const upIsUp=r.oblique_up_check.up_points_upward_on_screen;
      r.forward_north_ok=bowIsNorth;
      r.starboard_east_ok=stbdIsEast;
      r.up_ok=upIsUp;
      if(screenshotPath&&deg===0){
        const topPath=screenshotPath.replace(/\.png$/,'_topdown_0deg.png');
        fs.mkdirSync(path.dirname(topPath),{recursive:true});
        fs.writeFileSync(topPath,Buffer.from(pngB64.split(',')[1],'base64'));
      }
      if(bowIsNorth&&stbdIsEast&&upIsUp&&chosenOffsetDeg===null){
        chosenOffsetDeg=deg;
        if(screenshotPath){
          fs.mkdirSync(path.dirname(screenshotPath),{recursive:true});
          await page.screenshot({path:screenshotPath});
        }
      }
    }
    const report={
      status:(chosenOffsetDeg!==null&&errors.length===0&&notFoundUrls.length===0)?'PASS':'FAIL',
      chosen_heading_offset_deg:chosenOffsetDeg,
      browser_errors:errors,
      not_found_urls:notFoundUrls,
      candidates:results,
    };
    if(outJson){
      fs.mkdirSync(path.dirname(outJson),{recursive:true});
      fs.writeFileSync(outJson,JSON.stringify(report,null,2));
    }
    console.log(JSON.stringify(report,null,2));
    if(report.status!=='PASS')process.exitCode=1;
  }finally{
    await closeSession({browserServer,browser});
    server.close();
  }
}

main().catch(err=>{console.error(err);process.exitCode=1;});
