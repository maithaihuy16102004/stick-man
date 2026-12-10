import dns from 'node:dns';
import fs from 'node:fs';
import http from 'node:http';
import https from 'node:https';
import net from 'node:net';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {chromium} from 'playwright-core';

const MAX_REDIRECT_HOPS = 5;
const MAX_FETCH_BYTES = 15 * 1024 * 1024;
const HOP_BY_HOP_HEADERS = new Set([
  'connection',
  'keep-alive',
  'proxy-authenticate',
  'proxy-authorization',
  'te',
  'trailer',
  'transfer-encoding',
  'upgrade',
  'content-length',
]);

function parseIpv4Octets(ip) {
  const parts = ip.split('.');
  if (parts.length !== 4) return null;
  const octets = parts.map(part => Number(part));
  if (octets.some(n => !Number.isInteger(n) || n < 0 || n > 255)) return null;
  return octets;
}

function isPrivateIpv4Octets(octets) {
  if (!octets) return true;
  const [a, b, c] = octets;
  if (a === 0 || a === 10 || a === 127) return true;
  if (a === 100 && b >= 64 && b <= 127) return true;
  if (a === 169 && b === 254) return true;
  if (a === 172 && b >= 16 && b <= 31) return true;
  if (a === 192 && b === 0 && c === 0) return true;
  if (a === 192 && b === 168) return true;
  if (a === 198 && (b === 18 || b === 19)) return true;
  if (a >= 224) return true;
  return false;
}

function parseIpv6Groups(rawIp) {
  let ip = rawIp.toLowerCase();
  const lastColon = ip.lastIndexOf(':');
  if (lastColon !== -1 && ip.slice(lastColon + 1).includes('.')) {
    const embeddedIpv4 = parseIpv4Octets(ip.slice(lastColon + 1));
    if (!embeddedIpv4) return null;
    const hi = ((embeddedIpv4[0] << 8) | embeddedIpv4[1]).toString(16);
    const lo = ((embeddedIpv4[2] << 8) | embeddedIpv4[3]).toString(16);
    ip = `${ip.slice(0, lastColon)}:${hi}:${lo}`;
  }
  const halves = ip.split('::');
  if (halves.length > 2) return null;
  const left = halves[0] ? halves[0].split(':').filter(Boolean) : [];
  const right = halves.length === 2 && halves[1] ? halves[1].split(':').filter(Boolean) : [];
  const missing = halves.length === 2 ? 8 - (left.length + right.length) : 0;
  if ((halves.length === 1 && left.length !== 8) || missing < 0) return null;
  const tokens = halves.length === 2 ? [...left, ...Array(missing).fill('0'), ...right] : left;
  if (tokens.length !== 8) return null;
  const groups = tokens.map(tok => parseInt(tok, 16));
  if (groups.some(g => Number.isNaN(g) || g < 0 || g > 0xffff)) return null;
  return groups;
}

export function isPrivateOrReservedIp(rawIp) {
  if (!rawIp || typeof rawIp !== 'string') return true;
  const ip = rawIp.split('%')[0].trim().replace(/^\[|\]$/g, '').toLowerCase();
  const kind = net.isIP(ip);
  if (kind === 4) {
    return isPrivateIpv4Octets(parseIpv4Octets(ip));
  }
  if (kind === 6) {
    const g = parseIpv6Groups(ip);
    if (!g) return true;
    const allZeroPrefix = g[0] === 0 && g[1] === 0 && g[2] === 0 && g[3] === 0 && g[4] === 0;
    if (allZeroPrefix && g[5] === 0) {
      if (g[6] === 0 && (g[7] === 0 || g[7] === 1)) return true; // :: or ::1
      const v4 = [(g[6] >> 8) & 0xff, g[6] & 0xff, (g[7] >> 8) & 0xff, g[7] & 0xff];
      return isPrivateIpv4Octets(v4);
    }
    if (allZeroPrefix && g[5] === 0xffff) {
      const v4 = [(g[6] >> 8) & 0xff, g[6] & 0xff, (g[7] >> 8) & 0xff, g[7] & 0xff];
      return isPrivateIpv4Octets(v4);
    }
    if (g[0] === 0x0064 && g[1] === 0xff9b && g[2] === 0 && g[3] === 0 && g[4] === 0 && g[5] === 0) return true; // NAT64 64:ff9b::/96
    if (g[0] === 0x0064 && g[1] === 0xff9b && g[2] === 0x0001) return true; // NAT64 local 64:ff9b:1::/48
    if (g[0] === 0x0100 && g[1] === 0 && g[2] === 0 && g[3] === 0) return true; // discard-only 100::/64
    if (g[0] === 0x2001 && g[1] === 0x0000) return true; // Teredo 2001::/32
    if (g[0] === 0x2001 && g[1] === 0x0002 && g[2] === 0) return true; // Benchmarking 2001:2::/48
    if (g[0] === 0x2001 && g[1] === 0x0db8) return true; // Documentation 2001:db8::/32
    if (g[0] === 0x2002) return true; // 6to4 2002::/16
    if ((g[0] & 0xfe00) === 0xfc00) return true; // fc00::/7 ULA
    if ((g[0] & 0xffc0) === 0xfe80) return true; // fe80::/10 link-local
    if ((g[0] & 0xffc0) === 0xfec0) return true; // fec0::/10 site-local
    if ((g[0] & 0xff00) === 0xff00) return true; // ff00::/8 multicast
    return false;
  }
  return true;
}

