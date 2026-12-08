import { createServer } from 'node:http';
import { spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { mkdtemp, readFile, rm, writeFile, mkdir } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const resultsDir = path.join(root, 'results');
const controlledLatencyMs = 20;

const labels = {
  en: {
    title: 'Forty chunks are a request waterfall',
    mobileTitle: 'Forty chunks become requests',
    sub: `Local browser capture · ${controlledLatencyMs} ms controlled server latency · measured {date}`,
    one: '1 dynamic chunk',
    eight: '8 dynamic chunks',
    forty: '40 dynamic chunks',
    requests: 'requests',
    initial: 'initial/document',
    lazy: 'lazy chunk',
    note: 'Resource Timing · controlled latency lab, not a production time budget',
  },
  es: {
    title: 'Cuarenta chunks son una cascada de requests',
    mobileTitle: 'Cuarenta chunks se vuelven requests',
    sub: `Captura local de navegador · latencia controlada de ${controlledLatencyMs} ms · medido {date}`,
    one: '1 chunk dinámico',
    eight: '8 chunks dinámicos',
    forty: '40 chunks dinámicos',
    requests: 'requests',
    initial: 'inicial/documento',
    lazy: 'chunk lazy',
    note: 'Resource Timing · latencia de laboratorio; no es un budget de producción',
  },
};

function esc(value) {
  return String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
}

function text(x, y, value, options = {}) {
  const anchor = options.anchor ? ` text-anchor="${options.anchor}"` : '';
  const weight = options.weight ? ` font-weight="${options.weight}"` : '';
  return `<text x="${x}" y="${y}" font-family="Inter,Arial" font-size="${options.size || 11}" fill="${options.fill || '#334155'}"${anchor}${weight}>${esc(value)}</text>`;
}

function svg(width, height, aria, body) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(aria)}"><rect width="100%" height="100%" fill="#ffffff"/>${body}</svg>\n`;
}

function findChrome() {
  const candidates = [
    process.env.CHROME_PATH,
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    '/usr/bin/google-chrome',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  ].filter(Boolean);
  const found = candidates.find((candidate) => existsSync(candidate));
  if (!found) throw new Error('Chrome, Edge, or Chromium not found. Set CHROME_PATH to capture the waterfall.');
  return found;
}

async function listEntryFile(scenario) {
  const details = JSON.parse(await readFile(path.join(resultsDir, 'bundle-matrix-files.json'), 'utf8'));
  const row = details[`webpack/${scenario}`]?.find((file) => file.initial && file.file.includes('main.'));
  if (!row) throw new Error(`Missing webpack/${scenario}; run npm run build:matrix first`);
  return row.file;
}

function harnessHtml(entryFile) {
  return `<!doctype html><html><head><meta charset="utf-8"><title>waterfall harness</title></head><body><main id="app"></main><script src="/${entryFile}"></script><script>
window.addEventListener('load', () => {
  let count = -1;
  let stable = 0;
  const timer = setInterval(() => {
    const entries = performance.getEntriesByType('resource').map((entry) => ({
      name: entry.name,
      initiatorType: entry.initiatorType,
      startTime: entry.startTime,
      duration: entry.duration,
      responseEnd: entry.responseEnd,
      transferSize: entry.transferSize,
      encodedBodySize: entry.encodedBodySize,
      decodedBodySize: entry.decodedBodySize,
    }));
    if (entries.length === count) stable += 1;
    else { count = entries.length; stable = 0; }
    if (stable >= 4) {
      clearInterval(timer);
      const payload = {
        navigation: performance.getEntriesByType('navigation').map((entry) => ({
          name: entry.name,
          startTime: entry.startTime,
          duration: entry.duration,
          responseEnd: entry.responseEnd,
          transferSize: entry.transferSize,
          encodedBodySize: entry.encodedBodySize,
          decodedBodySize: entry.decodedBodySize,
        })),
        resources: entries,
        routeReady: document.querySelector('#app')?.textContent || '',
      };
      const pre = document.createElement('pre');
      pre.id = 'waterfall-data';
      pre.style.display = 'none';
      pre.textContent = JSON.stringify(payload);
      document.body.appendChild(pre);
      document.documentElement.dataset.waterfallReady = 'true';
    }
  }, 80);
});
</script></body></html>`;
}

