import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import {spawn} from 'node:child_process';

import {
  closeResearchSession,
  fetchPublicUrlSafe,
  isDisallowedByRobots,
  isPrivateOrReservedIp,
  validatePublicHttpUrl,
} from '../scripts/playwright_research.mjs';

test('isPrivateOrReservedIp blocks private IPv4 and IPv6 / NAT64 / 6to4 / Teredo literals', () => {
  for (const blocked of [
    '127.0.0.1',
    '127.0.0.2',
    '10.0.0.8',
    '172.16.5.4',
    '192.0.0.1',
    '192.168.1.10',
    '169.254.169.254',
    '100.64.0.1',
    '0.0.0.0',
    '224.0.0.1',
    '::1',
    '::',
    'fe80::1',
    'fc00::1',
    'ff02::1',
    '::ffff:127.0.0.1',
    '::ffff:7f00:1',
    '::ffff:169.254.169.254',
    '64:ff9b::127.0.0.1',
    '64:ff9b:1::10.0.0.1',
    '2002:7f00:0001::1',
    '2001::1',
    '2001:db8::1',
    '100::1',
    'not-an-ip',
  ]) {
    assert.equal(isPrivateOrReservedIp(blocked), true, `expected blocked: ${blocked}`);
  }
  for (const pub of ['8.8.8.8', '1.1.1.1', '93.184.216.34', '2606:4700:4700::1111']) {
    assert.equal(isPrivateOrReservedIp(pub), false, `expected public: ${pub}`);
  }
});

test('validatePublicHttpUrl blocks localhost, IPv6/mapped/NAT64 SSRF, malformed URLs, and DNS rebinding', async () => {
  for (const raw of [
    'not a url',
    'file:///etc/passwd',
    'http://[::1]:8788/',
    'http://[::ffff:127.0.0.1]/secret',
    'http://[::ffff:7f00:1]/secret',
    'http://[64:ff9b::127.0.0.1]/secret',
    'http://[2002:7f00:1::1]/secret',
    'http://169.254.169.254/latest/meta-data/',
    'http://127.0.0.2/',
    'http://sub.localhost/api',
    'https://svc.internal/metrics',
    'https://user:pass@example.org/secret',
  ]) {
    const verdict = await validatePublicHttpUrl(raw, async () => {
      throw new Error('DNS must not run for blocked literal/local host');
    });
    assert.equal(verdict.ok, false, `expected reject for ${raw}`);
  }

  const rebindV4 = await validatePublicHttpUrl('https://evil.example.com/page', async () => ['93.184.216.34', '10.0.0.8']);
  assert.equal(rebindV4.ok, false);

  const rebindV6 = await validatePublicHttpUrl('https://evil6.example.com/page', async () => ['::1']);
  assert.equal(rebindV6.ok, false);

  const allowed = await validatePublicHttpUrl('https://example.org/docs', async () => ['93.184.216.34']);
  assert.equal(allowed.ok, true);
});

test('fetchPublicUrlSafe blocks HTTP 302 redirect to loopback without sending packet to target', async () => {
  let calls = 0;
  await assert.rejects(
    fetchPublicUrlSafe('https://hop.example.test/start', {
      resolveHostIps: async host => (host === 'hop.example.test' ? ['93.184.216.34'] : ['127.0.0.1']),
      requestImpl: async urlObj => {
        calls += 1;
        assert.equal(urlObj.hostname, 'hop.example.test');
        return {
          status: 302,
          redirectLocation: 'http://127.0.0.1:8788/secret',
          headers: {},
          body: Buffer.alloc(0),
        };
      },
    }),
    /non-public IP/i,
  );
  assert.equal(calls, 1);

  await assert.rejects(
    fetchPublicUrlSafe('https://hop.example.test/nat64', {
      resolveHostIps: async host => (host === 'hop.example.test' ? ['93.184.216.34'] : ['64:ff9b::127.0.0.1']),
      requestImpl: async () => {
        calls += 1;
        return {
          status: 302,
          redirectLocation: 'https://nat64.example.test/hit',
          headers: {},
          body: Buffer.alloc(0),
        };
      },
    }),
    /private or reserved IP/i,
  );
  assert.equal(calls, 2);
});

test('isDisallowedByRobots strips comments and uses longest-prefix Allow/Disallow match', () => {
  const robots = `
    # Global rule
    User-agent: *
    Disallow: / # block all by default
    Allow: /public # exception for public docs

    User-agent: OtherBot
    Allow: /
  `;
  assert.equal(isDisallowedByRobots(robots, '/private'), true);
  assert.equal(isDisallowedByRobots(robots, '/public/earth.html'), false);

  const tieRobots = `
    User-agent: *
    Disallow: /same
    Allow: /same
  `;
  assert.equal(isDisallowedByRobots(tieRobots, '/same/item'), false);
});

test('closeResearchSession SIGKILLs hung browserServer child process', async () => {
  const child = spawn(process.execPath, ['-e', 'setInterval(() => {}, 1000)'], {stdio: 'ignore'});
  try {
    assert.equal(child.exitCode, null);
    await closeResearchSession({
      context: {close: () => Promise.reject(new Error('ctx hang'))},
      browser: {close: () => new Promise(() => {})},
      browserServer: {
        close: () => new Promise(() => {}),
        process: () => child,
      },
    }, 60);
    assert.ok(child.exitCode !== null || child.signalCode === 'SIGKILL', 'expected child to be killed');
  } finally {
    if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL');
  }
});
