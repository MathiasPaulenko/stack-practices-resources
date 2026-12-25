import express from "express";
import http from "node:http";
import { Server } from "socket.io";
import { createAdapter as createRedisAdapter } from "@socket.io/redis-adapter";
import { createAdapter as createRedisStreamsAdapter } from "@socket.io/redis-streams-adapter";
import { Redis } from "ioredis";
import { createClient } from "redis";

const ROOM_PATTERN = /^[a-zA-Z0-9:_-]{1,64}$/;

function envFlag(name, fallback = false) {
  const value = process.env[name];
  if (value === undefined) return fallback;
  return ["1", "true", "yes", "on"].includes(value.toLowerCase());
}

function corsOrigins() {
  const raw = process.env.CORS_ORIGIN || "http://localhost:5173";
  return raw.split(",").map((origin) => origin.trim()).filter(Boolean);
}

function consumeMessageRate(socket, settings) {
  const now = Date.now();
  const bucket = socket.data.messageRateBucket;
  if (!bucket || now - bucket.windowStartedAt >= settings.messageRateWindowMs) {
    socket.data.messageRateBucket = { windowStartedAt: now, count: 1 };
    return true;
  }

  bucket.count += 1;
  return bucket.count <= settings.messageRateMax;
}

async function buildAdapter() {
  const kind = (process.env.ADAPTER || "memory").toLowerCase();
  const redisUrl = process.env.REDIS_URL || "redis://localhost:6379";

  if (kind === "memory") return { kind, adapter: undefined };

  if (kind === "redis") {
    const pubClient = new Redis(redisUrl, { lazyConnect: false });
    const subClient = pubClient.duplicate();
    pubClient.on("error", (error) => console.error(`[redis-pub] ${error.message}`));
    subClient.on("error", (error) => console.error(`[redis-sub] ${error.message}`));
    return { kind, adapter: createRedisAdapter(pubClient, subClient), pubClient, subClient };
  }

  if (kind === "streams") {
    const redisClient = createClient({ url: redisUrl });
    redisClient.on("error", (error) => console.error(`[redis-streams] ${error.message}`));
    await redisClient.connect();
    return { kind, adapter: createRedisStreamsAdapter(redisClient), redisClient };
  }

  throw new Error(`unsupported ADAPTER value: ${kind}`);
}

