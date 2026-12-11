"use strict";

const zlib = require("node:zlib");

const MAX_FILE_BYTES = 5 * 1024 * 1024;
const MAX_ARCHIVE_UNCOMPRESSED_BYTES = 1024 * 1024;
const MAX_ARCHIVE_ENTRIES = 20;

const MIME_BY_EXTENSION = {
  png: "image/png",
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  pdf: "application/pdf",
  svg: "image/svg+xml",
  zip: "application/zip",
};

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

function layerResult(status, detail = undefined) {
  return detail ? { status, detail } : { status };
}

function validateArchivePreflight(data) {
  let entries;
  try {
    entries = parseZipCentralDirectory(data);
  } catch (error) {
    return [archiveResult(0, 0), `bad zip file: ${error.message}`, []];
  }
  if (entries.length > MAX_ARCHIVE_ENTRIES) return [archiveResult(entries.length, 0), "too many entries", entries];

  let totalUncompressed = 0;
  let inspected = 0;
  for (const entry of entries) {
    const unsafe = unsafeArchiveName(entry.name);
    if (unsafe) return [archiveResult(inspected, totalUncompressed), `unsafe entry name: ${unsafe}`, entries];
    const mode = (entry.externalAttrs >>> 16) & 0o170000;
    if (mode === 0o120000) return [archiveResult(inspected, totalUncompressed), "symlink entry", entries];
    if (entry.name.toLowerCase().endsWith(".zip")) return [archiveResult(inspected, totalUncompressed), "nested archive", entries];

    totalUncompressed += entry.uncompressedSize;
    if (totalUncompressed > MAX_ARCHIVE_UNCOMPRESSED_BYTES) {
      return [archiveResult(inspected, totalUncompressed), "uncompressed size cap exceeded", entries];
    }
    inspected += 1;
  }
  return [archiveResult(entries.length, totalUncompressed), null, entries];
}

function validateTransport(data, originalFilename, declaredMime, filenameValidator = null) {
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

  if (!rejectLayer && filenameValidator) {
    const filenameReason = filenameValidator(originalFilename);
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

  return { size_bytes: size, extension: ext, accepted: rejectLayer === null, reject_layer: rejectLayer, reason, layers };
}

function validateUploadCore(data, originalFilename, declaredMime) {
  const result = validateTransport(data, originalFilename, declaredMime);
  let archivePolicy = archiveResult(0, 0);
  if (result.reject_layer === null && result.extension === "zip") {
    const archive = validateArchivePreflight(data);
    archivePolicy = archive[0];
    const archiveProblem = archive[1];
    if (archiveProblem) {
      result.reject_layer = "archive_policy";
      result.reason = archiveProblem;
      result.layers.archive_policy = layerResult("fail", archiveProblem);
    } else {
      result.layers.archive_policy = layerResult("pass");
    }
  }
  result.archive_policy = archivePolicy;
  result.accepted = result.reject_layer === null;
  return result;
}

module.exports = {
  MAX_ARCHIVE_UNCOMPRESSED_BYTES,
  MIME_BY_EXTENSION,
  archiveResult,
  detectBinaryMime,
  extensionFor,
  layerResult,
  parseZipCentralDirectory,
  validateArchivePreflight,
  validateTransport,
  validateUploadCore,
};
