import { chromium } from 'playwright-core';
import http from 'node:http';
import { existsSync } from 'node:fs';
import { readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildExamples } from './build-examples.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const resultsPath = path.join(root, 'results', 'lazy-loading-lab.json');
const viewport = { width: 900, height: 700 };
const imageRepetitions = 3;
const behaviorRepetitions = 5;

function findChrome() {
  const candidates = [
    process.env.CHROME_PATH,
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  ].filter(Boolean);

  const executable = candidates.find((candidate) => existsSync(candidate));
  if (!executable) {
    throw new Error('Chrome or Edge was not found. Set CHROME_PATH to the browser executable.');
  }
  return executable;
}

function contentType(filePath) {
  if (filePath.endsWith('.html')) return 'text/html; charset=utf-8';
  if (filePath.endsWith('.js')) return 'text/javascript; charset=utf-8';
  if (filePath.endsWith('.svg')) return 'image/svg+xml; charset=utf-8';
  if (filePath.endsWith('.json')) return 'application/json; charset=utf-8';
  return 'application/octet-stream';
}

function productsFor(cursor) {
  const pageIndex = cursor === 'c2' ? 2 : cursor === 'c3' ? 3 : 1;
  const start = (pageIndex - 1) * 18 + 1;
  const products = Array.from({ length: 18 }, (_, index) => {
    const id = start + index;
    return { id, name: `Product ${id}`, price: `$${(29 + id).toFixed(2)}` };
  });
  return {
    products,
    nextCursor: pageIndex === 1 ? 'c2' : pageIndex === 2 ? 'c3' : null,
  };
}

async function startServer() {
  const server = http.createServer(async (request, response) => {
    const url = new URL(request.url, 'http://127.0.0.1');
    const pathname = decodeURIComponent(url.pathname);

    if (pathname === '/api/products') {
      response.writeHead(200, {
        'content-type': 'application/json; charset=utf-8',
        'cache-control': 'no-store',
      });
      response.end(JSON.stringify(productsFor(url.searchParams.get('after'))));
      return;
    }

    let filePath;
    if (pathname.startsWith('/img/')) {
      filePath = path.join(root, 'images', path.basename(pathname));
    } else if (pathname.startsWith('/build/')) {
      filePath = path.join(root, 'node_modules', '.lazy-loading-build', path.basename(pathname));
    } else if (pathname === '/intersection-observer.js') {
      filePath = path.join(root, 'intersection-observer.js');
    } else {
      filePath = path.join(root, pathname === '/' ? 'fixtures/images-native.html' : pathname.slice(1));
    }

    if (!filePath.startsWith(root) || !existsSync(filePath)) {
      response.writeHead(404);
      response.end('not found');
      return;
    }

    const delay = Number(url.searchParams.get('delay') || 0);
    if (delay > 0) await new Promise((resolve) => setTimeout(resolve, delay));

    const body = await readFile(filePath);
    response.writeHead(200, {
      'content-type': contentType(filePath),
      'content-length': body.byteLength,
      'cache-control': 'no-store',
    });
    response.end(body);
  });

  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  return { server, port: server.address().port };
}

function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

function round(value, digits = 1) {
  return Number(value.toFixed(digits));
}

function summarizeNumericRuns(runs, keys) {
  const summary = {};
  for (const key of keys) {
    summary[key] = round(median(runs.map((run) => run[key])), key.includes('Bytes') ? 0 : 1);
  }
  return summary;
}

async function resourceEntries(page) {
  return page.evaluate(() =>
    performance.getEntriesByType('resource').map((entry) => ({
      name: entry.name,
      startTime: entry.startTime,
      transferSize: entry.transferSize,
      encodedBodySize: entry.encodedBodySize,
      decodedBodySize: entry.decodedBodySize,
    }))
  );
}

function byteSize(entry) {
  return entry.transferSize || entry.encodedBodySize || entry.decodedBodySize || 0;
}

function photoStats(entries) {
  const images = entries.filter((entry) => entry.name.includes('/img/photo-'));
  return {
    requests: images.length,
    bytes: images.reduce((total, entry) => total + byteSize(entry), 0),
  };
}

