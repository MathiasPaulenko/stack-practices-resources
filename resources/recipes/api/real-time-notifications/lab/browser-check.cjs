const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright-core');

const ROOT = path.resolve(__dirname, '..');
const RESULTS = path.join(ROOT, 'results');

function argValue(name, fallback) {
  const prefix = `--${name}=`;
  const found = process.argv.slice(2).find((arg) => arg.startsWith(prefix));
  return found ? found.slice(prefix.length) : fallback;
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

async function connectPage(context, port, target, consoleErrors) {
  const page = await context.newPage();
  page.on('console', (message) => {
    if (message.type() === 'error' && !message.location().url.endsWith('/favicon.ico')) {
      consoleErrors.push(message.text());
    }
  });
  page.on('pageerror', (error) => consoleErrors.push(error.message));
  await page.goto(`http://127.0.0.1:${port}/`);
  await page.fill('#target', target);
  await page.click('#connect');
  await page.waitForFunction(
    () => document.querySelector('#log').textContent.includes('client-connected'),
    null,
    { timeout: 5_000 },
  );
  return page;
}

async function launchBrowser() {
  const executablePath = process.env.CHROME_PATH;
  if (executablePath) return chromium.launch({ headless: true, executablePath });
  try {
    return await chromium.launch({ headless: true, channel: 'chrome' });
  } catch (error) {
    throw new Error(`Chrome is required for the browser check; set CHROME_PATH if it is not on the standard channel. ${error.message}`);
  }
}

async function main() {
  const aPort = Number(argValue('a-port', '18101'));
  const bPort = Number(argValue('b-port', '18102'));
  const backend = argValue('backend', 'node');
  const runId = new Date().toISOString().replace(/[-:T.Z]/g, '').slice(0, 14);
  const target = `room:browser-${runId}`;
  const consoleErrors = [];

  await Promise.all([waitHealth(aPort), waitHealth(bPort)]);
  const browser = await launchBrowser();
  const context = await browser.newContext();
  try {
    const first = await connectPage(context, aPort, target, consoleErrors);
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
    await first.close();

    const missed = await publish(bPort, target, 'published while the browser page was closed');
    const second = await connectPage(context, aPort, target, consoleErrors);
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
    await second.close();

    const report = {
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
    fs.mkdirSync(RESULTS, { recursive: true });
    const out = path.join(RESULTS, 'browser-replay.json');
    fs.writeFileSync(out, `${JSON.stringify(report, null, 2)}\n`);
    console.log(`PASS browser replay: ${missed.id} returned exactly once after reconnect; wrote ${out}`);
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error(error.stack || error.message);
  process.exitCode = 1;
});
