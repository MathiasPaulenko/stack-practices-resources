#!/usr/bin/env node
"use strict";

const fs = require("node:fs");
const zlib = require("node:zlib");
const {
  MAX_ARCHIVE_UNCOMPRESSED_BYTES,
  archiveResult,
  detectBinaryMime,
  extensionFor,
  layerResult,
  parseZipCentralDirectory,
  validateArchivePreflight,
  validateTransport,
} = require("./upload_validator_core");

const MAX_PIXELS = 25_000_000;
const MAX_FILENAME_BYTES = 120;
const MAX_PNG_DECOMPRESSED_BYTES = 128 * 1024 * 1024;

const DANGEROUS_INTERMEDIATE_EXTENSIONS = new Set([
  "asp", "aspx", "bat", "cmd", "com", "exe", "jar", "jsp", "php", "ps1", "py", "scr", "sh",
]);
const WINDOWS_RESERVED_NAMES = new Set([
  "CON", "PRN", "AUX", "NUL",
  ...Array.from({ length: 9 }, (_, index) => `COM${index + 1}`),
  ...Array.from({ length: 9 }, (_, index) => `LPT${index + 1}`),
]);

function crc32(buffer) {
  return zlib.crc32(buffer) >>> 0;
}

function inflateBounded(parts, cap) {
  const compressed = Buffer.concat(parts);
  try {
    zlib.inflateSync(compressed, { maxOutputLength: cap + 1 });
  } catch (error) {
    throw new Error(`invalid or overlarge compressed image data: ${error.message}`);
  }
}

function parsePng(data) {
  const signature = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  if (data.length < 8 || !data.subarray(0, 8).equals(signature)) throw new Error("missing PNG signature");

  let offset = 8;
  let width = null;
  let height = null;
  let sawIend = false;
  let hasExif = false;
  const idatParts = [];

  while (offset + 8 <= data.length) {
    const length = data.readUInt32BE(offset);
    const type = data.toString("latin1", offset + 4, offset + 8);
    const end = offset + 8 + length + 4;
    if (end > data.length) throw new Error("truncated PNG chunk");
    const payload = data.subarray(offset + 8, offset + 8 + length);
    const expectedCrc = data.readUInt32BE(offset + 8 + length);
    const actualCrc = crc32(Buffer.concat([Buffer.from(type, "latin1"), payload]));
    if (actualCrc !== expectedCrc) throw new Error(`CRC mismatch in ${type}`);

    if (type === "IHDR") {
      if (offset !== 8 || length !== 13) throw new Error("IHDR must be the first 13-byte chunk");
      width = payload.readUInt32BE(0);
      height = payload.readUInt32BE(4);
    } else if (type === "IDAT") {
      idatParts.push(Buffer.from(payload));
    } else if (type === "eXIf") {
      hasExif = true;
    } else if (type === "IEND") {
      sawIend = true;
      offset = end;
      break;
    }
    offset = end;
  }

  if (!sawIend || width === null || height === null) throw new Error("missing IHDR or IEND");
  if (offset !== data.length) throw new Error("trailing bytes after IEND");
  if (idatParts.length) inflateBounded(idatParts, MAX_PNG_DECOMPRESSED_BYTES);
  return { width, height, hasExif };
}

function* jpegSegments(data) {
  if (data.length < 2 || data[0] !== 0xff || data[1] !== 0xd8) throw new Error("missing JPEG SOI");
  let offset = 2;
  while (offset < data.length) {
    if (data[offset] !== 0xff) {
      offset += 1;
      continue;
    }
    while (offset < data.length && data[offset] === 0xff) offset += 1;
    if (offset >= data.length) break;
    const marker = data[offset];
    offset += 1;
    if (marker === 0xd8 || marker === 0xd9 || (marker >= 0xd0 && marker <= 0xd7)) {
      yield { marker, payload: Buffer.alloc(0) };
      if (marker === 0xd9) return;
      continue;
    }
    if (offset + 2 > data.length) throw new Error("truncated JPEG marker");
    const length = data.readUInt16BE(offset);
    if (length < 2 || offset + length > data.length) throw new Error("truncated JPEG segment");
    yield { marker, payload: data.subarray(offset + 2, offset + length) };
    offset += length;
    if (marker === 0xda) {
      if (!(data[data.length - 2] === 0xff && data[data.length - 1] === 0xd9)) throw new Error("missing JPEG EOI");
      return;
    }
  }
  throw new Error("missing JPEG EOI");
}