async function captureScenario(serverState, scenario, chrome) {
  const entryFile = await listEntryFile(scenario);
  serverState.scenario = scenario;
  serverState.entryFile = entryFile;
  const port = serverState.server.address().port;
  const profile = await mkdtemp(path.join(os.tmpdir(), 'bundle-waterfall-chrome-'));
  const url = `http://127.0.0.1:${port}/reports?scenario=${scenario}`;
  const args = [
    '--headless=new', '--disable-gpu', '--no-first-run', '--disable-extensions',
    `--user-data-dir=${profile}`, '--disk-cache-size=1', '--virtual-time-budget=7000',
    '--dump-dom', url,
  ];
  const result = await new Promise((resolve, reject) => {
    const child = spawn(chrome, args, { stdio: ['ignore', 'pipe', 'pipe'] });
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (chunk) => { stdout += chunk; });
    child.stderr.on('data', (chunk) => { stderr += chunk; });
    child.on('error', reject);
    child.on('close', (code) => resolve({ code, stdout, stderr }));
  });
  await rm(profile, { recursive: true, force: true });
  if (result.code !== 0) throw new Error(`Chrome failed for ${scenario}: ${result.stderr.slice(-500)}`);
  const match = result.stdout.match(/<pre id="waterfall-data"[^>]*>([\s\S]*?)<\/pre>/);
  if (!match) throw new Error(`No waterfall payload captured for ${scenario}`);
  const payload = JSON.parse(match[1].replaceAll('&quot;', '"').replaceAll('&amp;', '&'));
  const entries = [
    ...payload.navigation.map((entry) => ({ ...entry, duration: entry.responseEnd - entry.startTime, kind: 'document' })),
    ...payload.resources.map((entry) => ({ ...entry, kind: entry.name.includes('main.') ? 'initial' : 'lazy' })),
  ].filter((entry) => entry.name.includes('/reports') || entry.name.includes('/assets/'));
  if (!entries.length) throw new Error(`Empty waterfall capture for ${scenario}`);
  return { scenario, entryFile, entries, routeReady: payload.routeReady };
}