async function defaultResolveHostIps(host) {
  const records = await dns.promises.lookup(host, {all: true, verbatim: true});
  return records.map(r => r.address);
}

export async function validatePublicHttpUrl(rawUrl, resolveHostIps = defaultResolveHostIps) {
  let url;
  try {
    url = new URL(rawUrl);
  } catch {
    return {ok: false, reason: 'invalid URL'};
  }
  if (!['http:', 'https:'].includes(url.protocol) || !url.hostname) {
    return {ok: false, reason: 'only public HTTP(S) URLs are allowed'};
  }
  if (url.username || url.password) {
    return {ok: false, reason: 'credentials in URL are disallowed'};
  }
  const host = url.hostname.replace(/^\[|\]$/g, '').replace(/\.$/, '').toLowerCase();
  if (!host || host === 'localhost' || host.endsWith('.localhost') || host.endsWith('.local') || host.endsWith('.internal')) {
    return {ok: false, reason: 'only public HTTP(S) URLs are allowed'};
  }
  if (net.isIP(host) !== 0) {
    if (isPrivateOrReservedIp(host)) {
      return {ok: false, reason: 'non-public IP address is blocked'};
    }
    return {ok: true, host, ips: [host]};
  }
  let ips;
  try {
    ips = await resolveHostIps(host);
  } catch {
    return {ok: false, reason: 'hostname DNS lookup failed'};
  }
  if (!Array.isArray(ips) || ips.length === 0) {
    return {ok: false, reason: 'hostname returned no IP addresses'};
  }
  if (ips.some(ip => isPrivateOrReservedIp(ip))) {
    return {ok: false, reason: 'hostname resolved to private or reserved IP'};
  }
  return {ok: true, host, ips};
}

function pinnedHttpRequest(urlObj, pinnedIp, {method = 'GET', headers = {}, body = null, timeoutMs = 15000}) {
  const transport = urlObj.protocol === 'https:' ? https : http;
  const family = net.isIP(pinnedIp) === 6 ? 6 : 4;
  return new Promise((resolve, reject) => {
    const req = transport.request(
      urlObj,
      {
        method,
        headers,
        timeout: timeoutMs,
        servername: family ? urlObj.hostname.replace(/^\[|\]$/g, '') : undefined,
        lookup: (_hostname, opts, cb) => {
          if (opts && typeof opts === 'object' && opts.all) {
            cb(null, [{address: pinnedIp, family}]);
          } else {
            cb(null, pinnedIp, family);
          }
        },
      },
      res => {
        const status = res.statusCode || 500;
        if (status >= 300 && status < 400 && res.headers.location) {
          res.resume();
          resolve({redirectLocation: res.headers.location, status, headers: res.headers, body: Buffer.alloc(0)});
          return;
        }
        const chunks = [];
        let total = 0;
        res.on('data', chunk => {
          total += chunk.length;
          if (total > MAX_FETCH_BYTES) {
            res.destroy(new Error(`response exceeded ${MAX_FETCH_BYTES} bytes`));
            return;
          }
          chunks.push(chunk);
        });
        res.on('end', () => {
          resolve({redirectLocation: null, status, headers: res.headers, body: Buffer.concat(chunks)});
        });
        res.on('error', reject);
      },
    );
    req.on('timeout', () => req.destroy(new Error(`request timed out: ${urlObj.href}`)));
    req.on('error', reject);
    if (body && body.length > 0 && !['GET', 'HEAD'].includes(method.toUpperCase())) {
      req.write(body);
    }
    req.end();
  });
}

