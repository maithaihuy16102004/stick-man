import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import {spawn} from 'node:child_process';
import {chromium} from 'playwright-core';

const ROOT = path.resolve(import.meta.dirname, '..');
const SEED_ID = 'EP_E2E_SEED_QA';
const PNG_1X1 = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
  'base64',
);

function findBrowser() {
  const candidates = [
    process.env.CHROME_EXECUTABLE,
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ].filter(Boolean);
  return candidates.find(candidate => fs.existsSync(candidate)) || null;
}

function findPython() {
  const venv = path.join(ROOT, '.venv', 'Scripts', 'python.exe');
  if (fs.existsSync(venv)) return venv;
  const venvPosix = path.join(ROOT, '.venv', 'bin', 'python');
  return fs.existsSync(venvPosix) ? venvPosix : 'python';
}

function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const {port} = server.address();
      server.close(() => resolve(port));
    });
  });
}

function seedEpisode(episodesDir) {
  const folder = path.join(episodesDir, SEED_ID);
  const bench = path.join(folder, 'reports', 'benchmarks', 'vebay_master');
  fs.mkdirSync(bench, {recursive: true});
  fs.mkdirSync(path.join(folder, 'renders'), {recursive: true});
  fs.mkdirSync(path.join(folder, 'audio', 'stems'), {recursive: true});
  fs.writeFileSync(path.join(folder, 'script.md'), 'EPISODE_ID: ' + SEED_ID + '\n', 'utf8');
  fs.writeFileSync(path.join(folder, 'renders', 'prototype_2shots_vebay_master.mp4'), Buffer.from('fake-mp4-seed'));
  const silentWav = Buffer.alloc(44);
  silentWav.write('RIFF', 0);
  silentWav.writeUInt32LE(36, 4);
  silentWav.write('WAVEfmt ', 8);
  silentWav.writeUInt32LE(16, 16);
  silentWav.writeUInt16LE(1, 20);
  silentWav.writeUInt16LE(2, 22);
  silentWav.writeUInt32LE(48000, 24);
  silentWav.writeUInt32LE(192000, 28);
  silentWav.writeUInt16LE(4, 32);
  silentWav.writeUInt16LE(16, 34);
  silentWav.write('data', 36);
  silentWav.writeUInt32LE(0, 40);
  for (const name of ['VO.wav', 'SFX.wav', 'AMBIENCE.wav', 'MASTER.wav']) {
    fs.writeFileSync(path.join(folder, 'audio', 'stems', name), silentWav);
  }
  fs.writeFileSync(path.join(folder, 'reports', 'audio_stems_report.json'), JSON.stringify({
    stems: {vo: 'audio/stems/VO.wav', sfx: 'audio/stems/SFX.wav', ambience: 'audio/stems/AMBIENCE.wav', master: 'audio/stems/MASTER.wav'},
    vo_rms_dbfs: -18.5,
    sfx_rms_dbfs: -30.2,
    sfx_to_vo_rms_db: -11.7,
    max_vo_pause_seconds: 0.4,
    integrated_lufs: -13.82,
    true_peak_dbtp: -1.35,
    lra_lu: 5.4,
    listening_status: 'AUDIO_LISTENING_PENDING',
  }), 'utf8');
  fs.writeFileSync(path.join(bench, 'contact_sheet.png'), PNG_1X1);
  fs.writeFileSync(path.join(bench, 'hook_contact_strip.png'), PNG_1X1);
  const pillar = {score: 20, max: 20};
  fs.writeFileSync(path.join(bench, 'benchmark_report.json'), JSON.stringify({
    preset: 'vebay_master',
    total_score: 100,
    max_score: 100,
    status: 'PASS',
    technical_compliance: {status: 'PASS', score: 100, max_score: 100},
    editorial_semantic_quality: {status: 'PASS', editorial_mode: 'v23_story_performance', listening_status: 'AUDIO_LISTENING_PENDING'},
    story_performance_quality: {status: 'PASS'},
    pillars: {
      visual_density_and_pacing: pillar,
      motion_smoothness_and_easing: pillar,
      av_sync_and_sfx: pillar,
      visual_contrast_and_safe_zone: pillar,
      delivery_and_style_fidelity: pillar,
    },
  }), 'utf8');
}

const EDGE_ID = 'EP_E2E_MINIMAL_EDGE';

