// Reference streaming export endpoint used in the failure-matrix tests.
//
//   GET /export/users.csv?rows=200000&failAt=50000&batch=1000
//   GET /export/users.xlsx?rows=20000
//
// Instrumentation is the point: every lifecycle event is logged as a JSON
// line so scripts/run_http_tests.py can verify what actually happened when
// a client aborts or the stream fails halfway.
//
// The row source here is SQLite read in batches, because the lab fixture is
// a file. With Postgres/MySQL you would use a real cursor driver
// (pg-query-stream, mysql2 streams) — the pipeline semantics are the same.
const express = require("express");
const { DatabaseSync } = require("node:sqlite");
const { pipeline } = require("node:stream/promises");
const { Readable } = require("node:stream");
const { format } = require("fast-csv");

const COLUMNS = ["id", "name", "email", "company", "address", "balance", "created_at", "notes"];
const DB = process.argv[2] || "../export-fixture.sqlite";
const PORT = Number(process.argv[3] || 3939);

function log(event, data) {
  process.stdout.write(JSON.stringify({ event, t: Date.now(), ...data }) + "\n");
}

async function* rowBatches(dbPath, rows, batchSize, failAt) {
  const db = new DatabaseSync(dbPath, { readOnly: true });
  let read = 0;
  try {
    const stmt = db.prepare(
      `SELECT ${COLUMNS.join(", ")} FROM users ORDER BY id LIMIT ?`
    );
    let batch = [];
    for (const row of stmt.iterate(rows)) {
      batch.push(row);
      read += 1;
      if (failAt && read >= failAt) {
        log("injected-db-error", { rowsRead: read });
        throw new Error("simulated database failure mid-stream");
      }
      if (batch.length >= batchSize) {
        yield batch;
        batch = [];
        // hand control back to the event loop between batches; sqlite is
        // synchronous, without this a big export starves every other request
        await new Promise((resolve) => setImmediate(resolve));
      }
    }
    if (batch.length) yield batch;
  } finally {
    db.close();
    log("row-source-closed", { rowsRead: read });
  }
}

const app = express();

app.get("/health", (_req, res) => res.json({ ok: true }));

app.get("/export/users.csv", async (req, res) => {
  const rows = Math.min(Number(req.query.rows) || 100000, 1000000);
  const batchSize = Number(req.query.batch) || 1000;
  const failAt = Number(req.query.failAt) || 0;

  res.setHeader("Content-Type", "text/csv; charset=utf-8");
  res.setHeader("Content-Disposition", 'attachment; filename="users.csv"');
  log("export-start", { rows });

  // Flatten batches into single rows for the formatter
  async function* flatRows() {
    for await (const batch of rowBatches(DB, rows, batchSize, failAt)) {
      yield* batch;
    }
  }

  try {
    await pipeline(
      Readable.from(flatRows(), { objectMode: true }),
      format({ headers: COLUMNS }),
      res,
    );
    log("export-finish", { rows });
  } catch (err) {
    // The status line and headers are long gone by now. The client holds a
    // truncated file with a 200 — that is exactly what this test demonstrates.
    log("pipeline-error", { message: err.message, headersSent: res.headersSent });
  }
});

app.get("/export/users.xlsx", (req, res) => {
  const XLSX = require("xlsx");
  const rows = Math.min(Number(req.query.rows) || 20000, 100000);
  log("xlsx-generation-start", { rows });
  const db = new DatabaseSync(DB, { readOnly: true });
  let data;
  try {
    data = db.prepare(
      `SELECT ${COLUMNS.join(", ")} FROM users ORDER BY id LIMIT ?`
    ).all(rows);
  } finally {
    db.close();
  }
  const ws = XLSX.utils.json_to_sheet(data);
  const wb = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(wb, ws, "users");
  const buffer = XLSX.write(wb, { type: "buffer", bookType: "xlsx" });
  log("xlsx-generation-done", { rows, bytes: buffer.length });
  // No valid byte can leave the server before this point: an xlsx is a zip,
  // and the zip central directory is written when the archive closes.
  res.setHeader("Content-Type", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet");
  res.setHeader("Content-Disposition", 'attachment; filename="users.xlsx"');
  res.end(buffer);
});

const server = app.listen(PORT, () => log("listening", { port: PORT }));

process.on("SIGTERM", () => server.close(() => process.exit(0)));
process.on("SIGINT", () => server.close(() => process.exit(0)));