async function measureImagePage(browser, baseUrl, fixture, query = '') {
  const context = await browser.newContext({ viewport });
  const page = await context.newPage();
  await page.goto(`${baseUrl}/fixtures/${fixture}${query}`, { waitUntil: 'load' });
  await page.waitForTimeout(800);
  const initial = photoStats(await resourceEntries(page));

  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await page.waitForTimeout(1200);
  const afterScroll = photoStats(await resourceEntries(page));
  await context.close();

  return {
    initialRequests: initial.requests,
    initialBytes: initial.bytes,
    afterScrollRequests: afterScroll.requests,
    afterScrollBytes: afterScroll.bytes,
  };
}

async function measureImageSet(browser, baseUrl, fixture, query = '') {
  const runs = [];
  for (let index = 0; index < imageRepetitions; index += 1) {
    runs.push(await measureImagePage(browser, baseUrl, fixture, query));
  }
  return {
    median: summarizeNumericRuns(runs, ['initialRequests', 'initialBytes', 'afterScrollRequests', 'afterScrollBytes']),
    runs,
  };
}

async function measureIoLeadOnce(browser, baseUrl, rootMargin) {
  const context = await browser.newContext({ viewport });
  const page = await context.newPage();
  await page.goto(`${baseUrl}/fixtures/images-io.html?root=${rootMargin}`, { waitUntil: 'load' });
  await page.waitForTimeout(500);
  await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight, behavior: 'smooth' }));
  await page.waitForFunction(() => window.__targetLoaded !== null && window.__firstVisible !== null, null, { timeout: 5000 });

  const measurements = await page.evaluate(() => {
    const target = performance
      .getEntriesByType('resource')
      .find((entry) => entry.name.includes('/img/photo-6.svg'));
    return {
      requestStart: target?.startTime ?? null,
      firstVisible: window.__firstVisible,
      targetLoaded: window.__targetLoaded,
    };
  });
  await context.close();

  if (measurements.requestStart === null) throw new Error(`Target image was not requested for rootMargin ${rootMargin}`);
  return {
    leadMs: measurements.firstVisible - measurements.requestStart,
    loadAfterVisibleMs: measurements.targetLoaded - measurements.firstVisible,
  };
}

async function measureIoLead(browser, baseUrl, rootMargin) {
  const runs = [];
  for (let index = 0; index < behaviorRepetitions; index += 1) {
    runs.push(await measureIoLeadOnce(browser, baseUrl, rootMargin));
  }
  return {
    median: summarizeNumericRuns(runs, ['leadMs', 'loadAfterVisibleMs']),
    runs: runs.map((run) => ({
      leadMs: round(run.leadMs, 1),
      loadAfterVisibleMs: round(run.loadAfterVisibleMs, 1),
    })),
  };
}

async function measureClsOnce(browser, baseUrl, fixture) {
  const context = await browser.newContext({ viewport });
  const page = await context.newPage();
  await page.goto(`${baseUrl}/fixtures/${fixture}`, { waitUntil: 'load' });
  await page.waitForTimeout(1300);
  const cls = await page.evaluate(() => window.__layoutShifts.reduce((total, value) => total + value, 0));
  await context.close();
  return { cls };
}

async function measureCls(browser, baseUrl, fixture) {
  const runs = [];
  for (let index = 0; index < behaviorRepetitions; index += 1) {
    runs.push(await measureClsOnce(browser, baseUrl, fixture));
  }
  return {
    median: { cls: round(median(runs.map((run) => run.cls)), 3) },
    runs: runs.map((run) => ({ cls: round(run.cls, 3) })),
  };
}

async function measureLcpOnce(browser, baseUrl, fixture) {
  const context = await browser.newContext({ viewport });
  const page = await context.newPage();
  await page.goto(`${baseUrl}/fixtures/${fixture}`, { waitUntil: 'load' });
  await page.waitForTimeout(1400);
  const lcp = await page.evaluate(() => new Promise((resolve) => {
    const entries = [];
    const observer = new PerformanceObserver((list) => entries.push(...list.getEntries()));
    observer.observe({ type: 'largest-contentful-paint', buffered: true });
    setTimeout(() => {
      observer.disconnect();
      resolve(entries.at(-1)?.startTime ?? null);
    }, 50);
  }));
  await context.close();
  if (lcp === null) throw new Error(`No LCP entry captured for ${fixture}`);
  return { lcpMs: lcp };
}

