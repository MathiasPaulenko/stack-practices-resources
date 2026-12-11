#!/usr/bin/env node
"use strict";

const fs = require("node:fs");
const zlib = require("node:zlib");

const MAX_FILE_BYTES = 5 * 1024 * 1024;
const MAX_PIXELS = 25_000_000;
const MAX_ARCHIVE_UNCOMPRESSED_BYTES = 1024 * 1024;
const MAX_ARCHIVE_ENTRIES = 20;
const MAX_FILENAME_BYTES = 120;
const MAX_PNG_DECOMPRESSED_BYTES = 128 * 1024 * 1024;

const MIME_BY_EXTENSION = {
  png: "image/png",
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  pdf: "application/pdf",
  svg: "image/svg+xml",
  zip: "application/zip",
};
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

function extensionFor(filename) {
  const base = filename.split(/[\\/]/).pop();
  const index = base.lastIndexOf(".");
  return index === -1 ? "" : base.slice(index + 1).toLowerCase();
}

function detectBinaryMime(data) {
  if (data.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]))) return "image/png";
  if (data.length >= 3 && data[0] === 0xff && data[1] === 0xd8 && data[2] === 0xff) return "image/jpeg";
  if (data.subarray(0, 5).toString("latin1") === "%PDF-") return "application/pdf";
  if ((data.length >= 4 && data.readUInt32LE(0) === 0x04034b50) || (data.length >= 4 && data.readUInt32LE(0) === 0x06054b50)) return "application/zip";
  return null;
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

function unsafeArchiveName(name) {
  const normalized = name.replace(/\\/g, "/");
  if (normalized.startsWith("/") || /^[A-Za-z]:\//.test(normalized)) return "absolute path";
  if (normalized.split("/").includes("..")) return "path traversal";
  return null;
}

function archiveResult(entries, uncompressedBytes) {
  return { entries, uncompressed_bytes: uncompressedBytes, bytes_written_before_rejection: 0 };
}

function parseZipCentralDirectory(data) {
  const minOffset = Math.max(0, data.length - 65558);
  let eocd = -1;
  for (let index = data.length - 22; index >= minOffset; index -= 1) {
    if (data.readUInt32LE(index) === 0x06054b50) {
      eocd = index;
      break;
    }
  }
  if (eocd === -1) throw new Error("bad zip file: missing end of central directory");
  const count = data.readUInt16LE(eocd + 10);
  let offset = data.readUInt32LE(eocd + 16);
  const entries = [];
  for (let index = 0; index < count; index += 1) {
    if (offset + 46 > data.length || data.readUInt32LE(offset) !== 0x02014b50) {
      throw new Error("bad zip file: corrupt central directory");
    }
    const method = data.readUInt16LE(offset + 10);
    const crc = data.readUInt32LE(offset + 16);
    const compressedSize = data.readUInt32LE(offset + 20);
    const uncompressedSize = data.readUInt32LE(offset + 24);
    const filenameLength = data.readUInt16LE(offset + 28);
    const extraLength = data.readUInt16LE(offset + 30);
    const commentLength = data.readUInt16LE(offset + 32);
    const externalAttrs = data.readUInt32LE(offset + 38);
    const localOffset = data.readUInt32LE(offset + 42);
    const name = data.toString("utf8", offset + 46, offset + 46 + filenameLength);
    entries.push({ name, method, crc, compressedSize, uncompressedSize, externalAttrs, localOffset });
    offset += 46 + filenameLength + extraLength + commentLength;
  }
  return entries;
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
  let entries;
  try {
    entries = parseZipCentralDirectory(data);
  } catch (error) {
    return [archiveResult(0, 0), `bad zip file: ${error.message}`];
  }
  if (entries.length > MAX_ARCHIVE_ENTRIES) return [archiveResult(entries.length, 0), "too many entries"];

  let totalUncompressed = 0;
  let inspected = 0;
  for (const entry of entries) {
    const unsafe = unsafeArchiveName(entry.name);
    if (unsafe) return [archiveResult(inspected, totalUncompressed), `unsafe entry name: ${unsafe}`];
    const mode = (entry.externalAttrs >>> 16) & 0o170000;
    if (mode === 0o120000) return [archiveResult(inspected, totalUncompressed), "symlink entry"];
    if (entry.name.toLowerCase().endsWith(".zip")) return [archiveResult(inspected, totalUncompressed), "nested archive"];

    totalUncompressed += entry.uncompressedSize;
    if (totalUncompressed > MAX_ARCHIVE_UNCOMPRESSED_BYTES) {
      return [archiveResult(inspected, totalUncompressed), "uncompressed size cap exceeded"];
    }
    try {
      inflateZipMember(data, entry, MAX_ARCHIVE_UNCOMPRESSED_BYTES - totalUncompressed + entry.uncompressedSize);
    } catch (error) {
      return [archiveResult(inspected, totalUncompressed), `corrupt member: ${error.message}`];
    }
    inspected += 1;
  }
  return [archiveResult(entries.length, totalUncompressed), null];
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

function layerResult(status, detail = undefined) {
  return detail ? { status, detail } : { status };
}

function validateUpload(filePath, originalFilename, declaredMime) {
  const data = fs.readFileSync(filePath);
  const layers = {};
  let rejectLayer = null;
  let reason = null;
  const reject = (layer, detail) => {
    rejectLayer = layer;
    reason = detail;
    layers[layer] = layerResult("fail", detail);
  };

  const size = data.length;
  if (size === 0) reject("size", "empty file");
  else if (size > MAX_FILE_BYTES) reject("size", "file exceeds 5 MiB");
  else layers.size = layerResult("pass");

  if (!rejectLayer) {
    const filenameReason = validateFilename(originalFilename);
    if (filenameReason) reject("filename", filenameReason);
    else layers.filename = layerResult("pass");
  }

  const ext = extensionFor(originalFilename);
  if (!rejectLayer) {
    if (!MIME_BY_EXTENSION[ext]) reject("extension", `extension not allowed: ${ext || "(none)"}`);
    else layers.extension = layerResult("pass");
  }

  if (!rejectLayer) {
    const expectedMime = MIME_BY_EXTENSION[ext];
    if (declaredMime !== expectedMime) reject("declared_mime", `declared ${declaredMime}, expected ${expectedMime}`);
    else layers.declared_mime = layerResult("pass");
  }

  if (!rejectLayer) {
    const detectedMime = detectBinaryMime(data);
    const expectedMime = MIME_BY_EXTENSION[ext];
    if (ext === "svg") layers.magic_bytes = layerResult("pass", "text format; no binary signature");
    else if (detectedMime !== expectedMime) reject("magic_bytes", `detected ${detectedMime || "unknown"}, expected ${expectedMime}`);
    else layers.magic_bytes = layerResult("pass");
  }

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
    size_bytes: size,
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
