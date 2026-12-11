#!/usr/bin/env python3
"""Dependency-light upload validator used as the Python reference implementation."""

from __future__ import annotations

import argparse
import binascii
import hashlib
import io
import json
import re
import struct
import sys
import unicodedata
import zipfile
import zlib
from pathlib import Path
from xml.etree import ElementTree

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 25_000_000
MAX_ARCHIVE_UNCOMPRESSED_BYTES = 1024 * 1024
MAX_ARCHIVE_ENTRIES = 20
MAX_FILENAME_BYTES = 120
MAX_PNG_DECOMPRESSED_BYTES = 128 * 1024 * 1024

MIME_BY_EXTENSION = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "pdf": "application/pdf",
    "svg": "image/svg+xml",
    "zip": "application/zip",
}
DANGEROUS_INTERMEDIATE_EXTENSIONS = {
    "asp",
    "aspx",
    "bat",
    "cmd",
    "com",
    "exe",
    "jar",
    "jsp",
    "php",
    "ps1",
    "py",
    "scr",
    "sh",
}
WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{index}" for index in range(1, 10)),
    *(f"LPT{index}" for index in range(1, 10)),
}


def extension_for(filename: str) -> str:
    base = filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
    if "." not in base:
        return ""
    return base.rsplit(".", 1)[-1].lower()


def detect_binary_mime(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"PK\x03\x04") or data.startswith(b"PK\x05\x06"):
        return "application/zip"
    return None


def inflate_bounded(parts: list[bytes], cap: int) -> int:
    decompressor = zlib.decompressobj()
    total = 0
    for part in parts:
        total += len(decompressor.decompress(part, cap - total + 1))
        if total > cap:
            raise ValueError("decompressed image data cap exceeded")
    total += len(decompressor.flush())
    if total > cap:
        raise ValueError("decompressed image data cap exceeded")
    return total


def parse_png(data: bytes) -> dict:
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("missing PNG signature")
    offset = 8
    width = height = None
    color_type = bit_depth = interlace = None
    idat_parts: list[bytes] = []
    saw_iend = False
    has_exif = False

    while offset + 8 <= len(data):
        length = struct.unpack(">I", data[offset : offset + 4])[0]
        chunk_type = data[offset + 4 : offset + 8]
        end = offset + 8 + length + 4
        if end > len(data):
            raise ValueError("truncated PNG chunk")
        payload = data[offset + 8 : offset + 8 + length]
        expected_crc = struct.unpack(">I", data[offset + 8 + length : end])[0]
        actual_crc = binascii.crc32(chunk_type + payload) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            raise ValueError(f"CRC mismatch in {chunk_type.decode('latin1')}")

        if chunk_type == b"IHDR":
            if offset != 8 or length != 13:
                raise ValueError("IHDR must be the first 13-byte chunk")
            width, height, bit_depth, color_type, _compression, _filter, interlace = struct.unpack(
                ">IIBBBBB", payload
            )
        elif chunk_type == b"IDAT":
            idat_parts.append(payload)
        elif chunk_type == b"eXIf":
            has_exif = True
        elif chunk_type == b"IEND":
            saw_iend = True
            offset = end
            break
        offset = end

    if not saw_iend or width is None or height is None:
        raise ValueError("missing IHDR or IEND")
    if offset != len(data):
        raise ValueError("trailing bytes after IEND")
    if idat_parts:
        try:
            inflate_bounded(idat_parts, MAX_PNG_DECOMPRESSED_BYTES)
        except zlib.error as exc:
            raise ValueError("invalid compressed image data") from exc

    return {
        "width": width,
        "height": height,
        "bit_depth": bit_depth,
        "color_type": color_type,
        "interlace": interlace,
        "has_exif": has_exif,
    }


