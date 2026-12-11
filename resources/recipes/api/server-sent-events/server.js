const express = require("express");
const path = require("path");

const app = express();

const FIRST = "id: 1\nretry: 250\ndata: hello\n\n";
const SECOND = "id: 2\nevent: notice\ndata: first line\ndata: second line\n\n";
const THIRD = ": heartbeat\nid: 3\ndata: done\n\n";

const EDGE_BYTES = Buffer.from(
  "foo: ignored\n" +
    "id: 7\n" +
    "data: kept\n\n" +
    "retry: nope\n" +
    "data: retry unchanged\n\n" +
    "id: bad\0id\n" +
    "data: id ignored\n\n" +
    "data: trailing incomplete",
  "utf8",
);

const REPLAY_EVENTS = new Map([
  [1, "id: 1\nretry: 250\ndata: replay one\n\n"],
  [2, "id: 2\ndata: replay two\n\n"],
  [3, "id: 3\ndata: replay three\n\n"],
  [4, "id: 4\ndata: replay four\n\n"],
]);

const replayRequests = [];

function sseHeaders(res) {
  res.setHeader("Content-Type", "text/event-stream");
  res.setHeader("Cache-Control", "no-cache");
  res.setHeader("X-Accel-Buffering", "no");
}

app.get("/", (req, res) => {
  res.sendFile(path.join(__dirname, "client.html"));
});

app.get("/healthz", (req, res) => {
  res.json({ backend: "node", runtime: `Node.js ${process.version}`, framework: "Express" });
});

app.get("/debug/replay-requests", (req, res) => {
  res.json(replayRequests.slice(-20));
});

app.get("/canonical", (req, res) => {
  sseHeaders(res);
  res.write(FIRST);
  const second = setTimeout(() => {
    if (!res.writableEnded) res.write(SECOND);
  }, 250);
  const third = setTimeout(() => {
    if (!res.writableEnded) {
      res.write(THIRD);
      res.end();
    }
  }, 500);
  req.on("close", () => {
    clearTimeout(second);
    clearTimeout(third);
  });
});

app.get("/edge", (req, res) => {
  sseHeaders(res);
  res.end(EDGE_BYTES);
});

app.get("/replay", (req, res) => {
  sseHeaders(res);
  const lastEventId = req.headers["last-event-id"];
  replayRequests.push({ at: new Date().toISOString(), lastEventId: lastEventId ?? null });

  if (lastEventId === undefined) {
    res.write(REPLAY_EVENTS.get(1));
    res.write(REPLAY_EVENTS.get(2));
    res.end();
    return;
  }

  const lastId = Number(lastEventId);
  if (!Number.isInteger(lastId) || lastId < 0 || lastId > 4) {
    res.end("event: reset\ndata: outside replay window\n\n");
    return;
  }

  for (const [eventId, frame] of REPLAY_EVENTS) {
    if (eventId > lastId) res.write(frame);
  }

  const heartbeat = setInterval(() => {
    if (!res.writableEnded) res.write(": heartbeat\n\n");
  }, 15000);
  req.on("close", () => clearInterval(heartbeat));
});

app.listen(8000, "0.0.0.0", () => {
  console.log("SSE contract server on http://localhost:8000");
});
