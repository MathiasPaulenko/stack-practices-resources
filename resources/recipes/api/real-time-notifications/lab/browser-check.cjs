const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright-core');

const ROOT = path.resolve(__dirname, '..');
const RESULTS = path.join(ROOT, 'results');
const CAPTURES = path.join(RESULTS, 'captures');

function argValue(name, fallback) {
  const prefix = `--${name}=`;
  const found = process.argv.slice(2).find((arg) => arg.startsWith(prefix));
  return found ? found.slice(prefix.length) : fallback;
}

function hasFlag(name) {
  return process.argv.slice(2).includes(`--${name}`);
}

async function waitHealth(port, timeoutMs = 10_000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(`http://127.0.0.1:${port}/health`);
      if (response.ok) return;
    } catch {
      // The container is still starting.
    }
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error(`health check timed out on port ${port}`);
}

async function publish(port, target, text) {
  const response = await fetch(`http://127.0.0.1:${port}/notify`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ target, text, type: 'browser-check' }),
  });
  const body = await response.json();
  if (!response.ok) throw new Error(`publish failed: ${JSON.stringify(body)}`);
  return body;
}

function visibleNotificationCopies(logText, id) {
  return logText.split('\n').filter((line) => {
    try {
      const message = JSON.parse(line);
      return message.type === 'notification' && message.id === id;
    } catch {
      return false;
    }
  }).length;
}

async function connectPage(context, port, target, consoleErrors, captureVideo) {
  const page = await context.newPage();
  page.on('console', (message) => {
    if (message.type() === 'error' && !message.location().url.endsWith('/favicon.ico')) {
      consoleErrors.push(message.text());
    }
  });
  page.on('pageerror', (error) => consoleErrors.push(error.message));
  await page.goto(`http://127.0.0.1:${port}/`);
  if (captureVideo) {
    await page.addStyleTag({
      content: `
        body { margin: 1rem; max-width: none; font-size: 18px; }
        input, button { font-size: 18px; }
        #log { font-size: 16px; line-height: 1.35; overflow-wrap: anywhere; }
      `,
    });
  }
  await page.fill('#target', target);
  await page.click('#connect');
  await page.waitForFunction(
    () => document.querySelector('#log').textContent.includes('client-connected'),
    null,
    { timeout: 5_000 },
  );
  if (captureVideo) await page.waitForTimeout(900);
  return page;
}

async function launchBrowser(captureVideo) {
  const executablePath = process.env.CHROME_PATH;
  const options = { headless: true, slowMo: captureVideo ? 250 : 0 };
  if (executablePath) return chromium.launch({ ...options, executablePath });
  try {
    return await chromium.launch({ ...options, channel: 'chrome' });
  } catch (error) {
    throw new Error(`Chrome is required for the browser check; set CHROME_PATH if it is not on the standard channel. ${error.message}`);
  }
}

function ffmpeg(args) {
  execFileSync('ffmpeg', args, { stdio: 'inherit' });
}