export async function fetchPublicUrlSafe(
  rawUrl,
  {method = 'GET', headers = {}, body = null, timeoutMs = 15000, resolveHostIps = defaultResolveHostIps, requestImpl = pinnedHttpRequest} = {},
) {
  let currentUrl = rawUrl;
  let currentMethod = method;
  let currentBody = body;
  for (let hop = 0; hop <= MAX_REDIRECT_HOPS; hop += 1) {
    const verdict = await validatePublicHttpUrl(currentUrl, resolveHostIps);
    if (!verdict.ok) {
      const err = new Error(verdict.reason);
      err.blocked = true;
      throw err;
    }
    const urlObj = new URL(currentUrl);
    const outHeaders = {};
    for (const [k, v] of Object.entries(headers || {})) {
      const lower = k.toLowerCase();
      if (!HOP_BY_HOP_HEADERS.has(lower) && lower !== 'host') {
        outHeaders[k] = v;
      }
    }
    if (!Object.keys(outHeaders).some(k => k.toLowerCase() === 'user-agent')) {
      outHeaders['User-Agent'] = 'VEBAY-Research/1.0';
    }
    const res = await requestImpl(urlObj, verdict.ips[0], {
      method: currentMethod,
      headers: outHeaders,
      body: currentBody,
      timeoutMs,
    });
    if (res.redirectLocation) {
      if (hop === MAX_REDIRECT_HOPS) {
        const err = new Error('too many redirects');
        err.blocked = true;
        throw err;
      }
      currentUrl = new URL(res.redirectLocation, urlObj).href;
      if (res.status === 303 || ((res.status === 301 || res.status === 302) && currentMethod.toUpperCase() === 'POST')) {
        currentMethod = 'GET';
        currentBody = null;
      }
      continue;
    }
    const cleanHeaders = {};
    for (const [k, v] of Object.entries(res.headers || {})) {
      const lower = k.toLowerCase();
      if (HOP_BY_HOP_HEADERS.has(lower) || v === undefined) continue;
      cleanHeaders[k] = Array.isArray(v) ? v.join(', ') : String(v);
    }
    return {status: res.status, url: urlObj.href, headers: cleanHeaders, body: res.body};
  }
  const err = new Error('redirect loop exceeded');
  err.blocked = true;
  throw err;
}

