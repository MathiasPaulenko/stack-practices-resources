import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { io } from "socket.io-client";

const execFileAsync = promisify(execFile);
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const RESULTS = path.join(ROOT, "results");
const RECEIPTS = path.join(RESULTS, "receipts");

fs.mkdirSync(RECEIPTS, { recursive: true });

const CONFIGS = {
  memoryOff: {
    label: "in-memory / recovery off",
    short: "memory off",
    ports: { a: 19001 },
    clustered: false,
    nodeServiceA: "memory-off"
  },
  memoryOn: {
    label: "in-memory / recovery on",
    short: "memory on",
    ports: { a: 19002 },
    clustered: false,
    nodeServiceA: "memory-on"
  },
  pubsub: {
    label: "Redis Pub/Sub / recovery on",
    short: "redis pub/sub",
    ports: { a: 19011, b: 19012 },
    clustered: true,
    nodeServiceA: "pubsub-a",
    redisService: "redis-pubsub"
  },
  streams: {
    label: "Redis Streams / recovery on",
    short: "redis streams",
    ports: { a: 19021, b: 19022 },
    clustered: true,
    nodeServiceA: "streams-a",
    redisService: "redis-streams"
  }
};

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function waitFor(predicate, timeoutMs, label) {
  const deadline = Date.now() + timeoutMs;
  let lastError;
  while (Date.now() < deadline) {
    try {
      const value = await predicate();
      if (value) return value;
    } catch (error) {
      lastError = error;
    }
    await delay(30);
  }
  throw new Error(`timed out waiting for ${label}${lastError ? `: ${lastError.message}` : ""}`);
}

async function waitForOptional(predicate, timeoutMs) {
  try {
    return await waitFor(predicate, timeoutMs, "optional condition");
  } catch {
    return null;
  }
}

async function docker(args) {
  return execFileAsync("docker", args, { cwd: ROOT, maxBuffer: 1024 * 1024 });
}

async function dockerCompose(args) {
  return docker(["compose", ...args]);
}

