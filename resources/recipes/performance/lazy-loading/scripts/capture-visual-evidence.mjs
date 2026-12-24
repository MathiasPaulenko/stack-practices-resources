import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, rmSync } from 'node:fs';
import { readFile, stat, writeFile } from 'node:fs/promises';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const resultsDir = path.join(root, 'results');
const capturesDir = path.join(resultsDir, 'captures');
const reportPath = path.join(resultsDir, 'visual-evidence.json');
const clsViewport = { width: 960, height: 520 };
const ioViewport = { width: 1200, height: 700 };
const ioScrollDurationMs = 4800;
const ioImageDelayMs = 250;
const recordingWarmupMs = 700;
const clsTrimSeconds = '0.8';
const ioLeadInSeconds = 0.45;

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
  return 'application/octet-stream';
}

async function startServer() {
  const server = http.createServer(async (request, response) => {
    const url = new URL(request.url, 'http://127.0.0.1');
    const pathname = decodeURIComponent(url.pathname);

    let filePath;
    if (pathname.startsWith('/img/')) {
      filePath = path.join(root, 'images', path.basename(pathname));
    } else if (pathname === '/intersection-observer.js') {
      filePath = path.join(root, 'intersection-observer.js');
    } else {
      filePath = path.join(root, pathname === '/' ? 'fixtures/capture-cls-split.html' : pathname.slice(1));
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

function ffmpeg(args) {
  execFileSync('ffmpeg', args, { stdio: 'inherit' });
}

function round(value, digits = 1) {
  return Number(value.toFixed(digits));
}

function assertCapture(condition, message) {
  if (!condition) throw new Error(`capture verification failed: ${message}`);
}

function attachConsoleTracking(page, consoleErrors) {
  page.on('console', (message) => {
    if (message.type() === 'error' && !message.location().url.endsWith('/favicon.ico')) {
      consoleErrors.push(message.text());
    }
  });
  page.on('pageerror', (error) => consoleErrors.push(error.message));
}

async function newCapturePage(browser, dir, viewport) {
  mkdirSync(dir, { recursive: true });
  const context = await browser.newContext({
    viewport,
    recordVideo: { dir, size: viewport },
  });
  let page;
  try {
    page = await context.newPage();
  } catch (error) {
    await context.close().catch(() => {});
    if (/ffmpeg/i.test(error.message)) {
      throw new Error(`Playwright video capture requires its ffmpeg component. Run: node node_modules/playwright-core/cli.js install ffmpeg. ${error.message}`);
    }
    throw error;
  }
  const consoleErrors = [];
  attachConsoleTracking(page, consoleErrors);
  return { context, page, video: page.video(), consoleErrors };
}

async function waitForClsFrames(page) {
  await page.waitForFunction(() => {
    const frames = [...document.querySelectorAll('iframe')];
    return frames.length === 2 && frames.every((frame) => (
      frame.contentDocument && frame.contentDocument.querySelector('#below-image')
    ));
  }, null, { timeout: 5000 });
}

async function readClsGeometry(page) {
  return page.evaluate(() => [...document.querySelectorAll('iframe')].map((frame) => {
    const doc = frame.contentDocument;
    const image = doc.querySelector('img');
    const paragraph = doc.querySelector('#below-image');
    return {
      paragraphY: paragraph.getBoundingClientRect().top,
      imageHeight: image.getBoundingClientRect().height,
      complete: image.complete && image.naturalWidth > 0,
      layoutShifts: frame.contentWindow.__layoutShifts || [],
    };
  }));
}

function detectScrollStartSeconds(videoPath, workDir, cropX) {
  const width = 50;
  const height = 50;
  const frameBytes = width * height * 3;
  const rawPath = path.join(workDir, 'sync-frames.rgb');
  ffmpeg([
    '-y', '-v', 'error', '-i', videoPath,
    '-vf', `crop=${width}:${height}:${cropX}:0,fps=25,format=rgb24`,
    '-f', 'rawvideo', rawPath,
  ]);
  const frames = readFileSync(rawPath);
  const frameCount = Math.floor(frames.length / frameBytes);
  for (let frame = 0; frame < frameCount; frame += 1) {
    let magentaPixels = 0;
    const frameStart = frame * frameBytes;
    for (let offset = frameStart; offset < frameStart + frameBytes; offset += 3) {
      const red = frames[offset];
      const green = frames[offset + 1];
      const blue = frames[offset + 2];
      if (red > 170 && blue > 120 && green < 120) magentaPixels += 1;
    }
    if (magentaPixels > 8) return frame / 25;
  }
  throw new Error('capture verification failed: the scroll-start sync marker was not found in the video recording');
}

async function captureClsEvidence(browser, baseUrl, tempDir) {
  const dir = path.join(tempDir, 'cls');
  const { context, page, video, consoleErrors } = await newCapturePage(browser, dir, clsViewport);
  const posterSource = path.join(dir, 'poster-source.png');
  let result;

  try {
    await page.waitForTimeout(recordingWarmupMs);
    await page.goto(`${baseUrl}/fixtures/capture-cls-split.html`, { waitUntil: 'domcontentloaded' });
    await waitForClsFrames(page);
    const before = await readClsGeometry(page);
    assertCapture(before.every((frame) => !frame.complete), 'a CLS image had already loaded before the initial geometry measurement');
    assertCapture(before[0].imageHeight < 20, `the unreserved image initially reserved ${before[0].imageHeight}px`);
    assertCapture(before[1].imageHeight > 400, `the reserved image initially reserved only ${before[1].imageHeight}px`);
    await page.screenshot({ path: posterSource });

    await page.waitForFunction(() => [...document.querySelectorAll('iframe')].every((frame) => {
      const image = frame.contentDocument?.querySelector('img');
      return image && image.complete && image.naturalWidth > 0;
    }), null, { timeout: 5000 });
    await page.waitForTimeout(800);
    const after = await readClsGeometry(page);
    await page.waitForTimeout(250);

    const unreservedDelta = after[0].paragraphY - before[0].paragraphY;
    const reservedDelta = after[1].paragraphY - before[1].paragraphY;
    const unreservedCls = after[0].layoutShifts.reduce((sum, value) => sum + value, 0);
    const reservedCls = after[1].layoutShifts.reduce((sum, value) => sum + value, 0);

    assertCapture(unreservedDelta > 350, `the unreserved paragraph moved only ${unreservedDelta}px`);
    assertCapture(Math.abs(reservedDelta) < 1, `the reserved paragraph moved ${reservedDelta}px`);
    assertCapture(unreservedCls > 0, 'the unreserved fixture recorded no CLS');
    assertCapture(reservedCls === 0, `the reserved fixture recorded CLS ${reservedCls}`);
    assertCapture(consoleErrors.length === 0, `browser console errors: ${consoleErrors.join(' | ')}`);

    result = {
      measurements: {
        unreserved: {
          initialImageHeightPx: round(before[0].imageHeight),
          paragraphDeltaPx: round(unreservedDelta),
          cls: round(unreservedCls, 3),
        },
        reserved: {
          initialImageHeightPx: round(before[1].imageHeight),
          paragraphDeltaPx: round(reservedDelta),
          cls: round(reservedCls, 3),
        },
      },
    };
  } finally {
    await page.close().catch(() => {});
    await context.close().catch(() => {});
  }

  return { ...result, videoPath: await video.path(), posterSource };
}

async function captureIoEvidence(browser, baseUrl, tempDir) {
  const dir = path.join(tempDir, 'io-split');
  const { context, page, video, consoleErrors } = await newCapturePage(browser, dir, ioViewport);
  const posterSource = path.join(dir, 'poster-source.png');
  let result;

  try {
    await page.waitForTimeout(recordingWarmupMs);
    await page.goto(`${baseUrl}/fixtures/capture-io-split.html`, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => (
      window.__io && window.__io.left.firstVisible === null && window.__io.right.firstVisible === null
    ), null, { timeout: 5000 });
    await page.waitForTimeout(500);

    await page.evaluate((duration) => window.__scrollBoth(duration), ioScrollDurationMs);

    await page.waitForFunction(() => (
      window.__io.left.firstVisible !== null && window.__io.right.firstVisible !== null
    ), null, { timeout: ioScrollDurationMs + 2000 });
    await page.waitForTimeout(150);
    await page.screenshot({ path: posterSource });
    await page.waitForFunction(() => window.__captureScrollDone, null, { timeout: 2000 });
    await page.waitForFunction(() => (
      window.__io.left.targetLoaded !== null && window.__io.right.targetLoaded !== null
    ), null, { timeout: 3000 });
    await page.waitForTimeout(600);

    const measurement = await page.evaluate(() => {
      const resources = performance.getEntriesByType('resource');
      const read = (side) => {
        const targetResource = resources.find((entry) => (
          entry.name.includes('/img/photo-6.svg') && entry.name.includes(`col=${side}`)
        ));
        const state = window.__io[side];
        return {
          firstVisible: state.firstVisible,
          targetLoaded: state.targetLoaded,
          requestStart: targetResource?.startTime ?? null,
          stateAtFirstVisible: state.stateAtFirstVisible ?? null,
        };
      };
      return { left: read('left'), right: read('right') };
    });

    const summarize = (side) => ({
      requestLeadMs: round(measurement[side].firstVisible - measurement[side].requestStart),
      loadAfterVisibleMs: round(measurement[side].targetLoaded - measurement[side].firstVisible),
      targetCompleteAtFirstVisible: measurement[side].stateAtFirstVisible.complete,
    });
    const root0 = summarize('left');
    const root600 = summarize('right');

    assertCapture(measurement.left.requestStart !== null, 'the left target image resource timing was missing');
    assertCapture(measurement.right.requestStart !== null, 'the right target image resource timing was missing');
    assertCapture(measurement.left.stateAtFirstVisible, 'the left target state at first visibility was not recorded');
    assertCapture(measurement.right.stateAtFirstVisible, 'the right target state at first visibility was not recorded');
    assertCapture(root0.targetCompleteAtFirstVisible === false, 'the rootMargin 0 target was already complete when it became visible');
    assertCapture(root600.targetCompleteAtFirstVisible === true, 'the rootMargin 600 target was not complete when it became visible');
    assertCapture(root0.requestLeadMs < 30, `rootMargin 0 started ${root0.requestLeadMs}ms before visibility`);
    assertCapture(root0.loadAfterVisibleMs > 100, `rootMargin 0 loaded only ${root0.loadAfterVisibleMs}ms after visibility`);
    assertCapture(root600.requestLeadMs > 250, `rootMargin 600 started only ${root600.requestLeadMs}ms before visibility`);
    assertCapture(root600.loadAfterVisibleMs < 0, `rootMargin 600 loaded ${root600.loadAfterVisibleMs}ms after visibility`);
    assertCapture(consoleErrors.length === 0, `browser console errors: ${consoleErrors.join(' | ')}`);

    result = {
      measurements: { root0, root600 },
    };
  } finally {
    await page.close().catch(() => {});
    await context.close().catch(() => {});
  }

  const videoPath = await video.path();
  const scrollStartVideoSeconds = detectScrollStartSeconds(videoPath, dir, ioViewport.width - 50);
  return {
    ...result,
    trimSeconds: round(Math.max(0, scrollStartVideoSeconds - ioLeadInSeconds), 3),
    videoPath,
    posterSource,
  };
}

async function fileBytes(filePath) {
  return (await stat(filePath)).size;
}

async function convertSingleCapture(capture, basename, trimSeconds = clsTrimSeconds, preFilter = '') {
  const mp4 = path.join(capturesDir, `${basename}.mp4`);
  const poster = path.join(capturesDir, `${basename}-poster.webp`);
  ffmpeg([
    '-y', '-v', 'error', '-i', capture.videoPath,
    '-vf', `trim=start=${trimSeconds},setpts=PTS-STARTPTS,${preFilter}format=yuv420p`, '-c:v', 'libx264', '-preset', 'veryslow', '-crf', '30',
    '-movflags', '+faststart', mp4,
  ]);
  ffmpeg(['-y', '-v', 'error', '-i', capture.posterSource, '-quality', '82', poster]);

  return {
    video: `results/captures/${basename}.mp4`,
    poster: `results/captures/${basename}-poster.webp`,
    videoBytes: await fileBytes(mp4),
    posterBytes: await fileBytes(poster),
  };
}

async function main() {
  mkdirSync(capturesDir, { recursive: true });
  const tempDir = path.join(capturesDir, `.tmp-${process.pid}`);
  rmSync(tempDir, { recursive: true, force: true });

  const { server, port } = await startServer();
  const browser = await chromium.launch({ executablePath: findChrome(), headless: true });
  let report;

  try {
    const baseUrl = `http://127.0.0.1:${port}`;
    const cls = await captureClsEvidence(browser, baseUrl, tempDir);
    const io = await captureIoEvidence(browser, baseUrl, tempDir);

    report = {
      generatedAt: new Date().toISOString(),
      browser: browser.version(),
      methodology: {
        capture: `Playwright recordVideo in a local Chrome instance with a ${recordingWarmupMs}ms recording warm-up trimmed before composition; ffmpeg converts real browser recordings to MP4 and timed screenshots to WebP posters.`,
        cls: {
          viewport: clsViewport,
          imageServerDelayMs: 350,
          fixture: 'fixtures/capture-cls-split.html',
        },
        rootMarginScroll: {
          viewport: ioViewport,
          imageServerDelayMs: ioImageDelayMs,
          scrollDurationMs: ioScrollDurationMs,
          fixture: 'fixtures/capture-io-split.html',
          composition: 'One recording of a single page with two side-by-side scrollable columns in the same document. Each column has its own IntersectionObserver rooted at its scroll container (rootMargin 0px left, 600px right); rootMargin is not applied across frames, so the same-document scroll-root pattern is the faithful harness. One requestAnimationFrame loop scrolls both columns to identical positions, so the panels are synchronized by construction. Per-column image URLs carry distinct cache keys with the same server delay. The transient capture-only sync marker at scroll start is used solely to trim the recording lead-in. No frames or browser behavior are simulated.',
        },
      },
      artifacts: {
        clsReservation: {
          ...(await convertSingleCapture(cls, 'lazy-loading-cls-reservation')),
          measurements: cls.measurements,
        },
        rootMarginScroll: {
          ...(await convertSingleCapture(io, 'lazy-loading-rootmargin-scroll', io.trimSeconds, 'scale=1000:-2,')),
          measurements: io.measurements,
        },
      },
    };
  } finally {
    await browser.close().catch(() => {});
    await new Promise((resolve) => server.close(resolve));
    rmSync(tempDir, { recursive: true, force: true });
  }

  await writeFile(reportPath, `${JSON.stringify(report, null, 2)}\n`);
  console.log(`PASS visual evidence: wrote ${report.artifacts.rootMarginScroll.video} and ${report.artifacts.clsReservation.video}`);
  console.log(`wrote ${path.relative(root, reportPath)}`);
}

main().catch((error) => {
  console.error(error.stack || error.message);
  process.exitCode = 1;
});
