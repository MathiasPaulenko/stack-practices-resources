// One benchmark operation per process invocation, JavaScript side.
// Usage: node bench.mjs <op> <file>
// Ops: sheetjs-full | sheetjs-csv | exceljs-stream
// Prints: rows=<n> checksum=<value>

import * as XLSX from "xlsx";
import * as fs from "fs";
import { fileURLToPath } from "url";
import path from "path";

XLSX.set_fs(fs);

const results = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "results");
const op = process.argv[2];
const file = process.argv[3] || path.join(results, "big.xlsx");

function checksumRow(v) {
  // v: array of cell values; mirrors bench_op.py
  let total = 0;
  for (const col of [0, 2, 5, 7]) {
    const x = v[col];
    if (typeof x === "number" && Number.isFinite(x)) total += x;
  }
  if (typeof v[1] === "string") total += v[1].length;
  return total;
}

async function sheetjsFull() {
  const wb = XLSX.readFile(file);
  const ws = wb.Sheets[wb.SheetNames[0]];
  const rows = XLSX.utils.sheet_to_json(ws, { header: 1, raw: true });
  let total = 0;
  for (const row of rows) total += checksumRow(row);
  return [rows.length, total];
}

async function sheetjsCsv() {
  // the workaround usually recommended: convert per sheet instead of JSON objects
  const wb = XLSX.readFile(file);
  const ws = wb.Sheets[wb.SheetNames[0]];
  const csv = XLSX.utils.sheet_to_csv(ws);
  let rows = 0;
  let total = 0;
  for (const line of csv.split("\n")) {
    if (!line) continue;
    rows++;
    // checksum approximation on the CSV text: sum is not comparable, so
    // this op reports rows and character volume instead — see harness notes
    total += line.length;
  }
  return [rows, total];
}

async function exceljsStream() {
  const ExcelJS = await import("exceljs");
  const workbookReader = new ExcelJS.default.stream.xlsx.WorkbookReader(file, {
    sharedStrings: "cache",
    worksheets: "emit",
    styles: "cache",
  });
  let rows = 0;
  let total = 0;
  for await (const worksheetReader of workbookReader) {
    for await (const row of worksheetReader) {
      rows++;
      // row.values is 1-based in exceljs; shift to the 0-based mirror layout
      const values = Array.isArray(row.values) ? row.values.slice(1) : [];
      total += checksumRow(values);
    }
    break; // only the first sheet matters for this benchmark
  }
  return [rows, total];
}

async function main() {
  let rows, total;
  if (op === "sheetjs-full") {
    [rows, total] = await sheetjsFull();
  } else if (op === "sheetjs-csv") {
    [rows, total] = await sheetjsCsv();
  } else if (op === "exceljs-stream") {
    [rows, total] = await exceljsStream();
  } else {
    throw new Error(`unknown op ${op}`);
  }
  console.log(`rows=${rows} checksum=${total.toFixed(2)}`);
}

main().catch((e) => {
  console.error(e.message);
  process.exit(1);
});
