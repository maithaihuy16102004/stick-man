/** Shared Motion Canvas exporter using the official `?render` workflow. */
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import {spawn, spawnSync} from 'node:child_process';
import puppeteer from 'puppeteer-core';

const root = path.resolve(import.meta.dirname, '..');

function parseArgs(argv) {
  const result = {project: 'motioncanvas/project.production', timeout: 20 * 60_000};
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === '--episode') result.episode = argv[++i];
    else if (argv[i] === '--project') result.project = argv[++i].replace(/\.tsx?$/, '');
    else if (argv[i] === '--output') result.output = argv[++i];
    else if (argv[i] === '--timeout-ms') result.timeout = Number(argv[++i]);
  }
  if (!result.episode) throw new Error('--episode episodes/<ID> is required');
  return result;
}

function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.unref();
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const {port} = server.address();
      server.close(() => resolve(port));
    });
  });
}

function findBrowser() {
  const candidates = [
    process.env.CHROME_PATH,
    process.env.EDGE_PATH,
    process.platform === 'win32' && 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    process.platform === 'win32' && 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    process.platform === 'win32' && 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    process.platform === 'darwin' && '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    process.platform === 'linux' && '/usr/bin/google-chrome',
    process.platform === 'linux' && '/usr/bin/chromium',
  ].filter(Boolean);
  const match = candidates.find(candidate => fs.existsSync(candidate));
  if (!match) throw new Error('missing dependency: Chrome/Edge executable (set CHROME_PATH)');
  return match;
}

function waitForHttp(url, child, timeout = 45_000) {
  const started = Date.now();
  return new Promise((resolve, reject) => {
    const poll = () => {
      if (child.exitCode !== null) return reject(new Error(`Vite exited early with ${child.exitCode}`));
      const request = http.get(url, response => {
        response.resume();
        if (response.statusCode && response.statusCode < 500) return resolve();
        setTimeout(poll, 250);
      });
      request.on('error', () => {
        if (Date.now() - started > timeout) reject(new Error(`Vite did not become ready: ${url}`));
        else setTimeout(poll, 250);
      });
      request.setTimeout(1500, () => request.destroy());
    };
    poll();
  });
}

function sha256(file) {
  return crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
}

function probe(file) {
  const run = spawnSync('ffprobe', ['-v', 'error', '-show_entries',
    'format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels',
    '-of', 'json', file], {encoding: 'utf8'});
  if (run.status !== 0) throw new Error(`ffprobe failed: ${run.stderr.trim()}`);
  return JSON.parse(run.stdout);
}

async function waitForExport(page, outputFile, timeout) {
  const started = Date.now();
  let lastSize = -1;
  let stable = 0;
  while (Date.now() - started < timeout) {
    const state = await page.evaluate(() => ({
      text: document.body.innerText,
      buttons: [...document.querySelectorAll('button')].map(button => button.innerText.trim()),
    }));
    if (/failed|uncaught|render error/i.test(state.text)) {
      throw new Error(`Motion Canvas UI reported an error: ${state.text.slice(-1200)}`);
    }
    const size = fs.existsSync(outputFile) ? fs.statSync(outputFile).size : 0;
    const rendering = state.buttons.includes('ABORT');
    if (!rendering && size > 1024) {
      stable = size === lastSize ? stable + 1 : 0;
      if (stable >= 3) return;
    }
    lastSize = size;
    await new Promise(resolve => setTimeout(resolve, 1000));
  }
  throw new Error(`Motion Canvas render timed out after ${Math.round(timeout / 1000)} seconds`);
}

async function main() {
  const options = parseArgs(process.argv.slice(2));
  const episode = path.resolve(root, options.episode);
  if (!episode.startsWith(path.join(root, 'episodes') + path.sep)) {
    throw new Error('--episode must resolve inside episodes/');
  }
  const episodeId = path.basename(episode);
  const port = await freePort();
  const projectName = path.basename(options.project);
  const viteOutput = path.join(root, 'output', `${projectName}.mp4`);
  const finalOutput = path.resolve(root, options.output || path.join(options.episode, 'renders', 'motion_canvas_composite.mp4'));
  fs.mkdirSync(path.dirname(finalOutput), {recursive: true});
  const logs = [];
  const errors = [];
  const command = ['vite', '--host', '127.0.0.1', '--port', String(port), '--strictPort', '--force'];
  const viteCli = path.join(root, 'node_modules', 'vite', 'bin', 'vite.js');
  if (!fs.existsSync(viteCli)) throw new Error('missing dependency: run npm install before rendering');
  const vite = spawn(process.execPath, [viteCli, ...command.slice(1)], {
    cwd: root,
    env: {...process.env, VITE_VEBAY_EPISODE_ID: episodeId},
    stdio: ['ignore', 'pipe', 'pipe'],
    shell: false,
  });
  vite.stdout.on('data', chunk => logs.push(chunk.toString()));
  vite.stderr.on('data', chunk => logs.push(chunk.toString()));
  let browser;
  const url = `http://127.0.0.1:${port}/${options.project}?render`;
  try {
    await waitForHttp(`http://127.0.0.1:${port}/`, vite);
    browser = await puppeteer.launch({
      executablePath: findBrowser(),
      headless: true,
      userDataDir: fs.mkdtempSync(path.join(os.tmpdir(), 'vebay-motion-canvas-')),
      args: ['--no-sandbox', '--disable-setuid-sandbox'],
    });
    const context = await browser.createBrowserContext();
    const page = await context.newPage();
    page.on('console', message => {
      const line = `[browser:${message.type()}] ${message.text()}`;
      logs.push(line);
      if (message.type() === 'error') errors.push(line);
    });
    page.on('pageerror', error => errors.push(`[pageerror] ${error.message}`));
    await page.goto(url, {waitUntil: 'networkidle0', timeout: 60_000});
    if (errors.length) throw new Error(`Motion Canvas project failed to load: ${errors.join(' | ')}`);
    await page.waitForFunction(() => document.body.innerText.includes('Rendering'), {timeout: 30_000});
    await waitForExport(page, viteOutput, options.timeout);
    if (errors.length) throw new Error(`browser errors during render: ${errors.join(' | ')}`);
    fs.copyFileSync(viteOutput, finalOutput);
    const media = probe(finalOutput);
    const packageJson = JSON.parse(fs.readFileSync(path.join(root, 'package.json'), 'utf8'));
    const report = {
      status: 'PASS',
      evidence: {
        runner: 'Motion Canvas official ?render exporter',
        project: options.project,
        project_url: url,
        isolated_browser_context: true,
        user_profile_used: false,
        vite_port: port,
        package_versions: {
          core: packageJson.dependencies['@motion-canvas/core'],
          ffmpeg: packageJson.dependencies['@motion-canvas/ffmpeg'],
        },
        output: path.relative(episode, finalOutput).replaceAll('\\', '/'),
        output_sha256: sha256(finalOutput),
        ffprobe: media,
        browser_console_errors: errors,
        render_command: [process.execPath, viteCli, ...command.slice(1)],
      },
    };
    const reportFile = path.join(episode, 'reports', 'motion_canvas_render_log.json');
    fs.mkdirSync(path.dirname(reportFile), {recursive: true});
    fs.writeFileSync(reportFile, JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report, null, 2));
  } finally {
    if (browser) await browser.close();
    if (vite.exitCode === null) vite.kill('SIGTERM');
  }
}

main().catch(error => {
  console.error(error.stack || error.message);
  process.exitCode = 1;
});
