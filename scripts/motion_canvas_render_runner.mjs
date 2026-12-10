/** Shared Motion Canvas exporter using the official `?render` workflow. */
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {spawn, spawnSync} from 'node:child_process';
import puppeteer from 'puppeteer-core';

const root = path.resolve(import.meta.dirname, '..');
const MAX_RING_ENTRIES = 400;
const MIN_TIMEOUT_MS = 1000;
const MAX_TIMEOUT_MS = 7_200_000;

function pushBounded(list, entry, limit = MAX_RING_ENTRIES) {
  list.push(entry);
  if (list.length > limit) {
    list.splice(0, list.length - limit);
  }
}

export function parseArgs(argv) {
  const result = {project: 'motioncanvas/project.production', timeout: 20 * 60_000};
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] === '--episode') {
      if (i + 1 >= argv.length) throw new Error('--episode requires a value');
      result.episode = argv[++i];
    } else if (argv[i] === '--project') {
      if (i + 1 >= argv.length) throw new Error('--project requires a value');
      result.project = argv[++i].replace(/\.tsx?$/, '');
    } else if (argv[i] === '--output') {
      if (i + 1 >= argv.length) throw new Error('--output requires a value');
      result.output = argv[++i];
    } else if (argv[i] === '--timeout-ms') {
      if (i + 1 >= argv.length) throw new Error('--timeout-ms requires a value');
      const raw = argv[++i];
      const parsed = Number(raw);
      if (!raw || !Number.isInteger(parsed) || parsed < MIN_TIMEOUT_MS || parsed > MAX_TIMEOUT_MS) {
        throw new Error(`--timeout-ms must be an integer between ${MIN_TIMEOUT_MS} and ${MAX_TIMEOUT_MS}`);
      }
      result.timeout = parsed;
    }
  }
  if (!result.episode || !String(result.episode).trim()) {
    throw new Error('--episode episodes/<ID> is required');
  }
  if (!/^[A-Za-z0-9_./-]+$/.test(result.project) || result.project.startsWith('/') || result.project.split('/').includes('..')) {
    throw new Error(`invalid --project path: ${result.project}`);
  }
  return result;
}

export function resolveRunnerPaths(rootDir, options) {
  const baseRoot = path.resolve(rootDir);
  const episodesNominal = path.resolve(baseRoot, 'episodes');
  const episodesRoot = fs.existsSync(episodesNominal) ? fs.realpathSync(episodesNominal) : episodesNominal;
  const episodeCandidate = path.resolve(baseRoot, options.episode);
  if (!episodeCandidate.startsWith(episodesNominal + path.sep)) {
    throw new Error('--episode must resolve inside episodes/');
  }
  if (!fs.existsSync(episodeCandidate) || !fs.statSync(episodeCandidate).isDirectory()) {
    throw new Error(`--episode directory does not exist: ${episodeCandidate}`);
  }
  const episodeReal = fs.realpathSync(episodeCandidate);
  if (!episodeReal.startsWith(episodesRoot + path.sep)) {
    throw new Error('--episode realpath escapes episodes/');
  }
  const episodeId = path.basename(episodeReal);
  const projectName = path.basename(options.project);
  const viteOutput = path.join(baseRoot, 'output', `${projectName}.mp4`);
  const defaultOutput = path.join(episodeCandidate, 'renders', 'motion_canvas_composite.mp4');
  const finalOutput = options.output
    ? (path.isAbsolute(options.output) ? path.resolve(options.output) : path.resolve(baseRoot, options.output))
    : defaultOutput;
  if (!finalOutput.startsWith(episodeCandidate + path.sep) && !finalOutput.startsWith(episodeReal + path.sep)) {
    throw new Error('--output must resolve inside episodes/<ID>/');
  }
  let probeDir = path.dirname(finalOutput);
  while (probeDir && !fs.existsSync(probeDir)) {
    const parent = path.dirname(probeDir);
    if (parent === probeDir) break;
    probeDir = parent;
  }
  const ancestorReal = fs.existsSync(probeDir) ? fs.realpathSync(probeDir) : probeDir;
  if (ancestorReal !== episodeReal && !ancestorReal.startsWith(episodeReal + path.sep)) {
    throw new Error('--output realpath escapes episodes/<ID>/');
  }
  return {
    episode: episodeCandidate,
    episodeReal,
    episodeId,
    projectName,
    viteOutput,
    finalOutput,
  };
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
    process.env.CHROME_EXECUTABLE,
    process.env.CHROME_PATH,
    process.env.EDGE_PATH,
    process.platform === 'win32' && 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    process.platform === 'win32' && 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    process.platform === 'win32' && 'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    process.platform === 'win32' && 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    process.platform === 'darwin' && '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    process.platform === 'linux' && '/usr/bin/google-chrome',
    process.platform === 'linux' && '/usr/bin/chromium',
  ].filter(Boolean);
  const match = candidates.find(candidate => fs.existsSync(candidate));
  if (!match) throw new Error('missing dependency: Chrome/Edge executable (set CHROME_EXECUTABLE)');
  return match;
}

