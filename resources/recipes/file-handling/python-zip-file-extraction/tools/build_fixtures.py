"""Build bounded ZIP fixtures and a hash manifest for the lab."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path


def write_zip(path: Path, entries: list[tuple[str, bytes]]) -> None:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in entries:
            archive.writestr(name, content)


def build_fixtures(output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    write_zip(output / "basic.zip", [("reports/result.txt", b"pass")])
    write_zip(output / "traversal.zip", [("../escape.txt", b"blocked")])
    write_zip(output / "absolute.zip", [("/absolute.txt", b"blocked")])
    write_zip(output / "windows-drive.zip", [("C:/escape.txt", b"blocked")])
    write_zip(output / "dotted-name.zip", [("report..txt", b"valid")])
    write_zip(output / "duplicate.zip", [("result.txt", b"first"), ("result.txt", b"second")])
    write_zip(output / "too-many-entries.zip", [(f"{i}.txt", b"x") for i in range(5)])
    write_zip(output / "oversized.zip", [("large.txt", b"x" * 33)])
    write_zip(output / "nested.zip", [("inner.zip", b"not extracted")])
    write_zip(output / "ratio.zip", [("zeros.txt", b"\0" * 4096)])
    (output / "corrupt.zip").write_bytes(b"not a ZIP archive")

    cases = []
    for fixture in sorted(output.glob("*.zip")):
        expected = "accepted" if fixture.name in {"basic.zip", "dotted-name.zip"} else "rejected"
        content = fixture.read_bytes()
        cases.append(
            {
                "name": fixture.stem,
                "file": fixture.name,
                "expected": expected,
                "sha256": hashlib.sha256(content).hexdigest(),
                "compressed_bytes": len(content),
            }
        )
    manifest = {
        "generated": "2026-12-15",
        "policy": {
            "max_entries": 4,
            "max_total_size": 32,
            "max_compression_ratio": 50
        },
        "cases": cases
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    build_fixtures(Path(__file__).parents[1] / "fixtures")
    print("fixtures generated")
