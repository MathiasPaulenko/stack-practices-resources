"""Run the Python benchmark over the corpus and write results/python-results.json.

Measures, per fixture and library: whether extraction completed, what error
type came back when it did not, how many characters came out, how long it
took, and task-specific checks (table cell accuracy against ground truth,
reading order on the two-column paper, scan detection, encryption handling,
malformed recovery, broken-encoding match ratio).
"""

import json
import re
import time
from pathlib import Path

import pdfplumber
import pikepdf
import pymupdf
import pypdf

HERE = Path(__file__).parent
CORPUS = HERE / "corpus"
RESULTS = HERE / "results"
PASSWORD = "corpus-pass"

GROUND_TRUTH = {
    "simple-marker": "Total spend on replacement parts was 12,480.55",
    "invoice-cells": [
        ["Item", "Description", "Qty", "Unit price", "Amount"],
        ["HP-1042", "Stainless hex bolts M8 x 40 (box of 100)", "12", "18.40", "220.80"],
        ["HP-2210", "Nitrile gasket sheet 300 x 300 mm", "4", "9.75", "39.00"],
        ["HP-3307", "Copper sealing washer M8 (pack of 50)", "6", "3.20", "19.20"],
    ],
    "left-column-start": "Extraction pipelines fail in ways that are hard to predict",
    "right-column-start": "the reading order survived",
    "broken-encoding-visible": "Supplier statement March 2026",
}


def timed(fn):
    start = time.perf_counter()
    outcome = {"status": "ok", "error": None, "text": ""}
    try:
        outcome["text"] = fn() or ""
    except Exception as exc:  # noqa: BLE001 - the error type IS the measurement
        outcome["status"] = "error"
        outcome["error"] = type(exc).__name__
    outcome["ms"] = round((time.perf_counter() - start) * 1000, 1)
    outcome["chars"] = len(outcome["text"].strip())
    return outcome


def extract_pypdf(path: Path, password: str | None = None) -> str:
    reader = pypdf.PdfReader(str(path))
    if reader.is_encrypted:
        if password is None:
            reader.decrypt("")
        else:
            reader.decrypt(password)
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def extract_pdfplumber(path: Path, password: str | None = None) -> str:
    with pdfplumber.open(str(path), password=password or "") as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def extract_pymupdf(path: Path, password: str | None = None) -> str:
    doc = pymupdf.open(str(path))
    if doc.needs_pass:
        doc.authenticate(password or "")
    text = "\n".join(page.get_text() for page in doc)
    doc.close()
    return text


def reading_order_ok(text: str) -> bool:
    """Left column body must appear before the right column opening line."""
    left = text.find(GROUND_TRUTH["left-column-start"])
    right = text.find(GROUND_TRUTH["right-column-start"])
    if left == -1:
        return False
    if right == -1:
        return True
    return left < right


def cell_accuracy(table: list[list[str | None]]) -> float:
    expected = GROUND_TRUTH["invoice-cells"]
    total = sum(len(row) for row in expected)
    if total == 0:
        return 0.0
    hits = 0
    flat = [[("" if c is None else c) for c in row] for row in table]
    for exp_row in expected:
        for cell in exp_row:
            if any(cell in row for row in flat):
                hits += 1
    return round(hits / total, 3)


def table_check(path: Path, settings: dict | None = None) -> dict:
    outcome = {"status": "ok", "error": None, "tables": 0, "cell_accuracy": 0.0}
    start = time.perf_counter()
    try:
        with pdfplumber.open(str(path)) as pdf:
            kwargs = {"table_settings": settings} if settings else {}
            tables = pdf.pages[0].extract_tables(**kwargs)
            outcome["tables"] = len(tables)
            if tables:
                outcome["cell_accuracy"] = max(cell_accuracy(t) for t in tables)
                outcome["first_row"] = tables[0][0]
    except Exception as exc:  # noqa: BLE001
        outcome["status"] = "error"
        outcome["error"] = type(exc).__name__
    outcome["ms"] = round((time.perf_counter() - start) * 1000, 1)
    return outcome


def font_count(path: Path) -> int | None:
    try:
        doc = pymupdf.open(str(path))
        if doc.needs_pass:
            doc.authenticate(PASSWORD)
        count = len(doc[0].get_fonts()) if len(doc) else 0
        doc.close()
        return count
    except Exception:  # noqa: BLE001 - malformed files may not even open here
        return None


