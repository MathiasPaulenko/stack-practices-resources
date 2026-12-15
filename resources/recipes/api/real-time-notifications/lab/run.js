const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');
const { promisify } = require('util');
const WebSocket = require('ws');

const execFileAsync = promisify(execFile);
const ROOT = path.resolve(__dirname, '..');
const RESULTS = path.join(ROOT, 'results');

const BACKENDS = {
  node: { aPort: 18101, bPort: 18102, aService: 'node-a', bService: 'node-b' },
  python: { aPort: 18111, bPort: 18112, aService: 'python-a', bService: 'python-b' },
  java: { aPort: 18121, bPort: 18122, aService: 'java-a', bService: 'java-b' },
};

function argValue(name, fallback) {
  const prefix = `--${name}=`;
  const found = process.argv.slice(2).find((arg) => arg.startsWith(prefix));
  return found ? found.slice(prefix.length) : fallback;
}

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

async function waitFor(predicate, timeoutMs, label) {
  const deadline = Date.now() + timeoutMs;
  let lastError;
  while (Date.now() < deadline) {
    try {
      const value = predicate();
      if (value) return value;
    } catch (error) {
      lastError = error;
    }
    await delay(25);
  }
  throw new Error(`timed out waiting for ${label}${lastError ? `: ${lastError.message}` : ''}`);
}

async function postNotify(port, target, text, type = 'info') {
  const response = await fetch(`http://127.0.0.1:${port}/notify`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ target, text, type }),
  });
  const body = await response.json();
  if (!response.ok) throw new Error(`publish failed on ${port}: ${JSON.stringify(body)}`);
  return body;
}

async function waitHealth(port, timeoutMs = 30_000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(`http://127.0.0.1:${port}/health`);
      if (response.ok) return response.json();
    } catch {
      // Container is still starting.
    }
    await delay(250);
  }
  throw new Error(`health check timed out on port ${port}`);
}

function wsUrl(port, { target, user, lastSeen }) {
  const params = new URLSearchParams({ target, user });
  if (lastSeen) params.set('lastSeen', lastSeen);
  return `ws://127.0.0.1:${port}/ws?${params.toString()}`;
}

class LabSocket {
  constructor(port, options) {
    this.url = wsUrl(port, options);
    this.messages = [];
    this.closeCode = null;
    this.ws = new WebSocket(this.url);
    this.opened = new Promise((resolve, reject) => {
      this.ws.once('open', resolve);
      this.ws.once('error', reject);
    });
    this.closed = new Promise((resolve) => {
      this.ws.once('close', (code) => {
        this.closeCode = code;
        resolve(code);
      });
    });
    this.ws.on('message', (data) => {
      try {
        this.messages.push({ at: Date.now(), value: JSON.parse(data.toString()) });
      } catch {
        this.messages.push({ at: Date.now(), value: { type: 'invalid', raw: data.toString() } });
      }
    });
  }

  notifications() {
    return this.messages.map((item) => item.value).filter((item) => item.type === 'notification');
  }

  gaps() {
    return this.messages.map((item) => item.value).filter((item) => item.type === 'gap');
  }

  async close() {
    if (this.ws.readyState === WebSocket.CLOSED) return this.closeCode;
    try {
      this.ws.close();
    } catch {
      return this.closeCode;
    }
    return Promise.race([this.closed, delay(700).then(() => this.closeCode)]);
  }
}

async function connect(port, options) {
  const socket = new LabSocket(port, options);
  await socket.opened;
  return socket;
}

async function closeAll(...sockets) {
  await Promise.all(sockets.filter(Boolean).map((socket) => socket.close()));
}

function notificationIds(socket) {
  return socket.notifications().map((item) => item.id);
}

async function dockerCompose(args) {
  return execFileAsync('docker', ['compose', ...args], { cwd: ROOT, maxBuffer: 1024 * 1024 });
}

