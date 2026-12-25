import fs from "node:fs";
import path from "node:path";
import assert from "node:assert/strict";
import { fileURLToPath, pathToFileURL } from "node:url";
import { io } from "socket.io-client";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const RECEIPTS = path.join(ROOT, "results", "receipts");
const corePath = process.env.SERVER_CORE_PATH
  ? path.resolve(process.env.SERVER_CORE_PATH)
  : path.join(ROOT, "server-core.mjs");
const { createRoomService } = await import(pathToFileURL(corePath));

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function waitFor(predicate, timeoutMs, label) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await predicate()) return true;
    await delay(20);
  }
  throw new Error(`timed out waiting for ${label}`);
}

process.env.ADAPTER = "memory";
process.env.RECOVERY = "true";
process.env.RECOVERY_MAX_MS = "2000";
process.env.NODE_NAME = "artifact-test";
process.env.MESSAGE_RATE_MAX = "100";
process.env.MESSAGE_RATE_WINDOW_MS = "1000";

const service = await createRoomService();
await new Promise((resolve) => service.server.listen(0, "127.0.0.1", resolve));
const port = service.server.address().port;

const socket = io(`http://127.0.0.1:${port}`, {
  auth: { client: "artifact-test" },
  reconnection: false,
  transports: ["websocket"]
});
const received = [];
socket.on("room-message", (message) => received.push(message));

const checks = [];
async function check(name, fn) {
  try {
    await fn();
    checks.push({ name, ok: true });
  } catch (error) {
    checks.push({ name, ok: false, error: error.message });
  }
}

try {
  await waitFor(() => socket.connected, 3000, "artifact client connect");

  await check("invalid join-room is rejected", async () => {
    const ack = await socket.emitWithAck("join-room", { room: "bad room!" });
    assert.equal(ack.ok, false);
    assert.equal(ack.error, "invalid-room");
  });

  await check("valid join-room is acknowledged", async () => {
    const ack = await socket.emitWithAck("join-room", { room: "artifact-room" });
    assert.equal(ack.ok, true);
    assert.equal(ack.room, "artifact-room");
  });

  await check("message to an unjoined room is rejected", async () => {
    const ack = await socket.emitWithAck("room-message", {
      room: "other-room",
      text: "not joined",
      messageId: "artifact-not-in-room"
    });
    assert.equal(ack.ok, false);
    assert.equal(ack.error, "not-in-room");
  });

  await check("invalid message room is rejected", async () => {
    const ack = await socket.emitWithAck("room-message", {
      room: "bad room!",
      text: "invalid room",
      messageId: "artifact-invalid-room"
    });
    assert.equal(ack.ok, false);
    assert.equal(ack.error, "invalid-room");
  });

  await check("empty and oversized messages are rejected", async () => {
    const emptyAck = await socket.emitWithAck("room-message", {
      room: "artifact-room",
      text: "",
      messageId: "artifact-empty"
    });
    const oversizedAck = await socket.emitWithAck("room-message", {
      room: "artifact-room",
      text: "x".repeat(1001),
      messageId: "artifact-oversized"
    });
    assert.equal(emptyAck.error, "invalid-text");
    assert.equal(oversizedAck.error, "invalid-text");
  });

  await check("io.to(room) includes the sender copy", async () => {
    const before = received.length;
    const ack = await socket.emitWithAck("room-message", {
      room: "artifact-room",
      text: "sender copy",
      messageId: "artifact-sender-copy"
    });
    assert.equal(ack.ok, true);
    await waitFor(() => received.length > before, 1000, "sender copy");
    assert.equal(received.at(-1).id, "artifact-sender-copy");
  });

  await check("per-socket message rate limiting trips", async () => {
    service.settings.messageRateMax = 2;
    service.settings.messageRateWindowMs = 1000;
    await delay(1100);
    const first = await socket.emitWithAck("room-message", {
      room: "artifact-room",
      text: "rate 1",
      messageId: "artifact-rate-1"
    });
    const second = await socket.emitWithAck("room-message", {
      room: "artifact-room",
      text: "rate 2",
      messageId: "artifact-rate-2"
    });
    const third = await socket.emitWithAck("room-message", {
      room: "artifact-room",
      text: "rate 3",
      messageId: "artifact-rate-3"
    });
    assert.equal(first.ok, true);
    assert.equal(second.ok, true);
    assert.equal(third.ok, false);
    assert.equal(third.error, "rate-limited");
  });

  await check("duplicate message ids emit once", async () => {
    service.settings.messageRateMax = 10;
    await delay(1100);
    const before = received.filter((message) => message.id === "artifact-dedupe").length;
    const first = await socket.emitWithAck("room-message", {
      room: "artifact-room",
      text: "dedupe",
      messageId: "artifact-dedupe"
    });
    const second = await socket.emitWithAck("room-message", {
      room: "artifact-room",
      text: "dedupe",
      messageId: "artifact-dedupe"
    });
    await delay(100);
    const copies = received.filter((message) => message.id === "artifact-dedupe").length - before;
    assert.equal(first.ok, true);
    assert.equal(second.ok, true);
    assert.equal(second.duplicate, true);
    assert.equal(copies, 1);
  });

  await check("recovery restores socket.data connectedAt", async () => {
    const recoverySocket = io(`http://127.0.0.1:${port}`, {
      auth: { client: "artifact-recovery" },
      reconnectionDelay: 50,
      reconnectionDelayMax: 100,
      transports: ["websocket"]
    });
    const infos = [];
    recoverySocket.on("server-info", (info) => infos.push({
      socketId: recoverySocket.id,
      recovered: recoverySocket.recovered,
      info
    }));

    try {
      await waitFor(() => recoverySocket.connected && infos.length === 1, 3000, "initial recovery probe server-info");
      const first = infos[0];
      recoverySocket.io.engine.close();
      await waitFor(
        () => recoverySocket.connected && recoverySocket.recovered && infos.length >= 2,
        3000,
        "recovered server-info"
      );
      const second = infos.at(-1);
      assert.equal(recoverySocket.id, first.socketId);
      assert.equal(second.recovered, true);
      assert.equal(second.info.connectedAt, first.info.connectedAt);
      assert.equal(second.info.client, "artifact-recovery");
    } finally {
      recoverySocket.disconnect();
    }
  });
} finally {
  socket.disconnect();
  await service.io.close();
}

const passed = checks.filter((item) => item.ok).length;
const lines = [
  `artifact-checks: ${passed}/${checks.length} passed`,
  ...checks.map((item) => `${item.ok ? "PASS" : "FAIL"}: ${item.name}${item.error ? ` — ${item.error}` : ""}`)
];
fs.mkdirSync(RECEIPTS, { recursive: true });
fs.writeFileSync(path.join(RECEIPTS, "artifact-checks.txt"), `${lines.join("\n")}\n`, "utf8");
console.log(lines.join("\n"));

if (passed !== checks.length) process.exitCode = 1;
