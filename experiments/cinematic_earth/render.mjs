import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {chromium} from 'playwright-core';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '..', '..');
const cesiumRoot = path.join(root, 'node_modules', 'cesium', 'Build', 'Cesium');
const nasaSource = path.join(here, 'assets', 'nasa_svs_3615_earth_clouds_8192.jpg');
const output = path.join(here, 'output');
const frames = path.join(output, 'cesium_frames');
const fps = 60;
const seconds = 5;
const frameCount = fps * seconds;
const width = 720;
const height = 1280;

fs.mkdirSync(frames, {recursive: true});
for (const name of fs.readdirSync(frames)) {
  if (name.endsWith('.png')) fs.rmSync(path.join(frames, name));
}

const mime = new Map([
  ['.html', 'text/html; charset=utf-8'], ['.js', 'text/javascript; charset=utf-8'],
  ['.css', 'text/css; charset=utf-8'], ['.json', 'application/json'],
  ['.png', 'image/png'], ['.jpg', 'image/jpeg'], ['.jpeg', 'image/jpeg'],
  ['.svg', 'image/svg+xml'], ['.wasm', 'application/wasm'], ['.ktx2', 'image/ktx2'],
]);

function safeFile(base, relative) {
  const candidate = path.resolve(base, relative.replace(/^[/\\]+/, ''));
  if (!candidate.startsWith(path.resolve(base) + path.sep)) return null;
  return candidate;
}

const server = http.createServer((request, response) => {
  const url = new URL(request.url, 'http://127.0.0.1');
  let file;
  if (url.pathname === '/nasa/earth.jpg') file = nasaSource;
  else if (url.pathname.startsWith('/cesium/')) file = safeFile(cesiumRoot, url.pathname.slice(8));
  else file = safeFile(here, url.pathname === '/' ? 'index.html' : url.pathname);
  if (!file || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
    response.writeHead(404); response.end('not found'); return;
  }
  response.writeHead(200, {'Content-Type': mime.get(path.extname(file).toLowerCase()) || 'application/octet-stream',
                           'Cache-Control': 'public, max-age=3600'});
  fs.createReadStream(file).pipe(response);
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const port = server.address().port;

const browserPaths = [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
];
const executablePath = browserPaths.find(item => fs.existsSync(item));
if (!executablePath) throw new Error('Chrome or Edge is required for the Cesium benchmark');

const started = Date.now();
const browser = await chromium.launch({
  headless: true, executablePath,
  args: ['--ignore-gpu-blocklist', '--enable-webgl', '--enable-features=Vulkan',
         '--disable-background-timer-throttling', '--disable-renderer-backgrounding'],
});
let info;
try {
  const page = await browser.newPage({viewport: {width, height}, deviceScaleFactor: 1});
  const errors = [];
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  page.on('pageerror', error => errors.push(String(error)));
  await page.goto(`http://127.0.0.1:${port}/`, {waitUntil: 'load', timeout: 60000});
  await page.waitForFunction(() => window.__earthReady || window.__earthError, null, {timeout: 60000});
  const bootError = await page.evaluate(() => window.__earthError || null);
  if (bootError) throw new Error(bootError);
  info = await page.evaluate(() => window.__earthInfo);
  for (let frame = 0; frame < frameCount; frame += 1) {
    await page.evaluate(([index, total]) => window.renderEarthFrame(index, total), [frame, frameCount]);
    await page.screenshot({path: path.join(frames, `frame_${String(frame).padStart(4, '0')}.png`)});
    if (frame === 0 || (frame + 1) % 30 === 0) process.stdout.write(`CESIUM_FRAME ${frame + 1}/${frameCount}\n`);
  }
  if (errors.length) fs.writeFileSync(path.join(output, 'browser_errors.json'), JSON.stringify(errors, null, 2));
} finally {
  await browser.close();
  server.close();
}

const video = path.join(output, 'test_a_cesium_earth_5s.mp4');
const encode = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', String(fps),
  '-i', path.join(frames, 'frame_%04d.png'), '-c:v', 'libx264', '-preset', 'medium',
  '-crf', '15', '-pix_fmt', 'yuv420p', '-r', String(fps), '-movflags', '+faststart', video],
  {encoding: 'utf8'});
if (encode.status !== 0) throw new Error(`ffmpeg failed: ${encode.stderr}`);
const contact = path.join(output, 'test_a_cesium_contact.jpg');
const sheet = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', video, '-vf',
  'fps=1,scale=216:384,tile=5x1', '-frames:v', '1', contact], {encoding: 'utf8'});
if (sheet.status !== 0) throw new Error(`contact sheet failed: ${sheet.stderr}`);

const hash = crypto.createHash('sha256').update(fs.readFileSync(nasaSource)).digest('hex');
const report = {
  schema: 'vebay.cinematic-earth-benchmark.v1', renderer: 'CesiumJS 1.148.0',
  status: 'RENDERED_NOT_ARTISTICALLY_APPROVED', resolution: [width, height], fps,
  duration_seconds: seconds, frame_count: frameCount,
  source: {path: path.relative(root, nasaSource).replaceAll('\\', '/'), sha256: hash,
    provider: 'NASA/GSFC Scientific Visualization Studio',
    source_page: 'https://svs.gsfc.nasa.gov/3615/',
    credit: 'NASA/GSFC SVS; Blue Marble Next Generation courtesy Reto Stockli (NASA/GSFC) and NASA Earth Observatory',
    role: 'art-directed Earth orientation texture with sourced global cloud composite'},
  camera: {model: 'real_3d_ellipsoid_orbit',
    motion: 'independent eased Earth rotation + restrained orbit + dolly',
    earth_rotation_degrees: 18.0, camera_orbit_degrees: 3.0, reset_count: 0},
  material: {directional_lighting: true, sky_atmosphere: true, ground_atmosphere: true,
    hdr: true, fxaa: true, msaa_samples: 4, bloom: false},
  browser: info, render_seconds: Number(((Date.now() - started) / 1000).toFixed(2)),
  outputs: {video: path.relative(root, video).replaceAll('\\', '/'),
    contact_sheet: path.relative(root, contact).replaceAll('\\', '/')},
  reference_review: {
    channel: 'https://www.youtube.com/@GeoGlobeTales/shorts',
    observed_shorts: [
      'https://www.youtube.com/shorts/jW0QR07SykY',
      'https://www.youtube.com/shorts/FmWxPKSGdms',
    ],
    observations: [
      'geography remains the continuous visual base while labels and evidence animate above it',
      'route, vehicle, endpoints and distance values are choreographed as one explanatory beat',
      'camera movement supports the active map object rather than replacing content animation',
    ],
  },
  limitations: ['single verified NASA beauty-pass raster for Test A; dynamic NASA tile LOD is not yet benchmarked',
    'two reference Shorts were inspected directly; this is not an exhaustive channel study'],
};
fs.writeFileSync(path.join(output, 'test_a_cesium_report.json'), JSON.stringify(report, null, 2));
process.stdout.write(`${video}\n`);
