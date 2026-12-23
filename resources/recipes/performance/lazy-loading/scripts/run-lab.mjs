import { chromium } from 'playwright-core';
import http from 'node:http';
import { existsSync } from 'node:fs';
import { readFile, stat, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildExamples } from './build-examples.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const resultsPath = path.join(root, 'results', 'lazy-loading-lab.json');
const viewport = { width: 900, height: 700 };
const imageRepetitions = 3;
const interactionRepetitions = 3;
const timingLayoutRepetitions = 5;
const fixtureDelayMs = 350;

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

function assertLab(condition, message) {
  if (!condition) throw new Error(`Lab assertion failed: ${message}`);
}

function usesCursorPagination(run) {
  if (run.apiUrls.length !== 3) return false;
  const urls = run.apiUrls.map((apiUrl) => new URL(apiUrl, 'http://fixture.local'));
  return urls[0].search === '' && urls[1].searchParams.get('after') === 'c2' && urls[2].searchParams.get('after') === 'c3';
}

async function imagePayloadDescription() {
  const sizes = [];
  for (let index = 1; index <= 6; index += 1) {
    sizes.push((await stat(path.join(root, 'images', `photo-${index}.svg`))).size);
  }
  return `six deterministic SVG fixtures of ${Math.min(...sizes)}-${Math.max(...sizes)} bytes each`;
}

async function assertFixtureDelay() {
  for (const fixture of ['cls-reserved.html', 'cls-unreserved.html', 'lcp-eager.html', 'lcp-lazy.html']) {
    const source = await readFile(path.join(root, 'fixtures', fixture), 'utf8');
    assertLab(source.includes(`delay=${fixtureDelayMs}`), `${fixture} no longer uses delay=${fixtureDelayMs}`);
  }
}

async function measureNativeExample(executablePath, baseUrl) {
  const isolatedBrowser = await chromium.launch({ executablePath, headless: true });
  const context = await isolatedBrowser.newContext({ viewport });
  const page = await context.newPage();
  await page.goto(`${baseUrl}/examples/native-images.html`, { waitUntil: 'load' });
  await page.waitForTimeout(800);
  const initialEntries = await resourceEntries(page);

  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await page.waitForTimeout(1000);
  const finalEntries = await resourceEntries(page);
  await isolatedBrowser.close();

  return {
    heroLoadedInitially: initialEntries.some((entry) => entry.name.includes('/images/hero-large.svg')),
    lazyLoadedInitially: initialEntries.some((entry) => entry.name.includes('/images/photo-2.svg')),
    lazyLoadedAfterScroll: finalEntries.some((entry) => entry.name.includes('/images/photo-2.svg')),
  };
}

async function measureIoCleanup(browser, baseUrl) {
  const context = await browser.newContext({ viewport });
  const page = await context.newPage();
  await page.goto(`${baseUrl}/fixtures/io-blank.html`, { waitUntil: 'load' });
  const targetRequested = await page.evaluate(async () => {
    document.body.innerHTML = `
      <div style="height: 3000px"></div>
      <img data-src="/img/photo-6.svg" alt="cleanup target" width="800" height="450">
    `;
    const { initLazyImages } = await import('/intersection-observer.js');
    const stop = initLazyImages({ rootMargin: '600px 0px' });
    stop();
    window.scrollTo(0, document.body.scrollHeight);
    await new Promise((resolve) => setTimeout(resolve, 700));
    return performance.getEntriesByType('resource').some((entry) => entry.name.includes('/img/photo-6.svg'));
  });
  await context.close();
  return { keptDeferredAfterDisconnect: !targetRequested };
}