def jpeg_segments(data: bytes):
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("missing JPEG SOI")
    offset = 2
    while offset < len(data):
        if data[offset] != 0xFF:
            offset += 1
            continue
        while offset < len(data) and data[offset] == 0xFF:
            offset += 1
        if offset >= len(data):
            break
        marker = data[offset]
        offset += 1
        if marker in {0xD8, 0xD9} or 0xD0 <= marker <= 0xD7:
            yield marker, b"", offset
            if marker == 0xD9:
                return
            continue
        if offset + 2 > len(data):
            raise ValueError("truncated JPEG marker")
        length = struct.unpack(">H", data[offset : offset + 2])[0]
        if length < 2 or offset + length > len(data):
            raise ValueError("truncated JPEG segment")
        payload = data[offset + 2 : offset + length]
        yield marker, payload, offset + length
        offset += length
        if marker == 0xDA:
            if not data.endswith(b"\xff\xd9"):
                raise ValueError("missing JPEG EOI")
            return
    raise ValueError("missing JPEG EOI")


def parse_jpeg(data: bytes) -> dict:
    width = height = None
    has_exif = False
    for marker, payload, _end in jpeg_segments(data):
        if marker == 0xE1 and payload.startswith(b"Exif\x00\x00"):
            has_exif = True
        if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
            if len(payload) < 5:
                raise ValueError("truncated JPEG frame header")
            height = struct.unpack(">H", payload[1:3])[0]
            width = struct.unpack(">H", payload[3:5])[0]
    if not data.endswith(b"\xff\xd9"):
        raise ValueError("missing JPEG EOI")
    if width is None or height is None:
        raise ValueError("missing JPEG frame header")
    return {"width": width, "height": height, "has_exif": has_exif}


def validate_pdf_structure(data: bytes) -> None:
    if not data.startswith(b"%PDF-"):
        raise ValueError("missing PDF header")
    tail = data[-1024:]
    if b"%%EOF" not in tail:
        raise ValueError("missing PDF EOF marker")
    if b"startxref" not in tail:
        raise ValueError("missing startxref")
    if b"xref" not in data and b"/XRef" not in data:
        raise ValueError("missing xref table or stream")


def validate_svg(data: bytes) -> tuple[dict, str | None]:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("SVG is not valid UTF-8") from exc
    lowered = text.lower()
    if "<!doctype" in lowered or "<!entity" in lowered:
        return {"format": "svg"}, "doctype or entity declaration"
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as exc:
        raise ValueError("SVG is not well-formed XML") from exc
    if not root.tag.lower().endswith("svg"):
        raise ValueError("root element is not svg")

    if "<script" in lowered or "javascript:" in lowered or "<foreignobject" in lowered:
        return {"format": "svg"}, "active content"
    if re.search(r"\son[a-z]+\s*=", lowered):
        return {"format": "svg"}, "event handler attribute"
    hrefs = re.findall(r"(?:href|xlink:href)\s*=\s*['\"]([^'\"]+)['\"]", text, flags=re.IGNORECASE)
    for href in hrefs:
        if href.lower().startswith(("http://", "https://", "//")):
            return {"format": "svg"}, "external reference"
    return {"format": "svg"}, None


def is_symlink(info: zipfile.ZipInfo) -> bool:
    mode = (info.external_attr >> 16) & 0o170000
    return mode == 0o120000


def unsafe_archive_name(name: str) -> str | None:
    normalized = name.replace("\\", "/")
    if normalized.startswith("/") or re.match(r"^[A-Za-z]:/", normalized):
        return "absolute path"
    parts = [part for part in normalized.split("/") if part not in {"", "."}]
    if any(part == ".." for part in parts):
        return "path traversal"
    return None


def archive_result(entries: int, uncompressed_bytes: int) -> dict:
    return {
        "entries": entries,
        "uncompressed_bytes": uncompressed_bytes,
        "bytes_written_before_rejection": 0,
    }