async function measureLcp(browser, baseUrl, fixture) {
  const runs = [];
  for (let index = 0; index < behaviorRepetitions; index += 1) {
    runs.push(await measureLcpOnce(browser, baseUrl, fixture));
  }
  return {
    median: { lcpMs: round(median(runs.map((run) => run.lcpMs)), 1) },
    runs: runs.map((run) => ({ lcpMs: round(run.lcpMs, 1) })),
  };
}

async function measureComponentOnce(browser, baseUrl) {
  const context = await browser.newContext({ viewport });
  const page = await context.newPage();
  await page.goto(`${baseUrl}/fixtures/component.html`, { waitUntil: 'load' });
  await page.waitForTimeout(700);
  const initialEntries = await resourceEntries(page);
  const initialScripts = new Set(
    initialEntries.filter((entry) => entry.name.endsWith('.js')).map((entry) => entry.name)
  );

  await page.click('#load-component');
  await page.waitForSelector('#heavy-panel', { timeout: 5000 });
  await page.waitForTimeout(300);
  const finalEntries = await resourceEntries(page);
  const deferredScripts = finalEntries.filter(
    (entry) => entry.name.endsWith('.js') && !initialScripts.has(entry.name)
  );
  await context.close();

  return {
    initialDeferredRequests: 0,
    postClickDeferredRequests: deferredScripts.length,
    deferredBytes: deferredScripts.reduce((total, entry) => total + byteSize(entry), 0),
  };
}

async function measureComponent(browser, baseUrl) {
  const runs = [];
  for (let index = 0; index < imageRepetitions; index += 1) {
    runs.push(await measureComponentOnce(browser, baseUrl));
  }
  return {
    median: summarizeNumericRuns(runs, ['initialDeferredRequests', 'postClickDeferredRequests', 'deferredBytes']),
    runs,
  };
}

async function measureDataOnce(browser, baseUrl) {
  const context = await browser.newContext({ viewport });
  const page = await context.newPage();
  await page.goto(`${baseUrl}/fixtures/data.html`, { waitUntil: 'load' });
  await page.waitForFunction(() => document.querySelectorAll('article').length >= 18, null, { timeout: 5000 });
  await page.waitForTimeout(300);
  const initialEntries = await resourceEntries(page);
  const initialApiRequests = initialEntries.filter((entry) => entry.name.includes('/api/products')).length;

  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await page.waitForFunction(() => document.querySelectorAll('article').length >= 36, null, { timeout: 5000 });
  await page.waitForTimeout(300);
  const finalEntries = await resourceEntries(page);
  const finalApiRequests = finalEntries.filter((entry) => entry.name.includes('/api/products')).length;
  await context.close();

  return {
    initialApiRequests,
    postScrollApiRequests: finalApiRequests,
  };
}

async function measureData(browser, baseUrl) {
  const runs = [];
  for (let index = 0; index < imageRepetitions; index += 1) {
    runs.push(await measureDataOnce(browser, baseUrl));
  }
  return {
    median: summarizeNumericRuns(runs, ['initialApiRequests', 'postScrollApiRequests']),
    runs,
  };
}

async function measureIoMissingFallback(browser, baseUrl) {
  const context = await browser.newContext({ viewport });
  await context.addInitScript(() => {
    delete window.IntersectionObserver;
  });
  const page = await context.newPage();
  await page.goto(`${baseUrl}/fixtures/images-io.html?root=0`, { waitUntil: 'load' });
  await page.waitForTimeout(800);
  const stats = photoStats(await resourceEntries(page));
  await context.close();

  return {
    fallbackRequests: stats.requests,
    fallbackBytes: stats.bytes,
    passes: stats.requests === 6,
  };
}