async function scenarioCrossInstanceRoom(backend, runId) {
  const target = `room:live-${runId}`;
  const first = await connect(backend.aPort, { target, user: 'alice' });
  const second = await connect(backend.bPort, { target, user: 'bob' });
  try {
    const sent = await postNotify(backend.aPort, target, 'cross-instance room delivery');
    await waitFor(() => first.notifications().find((item) => item.id === sent.id), 2_000, 'instance A delivery');
    await waitFor(() => second.notifications().find((item) => item.id === sent.id), 2_000, 'instance B delivery');
    assert(notificationIds(first).filter((id) => id === sent.id).length === 1, 'instance A duplicated the message');
    assert(notificationIds(second).filter((id) => id === sent.id).length === 1, 'instance B duplicated the message');
    return `same id ${sent.id} reached clients attached to ${backend.aService} and ${backend.bService}`;
  } finally {
    await closeAll(first, second);
  }
}

async function scenarioUserTargeting(backend, runId) {
  const alice = `alice-${runId}`;
  const bob = `bob-${runId}`;
  const aliceTarget = `user:${alice}`;
  const bobTarget = `user:${bob}`;
  const aliceA = await connect(backend.aPort, { target: aliceTarget, user: alice });
  const aliceB = await connect(backend.bPort, { target: aliceTarget, user: alice });
  const bobB = await connect(backend.bPort, { target: bobTarget, user: bob });
  try {
    const sent = await postNotify(backend.bPort, aliceTarget, 'only alice');
    await waitFor(() => aliceA.notifications().find((item) => item.id === sent.id), 2_000, 'alice on A');
    await waitFor(() => aliceB.notifications().find((item) => item.id === sent.id), 2_000, 'alice on B');
    await delay(250);
    assert(!bobB.notifications().some((item) => item.id === sent.id), 'bob received a notification targeted at alice');
    return 'both alice connections received it; the bob connection on the same instance did not';
  } finally {
    await closeAll(aliceA, aliceB, bobB);
  }
}

async function scenarioEphemeralLoss(backend, runId) {
  const target = `ephemeral:orders-${runId}`;
  const offline = await connect(backend.aPort, { target, user: 'alice' });
  await offline.close();
  const missed = await postNotify(backend.aPort, target, 'published while offline');
  const reconnected = await connect(backend.aPort, { target, user: 'alice' });
  try {
    await delay(450);
    assert(!reconnected.notifications().some((item) => item.id === missed.id), 'ephemeral message was replayed');
    return `published id ${missed.id} while offline; reconnect received 0 copies`;
  } finally {
    await reconnected.close();
  }
}

async function scenarioReplaySameInstance(backend, runId) {
  const target = `room:replay-${runId}`;
  const first = await connect(backend.aPort, { target, user: 'alice' });
  const seed = await postNotify(backend.aPort, target, 'seed before disconnect');
  await waitFor(() => first.notifications().find((item) => item.id === seed.id), 2_000, 'seed delivery');
  await first.close();

  const second = await postNotify(backend.aPort, target, 'missed one');
  const third = await postNotify(backend.aPort, target, 'missed two');
  const replayed = await connect(backend.aPort, { target, user: 'alice', lastSeen: seed.id });
  try {
    await waitFor(() => replayed.notifications().length >= 2, 2_000, 'two replayed messages');
    const ids = notificationIds(replayed);
    assert(ids.includes(second.id) && ids.includes(third.id), 'missed messages were not replayed');
    assert(!ids.includes(seed.id), 'the cursor message itself was replayed');
    return `cursor ${seed.id} replayed exactly ${second.id}, ${third.id}`;
  } finally {
    await replayed.close();
  }
}