function parseJpeg(data) {
  let width = null;
  let height = null;
  let hasExif = false;
  const frameMarkers = new Set([0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf]);
  for (const { marker, payload } of jpegSegments(data)) {
    if (marker === 0xe1 && payload.subarray(0, 6).toString("latin1") === "Exif\0\0") hasExif = true;
    if (frameMarkers.has(marker)) {
      if (payload.length < 5) throw new Error("truncated JPEG frame header");
      height = payload.readUInt16BE(1);
      width = payload.readUInt16BE(3);
    }
  }
  if (!(data[data.length - 2] === 0xff && data[data.length - 1] === 0xd9)) throw new Error("missing JPEG EOI");
  if (width === null || height === null) throw new Error("missing JPEG frame header");
  return { width, height, hasExif };
}

function validatePdfStructure(data) {
  const text = data.toString("latin1");
  if (!text.startsWith("%PDF-")) throw new Error("missing PDF header");
  const tail = text.slice(-1024);
  if (!tail.includes("%%EOF")) throw new Error("missing PDF EOF marker");
  if (!tail.includes("startxref")) throw new Error("missing startxref");
  if (!text.includes("xref") && !text.includes("/XRef")) throw new Error("missing xref table or stream");
}

function validateSvg(data) {
  let text;
  try {
    text = data.toString("utf8");
    if (text.includes("\ufffd")) throw new Error("replacement character");
  } catch {
    throw new Error("SVG is not valid UTF-8");
  }
  const loweredForEntities = text.toLowerCase();
  if (loweredForEntities.includes("<!doctype") || loweredForEntities.includes("<!entity")) {
    return { problem: "doctype or entity declaration" };
  }
  if (!/<svg(?:\s|>)/i.test(text)) throw new Error("root element is not svg");
  if (!/<\/svg>\s*$/i.test(text) && !/<svg[^>]*\/>\s*$/i.test(text)) throw new Error("SVG is not well-formed XML");

  const lowered = text.toLowerCase();
  if (lowered.includes("<script") || lowered.includes("javascript:") || lowered.includes("<foreignobject")) {
    return { problem: "active content" };
  }
  if (/\son[a-z]+\s*=/i.test(text)) return { problem: "event handler attribute" };
  const hrefs = [...text.matchAll(/(?:href|xlink:href)\s*=\s*['"]([^'"]+)['"]/gi)].map((match) => match[1]);
  if (hrefs.some((href) => /^(https?:)?\/\//i.test(href))) return { problem: "external reference" };
  return { problem: null };
}

function inflateZipMember(data, entry, remainingCap) {
  if (entry.localOffset + 30 > data.length || data.readUInt32LE(entry.localOffset) !== 0x04034b50) {
    throw new Error("corrupt local header");
  }
  const filenameLength = data.readUInt16LE(entry.localOffset + 26);
  const extraLength = data.readUInt16LE(entry.localOffset + 28);
  const start = entry.localOffset + 30 + filenameLength + extraLength;
  const compressed = data.subarray(start, start + entry.compressedSize);
  let output;
  if (entry.method === 0) {
    output = Buffer.from(compressed);
  } else if (entry.method === 8) {
    output = zlib.inflateRawSync(compressed, { maxOutputLength: Math.min(entry.uncompressedSize + 1, remainingCap + 1) });
  } else {
    throw new Error(`unsupported compression method ${entry.method}`);
  }
  if (output.length !== entry.uncompressedSize) throw new Error("uncompressed size mismatch");
  if ((crc32(output) >>> 0) !== entry.crc) throw new Error("member CRC mismatch");
  return output.length;
}

function validateArchive(data) {
  const preflight = validateArchivePreflight(data);
  if (preflight[1]) return [preflight[0], preflight[1]];

  const entries = preflight[2];
  for (let index = 0; index < entries.length; index += 1) {
    const entry = entries[index];
    const totalUncompressed = entries.slice(0, index + 1).reduce((total, item) => total + item.uncompressedSize, 0);
    try {
      inflateZipMember(data, entry, MAX_ARCHIVE_UNCOMPRESSED_BYTES - totalUncompressed + entry.uncompressedSize);
    } catch (error) {
      return [archiveResult(index, totalUncompressed), `corrupt member: ${error.message}`];
    }
  }
  return [preflight[0], null];
}

function validateFilename(filename) {
  if (!filename || filename === "." || filename === "..") return "empty or dot filename";
  if (/[/\\\0]/.test(filename)) return "path separator or NUL";
  if (filename.normalize("NFC") !== filename) return "filename is not Unicode NFC";
  if (Buffer.byteLength(filename, "utf8") > MAX_FILENAME_BYTES) return "filename too long";
  if (filename !== filename.trim() || /[. ]$/.test(filename)) return "trailing or leading normalization characters";
  if (/[\p{Cc}\p{Cf}]/u.test(filename)) return "control or bidirectional override character";
  const stem = filename.split(".", 1)[0].toUpperCase();
  if (WINDOWS_RESERVED_NAMES.has(stem)) return "reserved Windows device name";
  const parts = filename.split(".").map((part) => part.toLowerCase());
  if (parts.slice(0, -1).some((part) => DANGEROUS_INTERMEDIATE_EXTENSIONS.has(part))) {
    return "deceptive executable intermediate extension";
  }
  return null;
}

function validateUpload(filePath, originalFilename, declaredMime) {
  const data = fs.readFileSync(filePath);
  const transport = validateTransport(data, originalFilename, declaredMime, validateFilename);
  const layers = { ...transport.layers };
  let rejectLayer = transport.reject_layer;
  let reason = transport.reason;
  const ext = transport.extension;
  const reject = (layer, detail) => {
    rejectLayer = layer;
    reason = detail;
    layers[layer] = layerResult("fail", detail);
  };

  let parsed = {};
  let svgProblem = null;
  if (!rejectLayer) {
    try {
      if (ext === "png") parsed = parsePng(data);
      else if (ext === "jpg" || ext === "jpeg") parsed = parseJpeg(data);
      else if (ext === "pdf") validatePdfStructure(data);
      else if (ext === "zip") parseZipCentralDirectory(data);
      else if (ext === "svg") {
        const svg = validateSvg(data);
        svgProblem = svg.problem;
      }
      layers.structure = layerResult("pass");
    } catch (error) {
      reject("structure", error.message);
    }
  }

  let pixels = null;
  if (!rejectLayer && (ext === "png" || ext === "jpg" || ext === "jpeg")) {
    pixels = parsed.width * parsed.height;
    if (pixels > MAX_PIXELS) reject("image_dimensions", `${pixels} pixels exceeds ${MAX_PIXELS}`);
    else layers.image_dimensions = layerResult("pass");
  }

  if (!rejectLayer && (ext === "png" || ext === "jpg" || ext === "jpeg")) {
    if (parsed.hasExif) reject("image_privacy", "EXIF metadata present; re-encode before accepting");
    else layers.image_privacy = layerResult("pass");
  }

  if (!rejectLayer && ext === "svg") {
    if (svgProblem) reject("svg_content", svgProblem);
    else layers.svg_content = layerResult("pass");
  }

  let archivePolicy = archiveResult(0, 0);
  if (!rejectLayer && ext === "zip") {
    const archive = validateArchive(data);
    archivePolicy = archive[0];
    const archiveProblem = archive[1];
    if (archiveProblem) reject("archive_policy", archiveProblem);
    else layers.archive_policy = layerResult("pass");
  }

  for (const layer of [
    "size", "filename", "extension", "declared_mime", "magic_bytes", "structure",
    "image_dimensions", "image_privacy", "svg_content", "archive_policy",
  ]) {
    if (!layers[layer]) layers[layer] = layerResult("not_evaluated");
  }

  return {
    runtime: "nodejs",
    original_filename: originalFilename,
    declared_mime: declaredMime,
    size_bytes: transport.size_bytes,
    accepted: rejectLayer === null,
    reject_layer: rejectLayer,
    reason,
    layers,
    archive_policy: archivePolicy,
    pixels,
    storage_key: rejectLayer === null ? "generated-server-side" : null,
  };
}

function parseArgs(argv) {
  const args = { file: argv[2] };
  for (let index = 3; index < argv.length; index += 2) {
    args[argv[index].replace(/^--/, "").replace(/-([a-z])/g, (_, char) => char.toUpperCase())] = argv[index + 1];
  }
  return args;
}

if (require.main === module) {
  const args = parseArgs(process.argv);
  const originalFilename = args.originalFilenameHex
    ? Buffer.from(args.originalFilenameHex, "hex").toString("utf8")
    : args.originalFilename;
  const result = validateUpload(args.file, originalFilename, args.declaredMime);
  process.stdout.write(`${JSON.stringify(result)}\n`);
}

module.exports = { validateUpload };
