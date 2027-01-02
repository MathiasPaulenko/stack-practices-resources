// Capture the browser demo running against the real relay + fake upstream.
// Records a webm via playwright's video recorder; ffmpeg converts to mp4 after.
// Everything is a real execution — the page streams live tokens and the user
// click on "Stop generation" really aborts the fetch mid-stream.

import { chromium } from 'playwright-core';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

// The script lives in captures/ inside the resource directory.
const here = path.dirname(new URL(import.meta.url).pathname).replace(/^\/([A-Za-z]:)/, '$1');
const RESOURCE = path.resolve(here, '..');
const PYTHON = process.platform === 'win32'
  ? path.join(RESOURCE, '.venv', 'Scripts', 'python.exe')
  : path.join(RESOURCE, '.venv', 'bin', 'python');
const VIDEO_DIR = path.join(RESOURCE, 'captures', 'browser-video-raw');

const UPSTREAM_PORT = 8787;
const RELAY_PORT = 8788;
const DEMO_PORT = 8795;

function startServer(module, port, extraEnv = {}) {
  const proc = spawn(PYTHON, ['-m', 'uvicorn', `${module}:app`, '--port', String(port), '--log-level', 'warning'], {
    cwd: RESOURCE,
    env: { ...process.env, ...extraEnv },
    stdio: 'ignore',
  });
  return proc;
}

async function waitReady(url, timeout = 15000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    try {
      await fetch(url, { method: 'GET' }).catch(() => null);
      const res = await fetch(url, { method: 'GET' }).catch(() => null);
      if (res) return;
    } catch { /* retry */ }
    await new Promise(r => setTimeout(r, 300));
  }
  throw new Error(`${url} did not start`);
}

const procs = [];
try {
  fs.rmSync(VIDEO_DIR, { recursive: true, force: true });
  fs.mkdirSync(VIDEO_DIR, { recursive: true });

  procs.push(startServer('fake_upstream', UPSTREAM_PORT, {
    UPSTREAM_LOG: path.join(RESOURCE, 'results', 'demo-upstream-log.jsonl'),
    UPSTREAM_LONG_TOKEN_DELAY: '0.55',
  }));
  procs.push(startServer('server', RELAY_PORT, {
    OPENAI_BASE_URL: `http://127.0.0.1:${UPSTREAM_PORT}/v1`,
    OPENAI_API_KEY: 'fake',
  }));
  procs.push(startServer('demo_server', DEMO_PORT));

  await waitReady(`http://127.0.0.1:${UPSTREAM_PORT}/v1/responses`);
  await waitReady(`http://127.0.0.1:${RELAY_PORT}/chat/stream`);
  await waitReady(`http://127.0.0.1:${DEMO_PORT}/demo.html`);

  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({
    viewport: { width: 900, height: 560 },
    recordVideo: { dir: VIDEO_DIR, size: { width: 900, height: 560 } },
  });
  const page = await context.newPage();
  await page.goto(`http://127.0.0.1:${DEMO_PORT}/demo.html`);
  // let the stream visibly progress: tokens arrive ~0.55 s apart
  await page.waitForTimeout(4800);
  await page.click('#stop');
  // hold on the cancelled state so the viewer can read it
  await page.waitForTimeout(2600);
  await context.close();
  await browser.close();
  console.log('capture-ok', fs.readdirSync(VIDEO_DIR));
} finally {
  for (const proc of procs) proc.kill();
}
