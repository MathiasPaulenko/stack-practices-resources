import { createRoomService, installGracefulShutdown } from "./server-core.mjs";

const service = await createRoomService();
const { app, io, server, stats, settings, nodeName } = service;

function validRoom(room) {
  return typeof room === "string" && /^[a-zA-Z0-9:_-]{1,64}$/.test(room);
}

app.get("/lab/state", (req, res) => {
  res.json({
    node: nodeName,
    clients: io.engine.clientsCount,
    middlewareRuns: Object.fromEntries(stats.middlewareRuns),
    messageHandlerRuns: Object.fromEntries(stats.messageHandlerRuns),
    messageEmissions: Object.fromEntries(stats.messageEmissions),
    droppedAcks: [...stats.droppedAcks],
    dedupeMessages: settings.dedupeMessages,
    dropFirstAck: settings.dropFirstAck,
    connections: stats.connections.slice(-30)
  });
});

app.post("/lab/configure", (req, res) => {
  if (typeof req.body?.dropFirstAck === "boolean") settings.dropFirstAck = req.body.dropFirstAck;
  if (typeof req.body?.dedupeMessages === "boolean") settings.dedupeMessages = req.body.dedupeMessages;
  res.json({ ok: true, dropFirstAck: settings.dropFirstAck, dedupeMessages: settings.dedupeMessages });
});

app.post("/lab/emit", (req, res) => {
  const { room, event = "room-message", data } = req.body || {};
  if (!validRoom(room)) {
    res.status(400).json({ ok: false, error: "invalid-room" });
    return;
  }

  const message = {
    id: data?.id || `lab-${Date.now()}`,
    room,
    text: data?.text || "lab event",
    from: "lab-endpoint",
    node: nodeName,
    at: Date.now()
  };
  io.to(room).emit(event, message);
  res.json({ ok: true, message });
});

app.post("/lab/join-and-emit", async (req, res) => {
  const { socketId, room, messageId, awaitJoin = false, delayBeforeEmitMs = 0 } = req.body || {};
  if (typeof socketId !== "string" || !validRoom(room)) {
    res.status(400).json({ ok: false, error: "invalid-socket-or-room" });
    return;
  }

  try {
    const joinResult = io.in(socketId).socketsJoin(room);
    const joinReturnType = joinResult && typeof joinResult.then === "function" ? "promise" : "void";
    if (awaitJoin) await joinResult;
    if (delayBeforeEmitMs > 0) await new Promise((resolve) => setTimeout(resolve, delayBeforeEmitMs));

    const message = {
      id: messageId || `race-${Date.now()}`,
      room,
      text: "join then emit probe",
      from: "lab-endpoint",
      node: nodeName,
      at: Date.now()
    };
    io.to(room).emit("race-message", message);
    res.json({ ok: true, joinReturnType, message });
  } catch (error) {
    res.status(500).json({ ok: false, error: error.message });
  }
});

const port = Number(process.env.PORT || 3000);
server.listen(port, () => {
  console.log(`socket.io lab node=${nodeName} listening on :${port} adapter=${service.adapterInfo.kind} recovery=${service.recoveryEnabled}`);
});
installGracefulShutdown(service);