def validate_archive(data: bytes) -> tuple[dict, str | None]:
    try:
        with zipfile.ZipFile(io.BytesIO(data), "r") as archive:
            infos = archive.infolist()
            if len(infos) > MAX_ARCHIVE_ENTRIES:
                return archive_result(len(infos), 0), "too many entries"

            total_uncompressed = 0
            inspected = []
            for info in infos:
                reason = unsafe_archive_name(info.filename)
                if reason:
                    return archive_result(len(inspected), total_uncompressed), f"unsafe entry name: {reason}"
                if is_symlink(info):
                    return archive_result(len(inspected), total_uncompressed), "symlink entry"
                if info.filename.lower().endswith(".zip"):
                    return archive_result(len(inspected), total_uncompressed), "nested archive"

                total_uncompressed += info.file_size
                if total_uncompressed > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
                    return archive_result(len(inspected), total_uncompressed), "uncompressed size cap exceeded"

                actual_size = 0
                try:
                    with archive.open(info, "r") as member:
                        while True:
                            chunk = member.read(64 * 1024)
                            if not chunk:
                                break
                            actual_size += len(chunk)
                            if actual_size > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
                                return archive_result(len(inspected), total_uncompressed), "uncompressed size cap exceeded"
                except (zipfile.BadZipFile, RuntimeError, zlib.error) as exc:
                    return archive_result(len(inspected), total_uncompressed), f"corrupt member: {exc}"
                inspected.append(info.filename)
            return archive_result(len(infos), total_uncompressed), None
    except zipfile.BadZipFile as exc:
        return archive_result(0, 0), f"bad zip file: {exc}"


def validate_filename(filename: str) -> str | None:
    if not filename or filename in {".", ".."}:
        return "empty or dot filename"
    if "/" in filename or "\\" in filename or "\x00" in filename:
        return "path separator or NUL"
    normalized = unicodedata.normalize("NFC", filename)
    if normalized != filename:
        return "filename is not Unicode NFC"
    if len(filename.encode("utf-8")) > MAX_FILENAME_BYTES:
        return "filename too long"
    if filename != filename.strip() or filename.endswith((".", " ")):
        return "trailing or leading normalization characters"
    for char in filename:
        if unicodedata.category(char) in {"Cc", "Cf"}:
            return "control or bidirectional override character"
    stem = filename.split(".", 1)[0].upper()
    if stem in WINDOWS_RESERVED_NAMES:
        return "reserved Windows device name"
    parts = [part.lower() for part in filename.split(".")]
    if any(part in DANGEROUS_INTERMEDIATE_EXTENSIONS for part in parts[:-1]):
        return "deceptive executable intermediate extension"
    return None


def layer_result(status: str, detail: str | None = None) -> dict:
    result = {"status": status}
    if detail:
        result["detail"] = detail
    return result