async function startHarness() {
  const serverState = { scenario: null, entryFile: null, server: null };
  const server = createServer(async (req, res) => {
    const url = new URL(req.url, 'http://127.0.0.1');
    try {
      if (url.pathname === '/' || url.pathname === '/reports') {
        res.writeHead(200, { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' });
        res.end(harnessHtml(serverState.entryFile));
        return;
      }
      if (!url.pathname.startsWith('/assets/')) {
        res.writeHead(404); res.end('not found'); return;
      }
      const file = path.join(root, 'dist', 'matrix', 'webpack', serverState.scenario, url.pathname);
      const body = await readFile(file);
      await new Promise((resolve) => setTimeout(resolve, controlledLatencyMs));
      res.writeHead(200, { 'content-type': 'application/javascript', 'cache-control': 'no-store' });
      res.end(body);
    } catch (error) {
      res.writeHead(500); res.end(String(error));
    }
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  serverState.server = server;
  return serverState;
}

function fmtKiB(bytes, lang) {
  const formatted = (bytes / 1024).toFixed(1);
  return lang === 'es' ? formatted.replace('.', ',') : formatted;
}

function waterfallChart(data, lang, mobile) {
  const l = labels[lang];
  const width = mobile ? 430 : 980;
  const height = mobile ? 1010 : 560;
  const maxEnd = Math.max(...data.captures.flatMap((capture) => capture.entries.map((entry) => entry.startTime + entry.duration)));
  const panelWidth = mobile ? width - 44 : (width - 108) / 3;
  const panelHeight = mobile ? 240 : 370;
  let body = text(20, 30, mobile ? l.mobileTitle : l.title, { size: mobile ? 16 : 20, fill: '#0f172a', weight: 700 });
  body += text(20, 53, l.sub.replace('{date}', data.methodology.generatedAt.slice(0, 10)), { size: mobile ? 10 : 11 });
  body += `<rect x="20" y="68" width="16" height="9" rx="2" fill="#2563eb"/>${text(42, 76, l.initial, { size: 10 })}`;
  body += `<rect x="150" y="68" width="16" height="9" rx="2" fill="#f97316"/>${text(172, 76, l.lazy, { size: 10 })}`;

  data.captures.forEach((capture, index) => {
    const x0 = mobile ? 24 : 24 + index * (panelWidth + 30);
    const y0 = mobile ? 102 + index * 295 : 104;
    const bytes = capture.entries.reduce((sum, entry) => sum + (entry.encodedBodySize || entry.transferSize || 0), 0);
    const label = { 'split-1': l.one, 'split-8': l.eight, 'split-40': l.forty }[capture.scenario];
    body += text(x0, y0, `${label}: ${capture.entries.length} ${l.requests} · ${fmtKiB(bytes, lang)} KiB`, { size: mobile ? 12 : 13, fill: '#0f172a', weight: 700 });
    const chartY = y0 + 20;
    const chartH = panelHeight;
    const rowGap = capture.scenario === 'split-1' ? 34 : Math.max(4, Math.min(9, Math.floor(chartH / capture.entries.length)));
    const rowH = capture.scenario === 'split-1' ? 13 : Math.max(2, rowGap - 2);
    const scale = panelWidth / (maxEnd * 1.08);
    for (let tick = 0; tick <= Math.ceil(maxEnd / 40) * 40; tick += 40) {
      const x = x0 + tick * scale;
      body += `<line x1="${x}" y1="${chartY - 5}" x2="${x}" y2="${chartY + chartH}" stroke="#e2e8f0"/>`;
      body += text(x, chartY + chartH + 18, `${tick}`, { size: 9, anchor: 'middle', fill: '#64748b' });
    }
    capture.entries.slice().sort((a, b) => a.startTime - b.startTime).forEach((entry, rowIndex) => {
      const y = chartY + rowIndex * rowGap;
      if (y > chartY + chartH - 4) return;
      const x = x0 + entry.startTime * scale;
      const w = Math.max(2, entry.duration * scale);
      const color = entry.kind === 'lazy' ? '#f97316' : '#2563eb';
      body += `<rect x="${x}" y="${y}" width="${w}" height="${rowH}" rx="1.5" fill="${color}" opacity="${entry.kind === 'document' ? 0.75 : 0.92}"/>`;
    });
    body += text(x0 + panelWidth / 2, chartY + chartH + 36, 'ms', { size: 10, anchor: 'middle', fill: '#64748b' });
  });
  body += text(20, height - 15, l.note, { size: mobile ? 9 : 10, fill: '#64748b' });
  return svg(width, height, mobile ? l.mobileTitle : l.title, body);
}

async function main() {
  await mkdir(resultsDir, { recursive: true });
  const chrome = findChrome();
  const serverState = await startHarness();
  const captures = [];
  try {
    for (const scenario of ['split-1', 'split-8', 'split-40']) captures.push(await captureScenario(serverState, scenario, chrome));
  } finally {
    await new Promise((resolve) => serverState.server.close(resolve));
  }
  const payload = {
    methodology: {
      generatedAt: new Date().toISOString(),
      browser: path.basename(chrome),
      controlledLatencyMs,
      caveat: 'measured with Resource Timing in a fresh headless browser against a local server; absolute timings are laboratory values, request count and fan-out are the durable evidence',
    },
    captures,
  };
  await writeFile(path.join(resultsDir, 'chunk-waterfall.json'), `${JSON.stringify(payload, null, 2)}\n`);
  for (const lang of ['en', 'es']) {
    await writeFile(path.join(resultsDir, `bundle-chunk-waterfall${lang === 'es' ? '.es' : ''}.svg`), waterfallChart(payload, lang, false));
    await writeFile(path.join(resultsDir, `bundle-chunk-waterfall-mobile${lang === 'es' ? '.es' : ''}.svg`), waterfallChart(payload, lang, true));
  }
  process.stdout.write(`captured ${captures.map((capture) => `${capture.scenario}:${capture.entries.length}`).join(' and ')} requests\n`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
