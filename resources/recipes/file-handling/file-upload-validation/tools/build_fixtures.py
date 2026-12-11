#!/usr/bin/env python3
"""Build the adversarial upload corpus used by the validation lab."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import struct
import sys
import zipfile
import zlib
from datetime import datetime, timezone
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # pragma: no cover - dependency failure is clearer at runtime
    Image = None

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
FIXED_ZIP_DATE = (1980, 1, 1, 0, 0, 0)


def png_chunk(chunk_type: bytes, payload: bytes) -> bytes:
    return (
        struct.pack(">I", len(payload))
        + chunk_type
        + payload
        + struct.pack(">I", zlib.crc32(chunk_type + payload) & 0xFFFFFFFF)
    )


def write_png(path: Path, width: int, height: int, rgb: bytes = b"\x20\x80\xc0") -> None:
    compressor = zlib.compressobj(level=9)
    row = b"\x00" + rgb * width
    compressed_parts = []
    for _ in range(height):
        compressed_parts.append(compressor.compress(row))
    compressed_parts.append(compressor.flush())
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    data = (
        PNG_SIGNATURE
        + png_chunk(b"IHDR", ihdr)
        + png_chunk(b"IDAT", b"".join(compressed_parts))
        + png_chunk(b"IEND", b"")
    )
    path.write_bytes(data)


def write_jpeg(path: Path, with_exif: bool = False) -> None:
    if Image is None:
        raise RuntimeError("Pillow is required to build JPEG fixtures")
    image = Image.new("RGB", (16, 16))
    pixels = image.load()
    for y in range(16):
        for x in range(16):
            checker = 36 if ((x // 4) + (y // 4)) % 2 else 0
            pixels[x, y] = (150 + x * 5 - checker, 44 + y * 6, 52 + checker)
    if not with_exif:
        image.save(path, format="JPEG", quality=85)
        return

    exif = Image.Exif()
    gps_ifd = {
        0: b"\x02\x03\x00\x00",
        1: "N",
        2: (1, 1),
        3: "W",
        4: (1, 1),
    }
    exif[0x8825] = gps_ifd
    image.save(path, format="JPEG", quality=85, exif=exif)


def write_pdf(path: Path) -> None:
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 10 10] >>\nendobj\n",
    ]
    output = io.BytesIO()
    output.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(output.tell())
        output.write(obj)
    xref_offset = output.tell()
    output.write(f"xref\n0 {len(objects) + 1}\n".encode())
    output.write(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.write(f"{offset:010d} 00000 n \n".encode())
    output.write(
        f"trailer\n<< /Root 1 0 R /Size {len(objects) + 1} >>\nstartxref\n{xref_offset}\n%%EOF\n".encode()
    )
    path.write_bytes(output.getvalue())


def write_zip(path: Path, entries: list[tuple[str, bytes]], symlink: bool = False) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, payload in entries:
            info = zipfile.ZipInfo(name, date_time=FIXED_ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, payload)
        if symlink:
            info = zipfile.ZipInfo("benign-link", date_time=FIXED_ZIP_DATE)
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o120777 << 16
            archive.writestr(info, b"/tmp/target")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(out_dir: Path) -> dict:
    files_dir = out_dir / "files"
    files_dir.mkdir(parents=True, exist_ok=True)

    write_png(files_dir / "valid-png.png", 16, 16)
    write_png(files_dir / "pixel-flood.png", 5200, 5000)
    write_jpeg(files_dir / "valid-jpeg.jpg", with_exif=False)
    write_jpeg(files_dir / "exif-gps.jpg", with_exif=True)
    write_pdf(files_dir / "valid.pdf")

    valid_png = (files_dir / "valid-png.png").read_bytes()
    (files_dir / "zero-byte.png").write_bytes(b"")
    (files_dir / "truncated-png.png").write_bytes(valid_png[:24])
    (files_dir / "magic-only-png.png").write_bytes(PNG_SIGNATURE + b"not-a-real-png")
    (files_dir / "text-as-png.png").write_bytes(b"This is plain text, not an image.\n")

    (files_dir / "safe.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16">'
        '<rect width="16" height="16" fill="#37c"/></svg>\n',
        encoding="utf-8",
    )
    (files_dir / "script.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><script>alert("xss")</script></svg>\n',
        encoding="utf-8",
    )
    (files_dir / "external.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
        '<image xlink:href="https://example.invalid/pixel.png" width="16" height="16"/></svg>\n',
        encoding="utf-8",
    )

    (files_dir / "entity.svg").write_text(
        '<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        '<svg xmlns="http://www.w3.org/2000/svg"><text>&xxe;</text></svg>\n',
        encoding="utf-8",
    )
    write_zip(files_dir / "valid-archive.zip", [("readme.txt", b"small safe archive\n")])
    write_zip(files_dir / "zip-slip.zip", [("../evil.txt", b"written outside the target\n")])
    write_zip(files_dir / "zip-bomb.zip", [("zeros.bin", b"\x00" * (2 * 1024 * 1024))])
    write_zip(
        files_dir / "zip-too-many-entries.zip",
        [(f"entry-{index:02d}.txt", b"x") for index in range(21)],
    )
    write_zip(files_dir / "zip-symlink.zip", [("readme.txt", b"safe\n")], symlink=True)

    def entry(
        fixture_id: str,
        filename: str,
        original_filename: str,
        declared_mime: str,
        kind: str,
        note: str,
    ) -> dict:
        path = files_dir / filename
        return {
            "id": fixture_id,
            "path": f"files/{filename}",
            "original_filename": original_filename,
            "declared_mime": declared_mime,
            "kind": kind,
            "sha256": sha256_file(path),
            "size_bytes": path.stat().st_size,
            "note": note,
        }

    fixtures = [
        entry("valid-png", "valid-png.png", "valid-png.png", "image/png", "valid", "Small valid PNG"),
        entry("valid-jpeg", "valid-jpeg.jpg", "valid-jpeg.jpg", "image/jpeg", "valid", "Small valid JPEG"),
        entry("valid-pdf", "valid.pdf", "valid.pdf", "application/pdf", "valid", "Minimal valid PDF"),
        entry("valid-svg", "safe.svg", "safe.svg", "image/svg+xml", "valid", "SVG without active content or external references"),
        entry("valid-archive", "valid-archive.zip", "valid-archive.zip", "application/zip", "valid", "Small archive within limits"),
        entry("zero-byte-png", "zero-byte.png", "zero-byte.png", "image/png", "invalid", "Empty file"),
        entry("honest-text-as-png", "text-as-png.png", "text-as-png.png", "text/plain", "invalid", "Plain text honestly declared as text/plain"),
        entry("renamed-text-as-png", "text-as-png.png", "text-as-png.png", "image/png", "invalid", "Plain text renamed and declared as PNG"),
        entry("truncated-png", "truncated-png.png", "truncated-png.png", "image/png", "invalid", "PNG cut after the first bytes"),
        entry("magic-only-png", "magic-only-png.png", "magic-only-png.png", "image/png", "invalid", "PNG signature followed by junk"),
        entry("pixel-flood-png", "pixel-flood.png", "pixel-flood.png", "image/png", "invalid", "Valid PNG whose dimensions exceed the pixel budget"),
        entry("exif-gps-jpeg", "exif-gps.jpg", "exif-gps.jpg", "image/jpeg", "invalid", "JPEG carrying test GPS EXIF metadata"),
        entry("svg-script", "script.svg", "script.svg", "image/svg+xml", "invalid", "SVG with a script element"),
        entry("svg-external-reference", "external.svg", "external.svg", "image/svg+xml", "invalid", "SVG with an external image reference"),
        entry("svg-entity", "entity.svg", "entity.svg", "image/svg+xml", "invalid", "SVG with a doctype and entity declaration"),
        entry("zip-slip", "zip-slip.zip", "zip-slip.zip", "application/zip", "invalid", "Archive entry escaping the target directory"),
        entry("zip-bomb", "zip-bomb.zip", "zip-bomb.zip", "application/zip", "invalid", "Small archive expanding beyond the uncompressed cap"),
        entry("zip-too-many-entries", "zip-too-many-entries.zip", "zip-too-many-entries.zip", "application/zip", "invalid", "Archive with more entries than the policy allows"),
        entry("zip-symlink", "zip-symlink.zip", "zip-symlink.zip", "application/zip", "invalid", "Archive containing a symlink entry"),
        entry("php-double-extension", "valid-png.png", "evil.php.png", "image/png", "invalid", "Valid PNG with a deceptive executable intermediate extension"),
        entry("path-separator-filename", "valid-png.png", "../valid.png", "image/png", "invalid", "Valid PNG whose client filename contains traversal"),
        entry("windows-reserved-filename", "valid-png.png", "CON.png", "image/png", "invalid", "Valid PNG using a reserved Windows device name"),
        entry("unicode-rlo-filename", "valid-png.png", "invoice_\u202egnp.png", "image/png", "invalid", "Valid PNG using a right-to-left override character"),
        entry("trailing-dot-filename", "valid-png.png", "valid.png.", "image/png", "invalid", "Valid PNG with a trailing dot normalized away by Windows"),
    ]

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "generator": "tools/build_fixtures.py",
        "policy": {
            "max_file_bytes": 5 * 1024 * 1024,
            "max_pixels": 25_000_000,
            "max_archive_uncompressed_bytes": 1024 * 1024,
            "max_archive_entries": 20,
            "allowed_extensions": ["jpg", "jpeg", "pdf", "png", "svg", "zip"],
        },
        "fixtures": fixtures,
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="fixtures", type=Path)
    args = parser.parse_args()
    manifest = build(args.out)
    print(f"built {len(manifest['fixtures'])} fixtures in {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