def validate_upload(path: Path, original_filename: str, declared_mime: str) -> dict:
    data = path.read_bytes()
    layers: dict[str, dict] = {}
    details: dict = {}
    reject_layer = None
    reason = None

    def reject(layer: str, detail: str) -> None:
        nonlocal reject_layer, reason
        reject_layer = layer
        reason = detail
        layers[layer] = layer_result("fail", detail)

    size = len(data)
    if size == 0:
        reject("size", "empty file")
    elif size > MAX_FILE_BYTES:
        reject("size", "file exceeds 5 MiB")
    else:
        layers["size"] = layer_result("pass")

    if reject_layer is None:
        filename_reason = validate_filename(original_filename)
        if filename_reason:
            reject("filename", filename_reason)
        else:
            layers["filename"] = layer_result("pass")

    ext = extension_for(original_filename)
    if reject_layer is None:
        if ext not in MIME_BY_EXTENSION:
            reject("extension", f"extension not allowed: {ext or '(none)'}")
        else:
            layers["extension"] = layer_result("pass")

    if reject_layer is None:
        expected_mime = MIME_BY_EXTENSION[ext]
        if declared_mime != expected_mime:
            reject("declared_mime", f"declared {declared_mime}, expected {expected_mime}")
        else:
            layers["declared_mime"] = layer_result("pass")

    detected_mime = detect_binary_mime(data)
    if reject_layer is None:
        expected_mime = MIME_BY_EXTENSION[ext]
        if ext == "svg":
            layers["magic_bytes"] = layer_result("pass", "text format; no binary signature")
        elif detected_mime != expected_mime:
            reject("magic_bytes", f"detected {detected_mime or 'unknown'}, expected {expected_mime}")
        else:
            layers["magic_bytes"] = layer_result("pass")

    parsed: dict = {}
    archive_policy: dict | None = None
    svg_problem: str | None = None
    if reject_layer is None:
        try:
            if ext == "png":
                parsed = parse_png(data)
            elif ext in {"jpg", "jpeg"}:
                parsed = parse_jpeg(data)
            elif ext == "pdf":
                validate_pdf_structure(data)
                parsed = {"format": "pdf"}
            elif ext == "zip":
                with zipfile.ZipFile(io.BytesIO(data), "r") as archive:
                    parsed = {"format": "zip", "entries": len(archive.infolist())}
            elif ext == "svg":
                parsed, svg_problem = validate_svg(data)
            layers["structure"] = layer_result("pass")
        except (ValueError, zipfile.BadZipFile, struct.error, zlib.error) as exc:
            reject("structure", str(exc))

    if reject_layer is None and ext in {"png", "jpg", "jpeg"}:
        pixels = int(parsed.get("width", 0)) * int(parsed.get("height", 0))
        details["pixels"] = pixels
        if pixels > MAX_PIXELS:
            reject("image_dimensions", f"{pixels} pixels exceeds {MAX_PIXELS}")
        else:
            layers["image_dimensions"] = layer_result("pass")

    if reject_layer is None and ext in {"png", "jpg", "jpeg"}:
        if parsed.get("has_exif"):
            reject("image_privacy", "EXIF metadata present; re-encode before accepting")
        else:
            layers["image_privacy"] = layer_result("pass")

    if reject_layer is None and ext == "svg":
        if svg_problem:
            reject("svg_content", svg_problem)
        else:
            layers["svg_content"] = layer_result("pass")

    if reject_layer is None and ext == "zip":
        archive_policy, archive_problem = validate_archive(data)
        details["archive_policy"] = archive_policy
        if archive_problem:
            reject("archive_policy", archive_problem)
        else:
            layers["archive_policy"] = layer_result("pass")

    ordered_layers = [
        "size",
        "filename",
        "extension",
        "declared_mime",
        "magic_bytes",
        "structure",
        "image_dimensions",
        "image_privacy",
        "svg_content",
        "archive_policy",
    ]
    for layer in ordered_layers:
        layers.setdefault(layer, layer_result("not_evaluated"))

    accepted = reject_layer is None
    return {
        "runtime": "python",
        "file": str(path),
        "original_filename": original_filename,
        "declared_mime": declared_mime,
        "size_bytes": size,
        "sha256": hashlib.sha256(data).hexdigest(),
        "accepted": accepted,
        "reject_layer": reject_layer,
        "reason": reason,
        "layers": layers,
        "archive_policy": details.get("archive_policy", archive_result(0, 0)),
        "pixels": details.get("pixels"),
        "storage_key": "generated-server-side" if accepted else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--original-filename")
    parser.add_argument("--original-filename-hex")
    parser.add_argument("--declared-mime", required=True)
    args = parser.parse_args()
    original_filename = args.original_filename
    if args.original_filename_hex:
        original_filename = bytes.fromhex(args.original_filename_hex).decode("utf-8")
    if not original_filename:
        parser.error("--original-filename or --original-filename-hex is required")
    result = validate_upload(args.file, original_filename, args.declared_mime)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