export async function createRoomService(options = {}) {
  const adapterInfo = await buildAdapter();
  const app = express();
  const server = http.createServer(app);
  const nodeName = options.nodeName || process.env.NODE_NAME || "local-node";
  const recoveryEnabled = options.recovery ?? envFlag("RECOVERY", false);
  const maxDisconnectionDuration = Number(process.env.RECOVERY_MAX_MS || 2000);

  const serverOptions = {
    cors: { origin: corsOrigins(), methods: ["GET", "POST"] }
  };
  if (adapterInfo.adapter) serverOptions.adapter = adapterInfo.adapter;
  if (recoveryEnabled) {
    serverOptions.connectionStateRecovery = {
      maxDisconnectionDuration,
      skipMiddlewares: false
    };
  }

  const io = new Server(server, serverOptions);
  const settings = {
    dropFirstAck: envFlag("DROP_FIRST_ACK", false),
    dedupeMessages: envFlag("DEDUPE_MESSAGES", true),
    messageRateWindowMs: Number(process.env.MESSAGE_RATE_WINDOW_MS || 1000),
    messageRateMax: Number(process.env.MESSAGE_RATE_MAX || 10)
  };
  const stats = {
    middlewareRuns: new Map(),
    messageHandlerRuns: new Map(),
    messageEmissions: new Map(),
    droppedAcks: new Set(),
    seenMessageIds: new Set(),
    connections: []
  };

  app.use(express.json({ limit: "32kb" }));

  app.get("/health", (req, res) => {
    res.json({
      ok: true,
      node: nodeName,
      adapter: adapterInfo.kind,
      recovery: recoveryEnabled,
      maxDisconnectionDuration: recoveryEnabled ? maxDisconnectionDuration : null,
      clients: io.engine.clientsCount
    });
  });

  io.use((socket, next) => {
    const label = String(socket.handshake.auth?.client || "anonymous").slice(0, 64);
    socket.data.clientLabel = label;
    socket.data.connectedAt ??= Date.now();
    stats.middlewareRuns.set(label, (stats.middlewareRuns.get(label) || 0) + 1);
    next();
  });

  io.on("connection", (socket) => {
    stats.connections.push({
      id: socket.id,
      node: nodeName,
      recovered: socket.recovered === true,
      client: socket.data.clientLabel,
      at: Date.now()
    });

    if (socket.handshake.auth?.suppressWelcome !== "true") {
      socket.emit("server-info", {
        node: nodeName,
        socketId: socket.id,
        recovered: socket.recovered === true,
        client: socket.data.clientLabel,
        connectedAt: socket.data.connectedAt
      });
    }

    socket.on("join-room", async (payload, ack = () => {}) => {
      const room = typeof payload === "string" ? payload : payload?.room;
      if (typeof room !== "string" || !ROOM_PATTERN.test(room)) {
        ack({ ok: false, error: "invalid-room" });
        return;
      }

      await socket.join(room);
      ack({ ok: true, room, node: nodeName, socketId: socket.id });
    });

    socket.on("leave-room", async (payload, ack = () => {}) => {
      const room = typeof payload === "string" ? payload : payload?.room;
      if (typeof room !== "string" || !ROOM_PATTERN.test(room)) {
        ack({ ok: false, error: "invalid-room" });
        return;
      }

      await socket.leave(room);
      ack({ ok: true, room });
    });

    socket.on("room-message", (payload, ack = () => {}) => {
      const room = payload?.room;
      const text = payload?.text;
      const messageId = payload?.messageId;

      if (!consumeMessageRate(socket, settings)) {
        ack({ ok: false, error: "rate-limited" });
        return;
      }
      if (typeof room !== "string" || !ROOM_PATTERN.test(room)) {
        ack({ ok: false, error: "invalid-room" });
        return;
      }
      if (!socket.rooms.has(room)) {
        ack({ ok: false, error: "not-in-room" });
        return;
      }
      if (typeof text !== "string" || text.length === 0 || text.length > 1000) {
        ack({ ok: false, error: "invalid-text" });
        return;
      }

      const resolvedMessageId = typeof messageId === "string" && messageId.length <= 80 ? messageId : `m-${Date.now()}`;
      stats.messageHandlerRuns.set(resolvedMessageId, (stats.messageHandlerRuns.get(resolvedMessageId) || 0) + 1);

      if (settings.dedupeMessages && stats.seenMessageIds.has(resolvedMessageId)) {
        ack({ ok: true, duplicate: true, id: resolvedMessageId });
        return;
      }
      stats.seenMessageIds.add(resolvedMessageId);

      const message = {
        id: resolvedMessageId,
        room,
        text,
        from: socket.data.clientLabel,
        node: nodeName,
        at: Date.now()
      };

      stats.messageEmissions.set(resolvedMessageId, (stats.messageEmissions.get(resolvedMessageId) || 0) + 1);
      io.to(room).emit("room-message", message);

      if (settings.dropFirstAck && !stats.droppedAcks.has(resolvedMessageId)) {
        stats.droppedAcks.add(resolvedMessageId);
        return;
      }

      ack({ ok: true, message });
    });
  });

  return { app, server, io, stats, settings, adapterInfo, nodeName, recoveryEnabled, maxDisconnectionDuration };
}

export function installGracefulShutdown(service) {
  let shuttingDown = false;

  async function shutdown(signal) {
    if (shuttingDown) return;
    shuttingDown = true;
    console.log(`${signal}: closing socket.io server`);

    const forceTimer = setTimeout(() => process.exit(1), 5000);
    forceTimer.unref();
    await service.io.close();
    clearTimeout(forceTimer);
    process.exit(0);
  }

  process.once("SIGTERM", () => void shutdown("SIGTERM"));
  process.once("SIGINT", () => void shutdown("SIGINT"));
}

export async function startRoomService() {
  const service = await createRoomService();
  const port = Number(process.env.PORT || 3000);
  service.server.listen(port, () => {
    console.log(`room service listening on :${port} node=${service.nodeName} adapter=${service.adapterInfo.kind} recovery=${service.recoveryEnabled}`);
  });
  installGracefulShutdown(service);
  return service;
}
