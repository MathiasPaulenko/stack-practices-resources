// Node.js benchmark over the corpus: pdf-parse v2, pdf-parse v1 and pdf-lib.
// Writes results/node-results.json. Run: node run_benchmark.mjs

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { PDFParse } from "pdf-parse";
// v1 must load through its lib path: the package index runs a debug block
// when module.parent is unset (always the case under ESM) and crashes with
// ENOENT on test/data/05-versions-space.pdf. Reproduced on Node 26.13.1.
import pdfParseV1 from "pdf-parse-v1/lib/pdf-parse.js";
import { PDFDocument } from "pdf-lib";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const CORPUS = path.join(HERE, "corpus");
const RESULTS = path.join(HERE, "results");
const PASSWORD = "corpus-pass";

const LEFT_COLUMN_START = "Extraction pipelines fail in ways that are hard to predict";
const RIGHT_COLUMN_START = "the reading order survived";
const SIMPLE_MARKER = "Total spend on replacement parts was 12,480.55";

function readingOrderOk(text) {
  const left = text.indexOf(LEFT_COLUMN_START);
  const right = text.indexOf(RIGHT_COLUMN_START);
  if (left === -1) return false;
  if (right === -1) return true;
  return left < right;
}

async function extractV2(file, password) {
  const data = fs.readFileSync(file);
  const start = performance.now();
  const outcome = { status: "ok", error: null, text: "" };
  let parser;
  try {
    const options = { data };
    if (password) options.password = password;
    parser = new PDFParse(options);
    const result = await parser.getText();
    outcome.text = result.text || "";
    outcome.total = result.total;
  } catch (err) {
    outcome.status = "error";
    outcome.error = err.constructor.name + ": " + String(err.message).slice(0, 80);
  } finally {
    if (parser) await parser.destroy().catch(() => {});
  }
  outcome.ms = Math.round((performance.now() - start) * 10) / 10;
  outcome.chars = outcome.text.trim().length;
  return outcome;
}

async function extractV1(file) {
  const data = fs.readFileSync(file);
  const start = performance.now();
  const outcome = { status: "ok", error: null, text: "" };
  try {
    const result = await pdfParseV1(data);
    outcome.text = result.text || "";
    outcome.numpages = result.numpages;
  } catch (err) {
    outcome.status = "error";
    outcome.error = err.constructor.name + ": " + String(err.message).slice(0, 80);
  }
  outcome.ms = Math.round((performance.now() - start) * 10) / 10;
  outcome.chars = outcome.text.trim().length;
  return outcome;
}

async function tablesV2(file) {
  const data = fs.readFileSync(file);
  const outcome = { status: "ok", error: null, tables: 0 };
  let parser;
  const start = performance.now();
  try {
    parser = new PDFParse({ data });
    const result = await parser.getTable();
    outcome.tables = (result.tables || []).length;
    outcome.rawKeys = Object.keys(result);
    if (result.tables && result.tables.length) {
      outcome.firstRows = result.tables[0].slice(0, 3);
    }
  } catch (err) {
    outcome.status = "error";
    outcome.error = err.constructor.name + ": " + String(err.message).slice(0, 80);
  } finally {
    if (parser) await parser.destroy().catch(() => {});
  }
  outcome.ms = Math.round((performance.now() - start) * 10) / 10;
  return outcome;
}

async function main() {
  fs.mkdirSync(RESULTS, { recursive: true });
  const pdfParsePkg = JSON.parse(
    fs.readFileSync(path.join(HERE, "node_modules", "pdf-parse", "package.json"), "utf8")
  );
  const pdfParseV1Pkg = JSON.parse(
    fs.readFileSync(path.join(HERE, "node_modules", "pdf-parse-v1", "package.json"), "utf8")
  );
  const report = {
    libraries: {
      node: process.version,
      "pdf-parse": pdfParsePkg.version,
      "pdf-parse-v1": pdfParseV1Pkg.version,
    },
    fixtures: {},
  };

  const fixtures = fs.readdirSync(CORPUS).filter((f) => f.endsWith(".pdf")).sort();
  for (const name of fixtures) {
    const file = path.join(CORPUS, name);
    const entry = { size_bytes: fs.statSync(file).size };

    const v2 = await extractV2(file);
    entry.text_extraction = { "pdf-parse-v2": v2 };

    // v1 on every fixture: the migration evidence.
    const v1 = await extractV1(file);
    entry.v1_legacy = { status: v1.status, error: v1.error, chars: v1.chars, ms: v1.ms };

    const checks = {};
    if (name === "simple-text.pdf") {
      const normalized = v2.text.replace(/\s+/g, " ");
      checks.marker_found = { "pdf-parse-v2": normalized.includes(SIMPLE_MARKER) };

      // v1 vs v2 on the same file: the migration comparison.
      const v1 = await extractV1(file);
      checks.v1_vs_v2 = {
        v1: { numpages: v1.numpages, chars: v1.chars, ms: v1.ms, status: v1.status, error: v1.error },
        v2: { total: v2.total, chars: v2.chars, ms: v2.ms, status: v2.status },
      };

      // pdf-lib metadata and page count.
      const pdfDoc = await PDFDocument.load(fs.readFileSync(file));
      checks.pdf_lib = {
        pageCount: pdfDoc.getPageCount(),
        title: pdfDoc.getTitle() ?? null,
        author: pdfDoc.getAuthor() ?? null,
      };
    } else if (name === "invoice-bordered-table.pdf" || name === "borderless-table.pdf") {
      checks.table_v2 = await tablesV2(file);
    } else if (name === "two-column-paper.pdf") {
      checks.reading_order_ok = { "pdf-parse-v2": readingOrderOk(v2.text) };
    } else if (name === "broken-encoding-cid.pdf") {
      const expected = "Supplier statement March 2026";
      const words = expected.split(" ");
      const hits = words.filter((w) => v2.text.includes(w)).length;
      checks.visible_text_match_ratio = { "pdf-parse-v2": hits / words.length };
    } else if (name === "scanned-image-only.pdf") {
      // v2 emits "-- N of M --" page markers even when the page yields no
      // text at all, so emptiness must be tested after stripping them.
      const stripped = v2.text.replace(/-- \d+ of \d+ --/g, "").trim();
      checks.empty_extraction = { "pdf-parse-v2": stripped.length === 0 };
      checks.marker_chars = v2.chars;
    } else if (name === "encrypted.pdf") {
      checks.with_password = { "pdf-parse-v2": await extractV2(file, PASSWORD) };
    }
    entry.checks = checks;
    report.fixtures[name] = entry;
    console.log(
      `${name}: v2 ${v2.status} ${v2.chars}c/${v2.ms}ms${v2.error ? " (" + v2.error + ")" : ""}`
    );
  }

  const out = path.join(RESULTS, "node-results.json");
  fs.writeFileSync(out, JSON.stringify(report, null, 2));
  console.log("wrote " + out);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
