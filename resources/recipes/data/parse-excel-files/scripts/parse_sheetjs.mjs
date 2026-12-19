// Probe extraction with SheetJS — what the xlsx package actually hands you.
// Canonical pipe output: probe|coord|type|value
// Run modes: default, or --cellDates for the cellDates:true variant.

import * as XLSX from "xlsx";
import * as fs from "fs";
import { fileURLToPath } from "url";
import path from "path";

XLSX.set_fs(fs); // required in the ESM build: readFile does not work without it

const results = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "results");

const PROBES = [
  ["plain_text", "B2"], ["unicode", "B3"], ["integer", "B4"], ["float", "B5"],
  ["date", "B6"], ["datetime", "B7"], ["leading_zero", "B8"],
  ["bool_true", "B9"], ["bool_false", "B10"],
  ["formula_cached", "B11"], ["formula_nocache", "B12"],
  ["empty_cell", "B13"], ["merged_value", "B14"], ["merged_absorbed", "C14"],
  ["empty_string", "B15"],
];

const EPOCH_PROBES = [["date1904_epoch", "B2"], ["integer", "B3"]];

function describe(cell) {
  if (cell === undefined) return ["no-cell-object", "<absent>"];
  const type = cell.t;
  let value = cell.v;
  if (value instanceof Date) value = value.toISOString();
  else if (value === undefined) value = "<undefined>";
  else value = JSON.stringify(value);
  const w = cell.w !== undefined ? ` w=${JSON.stringify(cell.w)}` : "";
  return [type, `${value}${w}`];
}

function probeFile(file, probes) {
  const wb = XLSX.readFile(file, { cellDates: process.argv.includes("--cellDates") });
  const ws = wb.Sheets[wb.SheetNames[0]];
  for (const [name, coord] of probes) {
    const [type, value] = describe(ws[coord]);
    console.log(`${name}|${coord}|${type}|${value}`);
  }
}

console.log(`# sheetjs version=${XLSX.version} cellDates=${process.argv.includes("--cellDates")}`);
probeFile(path.join(results, "fixture.xlsx"), PROBES);
console.log("# fixture-1904.xlsx");
probeFile(path.join(results, "fixture-1904.xlsx"), EPOCH_PROBES);