export function waitForHttp(url, child, timeout = 45_000) {
  const started = Date.now();
  return new Promise((resolve, reject) => {
    const poll = () => {
      if (child.exitCode !== null) return reject(new Error(`Vite exited early with ${child.exitCode}`));
      const request = http.get(url, response => {
        response.resume();
        if (response.statusCode && response.statusCode < 500) return resolve();
        if (Date.now() - started > timeout) {
          return reject(new Error(`Vite returned HTTP ${response.statusCode || 500}: ${url}`));
        }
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

export async function waitForExport(page, outputFile, timeout, minMtimeMs = 0) {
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
    let size = 0;
    try {
      const stat = fs.statSync(outputFile);
      if (stat.mtimeMs >= minMtimeMs - 50) {
        size = stat.size;
      }
    } catch {}
    const rendering = state.buttons.includes('ABORT');
    if (!rendering && size > 1024) {
      stable = size === lastSize ? stable + 1 : 0;
      if (stable >= 3) return;
    } else {
      stable = 0;
    }
    lastSize = size;
    await new Promise(resolve => setTimeout(resolve, 1000));
  }
  throw new Error(`Motion Canvas render timed out after ${Math.round(timeout / 1000)} seconds`);
}

function isChildRunning(proc) {
  return Boolean(proc && proc.exitCode === null && proc.signalCode === null);
}

function waitForChildExit(proc, timeoutMs) {
  if (!proc || !isChildRunning(proc)) return Promise.resolve(true);
  return new Promise(resolve => {
    let timer;
    const done = exited => {
      clearTimeout(timer);
      proc.off?.('exit', onExit);
      resolve(exited);
    };
    const onExit = () => done(true);
    proc.once?.('exit', onExit);
    if (!isChildRunning(proc)) {
      done(true);
      return;
    }
    timer = setTimeout(() => done(!isChildRunning(proc)), timeoutMs);
  });
}

export async function cleanupRunner({browser, vite, userDataDir} = {}, closeTimeoutMs = 4000) {
  if (browser) {
    let closeTimer;
    try {
      const proc = typeof browser.process === 'function' ? browser.process() : null;
      const closed = await Promise.race([
        Promise.resolve().then(() => browser.close()).then(() => true),
        new Promise(resolve => {
          closeTimer = setTimeout(() => resolve(false), closeTimeoutMs);
        }),
      ]);
      if (!closed && isChildRunning(proc)) {
        try { proc.kill('SIGKILL'); } catch {}
        await waitForChildExit(proc, 1000);
      }
    } catch {
      try {
        const proc = typeof browser.process === 'function' ? browser.process() : null;
        if (isChildRunning(proc)) {
          proc.kill('SIGKILL');
          await waitForChildExit(proc, 1000);
        }
      } catch {}
    } finally {
      if (closeTimer) clearTimeout(closeTimer);
    }
  }
  if (vite) {
    try {
      if (isChildRunning(vite)) {
        try { vite.kill('SIGTERM'); } catch {}
        const exited = await waitForChildExit(vite, 2000);
        if (!exited && isChildRunning(vite)) {
          try { vite.kill('SIGKILL'); } catch {}
          await waitForChildExit(vite, 1000);
        }
      }
    } catch {}
  }
  if (userDataDir) {
    try {
      fs.rmSync(userDataDir, {recursive: true, force: true});
    } catch {}
  }
}

function atomicCopyFile(srcFile, dstFile) {
  fs.mkdirSync(path.dirname(dstFile), {recursive: true});
  const tmpFile = `${dstFile}.${process.pid}.${Date.now()}.tmp`;
  try {
    fs.copyFileSync(srcFile, tmpFile);
    fs.renameSync(tmpFile, dstFile);
  } finally {
    fs.rmSync(tmpFile, {force: true});
  }
}

function atomicWriteText(dstFile, text) {
  fs.mkdirSync(path.dirname(dstFile), {recursive: true});
  const tmpFile = `${dstFile}.${process.pid}.${Date.now()}.tmp`;
  try {
    fs.writeFileSync(tmpFile, text, 'utf8');
    fs.renameSync(tmpFile, dstFile);
  } finally {
    fs.rmSync(tmpFile, {force: true});
  }
}

async function main() {
  const options = parseArgs(process.argv.slice(2));
  const {episodeReal, episodeId, viteOutput, finalOutput} = resolveRunnerPaths(root, options);
  fs.mkdirSync(path.dirname(finalOutput), {recursive: true});
  fs.rmSync(viteOutput, {force: true});

  const port = await freePort();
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
  vite.stdout.on('data', chunk => pushBounded(logs, chunk.toString()));
  vite.stderr.on('data', chunk => pushBounded(logs, chunk.toString()));

  let browser;
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'vebay-motion-canvas-'));
  const url = `http://127.0.0.1:${port}/${options.project}?render`;
  try {
    await waitForHttp(`http://127.0.0.1:${port}/`, vite);
    const launchArgs = process.env.VEBAY_CHROMIUM_NO_SANDBOX === '1'
      ? ['--no-sandbox', '--disable-setuid-sandbox']
      : [];
    browser = await puppeteer.launch({
      executablePath: findBrowser(),
      headless: true,
      userDataDir,
      args: launchArgs,
    });
    const context = await browser.createBrowserContext();
    const page = await context.newPage();
    page.on('console', message => {
      const line = `[browser:${message.type()}] ${message.text()}`;
      pushBounded(logs, line);
      if (message.type() === 'error') pushBounded(errors, line);
    });
    page.on('pageerror', error => pushBounded(errors, `[pageerror] ${error.message}`));
    const renderStartedMs = Date.now();
    await page.goto(url, {waitUntil: 'networkidle0', timeout: 60_000});
    if (errors.length) throw new Error(`Motion Canvas project failed to load: ${errors.join(' | ')}`);
    await page.waitForFunction(() => document.body.innerText.includes('Rendering'), {timeout: 30_000});
    await waitForExport(page, viteOutput, options.timeout, renderStartedMs);
    if (errors.length) throw new Error(`browser errors during render: ${errors.join(' | ')}`);
    atomicCopyFile(viteOutput, finalOutput);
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
        output: path.relative(episodeReal, finalOutput).replaceAll('\\', '/'),
        output_sha256: sha256(finalOutput),
        ffprobe: media,
        browser_console_errors: errors,
        render_command: [process.execPath, viteCli, ...command.slice(1)],
      },
    };
    const reportFile = path.join(episodeReal, 'reports', 'motion_canvas_render_log.json');
    atomicWriteText(reportFile, JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report, null, 2));
  } finally {
    await cleanupRunner({browser, vite, userDataDir});
  }
}

const isEntrypoint = process.argv[1] && path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url));
if (isEntrypoint) {
  main().catch(error => {
    console.error(error.stack || error.message);
    process.exitCode = 1;
  });
}
