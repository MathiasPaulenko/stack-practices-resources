#!/usr/bin/env python3
"""Verify that re-encoding removes the test image's EXIF/GPS metadata."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

GPS_IFD_TAG = 0x8825


def inspect(path: Path) -> dict:
    with Image.open(path) as image:
        exif = image.getexif()
        gps = exif.get_ifd(GPS_IFD_TAG) if GPS_IFD_TAG in exif else {}
        return {
            "path": str(path),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "size_bytes": path.stat().st_size,
            "format": image.format,
            "width": image.width,
            "height": image.height,
            "has_exif": bool(exif),
            "has_gps": bool(gps),
            "gps_keys": sorted(str(key) for key in gps.keys()),
        }


def reencode_without_metadata(source: Path, target: Path) -> None:
    with Image.open(source) as image:
        clean = Image.new("RGB", image.size)
        clean.paste(image.convert("RGB"))
        target.parent.mkdir(parents=True, exist_ok=True)
        clean.save(target, format="JPEG", quality=90)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("reencoded", type=Path)
    args = parser.parse_args()

    before = inspect(args.source)
    reencode_without_metadata(args.source, args.reencoded)
    after = inspect(args.reencoded)
    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "command": f"python tools/verify_exif.py {args.source} {args.report} {args.reencoded}",
        "before": before,
        "after": after,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        f"exif before={before['has_exif']} gps_before={before['has_gps']} "
        f"exif_after={after['has_exif']} gps_after={after['has_gps']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
