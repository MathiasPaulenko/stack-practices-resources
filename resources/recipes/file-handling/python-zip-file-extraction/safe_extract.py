"""Bounded ZIP extraction with a reproducible security test surface."""

from __future__ import annotations

import argparse
import json
import posixpath
import shutil
import tempfile
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path


class UnsafeArchiveError(ValueError):
    """Raised when an archive violates the configured extraction policy."""


@dataclass(frozen=True)
class ExtractionReport:
    decision: str
    reason: str
    bytes_written_before_rejection: int
    files_created: int


def normalize_member(name: str) -> tuple[str, bool]:
    """Validate a ZIP member path and return its normalized name and type."""
    normalized = name.replace("\\", "/")
    is_directory = normalized.endswith("/")
    raw_parts = normalized.split("/")
    if ".." in raw_parts:
        raise UnsafeArchiveError(f"unsafe path: {name}")
    normalized = posixpath.normpath(normalized)
    if normalized in {"", "."} and is_directory:
        return "", True
    if normalized.startswith("/") or normalized == ".." or normalized.startswith("../"):
        raise UnsafeArchiveError(f"unsafe path: {name}")
    if len(normalized) >= 2 and normalized[1] == ":":
        raise UnsafeArchiveError(f"drive path: {name}")
    parts = [part for part in normalized.split("/") if part not in {"", "."}]
    return "/".join(parts), is_directory


def inspect_members(
    archive: zipfile.ZipFile,
    *,
    max_entries: int,
    max_total_size: int,
    max_compression_ratio: float,
) -> list[tuple[zipfile.ZipInfo, str, bool]]:
    """Validate the central directory before creating the destination."""
    infos = archive.infolist()
    if len(infos) > max_entries:
        raise UnsafeArchiveError(
            f"too many entries: {len(infos)} (max {max_entries})"
        )

    seen: set[str] = set()
    total_declared = 0
    inspected: list[tuple[zipfile.ZipInfo, str, bool]] = []
    for info in infos:
        member, is_directory = normalize_member(info.filename)
        if not member:
            continue
        if member in seen:
            raise UnsafeArchiveError(f"duplicate entry: {member}")
        seen.add(member)
        if info.compress_size == 0 and info.file_size > 0:
            raise UnsafeArchiveError(f"invalid compressed size: {member}")
        if (
            info.compress_size > 0
            and info.file_size / info.compress_size > max_compression_ratio
        ):
            raise UnsafeArchiveError(f"compression ratio too high: {member}")
        total_declared += info.file_size
        if total_declared > max_total_size:
            raise UnsafeArchiveError(
                f"declared size too large: {total_declared} bytes "
                f"(max {max_total_size})"
            )
        if not is_directory and member.lower().endswith(".zip"):
            raise UnsafeArchiveError(f"nested archive: {member}")
        inspected.append((info, member, is_directory))
    return inspected


def safe_extract(
    zip_path: str | Path,
    extract_to: str | Path,
    *,
    max_entries: int = 1000,
    max_total_size: int = 500 * 1024 * 1024,
    max_compression_ratio: float = 100,
) -> ExtractionReport:
    """Extract a ZIP atomically after applying bounded-input checks."""
    destination = Path(extract_to)
    staging = Path(
        tempfile.mkdtemp(prefix=f"{destination.name}.staging-", dir=destination.parent)
    )
    bytes_written = 0
    files_created = 0
    try:
        with zipfile.ZipFile(zip_path) as archive:
            members = inspect_members(
                archive,
                max_entries=max_entries,
                max_total_size=max_total_size,
                max_compression_ratio=max_compression_ratio,
            )
            for info, member, is_directory in members:
                target = staging / Path(member)
                if is_directory:
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as source, target.open("xb") as output:
                    while chunk := source.read(1024 * 1024):
                        bytes_written += len(chunk)
                        if bytes_written > max_total_size:
                            raise UnsafeArchiveError(
                                f"actual size too large: {bytes_written} bytes "
                                f"(max {max_total_size})"
                            )
                        output.write(chunk)
                files_created += 1
        staging.rename(destination)
        return ExtractionReport("accepted", "policy passed", bytes_written, files_created)
    except (OSError, RuntimeError, UnsafeArchiveError, zipfile.BadZipFile) as error:
        shutil.rmtree(staging, ignore_errors=True)
        return ExtractionReport("rejected", str(error), bytes_written, 0)


def run_manifest(manifest_path: Path, output_path: Path) -> list[dict[str, object]]:
    """Run every fixture in a manifest and write its result matrix."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    results = []
    for case in manifest["cases"]:
        fixture = manifest_path.parent / case["file"]
        with tempfile.TemporaryDirectory(prefix="zip-lab-") as temp_dir:
            destination = Path(temp_dir) / "extracted"
            report = safe_extract(
                fixture,
                destination,
                max_entries=4,
                max_total_size=32,
                max_compression_ratio=50,
            )
            results.append(
                {
                    "case": case["name"],
                    "expected": case["expected"],
                    **asdict(report),
                    "destination_exists": destination.exists(),
                }
            )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    results = run_manifest(args.fixtures, args.out)
    accepted = sum(result["decision"] == "accepted" for result in results)
    print(f"cases={len(results)} accepted={accepted} rejected={len(results) - accepted}")


if __name__ == "__main__":
    main()