def match_ratio(text: str, expected: str) -> float:
    """Share of expected words that survive extraction, in order or not."""
    if not expected:
        return 0.0
    words = expected.split()
    hits = sum(1 for w in words if w in text)
    return round(hits / len(words), 3)


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    report: dict = {"libraries": {}, "fixtures": {}}

    versions = {
        "pypdf": pypdf.__version__,
        "pdfplumber": pdfplumber.__version__,
        "pymupdf": pymupdf.__version__,
        "pikepdf": pikepdf.__version__,
        "python": f"{__import__('sys').version_info.major}.{__import__('sys').version_info.minor}",
    }
    report["libraries"] = versions

    extractors = {
        "pypdf": extract_pypdf,
        "pdfplumber": extract_pdfplumber,
        "pymupdf": extract_pymupdf,
    }

    fixtures = sorted(p.name for p in CORPUS.glob("*.pdf"))
    for name in fixtures:
        path = CORPUS / name
        entry: dict = {"size_bytes": path.stat().st_size, "fonts": font_count(path) if name != "malformed-truncated.pdf" else None}

        # 1. Plain text extraction per library, no password supplied.
        per_lib = {}
        for lib, fn in extractors.items():
            per_lib[lib] = timed(lambda fn=fn: fn(path))
        entry["text_extraction"] = per_lib

        # 2. Task-specific checks.
        checks: dict = {}
        if name == "simple-text.pdf":
            for lib in extractors:
                text = re.sub(r"\s+", " ", per_lib[lib]["text"])
                checks.setdefault("marker_found", {})[lib] = GROUND_TRUTH["simple-marker"] in text
        elif name in ("invoice-bordered-table.pdf", "borderless-table.pdf"):
            checks["table_default"] = table_check(path)
            if name == "borderless-table.pdf":
                checks["table_text_strategy"] = table_check(
                    path, {"vertical_strategy": "text", "horizontal_strategy": "text"}
                )
        elif name == "two-column-paper.pdf":
            checks["reading_order_ok"] = {
                lib: reading_order_ok(per_lib[lib]["text"]) for lib in extractors
            }
            with pdfplumber.open(str(path)) as pdf:
                page = pdf.pages[0]
                left = page.crop((0, 0, 290, page.height))
                right = page.crop((290, 0, page.width, page.height))
                cropped = (left.extract_text() or "") + "\n" + (right.extract_text() or "")
            checks["reading_order_after_crop"] = reading_order_ok(cropped)
        elif name == "scanned-image-only.pdf":
            checks["empty_extraction"] = {
                lib: per_lib[lib]["chars"] == 0 for lib in extractors
            }
        elif name == "encrypted.pdf":
            with_pass = {}
            for lib, fn in extractors.items():
                with_pass[lib] = timed(lambda fn=fn: fn(path, PASSWORD))
            checks["with_password"] = with_pass
        elif name == "malformed-truncated.pdf":
            repair = {"status": "ok", "error": None}
            try:
                repaired = RESULTS / "_repaired.pdf"
                with pikepdf.open(str(path)) as pdf:
                    pdf.save(str(repaired))
                r = pypdf.PdfReader(str(repaired))
                repair["chars_after_repair"] = len((r.pages[0].extract_text() or "").strip())
                repaired.unlink()
            except Exception as exc:  # noqa: BLE001
                repair["status"] = "error"
                repair["error"] = type(exc).__name__
            checks["pikepdf_repair"] = repair
        elif name == "broken-encoding-cid.pdf":
            checks["visible_text_match_ratio"] = {
                lib: match_ratio(per_lib[lib]["text"], GROUND_TRUTH["broken-encoding-visible"])
                for lib in extractors
            }
        entry["checks"] = checks
        report["fixtures"][name] = entry

    out = RESULTS / "python-results.json"
    out.write_text(json.dumps(report, indent=2))
    print(f"wrote {out}")
    for name, entry in report["fixtures"].items():
        line = " | ".join(
            f"{lib}:{r['status'][0]}{r['chars']}c/{r['ms']}ms"
            for lib, r in entry["text_extraction"].items()
        )
        print(f"{name}: fonts={entry['fonts']} {line}")


if __name__ == "__main__":
    main()
