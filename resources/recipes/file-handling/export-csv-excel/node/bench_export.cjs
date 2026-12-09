// Node export benchmark implementations. Same fixture, same rows.
// Memory is measured externally by scripts/run_benchmarks.py.
//
// Modes:
//   fastcsv-stream  iterate sqlite in batches, pipe through fast-csv into a file stream
//   xlsx-memory     read all rows, build workbook in memory, write .xlsx
const { DatabaseSync } = require("node:sqlite");
const fs = require("node:fs");
const { pipeline } = require("node:stream/promises");
const { Readable } = require("node:stream");

const COLUMNS = ["id", "name", "email", "company", "address", "balance", "created_at", "notes"];
const QUERY = `SELECT ${COLUMNS.join(", ")} FROM users ORDER BY id LIMIT ?`;

function* iterateRows(db, limit, batchSize = 2000) {
  const stmt = db.prepare(QUERY);
  let batch = [];
  for (const row of stmt.iterate(limit)) {
    batch.push(row);
    if (batch.length >= batchSize) {
      yield* batch;
      batch = [];
    }
  }
  yield* batch;
}

async function fastcsvStream(dbPath, limit, out) {
  const { format } = require("fast-csv");
  const db = new DatabaseSync(dbPath);
  try {
    const source = Readable.from(iterateRows(db, limit), { objectMode: true });
    await pipeline(source, format({ headers: COLUMNS }), fs.createWriteStream(out));
  } finally {
    db.close();
  }
}

function xlsxMemory(dbPath, limit, out) {
  const XLSX = require("xlsx");
  const db = new DatabaseSync(dbPath);
  let rows;
  try {
    rows = db.prepare(QUERY).all(limit);
  } finally {
    db.close();
  }
  const ws = XLSX.utils.json_to_sheet(rows);
  const wb = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(wb, ws, "users");
  XLSX.writeFile(wb, out);
}

const MODES = { "fastcsv-stream": fastcsvStream, "xlsx-memory": xlsxMemory };

async function main() {
  const [mode, db, rows, out] = process.argv.slice(2);
  if (!MODES[mode]) {
    console.error(`unknown mode ${mode}`);
    process.exit(2);
  }
  await MODES[mode](db, Number(rows), out);
  console.error(`done ${mode}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
