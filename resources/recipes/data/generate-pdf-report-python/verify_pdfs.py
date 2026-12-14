"""Validate the PDFs produced by the fpdf2 and ReportLab report generators."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

import fpdf
import reportlab
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "orders_report_fixture.csv"
OUTPUT_DIR = ROOT / "output"
TITLE = "Operations revenue report - Q3 2026"


def load_orders() -> list[dict[str, str]]:
    with DATA_PATH.open(newline="", encoding="utf-8") as csvfile:
        return list(csv.DictReader(csvfile))


def order_amount(row: dict[str, str]) -> Decimal:
    return Decimal(row["quantity"]) * Decimal(row["unit_price"])


def money(value: Decimal) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.2f}"


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def verify_pdf(path: Path, rows: list[dict[str, str]]) -> dict[str, object]:
    total = sum(order_amount(row) for row in rows)
    reader = PdfReader(path)
    pages = [page.extract_text() or "" for page in reader.pages]
    full_text = normalize(" ".join(pages))
    second_page = normalize(pages[1]) if len(pages) > 1 else ""
    metadata_title = reader.metadata.title if reader.metadata else None

    checks = {
        "exists": path.exists(),
        "at_least_two_pages": len(reader.pages) >= 2,
        "metadata_title": metadata_title == TITLE,
        "report_title": TITLE in full_text,
        "row_count_summary": f"{len(rows)} orders" in full_text,
        "total_revenue_summary": money(total) in full_text,
        "unicode_customer": "Müller GmbH" in full_text or "José Alvarez" in full_text,
        "cjk_text_extracted": "北京精密机械" in full_text and "高精度输送带" in full_text,
        "long_product_wrapped": "customer-approved engineering note" in full_text,
        "header_repeated_on_page_2": "Order" in second_page and "Product" in second_page,
    }

    return {
        "file": str(path.relative_to(ROOT)),
        "pages": len(reader.pages),
        "bytes": path.stat().st_size if path.exists() else 0,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "",
        "metadata_title": metadata_title,
        "checks": checks,
        "passed": all(checks.values()),
    }


def main() -> int:
    rows = load_orders()
    results = [
        verify_pdf(OUTPUT_DIR / "fpdf2_report.pdf", rows),
        verify_pdf(OUTPUT_DIR / "reportlab_report.pdf", rows),
    ]
    payload = {
        "python": sys.version.split()[0],
        "fpdf2": fpdf.__version__,
        "reportlab": reportlab.Version,
        "dataset_rows": len(rows),
        "results": results,
        "passed": all(result["passed"] for result in results),
    }

    OUTPUT_DIR.mkdir(exist_ok=True)
    (OUTPUT_DIR / "verification.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    lines = [
        f"verification python={payload['python']} fpdf2={payload['fpdf2']} reportlab={payload['reportlab']}",
    ]
    for result in results:
        status = "PASS" if result["passed"] else "FAIL"
        lines.append(
            f"{status} {result['file']}: pages={result['pages']} bytes={result['bytes']} "
            + ", ".join(f"{name}={value}" for name, value in result["checks"].items())
        )
    lines.append(f"overall={'PASS' if payload['passed'] else 'FAIL'}")
    for result in results:
        lines.append(f"sha256 {result['file']}={result['sha256']}")
    transcript = "\n".join(lines) + "\n"
    (OUTPUT_DIR / "verification.txt").write_text(transcript, encoding="utf-8")
    print(transcript, end="")
    return 0 if payload["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
