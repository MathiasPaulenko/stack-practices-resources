// Reproduce the real errors of the SheetJS ecosystem in Node ESM.
// Captured into results/errors-javascript.txt by run_extract_all.

import * as XLSX from "xlsx";
import * as fs from "fs";
import { fileURLToPath } from "url";
import path from "path";

const results = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "results");

console.log(`=== node ${process.version} | xlsx ${XLSX.version}`);

// Case 1: the ESM trap — readFile before set_fs. We clone the module surface
// state by importing fresh: set_fs is global for the module instance, so this
// case must run in a separate process to be honest. Here we demonstrate the
// error by calling readFile on a fresh worker instead — see errors-esm-trap.mjs.
console.log("--- readFile without set_fs: see errors-esm-trap.mjs output (separate process)");

// Case 2: missing file WITH set_fs correctly configured
XLSX.set_fs(fs);
try {
  XLSX.readFile(path.join(results, "nope.xlsx"));
  console.log("--- missing file: no error?");
} catch (e) {
  console.log(`--- missing file\n${e.constructor.name}: ${e.message}`);
}

// Case 3: corrupt file (renamed text)
try {
  const wb = XLSX.readFile(path.join(results, "corrupt.xlsx"));
  console.log("corrupt file: no error thrown");
  console.log("sheet names the parser invented:", JSON.stringify(wb.SheetNames));
  const first = wb.Sheets[wb.SheetNames[0]];
  console.log("first cell of that sheet:", JSON.stringify(first && first["A1"]));
} catch (e) {
  console.log(`--- corrupt file\n${e.constructor.name}: ${e.message}`);
}

// Case 4: sheet that does not exist — the silent JS version of the KeyError
const wb = XLSX.readFile(path.join(results, "fixture.xlsx"));
const missing = wb.Sheets["Data"];
console.log(`--- wb.Sheets["Data"] on renamed/missing sheet\nresult: ${missing} (undefined — no exception, downstream code blows up later)`);
