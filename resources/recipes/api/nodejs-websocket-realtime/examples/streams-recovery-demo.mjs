import { io } from "socket.io-client";

const nodeA = process.env.STREAMS_A_URL || "http://127.0.0.1:19021";
const nodeB = process.env.STREAMS_B_URL || "http://127.0.0.1:19022";
const room = "vhs-recovery-room";
const missedIds = ["vhs-missed-1", "vhs-missed-2"];
const startedAt = Date.now();

const color = {
  reset: "\x1b[0m",
  bold: "\x1b[1m",
  dim: "\x1b[2m",
  green: "\x1b[32m",
  cyan: "\x1b[36m",
  yellow: "\x1b[33m",
  red: "\x1b[31m"
};

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function waitFor(predicate, timeoutMs, label) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await predicate()) return true;
    await delay(25);
  }
  throw new Error(`timed out waiting for ${label}`);
}

function stamp() {
  return `+${String(Date.now() - startedAt).padStart(4, " ")}ms`;
}

function line(label, detail = "", tone = color.cyan) {
  console.log(`${color.dim}${stamp()}${color.reset} ${tone}${label}${color.reset}${detail ? ` ${detail}` : ""}`);
}

async function emitOffline(id, text) {
  const response = await fetch(`${nodeB}/lab/emit`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ room, data: { id, text } })
  });
  if (!response.ok) throw new Error(`offline emit ${id} failed with HTTP ${response.status}`);
}

console.log(`${color.bold}Redis Streams cross-node recovery — live lab run${color.reset}`);
console.log(`${color.dim}client starts on streams-a; offline writes and recovery land on streams-b${color.reset}`);

const socket = io(nodeA, {
  auth: { client: "vhs-recovery-demo" },
  reconnection: false,
  transports: ["websocket"],
  timeout: 3000
});

const connects = [];
const disconnects = [];
const replays = [];
const serverInfos = [];
socket.on("connect", () => connects.push({ id: socket.id, recovered: socket.recovered === true }));
socket.on("server-info", (info) => serverInfos.push(info));
socket.on("disconnect", (reason) => disconnects.push({ reason }));
socket.on("room-message", (message) => {
  if (missedIds.includes(message.id)) replays.push(message);
});

try {
  await waitFor(() => connects.length === 1, 4000, "initial connect");
  line("connected", `streams-a socket=${socket.id}`, color.green);

  const joinAck = await socket.emitWithAck("join-room", { room });
  if (!joinAck?.ok) throw new Error(`join-room failed: ${JSON.stringify(joinAck)}`);
  line("joined", room, color.green);

  const initialConnects = connects.length;
  const firstId = socket.id;
  socket.io.engine.close();
  await waitFor(() => disconnects.length === 1, 2000, "engine disconnect");
  const disconnectedAt = Date.now();
  line("engine closed", "simulated network loss", color.yellow);

  await emitOffline(missedIds[0], "first offline event");
  line("published", `${missedIds[0]} through streams-b`, color.yellow);
  await emitOffline(missedIds[1], "second offline event");
  line("published", `${missedIds[1]} through streams-b`, color.yellow);

  const waitRemaining = Math.max(0, 650 - (Date.now() - disconnectedAt));
  await delay(waitRemaining);
  socket.io.uri = nodeB;
  socket.connect();
  await waitFor(() => connects.length > initialConnects, 4000, "cross-node reconnect");
  const second = connects.at(-1);
  const socketDataRestored = serverInfos.length >= 2 && serverInfos[0].connectedAt === serverInfos.at(-1).connectedAt;
  line("reconnected", `streams-b recovered=${second.recovered} same-id=${second.id === firstId} socket-data=${socketDataRestored}`, second.recovered ? color.green : color.red);

  await waitFor(() => replays.length === 2, 3000, "offline packet replay");
  for (const [index, message] of replays.entries()) {
    line(`replay ${index + 1}/2`, `${message.id} order-preserved=${message.id === missedIds[index]}`, color.green);
  }

  const ok = second.recovered === true && second.id === firstId && socketDataRestored && replays.length === 2;
  line(ok ? "RESULT" : "FAILED", "session, room membership, socket.data and both packets recovered", ok ? color.green : color.red);
  await delay(1200);
  if (!ok) process.exitCode = 1;
} catch (error) {
  line("ERROR", error.message, color.red);
  process.exitCode = 1;
} finally {
  socket.disconnect();
}