export function isDisallowedByRobots(robotsTxt, pathname = '/') {
  if (!robotsTxt || typeof robotsTxt !== 'string') return false;
  const groups = new Map();
  let currentAgents = [];
  let sawRuleInBlock = false;
  for (const rawLine of robotsTxt.split(/\r?\n/)) {
    const cleaned = rawLine.replace(/#.*$/, '').trim();
    if (!cleaned) continue;
    const colon = cleaned.indexOf(':');
    if (colon === -1) continue;
    const field = cleaned.slice(0, colon).trim().toLowerCase();
    const value = cleaned.slice(colon + 1).trim();
    if (field === 'user-agent') {
      if (sawRuleInBlock) {
        currentAgents = [];
        sawRuleInBlock = false;
      }
      const agent = value.toLowerCase();
      currentAgents.push(agent);
      if (!groups.has(agent)) groups.set(agent, []);
    } else if ((field === 'allow' || field === 'disallow') && currentAgents.length > 0) {
      sawRuleInBlock = true;
      if (!value) continue;
      for (const agent of currentAgents) {
        groups.get(agent).push({allow: field === 'allow', pattern: value});
      }
    }
  }
  const activeRules = groups.get('vebay-research') || groups.get('*') || [];
  let best = null;
  for (const rule of activeRules) {
    if (!pathname.startsWith(rule.pattern)) continue;
    if (
      best === null
      || rule.pattern.length > best.pattern.length
      || (rule.pattern.length === best.pattern.length && rule.allow && !best.allow)
    ) {
      best = rule;
    }
  }
  return Boolean(best && !best.allow);
}

function isProcRunning(proc) {
  return Boolean(proc && proc.exitCode === null && proc.signalCode === null);
}

async function waitForProcExit(proc, timeoutMs) {
  if (!isProcRunning(proc)) return true;
  return new Promise(resolve => {
    let timer;
    const done = ok => {
      clearTimeout(timer);
      proc.off?.('exit', onExit);
      resolve(ok);
    };
    const onExit = () => done(true);
    proc.once?.('exit', onExit);
    if (!isProcRunning(proc)) {
      done(true);
      return;
    }
    timer = setTimeout(() => done(!isProcRunning(proc)), timeoutMs);
  });
}

async function closeWithTimeout(target, timeoutMs) {
  if (!target || typeof target.close !== 'function') return;
  let timer;
  try {
    await Promise.race([
      Promise.resolve().then(() => target.close()),
      new Promise((_, reject) => {
        timer = setTimeout(() => reject(new Error('close timeout')), timeoutMs);
      }),
    ]);
  } catch {
    // Best-effort bounded close.
  } finally {
    if (timer) clearTimeout(timer);
  }
}

export async function closeResearchSession({context, browser, browserServer} = {}, closeTimeoutMs = 4000) {
  await closeWithTimeout(context, closeTimeoutMs);
  await closeWithTimeout(browser, closeTimeoutMs);
  if (browserServer) {
    const proc = typeof browserServer.process === 'function' ? browserServer.process() : null;
    await closeWithTimeout(browserServer, closeTimeoutMs);
    if (isProcRunning(proc)) {
      try { proc.kill('SIGKILL'); } catch {}
      await waitForProcExit(proc, 1000);
    }
  }
}

async function main() {
  const input = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  if (!Array.isArray(input.urls) || input.urls.length > 6) {
    throw new Error('urls must contain at most 6 explicit pages');
  }
  const executablePath = input.executablePath;
  if (!executablePath || !fs.existsSync(executablePath)) {
    throw new Error('installed Chrome/Edge executable is required');
  }
  const launchArgs = process.env.VEBAY_CHROMIUM_NO_SANDBOX === '1'
    ? ['--no-sandbox', '--disable-setuid-sandbox']
    : [];
  const browserServer = await chromium.launchServer({headless: true, executablePath, args: launchArgs});
  let browser = null;
  let context = null;
  const results = [];
  try {
    browser = await chromium.connect(browserServer.wsEndpoint());
    context = await browser.newContext({userAgent: 'VEBAY-Research/1.0', viewport: {width: 1280, height: 900}});
    await context.route('**/*', async route => {
      const req = route.request();
      const targetUrl = req.url();
      if (!targetUrl.startsWith('http://') && !targetUrl.startsWith('https://')) {
        await route.abort('blockedbyclient');
        return;
      }
      try {
        const fetched = await fetchPublicUrlSafe(targetUrl, {
          method: req.method(),
          headers: req.headers(),
          body: req.postDataBuffer(),
          timeoutMs: 15000,
        });
        await route.fulfill({
          status: fetched.status,
          headers: fetched.headers,
          body: fetched.body,
        });
      } catch {
        await route.abort('blockedbyclient');
      }
    });

    for (const raw of input.urls) {
      const urlCheck = await validatePublicHttpUrl(raw);
      if (!urlCheck.ok) {
        results.push({url: raw, status: 'REJECTED', reason: urlCheck.reason});
        continue;
      }
      const url = new URL(raw);
      const robotsUrl = `${url.protocol}//${url.host}/robots.txt`;
      let disallowed = false;
      try {
        const robots = await fetchPublicUrlSafe(robotsUrl, {timeoutMs: 10000});
        if (robots.status >= 200 && robots.status < 300) {
          disallowed = isDisallowedByRobots(robots.body.toString('utf8'), url.pathname);
        }
      } catch (err) {
        if (err?.blocked) {
          results.push({url: raw, status: 'REJECTED', reason: err.message});
          continue;
        }
      }
      if (disallowed) {
        results.push({url: raw, status: 'REJECTED', reason: 'robots.txt disallows this path'});
        continue;
      }
      const page = await context.newPage();
      try {
        const response = await page.goto(raw, {waitUntil: 'domcontentloaded', timeout: 25000});
        const finalCheck = await validatePublicHttpUrl(page.url());
        if (!finalCheck.ok) {
          results.push({url: raw, status: 'REJECTED', reason: finalCheck.reason});
          continue;
        }
        const metadata = await page.evaluate(() => ({
          title: document.title,
          canonical: document.querySelector('link[rel="canonical"]')?.href || location.href,
          description: document.querySelector('meta[name="description"]')?.content || '',
          image: document.querySelector('meta[property="og:image"]')?.content || '',
          robots: document.querySelector('meta[name="robots"]')?.content || '',
        }));
        const httpStatus = response?.status() || null;
        results.push({url: raw, status: response?.ok() ? 'OK' : 'HTTP_ERROR', httpStatus, ...metadata});
      } catch (error) {
        results.push({url: raw, status: 'FAILED', reason: String(error).slice(0, 300)});
      } finally {
        await page.close();
      }
    }
  } finally {
    await closeResearchSession({context, browser, browserServer});
  }
  process.stdout.write(JSON.stringify({schema: 'vebay.playwright-discovery.v1', results}));
}

const isEntrypoint = process.argv[1] && path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url));
if (isEntrypoint) {
  main().catch(error => {
    console.error(error?.stack || error?.message || String(error));
    process.exitCode = 1;
  });
}