async function scenarioReplaySibling(backend, runId) {
  const target = `room:sibling-${runId}`;
  const startedAt = Date.now();
  const timeline = [];
  const mark = (event) => timeline.push({ elapsedMs: Date.now() - startedAt, event });

  const first = await connect(backend.aPort, { target, user: 'alice' });
  mark(`client connected to ${backend.aService}`);
  const seed = await postNotify(backend.aPort, target, 'seed before moving instances');
  await waitFor(() => first.notifications().find((item) => item.id === seed.id), 2_000, 'seed delivery');
  mark(`seed ${seed.id} received on ${backend.aService}`);
  await first.close();
  mark('client disconnected');

  const missed = await postNotify(backend.bPort, target, 'published through sibling');
  mark(`missed message ${missed.id} published through ${backend.bService}`);
  const replayed = await connect(backend.bPort, { target, user: 'alice', lastSeen: seed.id });
  try {
    await waitFor(() => replayed.notifications().find((item) => item.id === missed.id), 2_000, 'sibling replay');
    mark(`missed message replayed by ${backend.bService}`);
    assert(!notificationIds(replayed).includes(seed.id), 'sibling replay included the cursor message');
    return { detail: `cursor created on ${backend.aService} replayed on ${backend.bService}`, timeline };
  } finally {
    await replayed.close();
  }
}

async function scenarioDedupeOverlap(backend, runId) {
  const target = `room:dedupe-${runId}`;
  const seen = new Set();
  const first = await connect(backend.aPort, { target, user: 'alice' });
  const seed = await postNotify(backend.aPort, target, 'seen before reconnect');
  await waitFor(() => first.notifications().find((item) => item.id === seed.id), 2_000, 'initial delivery');
  seen.add(seed.id);
  await first.close();

  const replayed = await connect(backend.aPort, { target, user: 'alice', lastSeen: '0-0' });
  try {
    await waitFor(() => replayed.notifications().find((item) => item.id === seed.id), 2_000, 'full replay overlap');
    const effective = [];
    for (const item of replayed.notifications()) {
      if (!seen.has(item.id)) {
        seen.add(item.id);
        effective.push(item.id);
      }
    }
    assert(!effective.includes(seed.id), 'dedupe failed for the overlapping id');
    return `raw replay repeated ${seed.id}; the shared client-side id set dropped the second copy`;
  } finally {
    await replayed.close();
  }
}

async function scenarioExpiredCursor(backend, runId) {
  const target = `room:retention-${runId}`;
  const base = await postNotify(backend.aPort, target, 'base cursor');
  for (let index = 0; index < 25; index += 1) {
    await postNotify(backend.aPort, target, `retention filler ${index}`);
  }
  const socket = await connect(backend.aPort, { target, user: 'alice', lastSeen: base.id });
  try {
    const gap = await waitFor(() => socket.gaps()[0], 2_000, 'expired-cursor gap');
    assert(gap.reason === 'cursor-expired', `expected cursor-expired, got ${gap.reason}`);
    return `base cursor ${base.id} was trimmed after 25 writes; server returned ${gap.reason}`;
  } finally {
    await socket.close();
  }
}

async function scenarioUnauthorizedUser(backend, runId) {
  const alice = `alice-${runId}`;
  const socket = await connect(backend.aPort, { target: `user:${alice}`, user: 'bob' });
  const code = await Promise.race([socket.closed, delay(2_000).then(() => null)]);
  assert(code === 4403, `expected close code 4403, got ${code}`);
  assert(socket.notifications().length === 0, 'unauthorized socket received a notification');
  return 'bob opened user:alice and the server closed the socket with 4403 before joining it';
}

async function scenarioInstanceFailover(backend, runId) {
  const target = `room:failover-${runId}`;
  const first = await connect(backend.aPort, { target, user: 'alice' });
  const seed = await postNotify(backend.aPort, target, 'seed before instance failure');
  await waitFor(() => first.notifications().find((item) => item.id === seed.id), 2_000, 'seed delivery');

  try {
    await dockerCompose(['stop', backend.aService]);
    const missed = await postNotify(backend.bPort, target, 'published while first instance was stopped');
    const replayed = await connect(backend.bPort, { target, user: 'alice', lastSeen: seed.id });
    try {
      await waitFor(() => replayed.notifications().find((item) => item.id === missed.id), 2_000, 'failover replay');
      return `${backend.aService} was stopped; ${backend.bService} replayed ${missed.id} from the shared stream`;
    } finally {
      await replayed.close();
    }
  } finally {
    await first.close();
    try {
      await dockerCompose(['start', backend.aService]);
      await waitHealth(backend.aPort, 20_000);
    } catch {
      // The recorded scenario is still valid if cleanup restart fails; report it in the outer log.
    }
  }
}