function seedEdgeEpisode(episodesDir) {
  const folder = path.join(episodesDir, EDGE_ID);
  const bench = path.join(folder, 'reports', 'benchmarks', 'vebay_master');
  fs.mkdirSync(bench, {recursive: true});
  fs.mkdirSync(path.join(folder, 'renders'), {recursive: true});
  fs.writeFileSync(path.join(folder, 'script.md'), 'EPISODE_ID: ' + EDGE_ID + '\n', 'utf8');
  fs.writeFileSync(path.join(folder, 'renders', 'prototype_2shots_vebay_master.mp4'), Buffer.from('fake-mp4-edge'));
  // Deliberately minimal report: no status, no pillar sub-keys.
  fs.writeFileSync(path.join(bench, 'benchmark_report.json'), JSON.stringify({preset: 'vebay_master', pillars: {}}), 'utf8');
}

async function waitForHealth(base, deadlineMs = 60000) {
  const started = Date.now();
  let lastError = 'no response';
  while (Date.now() - started < deadlineMs) {
    try {
      const response = await fetch(`${base}/api/v1/system/health`);
      if (response.ok) return;
      lastError = `HTTP ${response.status}`;
    } catch (error) {
      lastError = String(error?.message || error);
    }
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  throw new Error(`Studio did not become healthy: ${lastError}`);
}

test('Studio UI: V23 three-tier QA, hook strip and human sign-off flow', {timeout: 180000}, async t => {
  const browserPath = findBrowser();
  if (!browserPath) {
    t.skip('No local Chrome/Edge/Chromium binary found');
    return;
  }
  const distIndex = path.join(ROOT, 'frontend', 'dist', 'index.html');
  assert.ok(fs.existsSync(distIndex), 'frontend/dist is missing; run `npm run build` in frontend/ first');

  const tempRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'vebay-e2e-'));
  const episodesDir = path.join(tempRoot, 'episodes');
  const stateDir = path.join(tempRoot, 'state');
  fs.mkdirSync(episodesDir, {recursive: true});
  fs.mkdirSync(stateDir, {recursive: true});
  seedEpisode(episodesDir);
  seedEdgeEpisode(episodesDir);

  const port = await freePort();
  const base = `http://127.0.0.1:${port}`;
  const env = {...process.env, PYTHONUTF8: '1', VEBAY_EPISODES_DIR: episodesDir, VEBAY_STATE_DIR: stateDir};
  delete env.VEBAY_STUDIO_TOKEN;
  const bootstrap = [
    'import os, sys',
    'print(f"SERVER_PID={os.getpid()}", flush=True)',
    `sys.argv = ["studio", "--host", "127.0.0.1", "--port", "${port}"]`,
    'from backend import local_studio_api as studio',
    'studio.main()',
  ].join('\n');
  const child = spawn(findPython(), ['-u', '-c', bootstrap], {cwd: ROOT, env, stdio: ['ignore', 'pipe', 'pipe']});
  let serverPid = null;
  let serverLog = '';
  child.stdout.on('data', chunk => {
    const text = String(chunk);
    serverLog += text;
    const match = /SERVER_PID=(\d+)/.exec(text);
    if (match) serverPid = Number(match[1]);
  });
  child.stderr.on('data', chunk => { serverLog += String(chunk); });

  let browser = null;
  const pageErrors = [];
  try {
    await waitForHealth(base);
    browser = await chromium.launch({headless: true, executablePath: browserPath});
    const page = await browser.newPage({viewport: {width: 1440, height: 1000}});
    page.on('pageerror', error => pageErrors.push(String(error?.stack || error?.message || error)));
    await page.goto(base, {waitUntil: 'networkidle'});
    await page.getByTestId('nav-dashboard').waitFor({state: 'visible', timeout: 30000});

    // Create a project through the real modal.
    await page.getByTestId('create-project-open').click();
    await page.getByTestId('create-project-name').fill('EP_099 E2E Smoke');
    await page.getByTestId('create-project-submit').click();
    await page.getByTestId('workspace-save-btn').waitFor({state: 'visible', timeout: 30000});

    const createdId = await page.getByTestId('workspace-project-select').inputValue();
    await page.getByTestId('script-preflight-panel').waitFor({state: 'visible', timeout: 30000});
    await page.waitForFunction(
      () => (document.querySelector('[data-testid="script-preflight-panel"]')?.textContent || '').includes('Sẵn sàng render (READY)'),
      null,
      {timeout: 30000},
    );

    // Open ChatGPT Prompt Builder Modal and verify unified VEBAY Master pacing + live topic + copy action.
    await page.getByTestId('open-chatgpt-prompt-btn').click();
    await page.getByTestId('chatgpt-prompt-modal').waitFor({state: 'visible', timeout: 30000});
    await page.getByTestId('unified-pacing-card').waitFor({state: 'visible', timeout: 30000});
    const modalText = await page.getByTestId('chatgpt-prompt-modal').textContent();
    assert.doesNotMatch(modalText, /GeoGlobeTales \(geoglobe\)|VaryKhamPha \(varykhampha\)|MapMath \(mapmath\)/);
    await page.getByTestId('prompt-topic-input').fill('Eo biển Malacca');
    await page.waitForFunction(
      () => {
        const val = document.querySelector('[data-testid="chatgpt-prompt-textarea"]')?.value || '';
        return val.includes('Eo biển Malacca') && val.includes('soft_swoosh') && val.includes('PHA 1');
      },
      null,
      {timeout: 30000},
    );
    await page.getByTestId('copy-rules-md-btn').waitFor({state: 'visible', timeout: 30000});
    await page.getByTestId('download-rules-md-btn').waitFor({state: 'visible', timeout: 30000});
    await page.getByTestId('copy-rules-md-btn').click();
    const rulesDlRes = await fetch(`${base}/api/v1/prompt-rules/download`);
    assert.equal(rulesDlRes.status, 200);
    const rulesDlText = await rulesDlRes.text();
    assert.match(rulesDlText, /CAMERA RULE/);
    await page.getByTestId('copy-chatgpt-prompt-btn').click();
    await page.getByTestId('close-chatgpt-prompt-btn').click();
    await page.getByTestId('chatgpt-prompt-modal').waitFor({state: 'detached', timeout: 30000});

    // Workspace preset selector is locked to the single unified VEBAY Master pacing.
    const presetOptCount = await page.getByTestId('preset-select').locator('option').count();
    assert.equal(presetOptCount, 1);
    assert.equal(await page.getByTestId('preset-select').inputValue(), 'vebay_master');
    await page.getByTestId('preset-summary-card').waitFor({state: 'visible', timeout: 30000});

    // Save a messy ChatGPT script onto the project (without auto-fix) -> UI flags errors and 1-click Auto-Fix rescues it.
    const messyChatGpt = [
      '```markdown',
      '**FORMAT:** 9:16 (1080x1920)',
      '**FPS:** 60fps',
      '',
      '### **SHOT 1 (00:00 - 00:05.4)**',
      '- **VOICE:** Việt Nam mở ra hành lang biển chiến lược nối liền khu vực Thái Bình Dương.',
      '- **HÌNH ẢNH:** Bản đồ 3D vệ tinh, hiển thị lãnh thổ Việt Nam, gắn huy hiệu cờ tròn Việt Nam.',
      '- **POPUP:** CỬA NGÕ BIỂN ĐÔNG',
      '- **SFX:** whoosh_transition, mystery_fake_sfx',
      '',
      '### **SHOT 3 (00:07 - 00:12)**',
      '- **VOICE:** Tuyến hàng hải nối từ Việt Nam đến Nhật Bản luôn nhộn nhịp suốt ngày đêm.',
      '- **HÌNH ẢNH:** Quả địa cầu 3D xoay mượt, hiển thị lãnh thổ Nhật Bản, gắn huy hiệu cờ tròn Nhật Bản.',
      '- **SFX:** ding',
      'Hy vọng kịch bản này hữu ích cho bạn!',
      '```',
    ].join('\n');
    const messySave = await fetch(`${base}/api/v1/projects/${createdId}/script`, {
      method: 'PUT',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({markdown: messyChatGpt, apply_autofix: false}),
    });
    assert.equal(messySave.status, 200);
    await page.getByTestId('workspace-project-select').selectOption(SEED_ID);
    await page.getByTestId('workspace-project-select').selectOption(createdId);
    await page.getByTestId('script-autofix-btn').waitFor({state: 'visible', timeout: 30000});
    assert.match(await page.getByTestId('script-preflight-panel').textContent(), /Cần sửa/);
    await page.getByTestId('script-autofix-btn').click();
    await page.waitForFunction(
      () => (document.querySelector('[data-testid="script-preflight-panel"]')?.textContent || '').includes('Sẵn sàng render (READY)'),
      null,
      {timeout: 30000},
    );

    // Open Quality Check for the seeded episode.
    await page.getByTestId('nav-quality').click();
    await page.getByTestId('qa-project-select').selectOption(SEED_ID);
    await page.getByTestId('human-review-panel').waitFor({state: 'visible', timeout: 30000});
    await page.getByTestId('qa-run-vebay_master').waitFor({state: 'visible', timeout: 30000});
    assert.equal(await page.getByTestId('qa-run-geoglobe').count(), 0);
    assert.equal(await page.getByTestId('qa-run-varykhampha').count(), 0);
    assert.equal(await page.getByTestId('qa-run-mapmath').count(), 0);
    const tiers = page.getByTestId('qa-tiers-vebay_master');
    await tiers.waitFor({state: 'visible', timeout: 30000});
    const hookStrip = page.getByTestId('qa-hook-strip-vebay_master');
    await hookStrip.waitFor({state: 'attached', timeout: 30000});
    assert.match(await hookStrip.getAttribute('src'), /hook_contact_strip\.png/);

    const before = await tiers.textContent();
    assert.match(before, /Technical:\s*PASS/);
    assert.match(before, /Editorial:\s*PASS/);
    assert.match(before, /Story Performance:\s*PASS/);
    assert.match(before, /NOT READY/);
    assert.doesNotMatch(before, /PUBLICATION READY/);

    // Genuine human sign-off through the UI.
    await page.getByTestId('human-visual-select').selectOption('APPROVED');
    await page.getByTestId('human-audio-select').selectOption('APPROVED');
    await page.getByTestId('human-review-reviewer').fill('E2E Reviewer');
    await page.getByTestId('human-review-save').click();
    await page.waitForFunction(
      () => (document.querySelector('[data-testid="qa-tiers-vebay_master"]')?.textContent || '').includes('PUBLICATION READY'),
      null,
      {timeout: 30000},
    );

    const review = await (await fetch(`${base}/api/v1/projects/${SEED_ID}/human-review`)).json();
    assert.equal(review.visual_status, 'APPROVED');
    assert.equal(review.audio_status, 'APPROVED');
    assert.equal(review.reviewer, 'E2E Reviewer');
    assert.equal(review.stale, false);

    // A re-render (new MP4 bytes) must invalidate the sign-off.
    fs.writeFileSync(
      path.join(episodesDir, SEED_ID, 'renders', 'prototype_2shots_vebay_master.mp4'),
      Buffer.from('fake-mp4-seed-rerendered-with-different-size'),
    );
    const stale = await (await fetch(`${base}/api/v1/projects/${SEED_ID}/human-review`)).json();
    assert.equal(stale.stale, true);
    assert.equal(stale.visual_status, 'PENDING');
    assert.equal(stale.audio_status, 'AUDIO_LISTENING_PENDING');

    // Edge episode: minimal report (no status, no pillar keys), NEEDS_FIX review, malformed timeline.
    // The UI must not crash and must not leak the previous project's APPROVED draft.
    await page.route(`**/api/v1/projects/${EDGE_ID}/timeline`, route => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        episode_id: EDGE_ID, fps: 0, total_frames: 90, width: 540, height: 960,
        shots: [{id: 'S1', start_frame: 0, end_frame: 30, voice: 'v', visual: '', scene_type: 'x', camera: null, characters: [], overlays: []}],
      }),
    }));
    const needsFix = await fetch(`${base}/api/v1/projects/${EDGE_ID}/human-review`, {
      method: 'PUT',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({visual_status: 'NEEDS_FIX', audio_status: 'AUDIO_LISTENING_PENDING', reviewer: 'E2E', notes: 'edge'}),
    });
    assert.equal(needsFix.status, 200);
    await page.getByTestId('qa-project-select').selectOption(EDGE_ID);
    await page.getByTestId('qa-row-vebay_master').waitFor({state: 'visible', timeout: 30000});
    assert.match(await page.getByTestId('qa-row-vebay_master').textContent(), /—/);
    await page.waitForFunction(
      () => (document.querySelector('[data-testid="human-review-panel"]')?.textContent || '').includes('NEEDS FIX'),
      null,
      {timeout: 30000},
    );
    assert.equal(await page.getByTestId('human-visual-select').inputValue(), 'NEEDS_FIX');
    await page.getByTestId('nav-scenes').click();
    const projection = page.locator('.scene-shot em').first();
    await projection.waitFor({state: 'visible', timeout: 30000});
    assert.equal((await projection.textContent()).trim(), 'PERSP');

    await page.getByTestId('nav-audio').click();
    await page.getByTestId('audio-shot-table').waitFor({state: 'visible', timeout: 30000});
    await page.getByTestId('audio-stems-panel').waitFor({state: 'visible', timeout: 30000});
    await page.getByTestId('audio-sfx-board').waitFor({state: 'visible', timeout: 30000});
    await page.locator('.audio-project select').selectOption(SEED_ID);
    await page.getByTestId('audio-integrated-lufs').waitFor({state: 'visible', timeout: 30000});
    assert.match(await page.getByTestId('audio-integrated-lufs').textContent(), /-13\.82 LUFS/);
    assert.match(await page.getByTestId('audio-true-peak').textContent(), /-1\.35 dBTP/);
    await page.waitForFunction(
      () => document.querySelectorAll('[data-testid="audio-sfx-board"] .audio-sfx-card').length >= 26,
      null,
      {timeout: 30000},
    );

    // Real backend /resume 404 check + Workspace 1-click resume button flow without page errors.
    const missingResume = await fetch(`${base}/api/v1/jobs/does_not_exist/resume`, {method: 'POST'});
    assert.equal(missingResume.status, 404);
    let resumeCalled = false;
    await page.route('**/api/v1/jobs?*', route => route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({items: [{
        id: 'deadbeef0001', project_id: SEED_ID, kind: 'AI_PRODUCTION',
        status: 'FAILED', stage: 'INTERRUPTED', message: 'Backend restarted',
        progress_current: 50, progress_total: 100, output_url: null,
        preset: 'vebay_master', can_resume: true, created_at: '2026-12-06T00:00:00Z',
      }]}),
    }));
    await page.route('**/api/v1/jobs/deadbeef0001/resume', route => {
      resumeCalled = true;
      return route.fulfill({
        status: 202,
        contentType: 'application/json',
        body: JSON.stringify({
          id: 'resumed0002', project_id: SEED_ID, kind: 'AI_PRODUCTION',
          status: 'FAILED', stage: 'QUEUED', message: 'Chạy tiếp từ job deadbeef0001',
          progress_current: 0, progress_total: 100, output_url: null,
          preset: 'vebay_master', can_resume: true, created_at: '2026-12-06T00:01:00Z',
        }),
      });
    });
    await page.getByTestId('nav-workspace').click();
    await page.locator('.topbar').waitFor({state: 'visible', timeout: 30000});
    // Trigger refresh so mocked FAILED/INTERRUPTED job populates Workspace console cleanly.
    await page.locator('.sidebar-foot .icon-btn').click();
    await page.getByTestId('job-resume-btn').waitFor({state: 'visible', timeout: 30000});
    await page.getByTestId('job-resume-btn').click();
    await page.waitForFunction(
      () => (document.querySelector('[data-testid="workspace-job-console"]')?.textContent || '').includes('resumed0002')
        || (document.querySelector('[data-testid="studio-toast"]')?.textContent || '').includes('resumed0002'),
      null,
      {timeout: 30000},
    );
    assert.equal(resumeCalled, true);

    assert.deepEqual(pageErrors, [], `unexpected page errors: ${pageErrors.join(' | ')}`);
  } catch (error) {
    error.message += `\n--- studio log ---\n${serverLog.slice(-3000)}`;
    throw error;
  } finally {
    if (browser) await browser.close().catch(() => {});
    if (serverPid) {
      try { process.kill(serverPid); } catch { /* already exited */ }
    }
    child.kill();
    await new Promise(resolve => {
      if (child.exitCode !== null) return resolve();
      const timer = setTimeout(resolve, 5000);
      child.once('exit', () => { clearTimeout(timer); resolve(); });
    });
    for (let attempt = 0; attempt < 5; attempt += 1) {
      try {
        fs.rmSync(tempRoot, {recursive: true, force: true});
        break;
      } catch {
        await new Promise(resolve => setTimeout(resolve, 500));
      }
    }
  }
});