async function measureIoErrorFallback(browser, baseUrl) {
  const context = await browser.newContext({ viewport });
  const page = await context.newPage();
  await page.goto(`${baseUrl}/fixtures/io-blank.html`, { waitUntil: 'load' });
  const result = await page.evaluate(async () => {
    document.body.innerHTML = '<img data-src="/img/definitely-missing.svg" alt="broken target" width="800" height="450">';
    const image = document.querySelector('img');
    const { initLazyImages } = await import('/intersection-observer.js');
    initLazyImages({ rootMargin: '0px', fallbackSrc: '/img/fallback.svg' });
    const started = performance.now();
    await new Promise((resolve) => {
      const timer = setInterval(() => {
        if (image.src.includes('/img/fallback.svg') || performance.now() - started > 1500) {
          clearInterval(timer);
          resolve();
        }
      }, 25);
    });
    return {
      alt: image.alt,
      fallbackRequested: performance.getEntriesByType('resource').some((entry) => entry.name.includes('/img/fallback.svg')),
    };
  });
  await context.close();
  return result;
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
  for (let index = 0; index < timingLayoutRepetitions; index += 1) {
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
  for (let index = 0; index < timingLayoutRepetitions; index += 1) {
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
  for (let index = 0; index < timingLayoutRepetitions; index += 1) {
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
  const initialDeferredRequests = initialEntries.filter((entry) => entry.name.includes('/HeavyPanel-')).length;

  await page.click('#load-component');
  await page.waitForSelector('#heavy-panel', { timeout: 5000 });
  await page.waitForTimeout(300);
  const finalEntries = await resourceEntries(page);
  const deferredScripts = finalEntries.filter(
    (entry) => entry.name.endsWith('.js') && !initialScripts.has(entry.name)
  );
  await context.close();

  return {
    initialDeferredRequests,
    postClickDeferredRequests: deferredScripts.length,
    deferredBytes: deferredScripts.reduce((total, entry) => total + byteSize(entry), 0),
  };
}

async function measureComponent(browser, baseUrl) {
  const runs = [];
  for (let index = 0; index < interactionRepetitions; index += 1) {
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
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await page.waitForFunction(() => document.querySelectorAll('article').length >= 54, null, { timeout: 5000 });
  await page.waitForTimeout(300);
  const finalEntries = await resourceEntries(page);
  const finalApiEntries = finalEntries
    .filter((entry) => entry.name.includes('/api/products'))
    .sort((a, b) => a.startTime - b.startTime);
  const finalApiRequests = finalApiEntries.length;
  await context.close();

  return {
    initialApiRequests,
    postScrollApiRequests: finalApiRequests,
    apiUrls: finalApiEntries.map((entry) => {
      const url = new URL(entry.name);
      return `${url.pathname}${url.search}`;
    }),
  };
}

async function measureData(browser, baseUrl) {
  const runs = [];
  for (let index = 0; index < interactionRepetitions; index += 1) {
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
  const hasReloadAction = (await page.getByRole('button', { name: 'Reload page' }).count()) === 1;
  await context.close();

  return {
    errorBoundaryShown: alertText.includes('This section could not be loaded.'),
    hasReloadAction,
    alertText,
  };
}

async function measureNextPageFailure(browser, baseUrl) {
  const context = await browser.newContext({ viewport });
  let failedNextPageAttempts = 0;
  await context.route('**/api/products**', (route) => {
    const url = new URL(route.request().url());
    if (url.searchParams.get('after') === 'c2') {
      failedNextPageAttempts += 1;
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
  await page.waitForTimeout(800);
  const automaticFailedNextPageAttempts = failedNextPageAttempts;
  const retryButton = page.getByRole('button', { name: 'Try again' });
  const retryShown = (await retryButton.count()) === 1;
  if (retryShown) {
    await retryButton.click();
    await page.waitForTimeout(500);
  }
  const manualRetryWorked = failedNextPageAttempts > automaticFailedNextPageAttempts;
  const renderedRows = await page.locator('article').count();
  await context.close();

  return {
    nextPageErrorShown: true,
    retryShown,
    manualRetryWorked,
    renderedRowsAfterFailure: renderedRows,
    automaticFailedNextPageAttempts,
    failedNextPageAttempts,
  };
}

async function main() {
  await buildExamples();
  await assertFixtureDelay();
  const { server, port } = await startServer();
  const executablePath = findChrome();
  const browser = await chromium.launch({ executablePath, headless: true });

  try {
    const baseUrl = `http://127.0.0.1:${port}`;
    const browserVersion = browser.version();

    const artifactChecks = {
      nativeExample: await measureNativeExample(executablePath, baseUrl),
      intersectionObserverCleanup: await measureIoCleanup(browser, baseUrl),
      intersectionObserverErrorFallback: await measureIoErrorFallback(browser, baseUrl),
    };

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

    assertLab(artifactChecks.nativeExample.heroLoadedInitially, 'the native example did not load its eager hero');
    assertLab(!artifactChecks.nativeExample.lazyLoadedInitially, 'the native example lazy image loaded before scrolling');
    assertLab(artifactChecks.nativeExample.lazyLoadedAfterScroll, 'the native example lazy image did not load after scrolling');
    assertLab(artifactChecks.intersectionObserverCleanup.keptDeferredAfterDisconnect, 'disconnecting the observer did not stop the deferred request');
    assertLab(artifactChecks.intersectionObserverErrorFallback.fallbackRequested, 'a broken image did not request fallbackSrc');
    assertLab(artifactChecks.intersectionObserverErrorFallback.alt === 'Image failed to load', 'the image error fallback did not replace the alt text');
    assertLab(component.runs.every((run) => run.initialDeferredRequests === 0 && run.postClickDeferredRequests === 1 && run.deferredBytes > 0), 'the component fixture did not defer exactly one non-empty chunk until click');
    assertLab(data.runs.every((run) => run.initialApiRequests === 1 && run.postScrollApiRequests === 3), 'the data fixture did not move from one to three API requests after two sentinel crossings');
    assertLab(data.runs.every(usesCursorPagination), 'the data fixture did not follow the c2 and c3 cursor chain');
    assertLab(imageInitial.observerRoot0.median.initialRequests === 1, 'IO rootMargin 0 no longer defers all lazy images on first paint');
    assertLab(imageInitial.observerRoot600.median.initialRequests === 2, 'IO rootMargin 600 no longer prefetches exactly one additional image on first paint');
    assertLab(intersectionObserverLead.root600.median.leadMs > 50, 'IO rootMargin 600 did not start meaningfully before visibility');
    assertLab(intersectionObserverLead.root0.median.leadMs < 20, 'IO rootMargin 0 started too early for an at-visibility trigger');
    assertLab(cls.unreserved.median.cls > 0, 'the unreserved image produced no CLS');
    assertLab(cls.reserved.median.cls === 0, 'the reserved image produced CLS');
    assertLab(failureModes.intersectionObserverMissing.passes, 'the no-IntersectionObserver fallback did not load every image');
    assertLab(failureModes.componentChunk404.errorBoundaryShown, 'the chunk 404 did not render the error boundary');
    assertLab(failureModes.componentChunk404.hasReloadAction, 'the chunk 404 error boundary lost its reload action');
    assertLab(failureModes.nextPage500.nextPageErrorShown, 'the next-page failure did not render the inline error');
    assertLab(failureModes.nextPage500.retryShown, 'the next-page failure did not render its retry action');
    assertLab(failureModes.nextPage500.manualRetryWorked, 'the next-page retry action did not issue another fetch');
    assertLab(failureModes.nextPage500.renderedRowsAfterFailure === 18, 'the next-page failure did not preserve the first 18 rows');
    assertLab(failureModes.nextPage500.automaticFailedNextPageAttempts === 1, 'the sentinel kept re-arming failed next-page fetches');

    const output = {
      methodology: {
        measuredAt: new Date().toISOString().slice(0, 10),
        labType: 'controlled local browser lab',
        browser: browserVersion,
        viewport: `${viewport.width}x${viewport.height}`,
        imageRepetitions,
        interactionRepetitions,
        timingLayoutRepetitions,
        fixtureDelayMs,
        imagePayload: await imagePayloadDescription(),
        byteMetric: 'PerformanceResourceTiming transferSize with encoded/decoded body fallback; includes browser-reported transfer overhead',
        caveat: 'Measures trigger behavior in one controlled browser environment; it is not field Core Web Vitals data.',
      },
      imageInitial,
      intersectionObserverLead,
      cls,
      lcpHero,
      component,
      data,
      artifactChecks,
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
