// Copy-paste starter: extract text from a PDF in Node.js with pdf-parse v2.
// Run: node quickstart.mjs [file.pdf]
// Requires an ES module context (.mjs, or "type": "module" in package.json).

import fs from "node:fs";
import { PDFParse } from "pdf-parse"; // npm install pdf-parse@^2

export async function extractText(path, password) {
  const options = { data: fs.readFileSync(path) };
  if (password) options.password = password;
  const parser = new PDFParse(options);
  try {
    const result = await parser.getText();
    // v2 emits "-- N of M --" page separators even for pages without any
    // text, so emptiness (a scan) must be tested after stripping them.
    const text = result.text.replace(/-- \d+ of \d+ --/g, "").trim();
    if (!text) {
      throw new Error("No text layer found - the PDF is probably a scan; run OCR first");
    }
    return { text, pages: result.total };
  } finally {
    await parser.destroy();
  }
}

const target = process.argv[2] ?? "corpus/simple-text.pdf";
const { text, pages } = await extractText(target);
console.log(`pages: ${pages}`);
console.log(text);