async function main() {
  const aPort = Number(argValue('a-port', '18101'));
  const bPort = Number(argValue('b-port', '18102'));
  const backend = argValue('backend', 'node');
  const runId = new Date().toISOString().replace(/[-:T.Z]/g, '').slice(0, 14);
  const target = `room:browser-${runId}`;
  const consoleErrors = [];
  const captureVideo = hasFlag('video') || argValue('video', 'false') === 'true';
  const captureDir = path.join(CAPTURES, `browser-replay-${runId}`);
  const videos = [];
  let report;

  await Promise.all([waitHealth(aPort), waitHealth(bPort)]);
  if (captureVideo) fs.mkdirSync(captureDir, { recursive: true });
  const browser = await launchBrowser(captureVideo);
  const context = await browser.newContext(captureVideo ? {
    viewport: { width: 640, height: 760 },
    recordVideo: { dir: captureDir, size: { width: 640, height: 760 } },
  } : {});
  try {
    const first = await connectPage(context, aPort, target, consoleErrors, captureVideo);
    await first.click('#publish');
    await first.waitForFunction(
      () => document.querySelector('#log').textContent.includes('"type":"notification"'),
      null,
      { timeout: 5_000 },
    );
    const seedId = await first.evaluate(
      (key) => window.localStorage.getItem(key),
      `notifications:${target}:lastSeen`,
    );
    if (!seedId) throw new Error('browser did not store the seed cursor');
    const initialVisible = await first.evaluate(() => [...document.querySelector('#log').children].map((row) => row.textContent).join('\n'));
    const seedCopies = visibleNotificationCopies(initialVisible, seedId);
    if (seedCopies !== 1) throw new Error(`expected one visible copy of ${seedId}, got ${seedCopies}`);
    if (captureVideo) {
      await first.waitForTimeout(1_400);
      videos.push(first.video());
    }
    await first.close();

    const missed = await publish(bPort, target, 'published while the browser page was closed');
    const second = await connectPage(context, aPort, target, consoleErrors, captureVideo);
    await second.waitForFunction(
      (id) => document.querySelector('#log').textContent.includes(id),
      missed.id,
      { timeout: 5_000 },
    );
    const visible = await second.evaluate(() => [...document.querySelector('#log').children].map((row) => row.textContent).join('\n'));
    const copies = visibleNotificationCopies(visible, missed.id);
    if (copies !== 1) throw new Error(`expected one visible copy of ${missed.id}, got ${copies}`);
    const seedCopiesAfterReconnect = visibleNotificationCopies(visible, seedId);
    if (seedCopiesAfterReconnect !== 0) {
      throw new Error(`expected no replayed copy of cursor ${seedId}, got ${seedCopiesAfterReconnect}`);
    }
    if (consoleErrors.length) throw new Error(`browser console errors: ${consoleErrors.join(' | ')}`);
    if (captureVideo) {
      await second.waitForTimeout(2_400);
      await second.screenshot({ path: path.join(captureDir, 'browser-final.png') });
      videos.push(second.video());
    }
    await second.close();

    report = {
      generatedAt: new Date().toISOString(),
      backend,
      browser: browser.version(),
      scenario: 'browser page closes, sibling publishes, browser page reconnects with localStorage cursor',
      target,
      seedId,
      seedVisibleExactlyOnce: true,
      seedCopiesAfterReconnect,
      missedId: missed.id,
      replayedExactlyOnce: true,
      consoleErrors,
    };
  } finally {
    await context.close().catch(() => {});
    await browser.close();
  }

  fs.mkdirSync(RESULTS, { recursive: true });
  const out = path.join(RESULTS, 'browser-replay.json');
  if (captureVideo) {
    const videoPaths = [];
    for (const video of videos) videoPaths.push(await video.path());
    if (videoPaths.length !== 2) throw new Error(`expected two browser video segments, got ${videoPaths.length}`);

    fs.mkdirSync(CAPTURES, { recursive: true });
    const concatList = path.join(captureDir, 'concat.txt');
    fs.writeFileSync(concatList, videoPaths.map((file) => `file '${file.replace(/\\/g, '/')}'`).join('\n'));
    const mp4 = path.join(CAPTURES, 'notification-browser-replay.mp4');
    const poster = path.join(CAPTURES, 'notification-browser-replay-poster.webp');
    ffmpeg([
      '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', concatList,
      '-vf', 'format=yuv420p', '-c:v', 'libx264', '-preset', 'veryslow', '-crf', '27',
      '-movflags', '+faststart', mp4,
    ]);
    ffmpeg([
      '-y', '-v', 'error', '-i', path.join(captureDir, 'browser-final.png'),
      '-quality', '82', poster,
    ]);
    fs.rmSync(captureDir, { recursive: true, force: true });
    report.captureArtifacts = {
      video: 'results/captures/notification-browser-replay.mp4',
      poster: 'results/captures/notification-browser-replay-poster.webp',
      note: 'Two real Chrome page recordings concatenated; the write between them was published through the sibling instance while the first page was closed. Capture CSS enlarges the demo page text for legibility without changing client behavior.',
    };
  }
  fs.writeFileSync(out, `${JSON.stringify(report, null, 2)}\n`);
  console.log(`PASS browser replay: ${report.missedId} returned exactly once after reconnect; wrote ${out}`);
  if (captureVideo) console.log('wrote results/captures/notification-browser-replay.mp4 and notification-browser-replay-poster.webp');
}

main().catch((error) => {
  console.error(error.stack || error.message);
  process.exitCode = 1;
});
