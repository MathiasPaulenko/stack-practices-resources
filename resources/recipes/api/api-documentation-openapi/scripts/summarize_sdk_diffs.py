"""Create compact unified diffs for the generated v1/v2 client models and APIs."""
import difflib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {
    "typescript-axios": [
        ("api.ts", "typescript-book-api-v1-v2.patch"),
    ],
    "python": [
        ("openapi_client/models/book.py", "python-book-v1-v2.patch"),
        ("openapi_client/models/ebook_format.py", "python-ebook-format-v1-v2.patch"),
        ("openapi_client/api/books_api.py", "python-books-api-v1-v2.patch"),
    ],
    "java": [
        ("src/main/java/org/openapitools/client/model/Book.java", "java-book-v1-v2.patch"),
        ("src/main/java/org/openapitools/client/model/EbookFormat.java", "java-ebook-format-v1-v2.patch"),
        ("src/main/java/org/openapitools/client/api/BooksApi.java", "java-books-api-v1-v2.patch"),
    ],
}


def diff_count(diff, prefix):
    return sum(1 for line in diff if line.startswith(prefix) and not line.startswith(prefix * 3))


def main() -> None:
    out_dir = ROOT / "results" / "diffs"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    totals = {}
    for generator, targets in TARGETS.items():
        totals[generator] = {"addedLines": 0, "removedLines": 0}
        for relative, patch_name in targets:
            v1 = ROOT / "results" / "versioning" / f"{generator}-book-api-v1" / relative
            v2 = ROOT / "results" / "versioning" / f"{generator}-book-api-v2" / relative
            if not v1.exists() or not v2.exists():
                raise SystemExit(f"missing generated client files for {generator}; run scripts/run_sdk_versioning_matrix.sh first")
            before = v1.read_text(encoding="utf-8").splitlines()
            after = v2.read_text(encoding="utf-8").splitlines()
            diff = list(difflib.unified_diff(before, after, fromfile=f"v1/{relative}", tofile=f"v2/{relative}", lineterm=""))
            patch = out_dir / patch_name
            patch.write_text(chr(10).join(diff) + chr(10), encoding="utf-8")
            added = diff_count(diff, "+")
            removed = diff_count(diff, "-")
            totals[generator]["addedLines"] += added
            totals[generator]["removedLines"] += removed
            rows.append({
                "generator": generator,
                "file": relative,
                "diff": str(patch.relative_to(ROOT)).replace("\\", "/"),
                "addedLines": added,
                "removedLines": removed,
            })
    payload = {"files": rows, "totals": totals}
    (ROOT / "results" / "sdk-diff-summary.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(totals, indent=2))


if __name__ == "__main__":
    main()