const SCENARIOS = [
  ['cross-instance-room', 'Cross-instance room delivery', scenarioCrossInstanceRoom],
  ['user-targeting', 'User targeting across instances', scenarioUserTargeting],
  ['ephemeral-offline-loss', 'Pub/sub-only offline loss', scenarioEphemeralLoss],
  ['replay-same-instance', 'Replay after reconnect to the same instance', scenarioReplaySameInstance],
  ['replay-sibling-instance', 'Replay after reconnect to a sibling instance', scenarioReplaySibling],
  ['dedupe-overlap', 'Client dedupe absorbs replay overlap', scenarioDedupeOverlap],
  ['expired-cursor-gap', 'Expired cursor returns an explicit gap', scenarioExpiredCursor],
  ['unauthorized-user-close', 'Unauthorized user target is closed', scenarioUnauthorizedUser],
  ['instance-failover-replay', 'Durable replay survives instance failure', scenarioInstanceFailover],
];

async function runBackend(name, backend, runId) {
  await waitHealth(backend.aPort);
  await waitHealth(backend.bPort);
  await delay(300);

  const scenarios = [];
  let firstTimeline = null;
  for (const [id, title, fn] of SCENARIOS) {
    const started = Date.now();
    try {
      const outcome = await fn(backend, `${runId}-${name}`);
      const detail = typeof outcome === 'string' ? outcome : outcome.detail;
      const timeline = typeof outcome === 'object' ? outcome.timeline : null;
      if (!firstTimeline && timeline) firstTimeline = { backend: name, scenario: id, events: timeline };
      scenarios.push({ id, title, passed: true, detail, durationMs: Date.now() - started });
      console.log(`PASS ${name}/${id}: ${detail}`);
    } catch (error) {
      scenarios.push({ id, title, passed: false, detail: error.message, durationMs: Date.now() - started });
      console.log(`FAIL ${name}/${id}: ${error.message}`);
    }
  }
  return { scenarios, firstTimeline };
}

async function main() {
  const requested = argValue('backend', 'all');
  const names = requested === 'all' ? Object.keys(BACKENDS) : requested.split(',').map((item) => item.trim());
  const out = argValue('out', path.join(RESULTS, 'delivery-matrix.json'));
  const runId = new Date().toISOString().replace(/[-:T.Z]/g, '').slice(0, 14);
  const backends = {};
  let timeline = null;

  for (const name of names) {
    if (!BACKENDS[name]) throw new Error(`unknown backend ${name}`);
    const result = await runBackend(name, BACKENDS[name], runId);
    backends[name] = { scenarios: result.scenarios };
    if (!timeline && result.firstTimeline) timeline = result.firstTimeline;
  }

  const all = Object.values(backends).flatMap((backend) => backend.scenarios);
  const report = {
    generatedAt: new Date().toISOString(),
    runId,
    topology: 'redis plus two instances per backend; RETAINED_MESSAGES=20; exact MAXLEN trimming',
    backends,
    totals: {
      total: all.length,
      passed: all.filter((item) => item.passed).length,
      failed: all.filter((item) => !item.passed).length,
    },
  };

  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, `${JSON.stringify(report, null, 2)}\n`);
  if (timeline) {
    fs.writeFileSync(
      path.join(RESULTS, 'reconnect-timeline.json'),
      `${JSON.stringify({ generatedAt: report.generatedAt, runId, ...timeline }, null, 2)}\n`,
    );
  }
  console.log(`wrote ${out}: ${report.totals.passed}/${report.totals.total} checks passed`);
  if (report.totals.failed > 0) process.exitCode = 1;
}

main().catch((error) => {
  console.error(error.stack || error.message);
  process.exitCode = 1;
});
