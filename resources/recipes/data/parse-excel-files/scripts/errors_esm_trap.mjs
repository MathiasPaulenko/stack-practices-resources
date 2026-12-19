// The ESM trap, isolated in its own process: readFile without set_fs.
// This is the exact pattern most snippets on the internet show — including
// the older version of the recipe this lab accompanies.

import xlsx from "xlsx";
import { fileURLToPath } from "url";
import path from "path";

const results = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "results");

console.log(`=== node ${process.version} | xlsx ${xlsx.version} | ESM default import, no set_fs`);
try {
  xlsx.readFile(path.join(results, "fixture.xlsx"));
  console.log("readFile worked without set_fs");
} catch (e) {
  console.log(`${e.constructor.name}: ${e.message}`);
}
