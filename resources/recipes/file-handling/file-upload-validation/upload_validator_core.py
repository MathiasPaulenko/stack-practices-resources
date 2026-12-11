"""Copy-pasteable core upload validation pipeline.

The module validates size, extension, declared MIME, magic bytes, and archive
preflight policy. It never extracts archive members to disk.
"""

from __future__ import annotations

import io
import re
import zipfile

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_ARCHIVE_UNCOMPRESSED_BYTES = 1024 * 1024
MAX_ARCHIVE_ENTRIES = 20

MIME_BY_EXTENSION = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "pdf": "application/pdf",
    "svg": "image/svg+xml",
    "zip": "application/zip",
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


def validate_archive_preflight(data: bytes) -> tuple[dict, str | None]:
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

                inspected.append(info.filename)
            return archive_result(len(infos), total_uncompressed), None
    except zipfile.BadZipFile as exc:
        return archive_result(0, 0), f"bad zip file: {exc}"


def layer_result(status: str, detail: str | None = None) -> dict:
    result = {"status": status}
    if detail:
        result["detail"] = detail
    return result


def validate_transport(
    data: bytes, original_filename: str, declared_mime: str, filename_validator=None
) -> dict:
    layers: dict[str, dict] = {}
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

    if reject_layer is None and filename_validator is not None:
        filename_reason = filename_validator(original_filename)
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

    return {
        "size_bytes": size,
        "extension": ext,
        "accepted": reject_layer is None,
        "reject_layer": reject_layer,
        "reason": reason,
        "layers": layers,
    }


def validate_upload_core(data: bytes, original_filename: str, declared_mime: str) -> dict:
    result = validate_transport(data, original_filename, declared_mime)
    archive_policy = archive_result(0, 0)
    if result["reject_layer"] is None and result["extension"] == "zip":
        archive_policy, archive_problem = validate_archive_preflight(data)
        if archive_problem:
            result["reject_layer"] = "archive_policy"
            result["reason"] = archive_problem
            result["layers"]["archive_policy"] = layer_result("fail", archive_problem)
        else:
            result["layers"]["archive_policy"] = layer_result("pass")
    result["archive_policy"] = archive_policy
    result["accepted"] = result["reject_layer"] is None
    return result
