const express = require("express");

const app = express();

const FIRST = "id: 1\nretry: 250\ndata: hello\n\n";
const SECOND = "id: 2\nevent: notice\ndata: first line\ndata: second line\n\n";
const THIRD = ": heartbeat\nid: 3\ndata: done\n\n";

app.get("/canonical", (req, res) => {
  res.setHeader("Content-Type", "text/event-stream");
  res.setHeader("Cache-Control", "no-cache");
  res.setHeader("X-Accel-Buffering", "no");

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

function start() {
  return app.listen(8000, "0.0.0.0");
}

if (require.main === module) {
  start();
}

module.exports = { app, start };
