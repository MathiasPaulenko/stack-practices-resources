from pathlib import Path

from safe_extract import safe_extract


report = safe_extract(
    "upload.zip",
    Path("extracted"),
    max_entries=1000,
    max_total_size=500 * 1024 * 1024,
    max_compression_ratio=100,
)
if report.decision != "accepted":
    raise RuntimeError(report.reason)

print(f"Extracted {report.files_created} files")