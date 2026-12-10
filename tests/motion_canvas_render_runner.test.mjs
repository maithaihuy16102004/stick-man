import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {spawn} from 'node:child_process';

import {
  cleanupRunner,
  parseArgs,
  resolveRunnerPaths,
  waitForExport,
  waitForHttp,
} from '../scripts/motion_canvas_render_runner.mjs';
import http from 'node:http';

test('parseArgs validates project path and timeout bounds', () => {
  assert.throws(() => parseArgs(['--episode', 'episodes/EP_TEST', '--project', '../evil']), /invalid --project/i);
  assert.throws(() => parseArgs(['--episode', 'episodes/EP_TEST', '--project', '/abs/proj']), /invalid --project/i);
  assert.throws(() => parseArgs(['--episode', 'episodes/EP_TEST', '--timeout-ms', 'NaN']), /--timeout-ms/i);
  assert.throws(() => parseArgs(['--episode', 'episodes/EP_TEST', '--timeout-ms', '0']), /--timeout-ms/i);
  assert.throws(() => parseArgs(['--episode', 'episodes/EP_TEST', '--timeout-ms', '1000.5']), /--timeout-ms/i);

  const ok = parseArgs(['--episode', 'episodes/EP_TEST', '--project', 'motioncanvas/p.tsx', '--timeout-ms', '5000']);
  assert.equal(ok.project, 'motioncanvas/p');
  assert.equal(ok.timeout, 5000);
});

test('resolveRunnerPaths blocks directory traversal and Windows junctions escaping episodes', () => {
  const tempRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'mc-runner-paths-'));
  try {
    const episodesDir = path.join(tempRoot, 'episodes');
    const epDir = path.join(episodesDir, 'EP_SAFE');
    const outsideDir = path.join(tempRoot, 'outside');
    fs.mkdirSync(epDir, {recursive: true});
    fs.mkdirSync(outsideDir, {recursive: true});

    assert.throws(
      () => resolveRunnerPaths(tempRoot, {episode: '../outside', project: 'motioncanvas/p'}),
      /must resolve inside episodes/i,
    );

    const escapeOutput = path.join(episodesDir, 'EP_SAFE', '..', '..', 'escape.mp4');
    assert.throws(
      () => resolveRunnerPaths(tempRoot, {episode: 'episodes/EP_SAFE', output: escapeOutput, project: 'motioncanvas/p'}),
      /must resolve inside episodes\/<ID>/i,
    );

    const linkType = process.platform === 'win32' ? 'junction' : 'dir';
    const epJunction = path.join(episodesDir, 'EP_LINK');
    fs.symlinkSync(outsideDir, epJunction, linkType);
    assert.throws(
      () => resolveRunnerPaths(tempRoot, {episode: 'episodes/EP_LINK', project: 'motioncanvas/p'}),
      /realpath escapes episodes/i,
    );

    const rendersJunction = path.join(epDir, 'renders');
    fs.symlinkSync(outsideDir, rendersJunction, linkType);
    assert.throws(
      () => resolveRunnerPaths(tempRoot, {episode: 'episodes/EP_SAFE', project: 'motioncanvas/p'}),
      /realpath escapes episodes\/<ID>/i,
    );
  } finally {
    fs.rmSync(tempRoot, {recursive: true, force: true});
  }
});

test('waitForExport ignores stale pre-existing file until fresh file stabilizes', async () => {
  const tempDir = fs.mkdtempSync(path.join(os.tmpdir(), 'mc-wait-export-'));
  try {
    const outFile = path.join(tempDir, 'project.mp4');
    fs.writeFileSync(outFile, Buffer.alloc(2048, 0x41));
    const oldTime = new Date(Date.now() - 60_000);
    fs.utimesSync(outFile, oldTime, oldTime);

    const minMtimeMs = Date.now();
    let polls = 0;
    const fakePage = {
      async evaluate() {
        polls += 1;
        if (polls === 2) {
          fs.writeFileSync(outFile, Buffer.alloc(4096, 0x42));
        }
        return {text: 'Done', buttons: []};
      },
    };

    await waitForExport(fakePage, outFile, 10_000, minMtimeMs);
    assert.ok(polls >= 5, `expected stale file to be ignored initially, got polls=${polls}`);
  } finally {
    fs.rmSync(tempDir, {recursive: true, force: true});
  }
});

test('cleanupRunner kills live child process and deletes userDataDir even when browser.close fails or hangs', async () => {
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'mc-cleanup-dir-'));
  fs.writeFileSync(path.join(userDataDir, 'marker.txt'), 'temp', 'utf8');
  const vite = spawn(process.execPath, ['-e', 'setInterval(() => {}, 1000)'], {stdio: 'ignore'});
  try {
    assert.equal(vite.exitCode, null);
    const hungBrowser = {
      close() {
        return new Promise(() => {});
      },
      process() {
        return null;
      },
    };
    await cleanupRunner({browser: hungBrowser, vite, userDataDir}, 80);
    assert.ok(vite.exitCode !== null || vite.signalCode !== null, 'expected live vite child to be killed');
    assert.equal(fs.existsSync(userDataDir), false, 'expected userDataDir to be deleted');
  } finally {
    if (vite.exitCode === null && vite.signalCode === null) vite.kill('SIGKILL');
    fs.rmSync(userDataDir, {recursive: true, force: true});
  }
});

test('waitForHttp rejects when Vite continuously returns HTTP 500 past timeout', async () => {
  const srv = http.createServer((_req, res) => {
    res.writeHead(503);
    res.end('starting');
  });
  await new Promise(resolve => srv.listen(0, '127.0.0.1', resolve));
  const {port} = srv.address();
  try {
    await assert.rejects(
      waitForHttp(`http://127.0.0.1:${port}/`, {exitCode: null}, 200),
      /returned HTTP 503/i,
    );
  } finally {
    srv.close();
  }
});
