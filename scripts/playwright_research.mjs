import fs from 'node:fs';
import {chromium} from 'playwright-core';

const input = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
if (!Array.isArray(input.urls) || input.urls.length > 6) throw new Error('urls must contain at most 6 explicit pages');
const executablePath = input.executablePath;
if (!executablePath || !fs.existsSync(executablePath)) throw new Error('installed Chrome/Edge executable is required');
const browser = await chromium.launch({headless: true, executablePath});
const context = await browser.newContext({userAgent: 'VEBAY-Research/1.0', viewport: {width: 1280, height: 900}});
const results = [];
try {
  for (const raw of input.urls) {
    const url = new URL(raw);
    if (!['http:', 'https:'].includes(url.protocol) || ['localhost', '127.0.0.1', '::1'].includes(url.hostname)) {
      results.push({url: raw, status: 'REJECTED', reason: 'only public HTTP(S) URLs are allowed'}); continue;
    }
    const robotsUrl = `${url.protocol}//${url.host}/robots.txt`;
    let disallowed = false;
    try {
      const robots = await context.request.get(robotsUrl, {timeout: 10000});
      if (robots.ok()) {
        const text = await robots.text();
        const blocks = text.split(/user-agent\s*:/i).slice(1);
        for (const block of blocks) {
          const lines = block.split(/\r?\n/).map(x => x.trim());
          if (lines[0] === '*' && lines.some(line => line.toLowerCase().startsWith('disallow:') && line.slice(9).trim() && url.pathname.startsWith(line.slice(9).trim()))) disallowed = true;
        }
      }
    } catch {}
    if (disallowed) {results.push({url: raw, status: 'REJECTED', reason: 'robots.txt disallows this path'}); continue;}
    const page = await context.newPage();
    try {
      const response = await page.goto(raw, {waitUntil: 'domcontentloaded', timeout: 25000});
      const metadata = await page.evaluate(() => ({
        title: document.title,
        canonical: document.querySelector('link[rel="canonical"]')?.href || location.href,
        description: document.querySelector('meta[name="description"]')?.content || '',
        image: document.querySelector('meta[property="og:image"]')?.content || '',
        robots: document.querySelector('meta[name="robots"]')?.content || '',
      }));
      const httpStatus = response?.status() || null;
      results.push({url: raw, status: response?.ok() ? 'OK' : 'HTTP_ERROR', httpStatus, ...metadata});
    } catch (error) {results.push({url: raw, status: 'FAILED', reason: String(error).slice(0, 300)});}
    finally {await page.close();}
  }
} finally {await context.close(); await browser.close();}
process.stdout.write(JSON.stringify({schema: 'vebay.playwright-discovery.v1', results}));