async function measureChunkFailure(browser, baseUrl) {
  const context = await browser.newContext({ viewport });
  await context.route('**/HeavyPanel-*.js', (route) => route.abort());
  const page = await context.newPage();
  await page.goto(`${baseUrl}/fixtures/component.html`, { waitUntil: 'load' });
  await page.click('#load-component');
  await page.waitForSelector('[role="alert"]', { timeout: 5000 });
  const alertText = await page.locator('[role="alert"]').innerText();
  await context.close();

  return {
    errorBoundaryShown: alertText.includes('This section could not be loaded.'),
    alertText,
  };
}

async function measureNextPageFailure(browser, baseUrl) {
  const context = await browser.newContext({ viewport });
  await context.route('**/api/products**', (route) => {
    const url = new URL(route.request().url());
    if (url.searchParams.get('after') === 'c2') {
      return route.fulfill({
        status: 500,
        contentType: 'application/json',
        body: JSON.stringify({ error: 'forced next-page failure' }),
      });
    }
    return route.continue();
  });
  const page = await context.newPage();
  await page.goto(`${baseUrl}/fixtures/data.html`, { waitUntil: 'load' });
  await page.waitForFunction(() => document.querySelectorAll('article').length >= 18, null, { timeout: 5000 });
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await page.waitForSelector('text=Could not load more products.', { timeout: 5000 });
  const renderedRows = await page.locator('article').count();
  await context.close();

  return {
    nextPageErrorShown: true,
    renderedRowsAfterFailure: renderedRows,
  };
}

async function existingMeasuredAt() {
  try {
    const existing = JSON.parse(await readFile(resultsPath, 'utf8'));
    return existing.methodology?.measuredAt;
  } catch {
    return undefined;
  }
}

async function main() {
  await buildExamples();
  const { server, port } = await startServer();
  const executablePath = findChrome();
  const browser = await chromium.launch({ executablePath, headless: true });

  try {
    const baseUrl = `http://127.0.0.1:${port}`;
    const browserVersion = browser.version();

    const imageInitial = {
      eager: await measureImageSet(browser, baseUrl, 'images-eager.html'),
      nativeLazy: await measureImageSet(browser, baseUrl, 'images-native.html'),
      observerRoot0: await measureImageSet(browser, baseUrl, 'images-io.html', '?root=0'),
      observerRoot600: await measureImageSet(browser, baseUrl, 'images-io.html', '?root=600'),
    };
    const intersectionObserverLead = {
      root0: await measureIoLead(browser, baseUrl, 0),
      root600: await measureIoLead(browser, baseUrl, 600),
    };
    const cls = {
      unreserved: await measureCls(browser, baseUrl, 'cls-unreserved.html'),
      reserved: await measureCls(browser, baseUrl, 'cls-reserved.html'),
    };
    const lcpHero = {
      eager: await measureLcp(browser, baseUrl, 'lcp-eager.html'),
      lazy: await measureLcp(browser, baseUrl, 'lcp-lazy.html'),
    };
    const component = await measureComponent(browser, baseUrl);
    const data = await measureData(browser, baseUrl);
    const failureModes = {
      intersectionObserverMissing: await measureIoMissingFallback(browser, baseUrl),
      componentChunk404: await measureChunkFailure(browser, baseUrl),
      nextPage500: await measureNextPageFailure(browser, baseUrl),
    };

    const measuredAt = (await existingMeasuredAt()) ?? new Date().toISOString().slice(0, 10);
    const output = {
      methodology: {
        measuredAt,
        labType: 'controlled local browser lab',
        browser: browserVersion,
        viewport: `${viewport.width}x${viewport.height}`,
        imageRepetitions,
        behaviorRepetitions,
        imagePayload: 'six deterministic SVG fixtures of about 33 KB each',
        caveat: 'Measures trigger behavior in one controlled browser environment; it is not field Core Web Vitals data.',
      },
      imageInitial,
      intersectionObserverLead,
      cls,
      lcpHero,
      component,
      data,
      failureModes,
    };

    await writeFile(resultsPath, `${JSON.stringify(output, null, 2)}\n`, 'utf8');
    console.log(`wrote ${path.relative(root, resultsPath)}`);
  } finally {
    await browser.close();
    server.close();
  }
}

await main();