async function postJson(port, endpoint, body) {
  const response = await fetch(`http://127.0.0.1:${port}${endpoint}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body)
  });
  const text = await response.text();
  let parsed;
  try {
    parsed = JSON.parse(text);
  } catch {
    parsed = { raw: text };
  }
  if (!response.ok) throw new Error(`${endpoint} on ${port} failed: ${response.status} ${text}`);
  return parsed;
}

async function getJson(port, endpoint) {
  const response = await fetch(`http://127.0.0.1:${port}${endpoint}`);
  if (!response.ok) throw new Error(`${endpoint} on ${port} failed: ${response.status}`);
  return response.json();
}

async function waitHealth(port) {
  await waitFor(async () => {
    try {
      const health = await getJson(port, "/health");
      return health.ok === true;
    } catch {
      return false;
    }
  }, 30_000, `health on ${port}`);
}

class TestClient {
  constructor(url, options = {}) {
    this.url = url;
    this.connects = [];
    this.disconnects = [];
    this.serverInfos = [];
    this.roomMessages = [];
    this.raceMessages = [];
    this.connectErrors = [];

    this.socket = io(url, {
      auth: options.auth || {},
      forceNew: true,
      reconnection: options.reconnection ?? true,
      reconnectionDelay: options.reconnectionDelay ?? 150,
      reconnectionDelayMax: options.reconnectionDelayMax ?? 400,
      randomizationFactor: 0,
      timeout: 5000,
      transports: options.transports || ["websocket"],
      retries: options.retries,
      ackTimeout: options.ackTimeout,
      query: options.query
    });

    this.socket.on("connect", () => {
      this.connects.push({
        id: this.socket.id,
        recovered: this.socket.recovered === true,
        transport: this.socket.io.engine?.transport?.name
      });
    });
    this.socket.on("server-info", (info) => this.serverInfos.push(info));
    this.socket.on("room-message", (message) => this.roomMessages.push(message));
    this.socket.on("race-message", (message) => this.raceMessages.push(message));
    this.socket.on("disconnect", (reason) => this.disconnects.push({ reason }));
    this.socket.on("connect_error", (error) => this.connectErrors.push(error.message));
  }

  async open() {
    if (!this.socket.connected) this.socket.connect();
    await waitFor(() => this.connects.length > 0, 5_000, `connect to ${this.url}`);
    return this;
  }

  async close() {
    this.socket.disconnect();
    await delay(120);
  }
}

async function joinRoom(client, room) {
  const ack = await client.socket.emitWithAck("join-room", { room });
  if (!ack?.ok) throw new Error(`join-room failed for ${room}: ${JSON.stringify(ack)}`);
  return ack;
}

async function forceDisconnect(client) {
  const before = client.disconnects.length;
  client.socket.io.engine.close();
  await waitFor(() => client.disconnects.length > before, 2_000, "forced disconnect");
}

async function waitNextConnect(client, timeoutMs = 5_000) {
  const before = client.connects.length;
  const connect = await waitFor(() => client.connects.length > before, timeoutMs, "next socket connect");
  return client.connects[client.connects.length - 1];
}

function writeJson(file, value) {
  fs.writeFileSync(path.join(RESULTS, file), `${JSON.stringify(value, null, 2)}\n`, "utf8");
}

function writeReceipt(file, lines) {
  fs.writeFileSync(path.join(RECEIPTS, file), `${lines.join("\n")}\n`, "utf8");
}

async function measureReconnectState(configKey, config) {
  const room = `state-room-${configKey}`;
  const client = await new TestClient(`http://127.0.0.1:${config.ports.a}`, {
    auth: { client: `state-${configKey}` },
    reconnectionDelay: 150,
    reconnectionDelayMax: 300
  }).open();

  try {
    await joinRoom(client, room);
    const first = client.connects[client.connects.length - 1];
    await forceDisconnect(client);
    const second = await waitNextConnect(client);

    const probeId = `state-probe-${configKey}`;
    await postJson(config.ports.a, "/lab/emit", { room, data: { id: probeId, text: "post-reconnect room probe" } });
    const roomDelivery = await waitForOptional(() => client.roomMessages.some((message) => message.id === probeId), 900);

    const restored = second.recovered === true && second.id === first.id && Boolean(roomDelivery);
    return {
      status: restored ? "restored" : "new session",
      recovered: second.recovered === true,
      sameSocketId: second.id === first.id,
      roomDeliveryAfterReconnect: Boolean(roomDelivery),
      detail: `recovered=${second.recovered === true}, sameId=${second.id === first.id}, roomProbe=${Boolean(roomDelivery)}`
    };
  } finally {
    await client.close();
  }
}

async function measureMissedRoomEvent(configKey, config) {
  const room = `missed-room-${configKey}`;
  const missedId = `missed-${configKey}`;
  const client = await new TestClient(`http://127.0.0.1:${config.ports.a}`, {
    auth: { client: `missed-${configKey}` },
    reconnectionDelay: 650,
    reconnectionDelayMax: 800
  }).open();

  try {
    await joinRoom(client, room);
    await forceDisconnect(client);
    await postJson(config.ports.a, "/lab/emit", { room, data: { id: missedId, text: "published while disconnected" } });
    await waitNextConnect(client);
    const replayed = await waitForOptional(() => client.roomMessages.some((message) => message.id === missedId), 1_200);

    return {
      status: replayed ? "replayed" : "lost",
      replayed: Boolean(replayed),
      detail: replayed ? "missed packet arrived after reconnect" : "no copy after reconnect"
    };
  } finally {
    await client.close();
  }
}

async function measureManualDisconnect(configKey, config) {
  const room = `manual-room-${configKey}`;
  const missedId = `manual-missed-${configKey}`;
  const client = await new TestClient(`http://127.0.0.1:${config.ports.a}`, {
    auth: { client: `manual-${configKey}` },
    reconnection: false
  }).open();

  try {
    await joinRoom(client, room);
    const first = client.connects[client.connects.length - 1];
    const beforeDisconnects = client.disconnects.length;
    client.socket.disconnect();
    await waitFor(() => client.disconnects.length > beforeDisconnects, 2_000, "manual disconnect");
    await postJson(config.ports.a, "/lab/emit", { room, data: { id: missedId, text: "after manual disconnect" } });

    const beforeConnects = client.connects.length;
    client.socket.connect();
    await waitFor(() => client.connects.length > beforeConnects, 5_000, "manual reconnect");
    const second = client.connects[client.connects.length - 1];
    const replayed = await waitForOptional(() => client.roomMessages.some((message) => message.id === missedId), 800);
    const recovered = second.recovered === true;

    return {
      status: recovered ? "restored" : "new session",
      recovered,
      sameSocketId: second.id === first.id,
      replayed: Boolean(replayed),
      detail: `recovered=${recovered}, sameId=${second.id === first.id}, replayed=${Boolean(replayed)}`
    };
  } finally {
    await client.close();
  }
}

async function measureExpiredRecovery(configKey, config) {
  const room = `expired-room-${configKey}`;
  const missedId = `expired-missed-${configKey}`;
  const client = await new TestClient(`http://127.0.0.1:${config.ports.a}`, {
    auth: { client: `expired-${configKey}` },
    reconnectionDelay: 3_300,
    reconnectionDelayMax: 3_600
  }).open();

  try {
    await joinRoom(client, room);
    await forceDisconnect(client);
    await postJson(config.ports.a, "/lab/emit", { room, data: { id: missedId, text: "after recovery expiry" } });
    const second = await waitNextConnect(client, 7_000);
    const replayed = await waitForOptional(() => client.roomMessages.some((message) => message.id === missedId), 800);
    const recovered = second.recovered === true;

    return {
      status: recovered ? "restored" : "expired",
      recovered,
      replayed: Boolean(replayed),
      detail: `recovered=${recovered}, replayed=${Boolean(replayed)} after maxDisconnectionDuration`
    };
  } finally {
    await client.close();
  }
}

async function measureNoPriorOffset(configKey, config) {
  const client = await new TestClient(`http://127.0.0.1:${config.ports.a}`, {
    auth: { client: `offset-${configKey}`, suppressWelcome: "true" },
    reconnectionDelay: 150,
    reconnectionDelayMax: 300
  }).open();

  try {
    const first = client.connects[client.connects.length - 1];
    await forceDisconnect(client);
    const second = await waitNextConnect(client);
    const recovered = second.recovered === true;

    return {
      status: recovered ? "restored" : "not recovered",
      recovered,
      sameSocketId: second.id === first.id,
      detail: `recovered=${recovered} without a pre-disconnect server event`
    };
  } finally {
    await client.close();
  }
}

async function measureCrossInstanceFanout(configKey, config) {
  if (!config.clustered) {
    return { status: "n/a", detail: "single-node configuration" };
  }

  const room = `fanout-room-${configKey}`;
  const eventId = `fanout-${configKey}`;
  const client = await new TestClient(`http://127.0.0.1:${config.ports.b}`, {
    auth: { client: `fanout-${configKey}` },
    reconnection: false
  }).open();

  try {
    await joinRoom(client, room);
    await postJson(config.ports.a, "/lab/emit", { room, data: { id: eventId, text: "cross-instance fanout" } });
    const delivered = await waitForOptional(() => client.roomMessages.some((message) => message.id === eventId), 1_200);
    return {
      status: delivered ? "delivered" : "lost",
      delivered: Boolean(delivered),
      detail: delivered ? "publish on A reached client on B" : "client on B received no copy"
    };
  } finally {
    await client.close();
  }
}

async function measureCrossNodeRecovery(configKey, config) {
  if (!config.clustered) {
    return { status: "n/a", detail: "single-node configuration" };
  }

  const room = `crossnode-room-${configKey}`;
  const missedId = `crossnode-missed-${configKey}`;
  const probeId = `crossnode-probe-${configKey}`;
  const client = await new TestClient(`http://127.0.0.1:${config.ports.a}`, {
    auth: { client: `crossnode-${configKey}` },
    reconnection: false
  }).open();

  try {
    await joinRoom(client, room);
    const first = client.connects[client.connects.length - 1];
    const connectCount = client.connects.length;
    await forceDisconnect(client);

    await postJson(config.ports.a, "/lab/emit", { room, data: { id: missedId, text: "published before cross-node reconnect" } });
    client.socket.io.uri = `http://127.0.0.1:${config.ports.b}`;
    client.socket.connect();
    await waitFor(() => client.connects.length > connectCount, 5_000, "cross-node reconnect");
    const second = client.connects[client.connects.length - 1];

    const replayedMissed = Boolean(await waitForOptional(() => client.roomMessages.some((message) => message.id === missedId), 1_200));
    await postJson(config.ports.b, "/lab/emit", { room, data: { id: probeId, text: "post-cross-node room probe" } });
    const roomDelivery = await waitForOptional(() => client.roomMessages.some((message) => message.id === probeId), 1_200);

    const recovered = second.recovered === true;
    const sameSocketId = second.id === first.id;
    const restored = recovered && sameSocketId && replayedMissed && Boolean(roomDelivery);
    return {
      status: restored ? "restored" : "new session",
      recovered,
      sameSocketId,
      replayedMissed,
      roomDeliveryAfterReconnect: Boolean(roomDelivery),
      detail: `recovered=${recovered}, sameId=${sameSocketId}, missedReplay=${replayedMissed}, roomProbe=${Boolean(roomDelivery)}`
    };
  } finally {
    await client.close();
  }
}

async function measureServerRestart(configKey, config) {
  const room = `restart-room-${configKey}`;
  const missedId = `restart-missed-${configKey}`;
  const probeId = `restart-probe-${configKey}`;
  const client = await new TestClient(`http://127.0.0.1:${config.ports.a}`, {
    auth: { client: `restart-${configKey}` },
    reconnectionDelay: 500,
    reconnectionDelayMax: 900
  }).open();

  try {
    await joinRoom(client, room);
    const first = client.connects[client.connects.length - 1];
    const connectCountBeforeStop = client.connects.length;
    const disconnectCountBeforeStop = client.disconnects.length;

    const stopStartedAt = Date.now();
    await dockerCompose(["stop", "-t", "1", config.nodeServiceA]);
    await waitFor(() => client.disconnects.length > disconnectCountBeforeStop, 6_000, "server-stop disconnect");

    if (config.clustered) {
      await postJson(config.ports.b, "/lab/emit", { room, data: { id: missedId, text: "published while node A was stopped" } });
    }

    await dockerCompose(["start", config.nodeServiceA]);
    await waitHealth(config.ports.a);
    const restartDownMs = Date.now() - stopStartedAt;
    await waitFor(() => client.connects.length > connectCountBeforeStop, 10_000, "post-restart reconnect");
    const second = client.connects[client.connects.length - 1];

    const replayedMissed = config.clustered
      ? Boolean(await waitForOptional(() => client.roomMessages.some((message) => message.id === missedId), 1_200))
      : null;
    await postJson(config.ports.a, "/lab/emit", { room, data: { id: probeId, text: "post-restart room probe" } });
    const roomDelivery = await waitForOptional(() => client.roomMessages.some((message) => message.id === probeId), 1_200);

    const recovered = second.recovered === true;
    const sameSocketId = second.id === first.id;
    const replayRequirement = config.clustered ? replayedMissed === true : true;
    const restored = recovered && sameSocketId && Boolean(roomDelivery) && replayRequirement;

    const expiredBeforeReconnect = restartDownMs > 3_000;
    return {
      status: restored ? "restored" : expiredBeforeReconnect ? "expired" : "new session",
      recovered,
      sameSocketId,
      replayedMissed,
      roomDeliveryAfterRestart: Boolean(roomDelivery),
      restartDownMs,
      expiredBeforeReconnect,
      detail: `recovered=${recovered}, sameId=${sameSocketId}, missedReplay=${replayedMissed}, roomProbe=${Boolean(roomDelivery)}, downMs=${restartDownMs}`
    };
  } finally {
    await client.close();
    await dockerCompose(["start", config.nodeServiceA]);
    await waitHealth(config.ports.a);
  }
}

async function waitRedisReady(service) {
  await waitFor(async () => {
    try {
      const result = await dockerCompose(["exec", "-T", service, "redis-cli", "ping"]);
      return result.stdout.includes("PONG");
    } catch {
      return false;
    }
  }, 15_000, `${service} PONG`);
}

async function measureRedisOutage(configKey, config, trials = 5) {
  if (!config.clustered) return { status: "n/a", detail: "single-node configuration" };

  const client = await new TestClient(`http://127.0.0.1:${config.ports.b}`, {
    auth: { client: `outage-${configKey}` },
    reconnection: false
  }).open();
  const details = [];

  try {
    for (let trial = 1; trial <= trials; trial += 1) {
      const room = `outage-${configKey}-${trial}`;
      const eventId = `outage-${configKey}-${trial}`;
      await joinRoom(client, room);
      await dockerCompose(["stop", config.redisService]);
      await delay(600);

      let emitError = null;
      try {
        await postJson(config.ports.a, "/lab/emit", { room, data: { id: eventId, text: `redis outage trial ${trial}` } });
      } catch (error) {
        emitError = error.message;
      }

      await dockerCompose(["start", config.redisService]);
      await waitRedisReady(config.redisService);
      const delivered = await waitForOptional(() => client.roomMessages.some((message) => message.id === eventId), 1_800);
      details.push({ trial, room, eventId, emitError, delivered: Boolean(delivered) });
      await delay(700);
    }
  } finally {
    await client.close();
  }

  const deliveredCount = details.filter((item) => item.delivered).length;
  const receiptLines = [
    `adapter=${configKey}; redis=${config.redisService}; trials=${trials}`,
    ...details.map((item) => `trial ${item.trial}: emitAcceptedWhileStopped=${item.emitError ? "endpoint-error" : "yes"}; deliveredAfterRestart=${item.delivered}`)
  ];
  writeReceipt(`${configKey}-redis-outage.txt`, receiptLines);

  return {
    status: `${deliveredCount}/${trials} delivered`,
    trials: details,
    deliveredCount,
    lostCount: trials - deliveredCount,
    detail: `${deliveredCount} of ${trials} events reached the client after Redis came back`
  };
}

async function measureJoinRace(configKey, config, trials = 20) {
  if (!config.clustered) return null;

  const client = await new TestClient(`http://127.0.0.1:${config.ports.b}`, {
    auth: { client: `race-${configKey}` },
    reconnection: false
  }).open();
  const variants = [
    { name: "no await", awaitJoin: false, delayBeforeEmitMs: 0 },
    { name: "await join", awaitJoin: true, delayBeforeEmitMs: 0 },
    { name: "await plus 25ms", awaitJoin: true, delayBeforeEmitMs: 25 }
  ];
  const output = [];

  try {
    const socketId = client.socket.id;
    for (const variant of variants) {
      const attempts = [];
      for (let trial = 1; trial <= trials; trial += 1) {
        const room = `race-${configKey}-${variant.name.replaceAll(" ", "-")}-${trial}`;
        const messageId = `race-${configKey}-${variant.name.replaceAll(" ", "-")}-${trial}`;
        const response = await postJson(config.ports.a, "/lab/join-and-emit", {
          socketId,
          room,
          messageId,
          awaitJoin: variant.awaitJoin,
          delayBeforeEmitMs: variant.delayBeforeEmitMs
        });
        const received = await waitForOptional(() => client.raceMessages.some((message) => message.id === messageId), 180);
        attempts.push({
          trial,
          received: Boolean(received),
          joinReturnType: response.joinReturnType
        });
        await delay(30);
      }

      const receivedCount = attempts.filter((item) => item.received).length;
      output.push({
        variant: variant.name,
        trials,
        receivedCount,
        lostCount: trials - receivedCount,
        lossRate: Number(((trials - receivedCount) / trials).toFixed(3)),
        joinReturnTypes: [...new Set(attempts.map((item) => item.joinReturnType))],
        attempts
      });
    }
  } finally {
    await client.close();
  }

  writeReceipt(`${configKey}-join-race.txt`, output.map((item) => `${item.variant}: ${item.receivedCount}/${item.trials} received; lost=${item.lostCount}; joinReturn=${item.joinReturnTypes.join("|")}`));
  return { adapter: configKey, variants: output };
}

async function measureAckRetries() {
  const port = CONFIGS.memoryOff.ports.a;
  const room = "ack-retry-room";
  await postJson(port, "/lab/configure", { dropFirstAck: true, dedupeMessages: false });

  const client = await new TestClient(`http://127.0.0.1:${port}`, {
    auth: { client: "ack-retry" },
    reconnection: false,
    retries: 2,
    ackTimeout: 150
  }).open();
  const runs = [];

  try {
    await joinRoom(client, room);

    for (const dedupe of [false, true]) {
      await postJson(port, "/lab/configure", { dropFirstAck: true, dedupeMessages: dedupe });
      const messageId = `ack-${dedupe ? "dedupe" : "raw"}-1`;
      const beforeMessages = client.roomMessages.filter((message) => message.id === messageId).length;
      const ack = await client.socket.emitWithAck("room-message", { room, text: `ack probe dedupe=${dedupe}`, messageId });
      await delay(250);
      const state = await getJson(port, "/lab/state");
      const copies = client.roomMessages.filter((message) => message.id === messageId).length - beforeMessages;
      runs.push({
        dedupe,
        messageId,
        ack,
        handlerRuns: state.messageHandlerRuns[messageId] || 0,
        emissions: state.messageEmissions[messageId] || 0,
        copiesReceivedBySender: copies
      });
    }
  } finally {
    await postJson(port, "/lab/configure", { dropFirstAck: false, dedupeMessages: true });
    await client.close();
  }

  writeReceipt("ack-retry.txt", runs.map((run) => `dedupe=${run.dedupe}: handlerRuns=${run.handlerRuns}; emissions=${run.emissions}; senderCopies=${run.copiesReceivedBySender}; ack=${JSON.stringify(run.ack)}`));
  return { runs };
}

async function measureLoadBalancer(trials = 10) {
  const scenarios = [
    { name: "round-robin / polling", port: 19031, transports: ["polling"] },
    { name: "ip-hash sticky / polling", port: 19032, transports: ["polling"] },
    { name: "round-robin / websocket", port: 19031, transports: ["websocket"] }
  ];
  const output = [];

  for (const scenario of scenarios) {
    const attempts = [];
    for (let trial = 1; trial <= trials; trial += 1) {
      const room = `lb-${scenario.name.replaceAll(" ", "-").replaceAll("/", "-")}-${trial}`;
      const client = new TestClient(`http://127.0.0.1:${scenario.port}`, {
        auth: { client: `lb-${trial}` },
        reconnection: false,
        transports: scenario.transports
      });
      let ack = null;
      let connectedAfterJoin = false;
      let error = null;

      try {
        await client.open();
        ack = await Promise.race([
          client.socket.emitWithAck("join-room", { room }),
          delay(1_200).then(() => null)
        ]);
        await delay(650);
        connectedAfterJoin = client.socket.connected;
      } catch (caught) {
        error = caught.message;
      }

      attempts.push({
        trial,
        success: ack?.ok === true && connectedAfterJoin,
        ackOk: ack?.ok === true,
        connectedAfterJoin,
        error,
        connectErrors: client.connectErrors.slice(-2)
      });
      await client.close();
    }

    const successCount = attempts.filter((item) => item.success).length;
    output.push({ ...scenario, trials, successCount, failureCount: trials - successCount, successRate: successCount / trials, attempts });
  }

  writeReceipt("load-balancer.txt", output.map((scenario) => `${scenario.name}: ${scenario.successCount}/${scenario.trials} stable joins`));
  return { scenarios: output };
}

async function measureRecoveryWindow(trials = 3) {
  const durationsMs = [500, 2500, 3500];
  const maxDisconnectionDurationMs = 3000;
  const outputs = [];

  for (const key of ["memoryOn", "pubsub", "streams"]) {
    const config = CONFIGS[key];
    const cells = [];

    for (const targetOfflineMs of durationsMs) {
      const attempts = [];

      for (let trial = 1; trial <= trials; trial += 1) {
        const room = `window-${key}-${targetOfflineMs}-${trial}`;
        const missedId = `window-${key}-${targetOfflineMs}-${trial}`;
        const client = await new TestClient(`http://127.0.0.1:${config.ports.a}`, {
          auth: { client: `window-${key}-${trial}` },
          reconnection: false
        }).open();

        try {
          await joinRoom(client, room);
          const first = client.connects[client.connects.length - 1];
          const connectCount = client.connects.length;
          await forceDisconnect(client);
          const disconnectedAt = Date.now();
          await postJson(config.ports.a, "/lab/emit", { room, data: { id: missedId, text: `offline for ${targetOfflineMs} ms` } });

          const remainingMs = Math.max(0, targetOfflineMs - (Date.now() - disconnectedAt));
          await delay(remainingMs);
          if (config.clustered) {
            client.socket.io.uri = `http://127.0.0.1:${config.ports.b}`;
          }
          client.socket.connect();
          await waitFor(() => client.connects.length > connectCount, 5_000, "controlled recovery-window reconnect");
          const reconnectedAt = Date.now();
          const second = client.connects[client.connects.length - 1];
          const replayed = Boolean(await waitForOptional(() => client.roomMessages.some((message) => message.id === missedId), 900));

          attempts.push({
            trial,
            targetOfflineMs,
            actualOfflineMs: reconnectedAt - disconnectedAt,
            recovered: second.recovered === true,
            sameSocketId: second.id === first.id,
            replayed,
            reconnectNode: config.clustered ? "other-node" : "same-node"
          });
        } finally {
          await client.close();
        }
      }

      const recoveredCount = attempts.filter((attempt) => attempt.recovered).length;
      const replayedCount = attempts.filter((attempt) => attempt.replayed).length;
      cells.push({
        targetOfflineMs,
        withinConfiguredWindow: targetOfflineMs < maxDisconnectionDurationMs,
        attempts,
        recoveredCount,
        replayedCount,
        recoveryRate: recoveredCount / trials
      });
    }

    outputs.push({
      adapter: key,
      label: config.label,
      reconnectNode: config.clustered ? "other node" : "same node",
      cells
    });
  }

  writeReceipt("recovery-window.txt", outputs.flatMap((run) => run.cells.map((cell) => `${run.adapter} · offline ${cell.targetOfflineMs} ms: recovered=${cell.recoveredCount}/${trials}; replayed=${cell.replayedCount}/${trials}; actual=${cell.attempts.map((attempt) => attempt.actualOfflineMs).join(",")} ms`)));
  return { maxDisconnectionDurationMs, durationsMs, trialsPerCell: trials, runs: outputs };
}

async function containerIp(service) {
  const id = (await dockerCompose(["ps", "-q", service])).stdout.trim();
  if (!id) throw new Error(`container for ${service} is not running`);
  return (await docker(["inspect", "-f", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", id])).stdout.trim();
}

function parseNginxSequenceLine(line, probe, nodeByIp) {
  if (!line.includes(`probe=${probe}`)) return null;
  const match = line.match(/port=(\d+) (GET|POST) (\/socket\.io\/\?\S+) status=(\d+) upstream=([^ ]+) upstream_status=([^ ]+) bytes=(\d+)/);
  if (!match) return null;

  const [, port, method, uri, status, upstream, upstreamStatus, bytes] = match;
  const parsed = new URL(`http://nginx-lab.local${uri}`);
  const upstreamNode = nodeByIp.get(upstream.replace(/:3000$/, "")) || upstream;
  return {
    port: Number(port),
    method,
    status: Number(status),
    upstreamNode,
    upstreamStatus: upstreamStatus === "-" ? null : Number(upstreamStatus),
    bytes: Number(bytes),
    transport: parsed.searchParams.get("transport"),
    hasSessionId: parsed.searchParams.has("sid"),
    normalized: `${method} transport=${parsed.searchParams.get("transport")} sid=${parsed.searchParams.has("sid") ? "yes" : "initial"} status=${status} upstream=${upstreamNode}`
  };
}

async function probeRoundRobinPollingSequence(probe) {
  const client = new TestClient("http://127.0.0.1:19031", {
    auth: { client: "lb-sequence-roundrobin" },
    reconnection: false,
    transports: ["polling"],
    timeout: 1200,
    query: { probe }
  });

  await delay(1_800);
  const outcome = {
    connected: client.socket.connected,
    connectErrors: client.connectErrors.slice(),
    disconnectReasons: client.disconnects.map((entry) => entry.reason)
  };
  await client.close();
  return outcome;
}

async function probeStickyPollingSequence(probe) {
  const client = await new TestClient("http://127.0.0.1:19032", {
    auth: { client: "lb-sequence-sticky" },
    reconnection: false,
    transports: ["polling"],
    timeout: 1200,
    query: { probe }
  }).open();

  let joinAck = null;
  try {
    joinAck = await client.socket.emitWithAck("join-room", { room: "lb-sequence-room" });
    await delay(650);
  } finally {
    await client.close();
  }

  return {
    connected: true,
    joinAck,
    connectErrors: client.connectErrors.slice(),
    disconnectReasons: client.disconnects.map((entry) => entry.reason)
  };
}

async function measureLoadBalancerSequences() {
  const [ipA, ipB] = await Promise.all([containerIp("streams-a"), containerIp("streams-b")]);
  const nodeByIp = new Map([[ipA, "streams-a"], [ipB, "streams-b"]]);
  const roundRobinProbe = `rr-${Date.now().toString(36)}`;
  const stickyProbe = `sticky-${Date.now().toString(36)}`;

  const roundRobinOutcome = await probeRoundRobinPollingSequence(roundRobinProbe);
  const stickyOutcome = await probeStickyPollingSequence(stickyProbe);
  await delay(500);

  const logs = (await dockerCompose(["logs", "--since", "10m", "nginx-lb"])).stdout.split(/\r?\n/);
  const parseProbe = (probe) => logs
    .map((line) => parseNginxSequenceLine(line, probe, nodeByIp))
    .filter(Boolean)
    .map((entry, index) => ({ sequence: index + 1, ...entry }));

  const scenarios = [
    {
      name: "round-robin / polling",
      probeKind: "round-robin",
      outcome: roundRobinOutcome,
      requests: parseProbe(roundRobinProbe)
    },
    {
      name: "ip-hash sticky / polling",
      probeKind: "sticky",
      outcome: stickyOutcome,
      requests: parseProbe(stickyProbe)
    }
  ];

  for (const scenario of scenarios) {
    if (scenario.requests.length < 3) {
      throw new Error(`missing NGINX sequence evidence for ${scenario.name}`);
    }
  }

  writeReceipt("lb-sequence.txt", scenarios.flatMap((scenario) => [
    `${scenario.name}: connected=${scenario.outcome.connected}; connectErrors=${scenario.outcome.connectErrors.join("|") || "none"}`,
    ...scenario.requests.slice(0, 8).map((entry) => `  ${entry.sequence}. ${entry.normalized}`)
  ]));
  return { scenarios };
}

async function measureReconnectTimeline() {
  const config = CONFIGS.streams;
  const room = "timeline-room";
  const startedAt = Date.now();
  const events = [];
  const mark = (event) => events.push({ elapsedMs: Date.now() - startedAt, event });

  const client = await new TestClient(`http://127.0.0.1:${config.ports.a}`, {
    auth: { client: "timeline-client" },
    reconnectionDelay: 650,
    reconnectionDelayMax: 800
  }).open();

  try {
    mark(`connected to ${config.ports.a} (streams-a)`);
    await joinRoom(client, room);
    mark("joined timeline-room");
    await forceDisconnect(client);
    mark("engine closed; server sees disconnect");

    const firstId = "timeline-missed-1";
    const secondId = "timeline-missed-2";
    await postJson(config.ports.b, "/lab/emit", { room, data: { id: firstId, text: "first offline event" } });
    mark(`published ${firstId} through streams-b`);
    await postJson(config.ports.b, "/lab/emit", { room, data: { id: secondId, text: "second offline event" } });
    mark(`published ${secondId} through streams-b`);

    const connect = await waitNextConnect(client, 5_000);
    mark(`reconnected; recovered=${connect.recovered === true}`);
    await waitFor(() => client.roomMessages.some((message) => message.id === firstId), 2_000, "first replay");
    mark(`received replay ${firstId}`);
    await waitFor(() => client.roomMessages.some((message) => message.id === secondId), 2_000, "second replay");
    mark(`received replay ${secondId}`);
  } finally {
    await client.close();
  }

  return { events };
}

async function main() {
  const runStartedAt = new Date().toISOString();
  const ports = Object.values(CONFIGS).flatMap((config) => Object.values(config.ports));
  await Promise.all(ports.map(waitHealth));

  const matrixRows = [
    { scenario: "Cross-instance fan-out", key: "crossInstanceFanout", cells: {} },
    { scenario: "Cross-node recovery", key: "crossNodeRecovery", cells: {} },
    { scenario: "Unexpected reconnect state", key: "reconnectState", cells: {} },
    { scenario: "Room event missed while offline", key: "missedRoomEvent", cells: {} },
    { scenario: "Manual disconnect", key: "manualDisconnect", cells: {} },
    { scenario: "Recovery after expiry", key: "expiredRecovery", cells: {} },
    { scenario: "Recovery without a prior server event", key: "noPriorOffset", cells: {} },
    { scenario: "Emit while Redis is stopped", key: "redisOutage", cells: {} },
    { scenario: "Server process restart", key: "serverRestart", cells: {} }
  ];

  const measurements = {};

  for (const [key, config] of Object.entries(CONFIGS)) {
    console.log(`measuring ${key}...`);
    measurements[key] = {
      crossInstanceFanout: await measureCrossInstanceFanout(key, config),
      crossNodeRecovery: await measureCrossNodeRecovery(key, config),
      reconnectState: await measureReconnectState(key, config),
      missedRoomEvent: await measureMissedRoomEvent(key, config),
      manualDisconnect: await measureManualDisconnect(key, config),
      expiredRecovery: await measureExpiredRecovery(key, config),
      noPriorOffset: await measureNoPriorOffset(key, config),
      redisOutage: await measureRedisOutage(key, config),
      serverRestart: await measureServerRestart(key, config)
    };

    for (const row of matrixRows) {
      row.cells[key] = measurements[key][row.key];
    }
  }

  console.log("measuring join race...");
  const joinRace = [];
  for (const key of ["pubsub", "streams"]) {
    joinRace.push(await measureJoinRace(key, CONFIGS[key], 20));
  }

  console.log("measuring ack retries...");
  const ackRetry = await measureAckRetries();

  console.log("measuring load balancer behavior...");
  const loadBalancer = await measureLoadBalancer();

  console.log("capturing load balancer request sequences...");
  const lbSequence = await measureLoadBalancerSequences();

  console.log("measuring recovery window boundaries...");
  const recoveryWindow = await measureRecoveryWindow();

  console.log("capturing reconnect timeline...");
  const reconnectTimeline = await measureReconnectTimeline();

  const packageJson = JSON.parse(fs.readFileSync(path.join(ROOT, "package.json"), "utf8"));
  const manifest = {
    measuredAt: runStartedAt,
    methodology: "Docker Compose lab; two Node instances per clustered adapter; forced engine close, controlled reconnection timing, Node and Redis stop/start, repeated remote join-then-emit trials, load-balancer transport probes with normalized NGINX upstream sequences, controlled recovery-window boundary probes, and ack retry probes.",
    versions: {
      nodeImage: "node:22-alpine",
      redisImage: "redis:7.4-alpine",
      socketio: packageJson.dependencies["socket.io"],
      socketioClient: packageJson.dependencies["socket.io-client"],
      redisAdapter: packageJson.dependencies["@socket.io/redis-adapter"],
      redisStreamsAdapter: packageJson.dependencies["@socket.io/redis-streams-adapter"],
      express: packageJson.dependencies.express
    }
  };
  fs.writeFileSync(path.join(RESULTS, "run-manifest.json"), `${JSON.stringify(manifest, null, 2)}\n`, "utf8");

  writeJson("behavior-matrix.json", {
    manifest,
    columns: Object.fromEntries(Object.entries(CONFIGS).map(([key, config]) => [key, config.label])),
    rows: matrixRows
  });
  writeJson("join-race.json", { manifest, runs: joinRace.filter(Boolean) });
  writeJson("ack-retry.json", { manifest, ...ackRetry });
  writeJson("load-balancer.json", { manifest, ...loadBalancer });
  writeJson("lb-sequence.json", { manifest, ...lbSequence });
  writeJson("recovery-window.json", { manifest, ...recoveryWindow });
  writeJson("reconnect-timeline.json", { manifest, ...reconnectTimeline });

  console.log("lab complete");
  console.log(`results written to ${RESULTS}`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
